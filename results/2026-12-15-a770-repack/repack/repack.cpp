// Repacked-layout microbenchmark for task 1 of the 2026-12-15 session: how much faster are Inkling's dense q8_0
// and IQ3_XXS mat-vecs with a layout that allows 16-byte loads, at the model's shapes and reading from VRAM?
//
// Each kernel variant runs NCALLS dependent dispatches (a barrier between each, as in the model), each on a
// different copy of the weights (q8_0: copies totalling >= 256 MB; IQ3_XXS: 8 random experts of 128 per call),
// so the reads come from VRAM, not L2 (16 MB). Times are GPU timestamps around the whole sequence, median of REPS.
// Every variant's output is checked against a CPU reference computed from the same logical matrix.
//
// Build: ./build.sh     Run: ./repack [q8|iq3|all]
#include <vulkan/vulkan.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <random>
#include <string>
#include <vector>
#include "iq3xxs_grid.h"

#define CK(x) do { VkResult r_ = (x); if (r_ != VK_SUCCESS) { fprintf(stderr, "%s failed: %d (line %d)\n", #x, r_, __LINE__); exit(1); } } while (0)

static std::vector<uint32_t> load_spv(const std::string & path) {
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f) { fprintf(stderr, "cannot open %s\n", path.c_str()); exit(1); }
    size_t sz = f.tellg(); f.seekg(0);
    std::vector<uint32_t> v(sz / 4);
    f.read((char *) v.data(), sz);
    return v;
}

static float half_to_float(uint16_t h) {
    const uint32_t s = (h >> 15) & 1, e = (h >> 10) & 31, m = h & 1023;
    float v = e == 0 ? std::ldexp((float) m, -24) : std::ldexp((float) (m | 1024), (int) e - 25);
    return s ? -v : v;
}
static uint16_t float_to_half(float f) { // normal range only, round to nearest
    int e; float m = std::frexp(std::fabs(f), &e); // f = m * 2^e, m in [0.5, 1)
    uint32_t mant = (uint32_t) std::lround(m * 2048.0f); // 11 bits incl. implicit
    if (mant == 2048) { mant = 1024; e++; }
    uint16_t h = (uint16_t) (((e + 14) << 10) | (mant & 1023));
    return f < 0 ? (h | 0x8000) : h;
}

struct Buf { VkBuffer b; VkDeviceMemory m; void * p; VkDeviceSize sz; };

static const int NCALLS = 256, REPS = 9;

struct Ctx {
    VkPhysicalDevice pd; VkPhysicalDeviceProperties props; VkDevice dev; VkQueue q; uint32_t qfi;
    VkPhysicalDeviceMemoryProperties mp;
    VkDescriptorSetLayout dsl; VkPipelineLayout pl; VkDescriptorPool dp; VkDescriptorSet ds;
    VkCommandPool cp; VkCommandBuffer cb; VkQueryPool qp; VkFence fence;
    Buf A, AS, B, D, IDS, GRID;
};
static Ctx C;

// host: mapped memory (device-local + host-visible = ReBAR); staging: host memory for uploads; else device-local only
static Buf mkbuf(VkDeviceSize sz, int kind = 0) {
    Buf r{}; r.sz = sz;
    VkBufferCreateInfo bci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    bci.size = sz; bci.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT | VK_BUFFER_USAGE_TRANSFER_SRC_BIT;
    CK(vkCreateBuffer(C.dev, &bci, nullptr, &r.b));
    VkMemoryRequirements req; vkGetBufferMemoryRequirements(C.dev, r.b, &req);
    const VkMemoryPropertyFlags want = kind == 0 ? VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT | VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT
                                     : kind == 1 ? VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT
                                                 : VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
    const VkMemoryPropertyFlags avoid = kind == 1 ? VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT : kind == 2 ? VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT : 0;
    uint32_t mt = UINT32_MAX;
    for (uint32_t i = 0; i < C.mp.memoryTypeCount; ++i)
        if ((req.memoryTypeBits & (1u << i)) && (C.mp.memoryTypes[i].propertyFlags & want) == want && !(C.mp.memoryTypes[i].propertyFlags & avoid)) { mt = i; break; }
    if (mt == UINT32_MAX) { fprintf(stderr, "no memory type for kind %d\n", kind); exit(1); }
    if (kind == 2) {
        VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO}; mai.allocationSize = req.size; mai.memoryTypeIndex = mt;
        CK(vkAllocateMemory(C.dev, &mai, nullptr, &r.m));
        CK(vkBindBufferMemory(C.dev, r.b, r.m, 0));
        return r;
    }
    if (mt == UINT32_MAX) { fprintf(stderr, "no device-local host-visible memory (ReBAR off?)\n"); exit(1); }
    VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO}; mai.allocationSize = req.size; mai.memoryTypeIndex = mt;
    CK(vkAllocateMemory(C.dev, &mai, nullptr, &r.m));
    CK(vkBindBufferMemory(C.dev, r.b, r.m, 0));
    CK(vkMapMemory(C.dev, r.m, 0, sz, 0, &r.p));
    return r;
}

static void init_vulkan() {
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO}; app.apiVersion = VK_API_VERSION_1_3;
    VkInstanceCreateInfo ici{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO}; ici.pApplicationInfo = &app;
    VkInstance inst; CK(vkCreateInstance(&ici, nullptr, &inst));
    uint32_t npd = 0; vkEnumeratePhysicalDevices(inst, &npd, nullptr);
    std::vector<VkPhysicalDevice> pds(npd); vkEnumeratePhysicalDevices(inst, &npd, pds.data());
    C.pd = VK_NULL_HANDLE;
    for (auto d : pds) { vkGetPhysicalDeviceProperties(d, &C.props); if (C.props.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU) { C.pd = d; break; } }
    if (!C.pd) { fprintf(stderr, "no discrete GPU\n"); exit(1); }
    printf("device: %s\n", C.props.deviceName);
    uint32_t nq = 0; vkGetPhysicalDeviceQueueFamilyProperties(C.pd, &nq, nullptr);
    std::vector<VkQueueFamilyProperties> qf(nq); vkGetPhysicalDeviceQueueFamilyProperties(C.pd, &nq, qf.data());
    C.qfi = 0; for (uint32_t i = 0; i < nq; ++i) if (qf[i].queueFlags & VK_QUEUE_COMPUTE_BIT) { C.qfi = i; break; }

    VkPhysicalDeviceVulkan13Features en13{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES};
    en13.subgroupSizeControl = VK_TRUE; en13.computeFullSubgroups = VK_TRUE;
    VkPhysicalDeviceVulkan12Features en12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES}; en12.pNext = &en13;
    en12.storageBuffer8BitAccess = VK_TRUE; en12.shaderInt8 = VK_TRUE;
    VkPhysicalDeviceVulkan11Features en11{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES}; en11.pNext = &en12;
    en11.storageBuffer16BitAccess = VK_TRUE;
    VkPhysicalDeviceFeatures2 f2{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2}; f2.pNext = &en11; f2.features.shaderInt16 = VK_TRUE;

    float prio = 1.0f;
    VkDeviceQueueCreateInfo qci{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO}; qci.queueFamilyIndex = C.qfi; qci.queueCount = 1; qci.pQueuePriorities = &prio;
    VkDeviceCreateInfo dci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO}; dci.pNext = &f2; dci.queueCreateInfoCount = 1; dci.pQueueCreateInfos = &qci;
    CK(vkCreateDevice(C.pd, &dci, nullptr, &C.dev));
    vkGetDeviceQueue(C.dev, C.qfi, 0, &C.q);
    vkGetPhysicalDeviceMemoryProperties(C.pd, &C.mp);

    VkDescriptorSetLayoutBinding bnd[5];
    for (int i = 0; i < 5; ++i) bnd[i] = {(uint32_t) i, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr};
    VkDescriptorSetLayoutCreateInfo dslci{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO}; dslci.bindingCount = 5; dslci.pBindings = bnd;
    CK(vkCreateDescriptorSetLayout(C.dev, &dslci, nullptr, &C.dsl));
    VkPushConstantRange pcr{VK_SHADER_STAGE_COMPUTE_BIT, 0, 64};
    VkPipelineLayoutCreateInfo plci{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    plci.setLayoutCount = 1; plci.pSetLayouts = &C.dsl; plci.pushConstantRangeCount = 1; plci.pPushConstantRanges = &pcr;
    CK(vkCreatePipelineLayout(C.dev, &plci, nullptr, &C.pl));

    C.A = mkbuf(300ull << 20, getenv("A_MAPPED") ? 0 : 2); C.AS = mkbuf(300ull << 20, 1);
    printf("weights in %s memory\n", getenv("A_MAPPED") ? "device-local host-visible (ReBAR)" : "device-local"); C.B = mkbuf(1 << 20); C.D = mkbuf(1 << 20); C.IDS = mkbuf(NCALLS * 8 * 4); C.GRID = mkbuf(1024);
    memcpy(C.GRID.p, iq3xxs_grid, 1024);

    VkDescriptorPoolSize ps{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 5};
    VkDescriptorPoolCreateInfo dpci{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO}; dpci.maxSets = 1; dpci.poolSizeCount = 1; dpci.pPoolSizes = &ps;
    CK(vkCreateDescriptorPool(C.dev, &dpci, nullptr, &C.dp));
    VkDescriptorSetAllocateInfo dsai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO}; dsai.descriptorPool = C.dp; dsai.descriptorSetCount = 1; dsai.pSetLayouts = &C.dsl;
    CK(vkAllocateDescriptorSets(C.dev, &dsai, &C.ds));
    Buf * bs[5] = {&C.A, &C.B, &C.D, &C.IDS, &C.GRID};
    VkDescriptorBufferInfo dbi[5]; VkWriteDescriptorSet wds[5];
    for (int i = 0; i < 5; ++i) {
        dbi[i] = {bs[i]->b, 0, VK_WHOLE_SIZE};
        wds[i] = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET}; wds[i].dstSet = C.ds; wds[i].dstBinding = i; wds[i].descriptorCount = 1;
        wds[i].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER; wds[i].pBufferInfo = &dbi[i];
    }
    vkUpdateDescriptorSets(C.dev, 5, wds, 0, nullptr);

    VkCommandPoolCreateInfo cpi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; cpi.queueFamilyIndex = C.qfi; cpi.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
    CK(vkCreateCommandPool(C.dev, &cpi, nullptr, &C.cp));
    VkCommandBufferAllocateInfo cbai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO}; cbai.commandPool = C.cp; cbai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY; cbai.commandBufferCount = 1;
    CK(vkAllocateCommandBuffers(C.dev, &cbai, &C.cb));
    VkQueryPoolCreateInfo qpci{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO}; qpci.queryType = VK_QUERY_TYPE_TIMESTAMP; qpci.queryCount = 2;
    CK(vkCreateQueryPool(C.dev, &qpci, nullptr, &C.qp));
    VkFenceCreateInfo fci{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO}; CK(vkCreateFence(C.dev, &fci, nullptr, &C.fence));
}

static VkPipeline mkpipe(const std::string & path, const std::vector<uint32_t> & spec = {}) {
    auto code = load_spv(path);
    VkShaderModuleCreateInfo smci{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO}; smci.codeSize = code.size() * 4; smci.pCode = code.data();
    VkShaderModule sm; CK(vkCreateShaderModule(C.dev, &smci, nullptr, &sm));
    VkPipelineShaderStageRequiredSubgroupSizeCreateInfo rss{VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_REQUIRED_SUBGROUP_SIZE_CREATE_INFO};
    rss.requiredSubgroupSize = 16;
    VkComputePipelineCreateInfo cpci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    cpci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, &rss, VK_PIPELINE_SHADER_STAGE_CREATE_REQUIRE_FULL_SUBGROUPS_BIT,
                  VK_SHADER_STAGE_COMPUTE_BIT, sm, "main", nullptr};
    std::vector<VkSpecializationMapEntry> me;
    for (uint32_t i = 0; i < spec.size(); ++i) me.push_back({i, i * 4, 4});
    VkSpecializationInfo si{(uint32_t) me.size(), me.data(), spec.size() * 4, spec.data()};
    if (!spec.empty()) cpci.stage.pSpecializationInfo = &si;
    cpci.layout = C.pl;
    VkPipeline p; CK(vkCreateComputePipelines(C.dev, VK_NULL_HANDLE, 1, &cpci, nullptr, &p));
    return p;
}

// Runs ncalls dispatches; pc(i) gives call i's push constants. Returns the median µs per call.
template <typename F>
static double run_once(VkPipeline pipe, uint32_t gx, uint32_t gy, int ncalls, F pc, int reps);
template <typename F>
static double run(VkPipeline pipe, uint32_t gx, uint32_t gy, int ncalls, F pc) {
    if (ncalls > 1) run_once(pipe, gx, gy, ncalls, pc, 2); // warm-up
    return run_once(pipe, gx, gy, ncalls, pc, REPS);
}
template <typename F>
static double run_once(VkPipeline pipe, uint32_t gx, uint32_t gy, int ncalls, F pc, int reps) {
    VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    mb.srcAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT; mb.dstAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT;
    std::vector<double> t;
    for (int r = 0; r < reps; ++r) {
        VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        CK(vkBeginCommandBuffer(C.cb, &bi));
        vkCmdResetQueryPool(C.cb, C.qp, 0, 2);
        vkCmdBindDescriptorSets(C.cb, VK_PIPELINE_BIND_POINT_COMPUTE, C.pl, 0, 1, &C.ds, 0, nullptr);
        vkCmdBindPipeline(C.cb, VK_PIPELINE_BIND_POINT_COMPUTE, pipe);
        vkCmdWriteTimestamp(C.cb, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, C.qp, 0);
        for (int i = 0; i < ncalls; ++i) {
            auto v = pc(i); v.resize(16, 0);
            vkCmdPushConstants(C.cb, C.pl, VK_SHADER_STAGE_COMPUTE_BIT, 0, 64, v.data());
            vkCmdDispatch(C.cb, gx, gy, 1);
            vkCmdPipelineBarrier(C.cb, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, 0, 1, &mb, 0, nullptr, 0, nullptr);
        }
        vkCmdWriteTimestamp(C.cb, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, C.qp, 1);
        CK(vkEndCommandBuffer(C.cb));
        VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO}; si.commandBufferCount = 1; si.pCommandBuffers = &C.cb;
        CK(vkResetFences(C.dev, 1, &C.fence));
        CK(vkQueueSubmit(C.q, 1, &si, C.fence));
        if (vkWaitForFences(C.dev, 1, &C.fence, VK_TRUE, 10ull * 1000 * 1000 * 1000) != VK_SUCCESS) { fprintf(stderr, "timeout\n"); exit(2); }
        uint64_t ts[2]; CK(vkGetQueryPoolResults(C.dev, C.qp, 0, 2, sizeof(ts), ts, 8, VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WAIT_BIT));
        t.push_back((ts[1] - ts[0]) * C.props.limits.timestampPeriod * 1e-3 / ncalls);
    }
    std::sort(t.begin(), t.end());
    return t[t.size() / 2];
}

static double check(const std::vector<float> & ref, size_t n) {
    const float * out = (const float *) C.D.p;
    double maxrel = 0, scale = 0;
    for (size_t i = 0; i < n; ++i) scale = std::max(scale, (double) std::fabs(ref[i]));
    for (size_t i = 0; i < n; ++i) maxrel = std::max(maxrel, std::fabs(out[i] - ref[i]) / scale);
    return maxrel;
}

static void uploadA() {
    if (C.A.p) { memcpy(C.A.p, C.AS.p, C.A.sz); return; }
    VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
    CK(vkBeginCommandBuffer(C.cb, &bi));
    VkBufferCopy bc{0, 0, C.A.sz}; vkCmdCopyBuffer(C.cb, C.AS.b, C.A.b, 1, &bc);
    CK(vkEndCommandBuffer(C.cb));
    VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO}; si.commandBufferCount = 1; si.pCommandBuffers = &C.cb;
    CK(vkResetFences(C.dev, 1, &C.fence)); CK(vkQueueSubmit(C.q, 1, &si, C.fence));
    CK(vkWaitForFences(C.dev, 1, &C.fence, VK_TRUE, UINT64_MAX));
}

static std::mt19937 rng(1234);

static void bench_q8() {
    struct Shape { uint32_t m, k, calls_per_token; };
    const std::vector<Shape> shapes = getenv("QWEN") ? std::vector<Shape>{{260, 8192, 40}, {512, 2048, 52}, {64, 2048, 15}, {2048, 512, 21}, {8192, 256, 41}, {2048, 4096, 20}}
                                                     : std::vector<Shape>{{1024, 2304, 86}, {3072, 2304, 72}, {2304, 3072, 43}, {384, 2304, 33}};
    struct Var { const char * name; bool orig; int rows; };
    const std::vector<Var> vars = getenv("QWEN") ? std::vector<Var>{
        {"lean_r4", true, 4}, {"lean_r2", true, 2}, {"lean_r1", true, 1},
        {"lean128_r1", true, 1}, {"lean256_r1", true, 1}, {"lean256_r2", true, 2}, {"lean512_r1", true, 1}, {"lean1024_r1", true, 1},
    } : std::vector<Var>{
        {"real_r2", true, 2}, {"real_r1", true, 1}, {"real_r4", true, 4}, {"lean_r2", true, 2}, {"lean_r4", true, 4},
        {"orig_r2", true, 2}, {"orig_r1", true, 1}, {"orig_r4", true, 4}, {"orig_r8", true, 8}, {"ospec_r4", true, 4}, {"ospec_r2", true, 2},
        {"o16_r2", true, 2}, {"o16_r4", true, 4}, {"o32_r2", true, 2}, {"o32_r4", true, 4},
        {"rp8_r2", false, 2}, {"rp16_r1", false, 1}, {"rp16_r2", false, 2}, {"rp16_r4", false, 4},
        {"rp32_r1", false, 1}, {"rp32_r2", false, 2}, {"bw16_r2", false, 2},
    };
    printf("\n== dense q8_0 mat-vec, %d dependent calls, median of %d (us per call, GB/s of weight bytes)\n", NCALLS, REPS);
    std::vector<double> token_us(vars.size(), 0.0);
    for (const auto & s : shapes) {
        const size_t nel = (size_t) s.m * s.k, nblk = nel / 32;
        std::vector<int8_t> q(nel); std::vector<uint16_t> d(nblk);
        for (auto & v : q) v = (int8_t) (rng() & 0xff);
        for (auto & v : d) v = float_to_half(0.001f + 0.01f * (rng() % 1000) / 1000.0f);
        std::vector<float> b(s.k);
        for (auto & v : b) v = ((int) (rng() % 2001) - 1000) / 1000.0f;
        memcpy(C.B.p, b.data(), s.k * 4);
        std::vector<float> ref(s.m);
        for (uint32_t r = 0; r < s.m; ++r) {
            double acc = 0;
            for (uint32_t c = 0; c < s.k; c += 32) {
                double part = 0;
                for (uint32_t j = 0; j < 32; ++j) part += q[(size_t) r * s.k + c + j] * (double) b[c + j];
                acc += part * half_to_float(d[((size_t) r * s.k + c) / 32]);
            }
            ref[r] = (float) acc;
        }
        // layouts
        std::vector<uint8_t> orig(nblk * 34), rp(nel + nblk * 2);
        for (size_t i = 0; i < nblk; ++i) { memcpy(&orig[i * 34], &d[i], 2); memcpy(&orig[i * 34 + 2], &q[i * 32], 32); }
        memcpy(rp.data(), q.data(), nel); memcpy(rp.data() + nel, d.data(), nblk * 2);
        const size_t copy_orig = (orig.size() + 255) & ~255ull, copy_rp = (rp.size() + 255) & ~255ull;
        const size_t bytes = nel + nblk * 2;
        printf("m %u k %u (%.2f MB, %u calls/token)\n", s.m, s.k, bytes / 1e6, s.calls_per_token);
        int last_layout = -1; uint32_t ncopies = 0; size_t copy = 0;
        for (size_t vi = 0; vi < vars.size(); ++vi) {
            const auto & v = vars[vi];
            const int layout = v.orig ? 0 : 1;
            if (layout != last_layout) {
                copy = layout == 0 ? copy_orig : copy_rp;
                ncopies = (uint32_t) std::min<size_t>(C.A.sz / copy, 256);
                const auto & src = layout == 0 ? orig : rp;
                for (uint32_t c = 0; c < ncopies; ++c) memcpy((uint8_t *) C.AS.p + c * copy, src.data(), src.size());
                uploadA();
                last_layout = layout;
            }
            const bool real = strncmp(v.name, "real", 4) == 0 || strncmp(v.name, "lean", 4) == 0;
            if (real) { // llama.cpp's kernel addresses the copies as batches: they must be contiguous (34-byte blocks)
                ncopies = (uint32_t) std::min<size_t>(C.A.sz / orig.size(), 256);
                for (uint32_t c = 0; c < ncopies; ++c) memcpy((uint8_t *) C.AS.p + c * orig.size(), orig.data(), orig.size());
                uploadA();
                last_layout = -1;
            }
            const uint32_t wg = (v.name[0] == 'l' && isdigit(v.name[4])) ? (uint32_t) atoi(v.name + 4) : 64u;
            VkPipeline p = real ? mkpipe(v.name[0] == 'r' ? "real_q8.spv" : "lean_q8.spv", {wg, (uint32_t) v.rows, 1u})
                                : strncmp(v.name, "ospec", 5) == 0 ? mkpipe("q8_ospec.spv", {0u, (uint32_t) v.rows})
                                : mkpipe(std::string("q8_") + v.name + ".spv");
            auto pc = [&](int i) {
                if (real) // ncols, stride_a, stride_b, stride_d, batch strides a/b/d, fusion, base_wg_y, ne02, ne12, bcast2, bcast3
                    return std::vector<uint32_t>{s.k, s.k, s.k, s.m, (uint32_t) nel, 0, 0, 0, (uint32_t) (i % ncopies), ncopies, ncopies, 1, 1};
                const uint32_t off = (uint32_t) ((i % ncopies) * copy);
                return std::vector<uint32_t>{s.m, s.k, off, off + (uint32_t) nel, 0, 0, 0, 0};
            };
            memset(C.D.p, 0, s.m * 4);
            run(p, s.m / v.rows, 1, 1, [&](int i) { return real ? pc(0) : std::vector<uint32_t>{s.m, s.k, 0, (uint32_t) nel, 0, 0, 0, 0}; });
            const double err = strncmp(v.name, "bw", 2) == 0 ? -1 : check(ref, s.m);
            const double us = run(p, s.m / v.rows, 1, NCALLS, pc);
            token_us[vi] += us * s.calls_per_token;
            printf("  %-9s %8.2f us %7.1f GB/s  (copies %u)  max rel err %s\n", v.name, us, bytes / us * 1e-3, ncopies,
                   err < 0 ? "n/a" : (std::to_string(err)).c_str());
            vkDestroyPipeline(C.dev, p, nullptr);
        }
    }
    printf("per token (Inkling's 234 dense q8_0 calls):\n");
    for (size_t vi = 0; vi < token_us.size(); ++vi) printf("  %-9s %6.3f ms\n", vars[vi].name, token_us[vi] * 1e-3);
}

static void bench_iq3() {
    const uint32_t E = 128, NU = 8, m = 2304, k = 2304, nb = k / 256;
    const size_t nblk = (size_t) E * m * nb;
    printf("\n== IQ3_XXS MUL_MAT_ID mat-vec, %u of %u experts, m %u k %u, %d dependent calls with random experts, median of %d\n",
           NU, E, m, k, NCALLS, REPS);
    std::vector<uint8_t> qi(nblk * 64); std::vector<uint32_t> ss(nblk * 8); std::vector<uint16_t> d(nblk);
    for (auto & v : qi) v = (uint8_t) (rng() & 0xff);
    for (auto & v : ss) v = rng();
    for (auto & v : d) v = float_to_half(0.001f + 0.01f * (rng() % 1000) / 1000.0f);
    std::vector<float> b(NU * k);
    for (auto & v : b) v = ((int) (rng() % 2001) - 1000) / 1000.0f;
    memcpy(C.B.p, b.data(), b.size() * 4);
    std::vector<uint32_t> ids(NCALLS * NU);
    for (int c = 0; c < NCALLS; ++c) {
        std::vector<uint32_t> perm(E); for (uint32_t i = 0; i < E; ++i) perm[i] = i;
        std::shuffle(perm.begin(), perm.end(), rng);
        for (uint32_t j = 0; j < NU; ++j) ids[c * NU + j] = perm[j];
    }
    memcpy(C.IDS.p, ids.data(), ids.size() * 4);
    // reference for call 0
    std::vector<float> ref(NU * m);
    for (uint32_t sl = 0; sl < NU; ++sl) {
        const uint32_t e = ids[sl];
        for (uint32_t r = 0; r < m; ++r) {
            double acc = 0;
            for (uint32_t i = 0; i < nb; ++i) {
                const size_t blk = ((size_t) e * m + r) * nb + i;
                const float dd = half_to_float(d[blk]);
                for (uint32_t g = 0; g < 8; ++g) { // 32-value groups
                    const uint32_t s = ss[blk * 8 + g];
                    const double db = dd * 0.5 * (0.5 + (s >> 28));
                    double part = 0;
                    for (uint32_t h = 0; h < 4; ++h) { // 8-value sign groups
                        uint32_t sign = (s >> (7 * h)) & 127; sign |= (__builtin_popcount(sign) & 1) << 7;
                        for (uint32_t t = 0; t < 2; ++t) {
                            const uint32_t gv = iq3xxs_grid[qi[blk * 64 + g * 8 + h * 2 + t]];
                            for (uint32_t u = 0; u < 4; ++u) {
                                const uint32_t j = h * 8 + t * 4 + u;
                                const double val = (double) ((gv >> (8 * u)) & 0xff) * ((sign >> (t * 4 + u)) & 1 ? -1 : 1);
                                part += val * b[sl * k + i * 256 + g * 32 + j];
                            }
                        }
                    }
                    acc += db * part;
                }
            }
            ref[sl * m + r] = (float) acc;
        }
    }
    std::vector<uint8_t> orig(nblk * 98);
    for (size_t i = 0; i < nblk; ++i) { memcpy(&orig[i * 98], &d[i], 2); memcpy(&orig[i * 98 + 2], &qi[i * 64], 64); memcpy(&orig[i * 98 + 66], &ss[i * 8], 32); }
    const size_t rp_qi = 0, rp_ss = nblk * 64, rp_d = rp_ss + nblk * 32;
    const size_t bytes = (size_t) NU * m * k * 98 / 256;
    struct Var { const char * name; bool orig; int rows; };
    const Var vars[] = {
        {"orig_r4", true, 4}, {"orig_gb_r4", true, 4}, {"orig_r2", true, 2},
        {"rp16_r4", false, 4}, {"rp16_gb_r4", false, 4}, {"rp16_r2", false, 2}, {"rp16_r8", false, 8},
        {"rp32_r4", false, 4}, {"rp32_gb_r4", false, 4}, {"rp32_r2", false, 2}, {"bw16_r4", false, 4},
        {"orig_ng_r4", true, 4}, {"rp32_ng_r4", false, 4}, {"o32_r4", true, 4}, {"o32_r2", true, 2}, {"o32_ng_r4", true, 4},
    };
    int last_layout = -1;
    for (const auto & v : vars) {
        const int layout = v.orig ? 0 : 1;
        if (layout != last_layout) {
            uint8_t * A = (uint8_t *) C.AS.p;
            if (layout == 0) memcpy(A, orig.data(), orig.size());
            else { memcpy(A + rp_qi, qi.data(), qi.size()); memcpy(A + rp_ss, ss.data(), ss.size() * 4); memcpy(A + rp_d, d.data(), d.size() * 2); }
            last_layout = layout;
            uploadA();
        }
        VkPipeline p = mkpipe(std::string("iq3_") + v.name + ".spv");
        auto pc = [&](int i) { return std::vector<uint32_t>{m, k, (uint32_t) rp_qi, (uint32_t) rp_ss, (uint32_t) rp_d, (uint32_t) i, NU, 0}; };
        memset(C.D.p, 0, NU * m * 4);
        run(p, m / v.rows, NU, 1, pc);
        const double err = (strncmp(v.name, "bw", 2) == 0 || strstr(v.name, "_ng_")) ? -1 : check(ref, NU * m);
        const double us = run(p, m / v.rows, NU, NCALLS, pc);
        printf("  %-11s %8.2f us %7.1f GB/s  max rel err %s   (29 calls/token: %.3f ms)\n", v.name, us, bytes / us * 1e-3,
               err < 0 ? "n/a" : std::to_string(err).c_str(), us * 29e-3);
        vkDestroyPipeline(C.dev, p, nullptr);
    }
}

int main(int argc, char ** argv) {
    const std::string what = argc > 1 ? argv[1] : "all";
    init_vulkan();
    if (what == "pipe") { // compile one pipeline: ./repack pipe file.spv [spec...] (for INTEL_DEBUG=cs)
        std::vector<uint32_t> spec; for (int i = 3; i < argc; ++i) spec.push_back(atoi(argv[i]));
        mkpipe(argv[2], spec); return 0;
    }
    if (what == "q8" || what == "all") bench_q8();
    if (what == "iq3" || what == "all") bench_iq3();
    return 0;
}

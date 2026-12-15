#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <random>
#include <string>
#include <vector>
#include <vulkan/vulkan.h>

#define CK(x)                                                                                                \
    do {                                                                                                     \
        VkResult r_ = (x);                                                                                   \
        if (r_ != VK_SUCCESS) {                                                                              \
            fprintf(stderr, "%s failed: %d (line %d)\n", #x, r_, __LINE__);                                  \
            exit(1);                                                                                         \
        }                                                                                                    \
    } while (0)

static std::vector<uint32_t> load_spv(const std::string &path) {
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f) {
        fprintf(stderr, "cannot open %s\n", path.c_str());
        exit(1);
    }
    size_t sz = f.tellg();
    f.seekg(0);
    std::vector<uint32_t> v(sz / 4);
    f.read((char *)v.data(), sz);
    return v;
}

static uint16_t float_to_half(float f) { // normal range only, round to nearest
    int e;
    float m = std::frexp(std::fabs(f), &e);             // f = m * 2^e, m in [0.5, 1)
    uint32_t mant = (uint32_t)std::lround(m * 2048.0f); // 11 bits incl. implicit
    if (mant == 2048) {
        mant = 1024;
        e++;
    }
    uint16_t h = (uint16_t)(((e + 14) << 10) | (mant & 1023));
    return f < 0 ? (h | 0x8000) : h;
}

struct Buf {
    VkBuffer b;
    VkDeviceMemory m;
    void *p;
    VkDeviceSize sz;
};

static const int NCALLS = 16, REPS = 11;

struct Ctx {
    VkPhysicalDevice pd;
    VkPhysicalDeviceProperties props;
    VkDevice dev;
    VkQueue q;
    uint32_t qfi;
    VkPhysicalDeviceMemoryProperties mp;
    VkDescriptorSetLayout dsl;
    VkPipelineLayout pl;
    VkDescriptorPool dp;
    VkDescriptorSet ds;
    VkCommandPool cp;
    VkCommandBuffer cb;
    VkQueryPool qp;
    VkFence fence;
    Buf A, AS, B, D, IDS, GRID;
};
static Ctx C;

// host: mapped memory (device-local + host-visible = ReBAR); staging: host memory for uploads; else
// device-local only
static Buf mkbuf(VkDeviceSize sz, int kind = 0) {
    Buf r{};
    r.sz = sz;
    VkBufferCreateInfo bci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
    bci.size = sz;
    bci.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT |
                VK_BUFFER_USAGE_TRANSFER_SRC_BIT;
    CK(vkCreateBuffer(C.dev, &bci, nullptr, &r.b));
    VkMemoryRequirements req;
    vkGetBufferMemoryRequirements(C.dev, r.b, &req);
    const VkMemoryPropertyFlags want =
        kind == 0   ? VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT | VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT |
                          VK_MEMORY_PROPERTY_HOST_COHERENT_BIT
        : kind == 1 ? VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT
                    : VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT;
    const VkMemoryPropertyFlags avoid = kind == 1   ? VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT
                                        : kind == 2 ? VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT
                                                    : 0;
    uint32_t mt = UINT32_MAX;
    for (uint32_t i = 0; i < C.mp.memoryTypeCount; ++i)
        if ((req.memoryTypeBits & (1u << i)) && (C.mp.memoryTypes[i].propertyFlags & want) == want &&
            !(C.mp.memoryTypes[i].propertyFlags & avoid)) {
            mt = i;
            break;
        }
    if (mt == UINT32_MAX) {
        fprintf(stderr, "no memory type for kind %d\n", kind);
        exit(1);
    }
    if (kind == 2) {
        VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
        mai.allocationSize = req.size;
        mai.memoryTypeIndex = mt;
        CK(vkAllocateMemory(C.dev, &mai, nullptr, &r.m));
        CK(vkBindBufferMemory(C.dev, r.b, r.m, 0));
        return r;
    }

    VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};
    mai.allocationSize = req.size;
    mai.memoryTypeIndex = mt;
    CK(vkAllocateMemory(C.dev, &mai, nullptr, &r.m));
    CK(vkBindBufferMemory(C.dev, r.b, r.m, 0));
    CK(vkMapMemory(C.dev, r.m, 0, sz, 0, &r.p));
    return r;
}

static void init_vulkan() {
    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.apiVersion = VK_API_VERSION_1_3;
    VkInstanceCreateInfo ici{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    ici.pApplicationInfo = &app;
    VkInstance inst;
    CK(vkCreateInstance(&ici, nullptr, &inst));
    uint32_t npd = 0;
    vkEnumeratePhysicalDevices(inst, &npd, nullptr);
    std::vector<VkPhysicalDevice> pds(npd);
    vkEnumeratePhysicalDevices(inst, &npd, pds.data());
    C.pd = VK_NULL_HANDLE;
    for (auto d : pds) {
        vkGetPhysicalDeviceProperties(d, &C.props);
        if (C.props.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU) {
            C.pd = d;
            break;
        }
    }
    if (!C.pd) {
        fprintf(stderr, "no discrete GPU\n");
        exit(1);
    }
    if (C.props.limits.maxStorageBufferRange < (2ull << 30))
        exit(1);
    printf("device: %s\n", C.props.deviceName);
    uint32_t nq = 0;
    vkGetPhysicalDeviceQueueFamilyProperties(C.pd, &nq, nullptr);
    std::vector<VkQueueFamilyProperties> qf(nq);
    vkGetPhysicalDeviceQueueFamilyProperties(C.pd, &nq, qf.data());
    C.qfi = 0;
    for (uint32_t i = 0; i < nq; ++i)
        if (qf[i].queueFlags & VK_QUEUE_COMPUTE_BIT) {
            C.qfi = i;
            break;
        }

    VkPhysicalDeviceVulkan13Features en13{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_3_FEATURES};
    en13.shaderIntegerDotProduct = VK_TRUE;
    en13.subgroupSizeControl = VK_TRUE;
    en13.computeFullSubgroups = VK_TRUE;
    VkPhysicalDeviceVulkan12Features en12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    en12.pNext = &en13;
    en12.storageBuffer8BitAccess = VK_TRUE;
    en12.shaderInt8 = VK_TRUE;
    VkPhysicalDeviceVulkan11Features en11{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_1_FEATURES};
    en11.pNext = &en12;
    en11.storageBuffer16BitAccess = VK_TRUE;
    VkPhysicalDeviceFeatures2 f2{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2};
    f2.pNext = &en11;
    f2.features.shaderInt16 = VK_TRUE;

    float prio = 1.0f;
    VkDeviceQueueCreateInfo qci{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
    qci.queueFamilyIndex = C.qfi;
    qci.queueCount = 1;
    qci.pQueuePriorities = &prio;
    VkDeviceCreateInfo dci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    dci.pNext = &f2;
    dci.queueCreateInfoCount = 1;
    dci.pQueueCreateInfos = &qci;
    CK(vkCreateDevice(C.pd, &dci, nullptr, &C.dev));
    vkGetDeviceQueue(C.dev, C.qfi, 0, &C.q);
    vkGetPhysicalDeviceMemoryProperties(C.pd, &C.mp);

    VkDescriptorSetLayoutBinding bnd[5];
    for (int i = 0; i < 5; ++i)
        bnd[i] = {(uint32_t)i, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr};
    VkDescriptorSetLayoutCreateInfo dslci{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};
    dslci.bindingCount = 5;
    dslci.pBindings = bnd;
    CK(vkCreateDescriptorSetLayout(C.dev, &dslci, nullptr, &C.dsl));
    VkPushConstantRange pcr{VK_SHADER_STAGE_COMPUTE_BIT, 0, 64};
    VkPipelineLayoutCreateInfo plci{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    plci.setLayoutCount = 1;
    plci.pSetLayouts = &C.dsl;
    plci.pushConstantRangeCount = 1;
    plci.pPushConstantRanges = &pcr;
    CK(vkCreatePipelineLayout(C.dev, &plci, nullptr, &C.pl));

    C.A = mkbuf(2ull << 30, 2);
    C.AS = mkbuf(1ull << 30, 1);
    C.B = mkbuf(1 << 20);
    C.D = mkbuf(4 << 20);
    C.IDS = mkbuf(NCALLS * 8 * 4);
    C.GRID = mkbuf(1024);

    VkDescriptorPoolSize ps{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 5};
    VkDescriptorPoolCreateInfo dpci{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};
    dpci.maxSets = 1;
    dpci.poolSizeCount = 1;
    dpci.pPoolSizes = &ps;
    CK(vkCreateDescriptorPool(C.dev, &dpci, nullptr, &C.dp));
    VkDescriptorSetAllocateInfo dsai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};
    dsai.descriptorPool = C.dp;
    dsai.descriptorSetCount = 1;
    dsai.pSetLayouts = &C.dsl;
    CK(vkAllocateDescriptorSets(C.dev, &dsai, &C.ds));
    Buf *bs[5] = {&C.A, &C.B, &C.D, &C.IDS, &C.GRID};
    VkDescriptorBufferInfo dbi[5];
    VkWriteDescriptorSet wds[5];
    for (int i = 0; i < 5; ++i) {
        dbi[i] = {bs[i]->b, 0, VK_WHOLE_SIZE};
        wds[i] = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};
        wds[i].dstSet = C.ds;
        wds[i].dstBinding = i;
        wds[i].descriptorCount = 1;
        wds[i].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;
        wds[i].pBufferInfo = &dbi[i];
    }
    vkUpdateDescriptorSets(C.dev, 5, wds, 0, nullptr);

    VkCommandPoolCreateInfo cpi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};
    cpi.queueFamilyIndex = C.qfi;
    cpi.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
    CK(vkCreateCommandPool(C.dev, &cpi, nullptr, &C.cp));
    VkCommandBufferAllocateInfo cbai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};
    cbai.commandPool = C.cp;
    cbai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY;
    cbai.commandBufferCount = 1;
    CK(vkAllocateCommandBuffers(C.dev, &cbai, &C.cb));
    VkQueryPoolCreateInfo qpci{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};
    qpci.queryType = VK_QUERY_TYPE_TIMESTAMP;
    qpci.queryCount = 2;
    CK(vkCreateQueryPool(C.dev, &qpci, nullptr, &C.qp));
    VkFenceCreateInfo fci{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};
    CK(vkCreateFence(C.dev, &fci, nullptr, &C.fence));
}

static VkPipeline mkpipe(const std::string &path, const std::vector<uint32_t> &spec = {}) {
    auto code = load_spv(path);
    VkShaderModuleCreateInfo smci{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};
    smci.codeSize = code.size() * 4;
    smci.pCode = code.data();
    VkShaderModule sm;
    CK(vkCreateShaderModule(C.dev, &smci, nullptr, &sm));
    VkPipelineShaderStageRequiredSubgroupSizeCreateInfo rss{
        VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_REQUIRED_SUBGROUP_SIZE_CREATE_INFO};
    rss.requiredSubgroupSize = path == "full.spv" || path == "order.spv" || path == "unpack.spv" ? 8 : 16;
    VkComputePipelineCreateInfo cpci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
    cpci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,
                  &rss,
                  VK_PIPELINE_SHADER_STAGE_CREATE_REQUIRE_FULL_SUBGROUPS_BIT,
                  VK_SHADER_STAGE_COMPUTE_BIT,
                  sm,
                  "main",
                  nullptr};
    std::vector<VkSpecializationMapEntry> me;
    for (uint32_t i = 0; i < spec.size(); ++i)
        me.push_back({i, i * 4, 4});
    VkSpecializationInfo si{(uint32_t)me.size(), me.data(), spec.size() * 4, spec.data()};
    if (!spec.empty())
        cpci.stage.pSpecializationInfo = &si;
    cpci.layout = C.pl;
    VkPipeline p;
    CK(vkCreateComputePipelines(C.dev, VK_NULL_HANDLE, 1, &cpci, nullptr, &p));
    return p;
}

// Runs ncalls dispatches; pc(i) gives call i's push constants. Returns the median µs per call.
template <typename F>
static double run_once(VkPipeline pipe, uint32_t gx, uint32_t gy, int ncalls, F pc, int reps);
template <typename F> static double run(VkPipeline pipe, uint32_t gx, uint32_t gy, int ncalls, F pc) {
    if (ncalls > 1)
        run_once(pipe, gx, gy, ncalls, pc, getenv("SOAK") ? 96 : 2); // warm-up
    return run_once(pipe, gx, gy, ncalls, pc, REPS);
}
template <typename F>
static double run_once(VkPipeline pipe, uint32_t gx, uint32_t gy, int ncalls, F pc, int reps) {
    VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    mb.srcAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT;
    mb.dstAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT;
    std::vector<double> t;
    for (int r = 0; r < reps; ++r) {
        VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
        bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
        CK(vkBeginCommandBuffer(C.cb, &bi));
        vkCmdResetQueryPool(C.cb, C.qp, 0, 2);
        vkCmdBindDescriptorSets(C.cb, VK_PIPELINE_BIND_POINT_COMPUTE, C.pl, 0, 1, &C.ds, 0, nullptr);
        vkCmdBindPipeline(C.cb, VK_PIPELINE_BIND_POINT_COMPUTE, pipe);
        vkCmdWriteTimestamp(C.cb, VK_PIPELINE_STAGE_TOP_OF_PIPE_BIT, C.qp, 0);
        for (int i = 0; i < ncalls; ++i) {
            auto v = pc(i);
            v.resize(16, 0);
            vkCmdPushConstants(C.cb, C.pl, VK_SHADER_STAGE_COMPUTE_BIT, 0, 64, v.data());
            vkCmdDispatch(C.cb, gx, 1, gy);
            vkCmdPipelineBarrier(C.cb, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,
                                 VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, 0, 1, &mb, 0, nullptr, 0, nullptr);
        }
        vkCmdWriteTimestamp(C.cb, VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT, C.qp, 1);
        mb.dstAccessMask = VK_ACCESS_HOST_READ_BIT;
        vkCmdPipelineBarrier(C.cb, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, VK_PIPELINE_STAGE_HOST_BIT, 0, 1,
                             &mb, 0, nullptr, 0, nullptr);
        mb.dstAccessMask = mb.srcAccessMask;
        CK(vkEndCommandBuffer(C.cb));
        VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};
        si.commandBufferCount = 1;
        si.pCommandBuffers = &C.cb;
        CK(vkResetFences(C.dev, 1, &C.fence));
        CK(vkQueueSubmit(C.q, 1, &si, C.fence));
        if (vkWaitForFences(C.dev, 1, &C.fence, VK_TRUE, 10ull * 1000 * 1000 * 1000) != VK_SUCCESS) {
            fprintf(stderr, "timeout\n");
            exit(2);
        }
        uint64_t ts[2];
        CK(vkGetQueryPoolResults(C.dev, C.qp, 0, 2, sizeof(ts), ts, 8,
                                 VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WAIT_BIT));
        if (reps == REPS) {
            const std::string path = "/sys/class/drm/card1/gt/gt0/";
            for (auto key : {"rps_act_freq_mhz", "throttle_reason_status", "throttle_reason_pl1",
                             "throttle_reason_thermal", "rc6_residency_ms"}) {
                int v = -1;
                std::ifstream(path + key) >> v;
                fprintf(stderr, "%d ", v);
            }
            if (getenv("SOAK")) {
                for (auto key : {"pl2", "pl4", "prochot", "ratl", "vr_tdc", "vr_thermalert"}) {
                    int reason = -1;
                    std::ifstream(path + "throttle_reason_" + key) >> reason;
                    fprintf(stderr, "%d ", reason);
                }
            }
            fprintf(stderr, "\n");
        }
        t.push_back((ts[1] - ts[0]) * C.props.limits.timestampPeriod * 1e-3 / ncalls);
    }
    if (reps == REPS)
        for (double x : t)
            printf(" %.3f", x);
    std::sort(t.begin(), t.end());
    return t[t.size() / 2];
}

constexpr uint32_t rows = 201024, bytes = rows * 9 * 176, gib = 1u << 30;
uint32_t sums[2][2], parity[2][2];
std::vector<float> ref[3];
int8_t x[2304];

void prepare(int copy) {
    auto w = (uint32_t *)C.AS.p;
    std::mt19937 rng(23 + copy);
    for (uint32_t i = 0; i < gib / 4; i++)
        w[i] = rng();
    for (uint32_t r = 0; r < rows; r++) {
        int hash = 0, sum = 0, dot = 0;
        for (int k = 0; k < 9; k++) {
            auto p = w + (r * 9 + k) * 44;
            p[0] = 0x24002000; // d=1/128, dmin=1/64
            auto s = (uint8_t *)(p + 1);
            for (int j = 0; j < 8; j++) {
                int sc = j < 4 ? s[j] & 63 : (s[j + 4] & 15) + 16 * (s[j - 4] >> 6);
                int mn = j < 4 ? s[j + 4] & 63 : (s[j + 4] >> 4) + 16 * (s[j] >> 6);
                for (int i = 0; i < 32; i++) {
                    int q = ((s[44 + j / 2 * 32 + i] >> (4 * (j % 2))) & 15) + 16 * ((s[12 + i] >> j) & 1);
                    int a = q * sc - 2 * mn;
                    sum += a;
                    dot += a * x[k * 256 + 32 * j + i];
                }
                for (int l : {0, 4}) {
                    uint32_t h = p[0] + p[1] + p[2] + p[3];
                    for (int i = l; i < l + 4; i++)
                        h += p[4 + i] + p[12 + 8 * (j / 2) + i];
                    hash += (h ^ (h >> 16)) & 65535;
                }
            }
        }
        ref[0].push_back(hash);
        ref[1].push_back(sum / 128.f);
        ref[2].push_back(dot / 128.f);
    }
    for (int n : {0, 1}) {
        uint32_t a = 0, b = 0;
        for (uint32_t i = 0; i < (n ? gib : bytes) / 4; i++) {
            a += w[i];
            b ^= w[i];
        }
        sums[n][copy] = a;
        parity[n][copy] = b;
    }
    VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    CK(vkBeginCommandBuffer(C.cb, &bi));
    VkBufferCopy region{0, copy * gib, gib};
    vkCmdCopyBuffer(C.cb, C.AS.b, C.A.b, 1, &region);
    VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    mb.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
    mb.dstAccessMask = VK_ACCESS_SHADER_READ_BIT;
    vkCmdPipelineBarrier(C.cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, 0, 1,
                         &mb, 0, nullptr, 0, nullptr);
    CK(vkEndCommandBuffer(C.cb));
    VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    si.commandBufferCount = 1;
    si.pCommandBuffers = &C.cb;
    CK(vkQueueSubmit(C.q, 1, &si, VK_NULL_HANDLE));
    CK(vkQueueWaitIdle(C.q));
}

int main() {
    setbuf(stdout, nullptr);
    init_vulkan();
    // Q8_1 x4 layout: 4 pairs (scale, scaled sum), then 128 signed bytes.
    std::mt19937 rng(42);
    for (int j = 0; j < 72; j++) {
        auto b = (int8_t *)C.B.p + 144 * (j / 4);
        int sum = 0;
        for (int i = 0; i < 32; i++)
            sum += (b[16 + 32 * (j % 4) + i] = x[32 * j + i] = int(rng() % 7) - 3);
        ((uint16_t *)b)[2 * (j % 4)] = 0x3c00;
        ((uint16_t *)b)[2 * (j % 4) + 1] = sum ? float_to_half(sum) : 0;
    }
    prepare(0);
    prepare(1);
    using U = std::vector<uint32_t>;
    for (int n : {0, 1})
        for (std::string name : {"1", "2", "4", "8", "16", "LINEAR", "BLOCK"})
            for (uint32_t wg : {32, 64, 128, 256, 512}) {
                if (name == "BLOCK" && !getenv("SOAK"))
                    continue;
                if (getenv("SOAK") && !(name == "4" && wg == 256) && name != "LINEAR" && name != "BLOCK")
                    continue;
                if (name != "4" && wg != 128)
                    continue;
                uint32_t size = n ? gib : bytes, groups = 1024, parts = groups * wg / 16;
                auto pipe = mkpipe(name + ".spv", {wg});
                auto pc = [&](int i) -> U { return {(i % 2) * (gib / 16), size / 16, (i % 2) * parts}; };
                auto check = [&]() {
                    for (int c : {0, 1}) {
                        uint32_t a = 0;
                        for (uint32_t i = 0; i < parts; i++) {
                            auto v = ((uint32_t *)C.D.p)[c * parts + i];
                            if (name == "LINEAR" || name == "BLOCK")
                                a ^= v;
                            else
                                a += v;
                        }
                        if (a != ((name == "LINEAR" || name == "BLOCK") ? parity : sums)[n][c]) {
                            printf("FAIL %s %u\n", name.c_str(), wg);
                            exit(3);
                        }
                    }
                };
                run_once(pipe, groups, 1, 2, pc, 1);
                check();
                printf("%s %u %u", name.c_str(), wg, size);
                run(pipe, groups, 1, NCALLS, pc);
                check();
                puts(" OK");
            }
    // Staging still holds copy 1. Place it immediately after tensor 0.
    VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};
    CK(vkBeginCommandBuffer(C.cb, &bi));
    VkBufferCopy region{0, bytes, bytes};
    vkCmdCopyBuffer(C.cb, C.AS.b, C.A.b, 1, &region);
    VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    mb.srcAccessMask = VK_ACCESS_TRANSFER_WRITE_BIT;
    mb.dstAccessMask = VK_ACCESS_SHADER_READ_BIT;
    vkCmdPipelineBarrier(C.cb, VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, 0, 1,
                         &mb, 0, nullptr, 0, nullptr);
    CK(vkEndCommandBuffer(C.cb));
    VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};
    si.commandBufferCount = 1;
    si.pCommandBuffers = &C.cb;
    CK(vkQueueSubmit(C.q, 1, &si, VK_NULL_HANDLE));
    CK(vkQueueWaitIdle(C.q));
    int stage = 0;
    for (std::string name : {"order", "unpack", "full"}) {
        auto pipe = mkpipe(name + ".spv", {8, 1, 1});
        for (uint32_t m : {rows, 4096u}) {
            auto pc = [](int i) -> U {
                return {2304, 2304, 2304, rows, rows * 2304, 0, rows, 0, uint32_t(i % 2), 1, 1, 1, 1};
            };
            auto check = [&]() {
                for (uint32_t r = 0; r < 2 * rows; r++) {
                    if (r % rows >= m)
                        continue;
                    float got = ((float *)C.D.p)[r];
                    if (got != ref[stage][r]) {
                        printf("FAIL %s row %u got %g expected %g\n", name.c_str(), r, got, ref[stage][r]);
                        exit(4);
                    }
                }
            };
            run_once(pipe, m / 4, 4, 2, pc, 1);
            check();
            printf("%s 8 %u", name.c_str(), m * 1584);
            run(pipe, m / 4, 4, m == rows || !getenv("SOAK") ? NCALLS : 512, pc);
            check();
            puts(" OK");
        }
        stage++;
    }
}

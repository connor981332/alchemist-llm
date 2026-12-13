// Grid-sync microbenchmark for the phase 5 (decode megakernel) question: what does one dependent step cost
// as (1) a dispatch behind a pipeline barrier (what ggml-vulkan does), (2) a dispatch without a barrier (wrong
// results, isolates dispatch cost), (3) one step of a persistent dispatch with a software grid barrier, (4) one step
// of a single-workgroup persistent dispatch (workgroup barriers only)?
// Each step is an RMS-norm-like op on one row (default 2304 floats, step.comp). Times are GPU timestamps.
//
// Build: glslc --target-env=vulkan1.2 -O step.comp -o step.spv
//        glslc --target-env=vulkan1.2 -O -DPERSISTENT step.comp -o step_persistent.spv
//        glslc --target-env=vulkan1.2 -O -DPERSISTENT -DSINGLE_WG step.comp -o step_single.spv
//        g++ -O2 -std=c++17 gridsync.cpp -lvulkan -o gridsync
// Run (in this folder, it loads the .spv files): ./gridsync [steps=256] [reps=20] [row=2304]
#include <vulkan/vulkan.h>
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fstream>
#include <vector>

#define CK(x) do { VkResult r_ = (x); if (r_ != VK_SUCCESS) { fprintf(stderr, "%s failed: %d (line %d)\n", #x, r_, __LINE__); exit(1); } } while (0)

static std::vector<uint32_t> load_spv(const char * path) {
    std::ifstream f(path, std::ios::binary | std::ios::ate);
    if (!f) { fprintf(stderr, "cannot open %s\n", path); exit(1); }
    size_t sz = f.tellg(); f.seekg(0);
    std::vector<uint32_t> v(sz / 4);
    f.read((char *) v.data(), sz);
    return v;
}

struct Buf { VkBuffer b; VkDeviceMemory m; void * p; };

int main(int argc, char ** argv) {
    const uint32_t steps = argc > 1 ? atoi(argv[1]) : 256;
    const int reps = argc > 2 ? atoi(argv[2]) : 20;
    const uint32_t n = argc > 3 ? atoi(argv[3]) : 2304;

    VkApplicationInfo app{VK_STRUCTURE_TYPE_APPLICATION_INFO};
    app.apiVersion = VK_API_VERSION_1_2;
    VkInstanceCreateInfo ici{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};
    ici.pApplicationInfo = &app;
    VkInstance inst; CK(vkCreateInstance(&ici, nullptr, &inst));

    uint32_t npd = 0; vkEnumeratePhysicalDevices(inst, &npd, nullptr);
    std::vector<VkPhysicalDevice> pds(npd); vkEnumeratePhysicalDevices(inst, &npd, pds.data());
    VkPhysicalDevice pd = VK_NULL_HANDLE; VkPhysicalDeviceProperties props{};
    for (auto d : pds) {
        vkGetPhysicalDeviceProperties(d, &props);
        if (props.deviceType == VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU) { pd = d; break; }
    }
    if (!pd) { fprintf(stderr, "no discrete GPU\n"); return 1; }
    printf("device: %s, timestampPeriod %.3f ns\n", props.deviceName, props.limits.timestampPeriod);

    uint32_t nq = 0; vkGetPhysicalDeviceQueueFamilyProperties(pd, &nq, nullptr);
    std::vector<VkQueueFamilyProperties> qf(nq); vkGetPhysicalDeviceQueueFamilyProperties(pd, &nq, qf.data());
    uint32_t qfi = 0;
    for (uint32_t i = 0; i < nq; ++i) if (qf[i].queueFlags & VK_QUEUE_COMPUTE_BIT) { qfi = i; break; }

    VkPhysicalDeviceVulkan12Features f12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    VkPhysicalDeviceFeatures2 f2{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_FEATURES_2}; f2.pNext = &f12;
    vkGetPhysicalDeviceFeatures2(pd, &f2);
    VkPhysicalDeviceVulkan12Features en12{VK_STRUCTURE_TYPE_PHYSICAL_DEVICE_VULKAN_1_2_FEATURES};
    en12.vulkanMemoryModel = f12.vulkanMemoryModel;
    en12.vulkanMemoryModelDeviceScope = f12.vulkanMemoryModelDeviceScope;

    float prio = 1.0f;
    VkDeviceQueueCreateInfo qci{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};
    qci.queueFamilyIndex = qfi; qci.queueCount = 1; qci.pQueuePriorities = &prio;
    VkDeviceCreateInfo dci{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};
    dci.pNext = &en12; dci.queueCreateInfoCount = 1; dci.pQueueCreateInfos = &qci;
    VkDevice dev; CK(vkCreateDevice(pd, &dci, nullptr, &dev));
    VkQueue q; vkGetDeviceQueue(dev, qfi, 0, &q);

    VkPhysicalDeviceMemoryProperties mp; vkGetPhysicalDeviceMemoryProperties(pd, &mp);
    auto mkbuf = [&](VkDeviceSize sz) {
        Buf r{};
        VkBufferCreateInfo bci{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};
        bci.size = sz; bci.usage = VK_BUFFER_USAGE_STORAGE_BUFFER_BIT | VK_BUFFER_USAGE_TRANSFER_DST_BIT;
        CK(vkCreateBuffer(dev, &bci, nullptr, &r.b));
        VkMemoryRequirements req; vkGetBufferMemoryRequirements(dev, r.b, &req);
        const VkMemoryPropertyFlags want = VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT | VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT | VK_MEMORY_PROPERTY_HOST_COHERENT_BIT;
        uint32_t mt = UINT32_MAX;
        for (uint32_t i = 0; i < mp.memoryTypeCount; ++i)
            if ((req.memoryTypeBits & (1u << i)) && (mp.memoryTypes[i].propertyFlags & want) == want) { mt = i; break; }
        if (mt == UINT32_MAX) { fprintf(stderr, "no device-local host-visible memory (ReBAR off?)\n"); exit(1); }
        VkMemoryAllocateInfo mai{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO}; mai.allocationSize = req.size; mai.memoryTypeIndex = mt;
        CK(vkAllocateMemory(dev, &mai, nullptr, &r.m));
        CK(vkBindBufferMemory(dev, r.b, r.m, 0));
        CK(vkMapMemory(dev, r.m, 0, sz, 0, &r.p));
        return r;
    };
    Buf A = mkbuf(n * 4), B = mkbuf(n * 4), W = mkbuf(n * 4), S = mkbuf(64);

    VkDescriptorSetLayoutBinding bnd[4];
    for (int i = 0; i < 4; ++i) bnd[i] = {(uint32_t) i, VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 1, VK_SHADER_STAGE_COMPUTE_BIT, nullptr};
    VkDescriptorSetLayoutCreateInfo dslci{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO}; dslci.bindingCount = 4; dslci.pBindings = bnd;
    VkDescriptorSetLayout dsl; CK(vkCreateDescriptorSetLayout(dev, &dslci, nullptr, &dsl));
    VkPushConstantRange pcr{VK_SHADER_STAGE_COMPUTE_BIT, 0, 12};
    VkPipelineLayoutCreateInfo plci{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};
    plci.setLayoutCount = 1; plci.pSetLayouts = &dsl; plci.pushConstantRangeCount = 1; plci.pPushConstantRanges = &pcr;
    VkPipelineLayout pl; CK(vkCreatePipelineLayout(dev, &plci, nullptr, &pl));

    auto mkpipe = [&](const char * path) {
        auto code = load_spv(path);
        VkShaderModuleCreateInfo smci{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO}; smci.codeSize = code.size() * 4; smci.pCode = code.data();
        VkShaderModule sm; CK(vkCreateShaderModule(dev, &smci, nullptr, &sm));
        VkComputePipelineCreateInfo cpci{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};
        cpci.stage = {VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO, nullptr, 0, VK_SHADER_STAGE_COMPUTE_BIT, sm, "main", nullptr};
        cpci.layout = pl;
        VkPipeline p; CK(vkCreateComputePipelines(dev, VK_NULL_HANDLE, 1, &cpci, nullptr, &p));
        return p;
    };
    VkPipeline p_step = mkpipe("step.spv"), p_pers = mkpipe("step_persistent.spv"), p_single = mkpipe("step_single.spv");

    VkDescriptorPoolSize ps{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER, 4};
    VkDescriptorPoolCreateInfo dpci{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO}; dpci.maxSets = 1; dpci.poolSizeCount = 1; dpci.pPoolSizes = &ps;
    VkDescriptorPool dp; CK(vkCreateDescriptorPool(dev, &dpci, nullptr, &dp));
    VkDescriptorSetAllocateInfo dsai{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO}; dsai.descriptorPool = dp; dsai.descriptorSetCount = 1; dsai.pSetLayouts = &dsl;
    VkDescriptorSet ds; CK(vkAllocateDescriptorSets(dev, &dsai, &ds));
    VkDescriptorBufferInfo dbi[4] = {{A.b, 0, VK_WHOLE_SIZE}, {B.b, 0, VK_WHOLE_SIZE}, {W.b, 0, VK_WHOLE_SIZE}, {S.b, 0, VK_WHOLE_SIZE}};
    VkWriteDescriptorSet wds[4];
    for (int i = 0; i < 4; ++i) { wds[i] = {VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET}; wds[i].dstSet = ds; wds[i].dstBinding = i; wds[i].descriptorCount = 1; wds[i].descriptorType = VK_DESCRIPTOR_TYPE_STORAGE_BUFFER; wds[i].pBufferInfo = &dbi[i]; }
    vkUpdateDescriptorSets(dev, 4, wds, 0, nullptr);

    VkCommandPoolCreateInfo cpi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO}; cpi.queueFamilyIndex = qfi; cpi.flags = VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;
    VkCommandPool cp; CK(vkCreateCommandPool(dev, &cpi, nullptr, &cp));
    VkCommandBufferAllocateInfo cbai{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO}; cbai.commandPool = cp; cbai.level = VK_COMMAND_BUFFER_LEVEL_PRIMARY; cbai.commandBufferCount = 1;
    VkCommandBuffer cb; CK(vkAllocateCommandBuffers(dev, &cbai, &cb));
    VkQueryPoolCreateInfo qpci{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO}; qpci.queryType = VK_QUERY_TYPE_TIMESTAMP; qpci.queryCount = 2;
    VkQueryPool qp; CK(vkCreateQueryPool(dev, &qpci, nullptr, &qp));
    VkFenceCreateInfo fci{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO}; VkFence fence; CK(vkCreateFence(dev, &fci, nullptr, &fence));

    VkMemoryBarrier mb{VK_STRUCTURE_TYPE_MEMORY_BARRIER};
    mb.srcAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT | VK_ACCESS_TRANSFER_WRITE_BIT;
    mb.dstAccessMask = VK_ACCESS_SHADER_READ_BIT | VK_ACCESS_SHADER_WRITE_BIT;
    auto bar = [&]() { vkCmdPipelineBarrier(cb, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT | VK_PIPELINE_STAGE_TRANSFER_BIT, VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT, 0, 1, &mb, 0, nullptr, 0, nullptr); };

    auto init = [&]() {
        for (uint32_t i = 0; i < n; ++i) { ((float *) A.p)[i] = 0.5f + 0.001f * (i % 97); ((float *) B.p)[i] = 0; ((float *) W.p)[i] = 1.0f + 0.0001f * (i % 13); }
        memset(S.p, 0, 64);
    };

    // mode 0: dispatch per step + barrier, 1: dispatch per step, no barrier, 2: persistent with grid barriers
    auto run = [&](int mode, uint32_t G) {
        std::vector<double> t;
        for (int r = 0; r < reps; ++r) {
            init();
            VkCommandBufferBeginInfo bi{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO}; bi.flags = VK_COMMAND_BUFFER_USAGE_ONE_TIME_SUBMIT_BIT;
            CK(vkBeginCommandBuffer(cb, &bi));
            vkCmdResetQueryPool(cb, qp, 0, 2);
            vkCmdBindDescriptorSets(cb, VK_PIPELINE_BIND_POINT_COMPUTE, pl, 0, 1, &ds, 0, nullptr);
            bar();
            vkCmdWriteTimestamp(cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, qp, 0);
            if (mode == 2 || mode == 3) {
                vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, mode == 2 ? p_pers : p_single);
                uint32_t pcv[3] = {n, steps, 0};
                vkCmdPushConstants(cb, pl, VK_SHADER_STAGE_COMPUTE_BIT, 0, 12, pcv);
                vkCmdDispatch(cb, G, 1, 1);
            } else {
                vkCmdBindPipeline(cb, VK_PIPELINE_BIND_POINT_COMPUTE, p_step);
                for (uint32_t s = 0; s < steps; ++s) {
                    uint32_t pcv[3] = {n, 1, s & 1u};
                    vkCmdPushConstants(cb, pl, VK_SHADER_STAGE_COMPUTE_BIT, 0, 12, pcv);
                    vkCmdDispatch(cb, G, 1, 1);
                    if (mode == 0) bar();
                }
            }
            bar();
            vkCmdWriteTimestamp(cb, VK_PIPELINE_STAGE_ALL_COMMANDS_BIT, qp, 1);
            CK(vkEndCommandBuffer(cb));
            VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO}; si.commandBufferCount = 1; si.pCommandBuffers = &cb;
            CK(vkResetFences(dev, 1, &fence));
            CK(vkQueueSubmit(q, 1, &si, fence));
            if (vkWaitForFences(dev, 1, &fence, VK_TRUE, 5ull * 1000 * 1000 * 1000) != VK_SUCCESS) { fprintf(stderr, "timeout (mode %d, G %u)\n", mode, G); exit(2); }
            uint64_t ts[2]; CK(vkGetQueryPoolResults(dev, qp, 0, 2, sizeof(ts), ts, 8, VK_QUERY_RESULT_64_BIT | VK_QUERY_RESULT_WAIT_BIT));
            t.push_back((ts[1] - ts[0]) * props.limits.timestampPeriod * 1e-3 / steps);
        }
        std::sort(t.begin(), t.end());
        const float * out = (steps & 1) ? (const float *) B.p : (const float *) A.p;
        double cs = 0; for (uint32_t i = 0; i < n; ++i) cs += out[i];
        printf("mode %-22s G=%3u: %7.3f us/step (median of %d; min %.3f)  checksum %.6f\n",
               mode == 0 ? "dispatch+barrier" : mode == 1 ? "dispatch, no barrier" : mode == 2 ? "persistent+grid-sync" : "persistent, 1 workgroup", G, t[t.size() / 2], reps, t[0], cs);
    };

    printf("steps %u, row %u floats, workgroup 256 threads\n", steps, n);
    run(3, 1);
    for (uint32_t G : {1u, 4u, 8u, 16u, 32u}) {
        run(0, G); run(1, G); run(2, G);
    }
    return 0;
}

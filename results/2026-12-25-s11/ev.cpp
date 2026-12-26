// Round trip of a GPU -> CPU -> GPU handshake inside one command buffer, with VkEvents (vkCmdSetEvent, host poll, vkSetEvent, vkCmdWaitEvents).
#include <vulkan/vulkan.h>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <vector>
#include <chrono>
#include <thread>
#include <algorithm>
#include <immintrin.h>
#define V(x) do{VkResult r_=(x); if(r_){printf("%s -> %d line %d\n",#x,r_,__LINE__);exit(1);}}while(0)
using clk=std::chrono::steady_clock; static double us(clk::time_point a,clk::time_point b){return std::chrono::duration<double,std::micro>(b-a).count();}
VkDevice d; VkPhysicalDevice pd;
struct Buf{VkBuffer b;VkDeviceMemory m;void*p=nullptr;};
Buf mk(size_t n,VkMemoryPropertyFlags f,bool map){Buf r;VkBufferCreateInfo c{VK_STRUCTURE_TYPE_BUFFER_CREATE_INFO};c.size=n;c.usage=VK_BUFFER_USAGE_STORAGE_BUFFER_BIT|VK_BUFFER_USAGE_TRANSFER_DST_BIT;V(vkCreateBuffer(d,&c,0,&r.b));
 VkMemoryRequirements q;vkGetBufferMemoryRequirements(d,r.b,&q);VkPhysicalDeviceMemoryProperties mp;vkGetPhysicalDeviceMemoryProperties(pd,&mp);int t=-1;
 for(uint32_t i=0;i<mp.memoryTypeCount;i++) if((q.memoryTypeBits>>i&1)&&(mp.memoryTypes[i].propertyFlags&f)==f){t=i;break;}
 VkMemoryAllocateInfo a{VK_STRUCTURE_TYPE_MEMORY_ALLOCATE_INFO};a.allocationSize=q.size;a.memoryTypeIndex=t;V(vkAllocateMemory(d,&a,0,&r.m));V(vkBindBufferMemory(d,r.b,r.m,0));if(map){V(vkMapMemory(d,r.m,0,n,0,&r.p));memset(r.p,0,n);}return r;}
int main(){
 VkApplicationInfo ai{VK_STRUCTURE_TYPE_APPLICATION_INFO};ai.apiVersion=VK_API_VERSION_1_2;VkInstanceCreateInfo ic{VK_STRUCTURE_TYPE_INSTANCE_CREATE_INFO};ic.pApplicationInfo=&ai;VkInstance in;V(vkCreateInstance(&ic,0,&in));
 uint32_t n=8;VkPhysicalDevice ps[8];vkEnumeratePhysicalDevices(in,&n,ps);pd=0;for(uint32_t i=0;i<n;i++){VkPhysicalDeviceProperties p;vkGetPhysicalDeviceProperties(ps[i],&p);if(p.deviceType==VK_PHYSICAL_DEVICE_TYPE_DISCRETE_GPU){pd=ps[i];printf("%s, timestampPeriod %.2f ns\n",p.deviceName,p.limits.timestampPeriod);}}
 float pr=1;VkDeviceQueueCreateInfo qc{VK_STRUCTURE_TYPE_DEVICE_QUEUE_CREATE_INFO};qc.queueCount=1;qc.pQueuePriorities=&pr;VkDeviceCreateInfo dc{VK_STRUCTURE_TYPE_DEVICE_CREATE_INFO};dc.queueCreateInfoCount=1;dc.pQueueCreateInfos=&qc;V(vkCreateDevice(pd,&dc,0,&d));VkQueue q;vkGetDeviceQueue(d,0,0,&q);
 Buf vr=mk(1<<20,VK_MEMORY_PROPERTY_DEVICE_LOCAL_BIT,false),ho=mk(1<<20,VK_MEMORY_PROPERTY_HOST_VISIBLE_BIT|VK_MEMORY_PROPERTY_HOST_COHERENT_BIT|VK_MEMORY_PROPERTY_HOST_CACHED_BIT,true);
 VkDescriptorSetLayoutBinding lb[2]={{0,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_COMPUTE_BIT,0},{1,VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,1,VK_SHADER_STAGE_COMPUTE_BIT,0}};
 VkDescriptorSetLayoutCreateInfo sl{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_LAYOUT_CREATE_INFO};sl.bindingCount=2;sl.pBindings=lb;VkDescriptorSetLayout L;V(vkCreateDescriptorSetLayout(d,&sl,0,&L));
 VkPushConstantRange pc{VK_SHADER_STAGE_COMPUTE_BIT,0,12};VkPipelineLayoutCreateInfo pl{VK_STRUCTURE_TYPE_PIPELINE_LAYOUT_CREATE_INFO};pl.setLayoutCount=1;pl.pSetLayouts=&L;pl.pushConstantRangeCount=1;pl.pPushConstantRanges=&pc;VkPipelineLayout P;V(vkCreatePipelineLayout(d,&pl,0,&P));
 FILE*f=fopen("work.spv","rb");std::vector<uint32_t> code(1<<16);size_t cs=fread(code.data(),1,code.size()*4,f);fclose(f);VkShaderModuleCreateInfo sm{VK_STRUCTURE_TYPE_SHADER_MODULE_CREATE_INFO};sm.codeSize=cs;sm.pCode=code.data();VkShaderModule M;V(vkCreateShaderModule(d,&sm,0,&M));
 VkComputePipelineCreateInfo cp{VK_STRUCTURE_TYPE_COMPUTE_PIPELINE_CREATE_INFO};cp.stage={VK_STRUCTURE_TYPE_PIPELINE_SHADER_STAGE_CREATE_INFO,0,0,VK_SHADER_STAGE_COMPUTE_BIT,M,"main",0};cp.layout=P;VkPipeline pipe;V(vkCreateComputePipelines(d,0,1,&cp,0,&pipe));
 VkDescriptorPoolSize dps{VK_DESCRIPTOR_TYPE_STORAGE_BUFFER,2};VkDescriptorPoolCreateInfo dp{VK_STRUCTURE_TYPE_DESCRIPTOR_POOL_CREATE_INFO};dp.maxSets=1;dp.poolSizeCount=1;dp.pPoolSizes=&dps;VkDescriptorPool DP;V(vkCreateDescriptorPool(d,&dp,0,&DP));VkDescriptorSetAllocateInfo da{VK_STRUCTURE_TYPE_DESCRIPTOR_SET_ALLOCATE_INFO};da.descriptorPool=DP;da.descriptorSetCount=1;da.pSetLayouts=&L;VkDescriptorSet S;V(vkAllocateDescriptorSets(d,&da,&S));
 VkDescriptorBufferInfo bi[2]={{vr.b,0,VK_WHOLE_SIZE},{ho.b,0,VK_WHOLE_SIZE}};VkWriteDescriptorSet w{VK_STRUCTURE_TYPE_WRITE_DESCRIPTOR_SET};w.dstSet=S;w.descriptorCount=2;w.descriptorType=VK_DESCRIPTOR_TYPE_STORAGE_BUFFER;w.pBufferInfo=bi;vkUpdateDescriptorSets(d,1,&w,0,0);
 VkCommandPoolCreateInfo cpi{VK_STRUCTURE_TYPE_COMMAND_POOL_CREATE_INFO};cpi.flags=VK_COMMAND_POOL_CREATE_RESET_COMMAND_BUFFER_BIT;VkCommandPool CP;V(vkCreateCommandPool(d,&cpi,0,&CP));VkCommandBufferAllocateInfo ca{VK_STRUCTURE_TYPE_COMMAND_BUFFER_ALLOCATE_INFO};ca.commandPool=CP;ca.commandBufferCount=1;VkCommandBuffer cb;V(vkAllocateCommandBuffers(d,&ca,&cb));
 const int LAY=40;std::vector<VkEvent> A(LAY),B(LAY);VkEventCreateInfo ec{VK_STRUCTURE_TYPE_EVENT_CREATE_INFO};for(int i=0;i<LAY;i++){V(vkCreateEvent(d,&ec,0,&A[i]));V(vkCreateEvent(d,&ec,0,&B[i]));}
 VkFenceCreateInfo fc{VK_STRUCTURE_TYPE_FENCE_CREATE_INFO};VkFence F;V(vkCreateFence(d,&fc,0,&F));
 VkQueryPoolCreateInfo qp{VK_STRUCTURE_TYPE_QUERY_POOL_CREATE_INFO};qp.queryType=VK_QUERY_TYPE_TIMESTAMP;qp.queryCount=2;VkQueryPool Q;V(vkCreateQueryPool(d,&qp,0,&Q));
 auto disp=[&](uint32_t mode,uint32_t g,uint32_t it){uint32_t k[3]={mode,g,it};vkCmdPushConstants(cb,P,VK_SHADER_STAGE_COMPUTE_BIT,0,12,k);vkCmdDispatch(cb,g,1,1);};
 auto bar=[&](VkAccessFlags s,VkAccessFlags t,VkPipelineStageFlags ts){VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER,0,s,t};vkCmdPipelineBarrier(cb,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,ts,0,1,&b,0,0,0,0);};
 const VkAccessFlags SW=VK_ACCESS_SHADER_WRITE_BIT,SR=VK_ACCESS_SHADER_READ_BIT;
 // variants: 0 no handshake (copy out, work, add), 1 handshake with host delay D and GPU work W between
 for(uint32_t it: {0u,400u,4000u}) for(int hs=0;hs<2;hs++) for(int delay: {0,30,100}){ if(!hs&&delay)continue;
  VkCommandBufferBeginInfo bi2{VK_STRUCTURE_TYPE_COMMAND_BUFFER_BEGIN_INFO};V(vkBeginCommandBuffer(cb,&bi2));vkCmdResetQueryPool(cb,Q,0,2);vkCmdBindPipeline(cb,VK_PIPELINE_BIND_POINT_COMPUTE,pipe);vkCmdBindDescriptorSets(cb,VK_PIPELINE_BIND_POINT_COMPUTE,P,0,1,&S,0,0);vkCmdWriteTimestamp(cb,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,Q,0);
  for(int l=0;l<LAY;l++){disp(0,32,0);bar(SW,SR|SW|(hs?VK_ACCESS_HOST_READ_BIT:0),VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT|(hs?VK_PIPELINE_STAGE_HOST_BIT:0));
   if(hs)vkCmdSetEvent(cb,A[l],VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT);
   if(it){disp(2,1024,it);bar(SW,SR|SW,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT);}
   if(hs){VkMemoryBarrier b{VK_STRUCTURE_TYPE_MEMORY_BARRIER,0,VK_ACCESS_HOST_WRITE_BIT,SR};vkCmdWaitEvents(cb,1,&B[l],VK_PIPELINE_STAGE_HOST_BIT,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT,1,&b,0,0,0,0);vkCmdResetEvent(cb,B[l],VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT);}
   disp(1,32,0);bar(SW,SR|SW,VK_PIPELINE_STAGE_COMPUTE_SHADER_BIT);}
  vkCmdWriteTimestamp(cb,VK_PIPELINE_STAGE_BOTTOM_OF_PIPE_BIT,Q,1);V(vkEndCommandBuffer(cb));
  std::vector<double> t,g;for(int r=0;r<300;r++){VkSubmitInfo si{VK_STRUCTURE_TYPE_SUBMIT_INFO};si.commandBufferCount=1;si.pCommandBuffers=&cb;auto t0=clk::now();V(vkQueueSubmit(q,1,&si,F));
   if(hs)for(int l=0;l<LAY;l++){while(vkGetEventStatus(d,A[l])!=VK_EVENT_SET)_mm_pause();auto s=clk::now();if(delay)while(us(s,clk::now())<delay)_mm_pause();vkResetEvent(d,A[l]);vkSetEvent(d,B[l]);_mm_sfence();}
   V(vkWaitForFences(d,1,&F,1,~0ull));V(vkResetFences(d,1,&F));t.push_back(us(t0,clk::now()));uint64_t ts[2];vkGetQueryPoolResults(d,Q,0,2,16,ts,8,VK_QUERY_RESULT_64_BIT|VK_QUERY_RESULT_WAIT_BIT);VkPhysicalDeviceProperties p;vkGetPhysicalDeviceProperties(pd,&p);g.push_back((ts[1]-ts[0])*p.limits.timestampPeriod/1e3);}
  std::sort(t.begin(),t.end());std::sort(g.begin(),g.end());printf("gpu work iters %4u, handshake %d, host delay %3d us: per layer GPU span median %7.2f us p95 %7.2f, wall %7.2f\n",it,hs,delay,g[150]/LAY,g[285]/LAY,t[150]/LAY);fflush(stdout);}
}

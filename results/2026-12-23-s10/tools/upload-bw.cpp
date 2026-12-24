// Upload paths into VRAM, timing the write and the following small read separately.
#include "ggml.h"
#include "ggml-backend.h"
#include "ggml-vulkan.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <fcntl.h>
#include <sys/mman.h>
#include <thread>
#include <vector>
int main(int argc, char ** argv) {
    const size_t sz = (size_t) atoll(argv[2]) << 20, off = 6ull << 30; const int R = 4;
    int fd = open(argv[1], O_RDONLY);
    char * src = (char *) mmap(nullptr, off + R*sz, PROT_READ, MAP_SHARED, fd, 0);
    volatile long sum = 0; for (size_t i = off; i < off + R*sz; i += 4096) sum += src[i];
    ggml_backend_t vk = ggml_backend_vk_init(0);
    ggml_init_params p = { 1 << 20, nullptr, true };
    ggml_context * cd = ggml_init(p), * ch = ggml_init(p);
    ggml_tensor * t = ggml_new_tensor_1d(cd, GGML_TYPE_I8, sz), * h = ggml_new_tensor_1d(ch, GGML_TYPE_I8, sz);
    ggml_backend_alloc_ctx_tensors(cd, vk);
    ggml_backend_alloc_ctx_tensors_from_buft(ch, ggml_backend_vk_host_buffer_type());
    char tail[64];
    for (int order = 0; order < 2; order++) {
        for (int nt : {1, 4, 8, 12}) for (int r = 0; r < R; r++) {
            const char * s = src + off + (size_t) r*sz; const size_t chunk = 2 << 20;
            const int64_t t0 = ggml_time_us();
            std::vector<std::thread> th;
            for (int k = 0; k < nt; k++) th.emplace_back([&, k] {
                for (size_t o = k*chunk; o < sz; o += nt*chunk) ggml_backend_tensor_set(t, s + o, o, std::min(chunk, sz - o)); });
            for (auto & x : th) x.join();
            const int64_t t1 = ggml_time_us(); ggml_backend_tensor_get(t, tail, sz - 64, 64);
            const int64_t t2 = ggml_time_us(); ggml_backend_tensor_get(t, tail, 0, 64);
            const int64_t t3 = ggml_time_us();
            printf("BAR nt=%2d r=%d write %6.1f ms (%.1f GB/s)  read1 %6.2f ms  read2 %6.2f ms\n", nt, r, (t1-t0)/1e3, sz/1e3/(t1-t0), (t2-t1)/1e3, (t3-t2)/1e3);
        }
        for (int r = 0; r < R; r++) {
            memcpy(h->data, src + off + (size_t) r*sz, sz);
            const int64_t t0 = ggml_time_us();
            ggml_backend_tensor_set_async(vk, t, h->data, 0, sz); ggml_backend_synchronize(vk);
            const int64_t t1 = ggml_time_us();
            printf("GPU copy from pinned r=%d %6.1f ms (%.1f GB/s)\n", r, (t1-t0)/1e3, sz/1e3/(t1-t0));
        }
    }
    std::vector<char> back(sz); ggml_backend_tensor_get(t, back.data(), 0, sz);
    printf("verify: %s\n", memcmp(back.data(), src + off + (R-1)*sz, sz) == 0 ? "ok" : "MISMATCH");
}

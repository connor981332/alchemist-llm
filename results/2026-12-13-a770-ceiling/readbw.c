// DRAM read bandwidth: T threads each sum their slice of a 4 GiB buffer; best of 5 passes.
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <immintrin.h>

static size_t N; static uint8_t *buf; static int T;
static volatile uint64_t sink[64];

static void *work(void *arg) {
    long t = (long)arg; size_t per = N / T; const __m256i *p = (const __m256i *)(buf + t * per);
    __m256i a0 = _mm256_setzero_si256(), a1 = a0, a2 = a0, a3 = a0;
    for (size_t i = 0; i < per / 32; i += 4) {
        a0 = _mm256_add_epi64(a0, _mm256_load_si256(p + i));
        a1 = _mm256_add_epi64(a1, _mm256_load_si256(p + i + 1));
        a2 = _mm256_add_epi64(a2, _mm256_load_si256(p + i + 2));
        a3 = _mm256_add_epi64(a3, _mm256_load_si256(p + i + 3));
    }
    a0 = _mm256_add_epi64(_mm256_add_epi64(a0, a1), _mm256_add_epi64(a2, a3));
    sink[t] = _mm256_extract_epi64(a0, 0);
    return NULL;
}

static double now(void) { struct timespec ts; clock_gettime(CLOCK_MONOTONIC, &ts); return ts.tv_sec + ts.tv_nsec * 1e-9; }

int main(int argc, char **argv) {
    T = argc > 1 ? atoi(argv[1]) : 8; N = (size_t)4 << 30;
    buf = aligned_alloc(64, N); memset(buf, 1, N);
    double best = 0;
    for (int r = 0; r < 5; r++) {
        pthread_t th[64]; double t0 = now();
        for (long t = 0; t < T; t++) pthread_create(&th[t], NULL, work, (void *)t);
        for (int t = 0; t < T; t++) pthread_join(th[t], NULL);
        double gbs = N / (now() - t0) / 1e9; if (gbs > best) best = gbs;
    }
    printf("threads %d  read %.1f GB/s (best of 5, 4 GiB)\n", T, best);
    return 0;
}

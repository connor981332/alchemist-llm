#define _GNU_SOURCE
#include <dlfcn.h>
#include <pthread.h>
#include <stdatomic.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include <time.h>
typedef void (*sync_fn)(void *);
typedef void (*copy_fn)(const void *, void *);
typedef const char *(*name_fn)(void *);
static sync_fn real_sync;
static copy_fn real_copy;
static name_fn backend_name;
static pthread_once_t init_once=PTHREAD_ONCE_INIT;
static _Atomic uint64_t ns_sync[2], n_sync[2], ns_copy, n_copy;
static void init(void) {
    *(void **) (&real_sync)=dlsym(RTLD_NEXT,"ggml_backend_synchronize");
    *(void **) (&real_copy)=dlsym(RTLD_NEXT,"ggml_backend_tensor_copy");
    *(void **) (&backend_name)=dlsym(RTLD_NEXT,"ggml_backend_name");
}
static uint64_t now(void) { struct timespec t; clock_gettime(CLOCK_MONOTONIC,&t); return (uint64_t)t.tv_sec*1000000000+t.tv_nsec; }
void ggml_backend_synchronize(void * backend) {
    pthread_once(&init_once,init);
    const char * name=backend_name(backend);
    int gpu=name && strstr(name,"Vulkan") != NULL;
    uint64_t t=now(); real_sync(backend); t=now()-t;
    atomic_fetch_add(&n_sync[gpu],1); atomic_fetch_add(&ns_sync[gpu],t);
}
void ggml_backend_tensor_copy(const void * src, void * dst) {
    pthread_once(&init_once,init);
    uint64_t t=now(); real_copy(src,dst); t=now()-t;
    atomic_fetch_add(&n_copy,1); atomic_fetch_add(&ns_copy,t);
}
__attribute__((destructor)) static void report(void) {
    fprintf(stderr,"S9_PROFILE sync_other=%lu sync_other_ms=%.3f sync_vulkan=%lu sync_vulkan_ms=%.3f tensor_copy=%lu tensor_copy_ms=%.3f\n",
        (unsigned long)n_sync[0],(double)ns_sync[0]/1e6,(unsigned long)n_sync[1],(double)ns_sync[1]/1e6,(unsigned long)n_copy,(double)ns_copy/1e6);
}

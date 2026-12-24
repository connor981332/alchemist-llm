#define _GNU_SOURCE
#include <dlfcn.h>
#include <inttypes.h>
#include <pthread.h>
#include <stdint.h>
#include <stdio.h>
#include <string.h>
#include "ggml.h"
#include "ggml-backend.h"
static enum ggml_status (*next_compute)(ggml_backend_t,struct ggml_cgraph *);
static const char *(*get_backend_name)(ggml_backend_t);
static int (*n_nodes)(struct ggml_cgraph *);
static struct ggml_tensor *(*get_node)(struct ggml_cgraph *,int);
static size_t (*bytes)(const struct ggml_tensor *);
static bool (*contig)(const struct ggml_tensor *);
static pthread_once_t once=PTHREAD_ONCE_INIT;
static void init(void) {
 *(void **)(&next_compute)=dlsym(RTLD_NEXT,"ggml_backend_graph_compute_async");
 *(void **)(&get_backend_name)=dlsym(RTLD_NEXT,"ggml_backend_name");
 *(void **)(&n_nodes)=dlsym(RTLD_NEXT,"ggml_graph_n_nodes");
 *(void **)(&get_node)=dlsym(RTLD_NEXT,"ggml_graph_node");
 *(void **)(&bytes)=dlsym(RTLD_NEXT,"ggml_nbytes");
 *(void **)(&contig)=dlsym(RTLD_NEXT,"ggml_is_contiguous");
}
static uint64_t hash(const struct ggml_tensor *t) {
 if (!t || !t->data || !contig(t)) return 0;
 const uint8_t *p=t->data; uint64_t h=1469598103934665603ULL;
 for (size_t i=0;i<bytes(t);i++) { h^=p[i]; h*=1099511628211ULL; }
 return h;
}
enum ggml_status ggml_backend_graph_compute_async(ggml_backend_t b,struct ggml_cgraph *g) {
 pthread_once(&once,init);
 struct ggml_tensor *first=NULL,*last=NULL;
 if (!strcmp(get_backend_name(b),"CPU")) {
  for (int i=0;i<n_nodes(g);i++) {
   struct ggml_tensor *n=get_node(g,i);
   if(n->op == GGML_OP_MUL_MAT_ID) { if(!first) first=n; last=n; }
  }
 }
 uint64_t a=0,r=0; int32_t id=-1;
 if(first) {
  a=hash(first->src[1]); r=hash(first->src[2]);
  if(first->src[2] && first->src[2]->data && bytes(first->src[2])>=sizeof(id)) memcpy(&id,first->src[2]->data,sizeof(id));
 }
 enum ggml_status rc=next_compute(b,g);
 if(first) fprintf(stderr,"S9_TENSOR %s act=%016" PRIx64 " route=%016" PRIx64 " id0=%d output=%016" PRIx64 "\n",first->name,a,r,id,hash(last));
 return rc;
}

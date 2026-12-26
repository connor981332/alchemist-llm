// Tensor parity of split MoE layers: feeds the same tokens to one context per arm (one model load) and compares ffn_norm input ids and the
// output of the experts (ffn_moe_out) per layer with the first arm (experts of the layer computed unsplit by the CPU).
#include "llama.h"
#include "ggml.h"
#include "ggml-backend.h"
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <map>
#include <string>
#include <vector>
struct cap { std::string il; std::vector<std::vector<float>> out; std::vector<std::vector<int>> ids; std::vector<std::vector<float>> in; };
static bool cb(struct ggml_tensor * t, bool ask, void * u) {
    cap * c = (cap *) u; bool o = t->name == "ffn_moe_out-" + c->il, i = t->name == "ffn_moe_topk-" + c->il, x = t->name == "hc_mixed-" + c->il;
    if (ask) return o || i || x;
    if (o || x) { std::vector<float> v(ggml_nelements(t)); ggml_backend_tensor_get(t, v.data(), 0, ggml_nbytes(t)); (o ? c->out : c->in).push_back(v); }
    if (i) { std::vector<int> v; for (int64_t r = 0; r < t->ne[1]; ++r) { std::vector<int> w(t->ne[0]); ggml_backend_tensor_get(t, w.data(), r*t->nb[1], t->ne[0]*4); v.insert(v.end(), w.begin(), w.end()); } c->ids.push_back(v); }
    return true;
}
int main(int argc, char ** argv) { // MODEL CORPUS LAYER MIB...
    setenv("LLAMA_HOT_CB", "1", 1); setenv("LLAMA_HOT", "-", 1);
    llama_log_set([](ggml_log_level l, const char * s, void *) { if (l >= GGML_LOG_LEVEL_WARN && strstr(s, "hot")) fputs(s, stderr); }, nullptr);
    llama_backend_init(); ggml_backend_load_all();
    auto mp = llama_model_default_params(); mp.n_gpu_layers = 99; mp.load_mode = LLAMA_LOAD_MODE_NONE;
    static std::vector<llama_model_tensor_buft_override> ov; ov.push_back({ "blk\\.([0-9]|[1-3][0-9])\\.ffn_(up|down|gate)_exps", ggml_backend_cpu_buffer_type() }); ov.push_back({ nullptr, nullptr }); mp.tensor_buft_overrides = ov.data();
    llama_model * m = llama_model_load_from_file(argv[1], mp); if (!m) return 1;
    FILE * f = fopen(argv[2], "rb"); std::string s(40000, 0); s.resize(fread(&s[0], 1, s.size(), f)); fclose(f);
    std::vector<llama_token> tok(20000); int n = llama_tokenize(llama_model_get_vocab(m), s.c_str() + 20000, 16000, tok.data(), tok.size(), true, false);
    setenv("LLAMA_HOT_LAYERS", argv[3], 1); std::string il = argv[3]; cap ref;
    for (int a = 3; a < argc; ++a) {
        if (a == 3) setenv("LLAMA_HOT_LAYERS", "999", 1); else { setenv("LLAMA_HOT_LAYERS", argv[3], 1); setenv("LLAMA_HOT_MIB", argv[a], 1); }
        cap c; c.il = il; auto cp = llama_context_default_params(); cp.n_ctx = 4096; cp.n_batch = cp.n_ubatch = 1024; cp.type_k = cp.type_v = GGML_TYPE_Q8_0; cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED; cp.cb_eval = cb; cp.cb_eval_user_data = &c; cp.n_threads = cp.n_threads_batch = 8;
        llama_context * ctx = llama_init_from_model(m, cp); if (!ctx) return 2; c.out.clear(); c.ids.clear(); c.in.clear();
        std::vector<int> ks; { std::string q = getenv("KS") ? getenv("KS") : "1,4,8,2"; for (size_t i = 0; i < q.size(); i = q.find(',', i) == std::string::npos ? q.size() : q.find(',', i) + 1) ks.push_back(atoi(q.c_str() + i)); } int pos = 0; for (int rep = 0; rep < (getenv("REPS") ? atoi(getenv("REPS")) : 60); ++rep) { int k = ks[rep % ks.size()]; if (pos + k > n) break; llama_batch b = llama_batch_get_one(tok.data() + pos, k); if (llama_decode(ctx, b)) return 3; pos += k; }
        if (a == 3) { ref = c; printf("reference: unsplit (GPU with uploads from GGML_OP_OFFLOAD_MIN_BATCH tokens, else CPU), layer %s, %zu graphs, %d tokens\n", argv[3], c.out.size(), pos); }
        else { // graphs are comparable while the layer input is the same: the KV of later graphs only depends on layers after this one through nothing
            double e = 0, p = 0, emax = 0; int same_in = 0, same_id = 0; for (size_t g = 0; g < c.out.size(); ++g) { same_in += c.in[g] == ref.in[g]; same_id += c.ids[g] == ref.ids[g]; double eg = 0, pg = 0; for (size_t i = 0; i < c.out[g].size(); ++i) { double d = c.out[g][i] - ref.out[g][i]; eg += d*d; pg += (double) ref.out[g][i]*ref.out[g][i]; } e += eg; p += pg; emax = std::max(emax, eg/pg); }
            printf("hot %5s MiB: same input %d/%zu, same routes %d/%zu, NMSE of the expert sum mean %.3g worst graph %.3g\n", argv[a], same_in, c.out.size(), same_id, c.out.size(), e/p, emax);
        }
        fflush(stdout); llama_free(ctx);
    }
}

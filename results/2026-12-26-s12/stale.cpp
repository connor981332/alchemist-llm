// A small batch right after a large (balanced) one, for the markers of the split experts' host region: the expert sum of one layer in the small
// graphs against unsplit execution. stale MODEL CORPUS LAYER MIB     prints the NMSE of each graph; a stale region gives an error near or above 1.
#include "llama.h"
#include "ggml-backend.h"
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
struct cap { std::string il; std::vector<std::vector<float>> out; };
static bool cb(ggml_tensor * t, bool ask, void * u) {
    cap * c = (cap *) u; const bool o = t->name == "ffn_moe_out-" + c->il;
    if (!ask && o) { std::vector<float> v(ggml_nelements(t)); ggml_backend_tensor_get(t, v.data(), 0, ggml_nbytes(t)); c->out.push_back(v); }
    return ask ? o : true;
}
int main(int, char ** argv) {
    setenv("LLAMA_HOT_CB", "1", 1); setenv("LLAMA_HOT", "-", 1); setenv("LLAMA_HOT_BALANCE", "4096", 1); setenv("GGML_OP_OFFLOAD_MIN_BATCH", "288", 1); setenv("LLAMA_HOT_MIB", argv[4], 1);
    llama_log_set([](ggml_log_level l, const char * s, void *) { if (l >= GGML_LOG_LEVEL_ERROR) fputs(s, stderr); }, nullptr);
    llama_backend_init(); ggml_backend_load_all();
    auto mp = llama_model_default_params(); mp.n_gpu_layers = 99; mp.load_mode = LLAMA_LOAD_MODE_NONE;
    std::vector<llama_model_tensor_buft_override> ov { { "blk\\.([0-9]|[1-3][0-9])\\.ffn_(up|down|gate)_exps", ggml_backend_cpu_buffer_type() }, { nullptr, nullptr } }; mp.tensor_buft_overrides = ov.data();
    llama_model * m = llama_model_load_from_file(argv[1], mp); if (!m) return 1;
    FILE * f = fopen(argv[2], "rb"); std::string s(60000, 0); s.resize(fread(&s[0], 1, s.size(), f)); fclose(f);
    std::vector<llama_token> tok(30000); const int n = llama_tokenize(llama_model_get_vocab(m), s.c_str(), s.size(), tok.data(), tok.size(), true, false);
    const int ks[] = { 600, 1, 1, 600, 4, 200, 600, 64, 3, 700, 280, 1 }; std::vector<cap> r(2);
    for (int a = 0; a < 2; ++a) {
        setenv("LLAMA_HOT_LAYERS", a ? argv[3] : "999", 1); r[a].il = argv[3];
        auto cp = llama_context_default_params(); cp.n_ctx = 4096; cp.n_batch = cp.n_ubatch = 1024; cp.cb_eval = cb; cp.cb_eval_user_data = &r[a]; cp.n_threads = cp.n_threads_batch = 8; cp.type_k = cp.type_v = GGML_TYPE_Q8_0; cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
        llama_context * ctx = llama_init_from_model(m, cp); if (!ctx) return 2; r[a].out.clear(); int pos = 0;
        for (int k : ks) { if (pos + k > n || llama_decode(ctx, llama_batch_get_one(tok.data() + pos, k))) return 3; pos += k; }
        llama_free(ctx);
    }
    int bad = 0;
    for (size_t g = 0; g < r[0].out.size(); ++g) { double e = 0, p = 0; for (size_t i = 0; i < r[0].out[g].size(); ++i) { const double d = r[1].out[g][i] - r[0].out[g][i]; e += d*d; p += (double) r[0].out[g][i]*r[0].out[g][i]; } bad += !(e/p < 1e-2); printf("%d tokens%s: NMSE %.3g\n", ks[g], g && ks[g] < 288 && ks[g - 1] > 287 ? " after a large batch" : "", e/p); }
    printf("%s\n", bad ? "FAILED" : "OK"); return bad != 0;
}

// Tensor parity of split MoE layers (Session 11's tool, for any model with one or merged gate and up tensors, and for each visit of a looped layer).
//   tpar MODEL CORPUS VISITS MIB,MIB,...    VISITS: layers of the graph (Inkling 2: 7, 25 and 37 are the three passes of layer 7). env: KS batch sizes, REPS graphs, REF_OFFLOAD
// The same tokens go to one context per arm on one loaded model. Only the visit under test is split, so its inputs are the same as in the reference (all experts computed by the CPU).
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
struct rec { std::vector<float> out, in; std::vector<int> ids; };
struct cap { std::map<int, std::vector<rec>> v; };
static std::vector<float> get(ggml_tensor * t) {
    std::vector<float> r(ggml_nelements(t)); std::vector<uint8_t> raw(ggml_nbytes(t)); ggml_backend_tensor_get(t, raw.data(), 0, raw.size());
    if (t->type == GGML_TYPE_F32) memcpy(r.data(), raw.data(), raw.size()); else ggml_get_type_traits(t->type)->to_float(raw.data(), r.data(), r.size());
    return r;
}
static bool cb(ggml_tensor * t, bool ask, void * u) {
    cap * c = (cap *) u; const char * d = strrchr(t->name, '-'); if (!d) return false; char * end; const int il = strtol(d + 1, &end, 10); if (*end) return false; if (!c->v.count(il)) return false;
    const std::string n(t->name, d - t->name); const bool o = n == "ffn_moe_out", i = n == "ffn_moe_topk", x = n == "ffn_moe_probs";
    if (ask) return o || i || x;
    auto & v = c->v[il];
    if (x) { v.emplace_back(); v.back().in = get(t); }
    if (i) for (int64_t r = 0; r < t->ne[1]; ++r) { std::vector<int> w(t->ne[0]); ggml_backend_tensor_get(t, w.data(), r*t->nb[1], t->ne[0]*4); v.back().ids.insert(v.back().ids.end(), w.begin(), w.end()); }
    if (o) v.back().out = get(t);
    return true;
}
static std::vector<int> list(const char * s) { std::vector<int> r; for (const char * p = s; p; p = strchr(p, ',')) { if (*p == ',') ++p; r.push_back(atoi(p)); } return r; }
int main(int argc, char ** argv) {
    if (argc < 5) return 1;
    setenv("LLAMA_HOT_CB", "1", 1); setenv("LLAMA_HOT", "-", 1); setenv("GGML_OP_OFFLOAD_MIN_BATCH", getenv("REF_OFFLOAD") ? getenv("REF_OFFLOAD") : "1000000", 1);
    llama_log_set([](ggml_log_level l, const char * s, void *) { if (l >= GGML_LOG_LEVEL_WARN && strstr(s, "not supported")) fputs(s, stderr); }, nullptr);
    llama_backend_init(); ggml_backend_load_all();
    auto mp = llama_model_default_params(); mp.n_gpu_layers = 99;
    static std::vector<llama_model_tensor_buft_override> ov; ov.push_back({ "ffn_(up|down|gate|gate_up)_exps", ggml_backend_cpu_buffer_type() }); ov.push_back({ nullptr, nullptr }); mp.tensor_buft_overrides = ov.data();
    llama_model * m = llama_model_load_from_file(argv[1], mp); if (!m) return 1;
    FILE * f = fopen(argv[2], "rb"); std::string s(60000, 0); s.resize(fread(&s[0], 1, s.size(), f)); fclose(f);
    std::vector<llama_token> tok(30000); int n = llama_tokenize(llama_model_get_vocab(m), s.c_str(), s.size(), tok.data(), tok.size(), true, false);
    const auto visits = list(argv[3]), mib = list(argv[4]), ks = list(getenv("KS") ? getenv("KS") : "1,1,4,8,2,1"); const int reps = getenv("REPS") ? atoi(getenv("REPS")) : 36;
    auto run = [&](cap & c) {
        auto cp = llama_context_default_params(); cp.n_ctx = 4096; cp.n_batch = cp.n_ubatch = 1024; cp.type_k = cp.type_v = GGML_TYPE_Q8_0; cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED;
        cp.cb_eval = cb; cp.cb_eval_user_data = &c; cp.n_threads = cp.n_threads_batch = 8;
        llama_context * ctx = llama_init_from_model(m, cp); if (!ctx) exit(2);
        for (auto & [il, v] : c.v) v.clear();
        int pos = 0; llama_batch b = llama_batch_init(1024, 0, 1);
        for (int r = 0; r < reps; ++r) { const int k = ks[r % ks.size()]; if (pos + k > n) break; b.n_tokens = k; for (int i = 0; i < k; ++i) { b.token[i] = tok[pos + i]; b.pos[i] = pos + i; b.n_seq_id[i] = 1; b.seq_id[i][0] = 0; b.logits[i] = i == k - 1; } if (llama_decode(ctx, b)) exit(3); pos += k; }
        llama_batch_free(b); llama_free(ctx); return pos;
    };
    cap ref; for (int v : visits) ref.v[v]; setenv("LLAMA_HOT_LAYERS", "999", 1); const int n_tok = run(ref); int bad = 0;
    printf("reference: CPU experts, %d tokens, batches %s\n", n_tok, getenv("KS") ? getenv("KS") : "1,1,4,8,2,1");
    for (int v : visits) for (int mb : mib) {
        setenv("LLAMA_HOT_LAYERS", std::to_string(v).c_str(), 1); setenv("LLAMA_HOT_MIB", std::to_string(mb).c_str(), 1); cap c; for (int o : visits) c.v[o]; run(c); // observing a tensor changes the fusions, so all arms observe the same
        const auto & a = c.v[v]; const auto & r = ref.v[v]; double e = 0, p = 0, emax = 0; int in = 0, id = 0; if (a.size() != r.size() || a.empty()) { printf("visit %d: %zu graphs, reference %zu\n", v, a.size(), r.size()); return 4; }
        for (size_t g = 0; g < a.size(); ++g) { in += a[g].in == r[g].in; id += a[g].ids == r[g].ids; double eg = 0, pg = 0; for (size_t i = 0; i < r[g].out.size(); ++i) { const double d = a[g].out[i] - r[g].out[i]; eg += d*d; pg += (double) r[g].out[i]*r[g].out[i]; } e += eg; p += pg; if (a[g].in == r[g].in) emax = std::max(emax, eg/pg); }
        const bool ok = std::isfinite(e) && emax < 1e-2; bad += !ok;
        printf("visit %2d hot %4d MiB: same input %d/%zu, same routes %d/%zu, NMSE of the expert sum %.3g, worst graph with the same input %.3g %s\n", v, mb, in, a.size(), id, a.size(), e/p, emax, ok ? "" : "BAD"); fflush(stdout);
    }
    return bad != 0;
}

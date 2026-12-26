// Teacher-forced comparison of whole-model outputs: KL from the reference and NLL of the text. One process per arm; the first writes the reference.
//   kl MODEL CORPUS N_TOKENS BATCH,BATCH,... REF.bin NAME      (REF.bin is written if it does not exist)
#include "llama.h"
#include "ggml-backend.h"
#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <string>
#include <vector>
int main(int argc, char ** argv) {
    llama_log_set([](ggml_log_level l, const char * s, void *) { if (l >= GGML_LOG_LEVEL_WARN && strstr(s, "hot:")) fputs(s, stdout); }, nullptr);
    llama_backend_init(); ggml_backend_load_all();
    auto mp = llama_model_default_params(); mp.n_gpu_layers = 99; mp.load_mode = LLAMA_LOAD_MODE_NONE;
    std::vector<llama_model_tensor_buft_override> ov; ov.push_back({ "blk\\.([0-9]|[1-3][0-9])\\.ffn_(up|down|gate)_exps", ggml_backend_cpu_buffer_type() }); ov.push_back({ nullptr, nullptr }); mp.tensor_buft_overrides = ov.data();
    llama_model * m = llama_model_load_from_file(argv[1], mp); if (!m) return 1;
    const auto * vocab = llama_model_get_vocab(m); const int nv = llama_vocab_n_tokens(vocab), N = atoi(argv[3]);
    FILE * f = fopen(argv[2], "rb"); std::string s(200000, 0); s.resize(fread(&s[0], 1, s.size(), f)); fclose(f);
    std::vector<llama_token> tok(100000); int n = llama_tokenize(vocab, s.c_str() + 20000, 100000, tok.data(), tok.size(), true, false); if (n < N + 1) return 2;
    std::vector<int> ks; for (char * p = strtok(argv[4], ","); p; p = strtok(nullptr, ",")) ks.push_back(atoi(p));
    auto cp = llama_context_default_params(); cp.n_ctx = 8192; cp.n_batch = cp.n_ubatch = 1024; cp.type_k = cp.type_v = GGML_TYPE_Q8_0; cp.flash_attn_type = LLAMA_FLASH_ATTN_TYPE_ENABLED; cp.n_threads = cp.n_threads_batch = 8;
    llama_context * ctx = llama_init_from_model(m, cp); if (!ctx) return 3;
    FILE * r = fopen(argv[5], "rb"); const bool write = !r; if (write) r = fopen(argv[5], "wb");
    std::vector<float> ref(nv), lp(nv); double kl = 0, klmax = 0, nll = 0; int cnt = 0, top = 0; llama_batch b = llama_batch_init(1024, 0, 1); std::vector<double> kls;
    for (int pos = 0, g = 0; pos < N; ++g) {
        const int k = std::min(ks[g % ks.size()], N - pos); b.n_tokens = k;
        for (int i = 0; i < k; ++i) { b.token[i] = tok[pos + i]; b.pos[i] = pos + i; b.n_seq_id[i] = 1; b.seq_id[i][0] = 0; b.logits[i] = 1; }
        if (llama_decode(ctx, b)) return 4;
        for (int i = 0; i < k; ++i) {
            const float * l = llama_get_logits_ith(ctx, i); const float mx = *std::max_element(l, l + nv); double z = 0; for (int v = 0; v < nv; ++v) z += exp(l[v] - mx); const float lz = mx + log(z);
            for (int v = 0; v < nv; ++v) lp[v] = l[v] - lz;
            nll -= lp[tok[pos + i + 1]]; cnt++;
            if (write) { fwrite(lp.data(), 4, nv, r); continue; }
            if (fread(ref.data(), 4, nv, r) != (size_t) nv) return 5;
            double d = 0; for (int v = 0; v < nv; ++v) d += exp(ref[v])*(ref[v] - lp[v]);
            kl += d; kls.push_back(d); top += std::max_element(lp.begin(), lp.end()) - lp.begin() == std::max_element(ref.begin(), ref.end()) - ref.begin();
        }
        pos += k;
    }
    std::sort(kls.begin(), kls.end());
    if (write) printf("%-10s NLL %.4f over %d tokens (reference)\n", argv[6], nll/cnt, cnt);
    else printf("%-10s NLL %.4f  KL mean %.5f median %.5f p99 %.4f max %.4f  same top token %.1f%%\n", argv[6], nll/cnt, kl/cnt, kls[cnt/2], kls[cnt*99/100], kls.back(), 100.0*top/cnt);
    fclose(r); llama_free(ctx);
}

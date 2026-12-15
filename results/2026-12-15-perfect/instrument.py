"""Run on a disposable archive of e22e09ea4."""
from pathlib import Path
def edit(file,changes):
    path=Path(file)
    src=path.read_text()
    for before,after in changes:
        assert src.count(before)==1,before
        src=src.replace(before,after)
    path.write_text(src)
edit('tools/server/server-context.cpp',[
('                common_speculative_draft(spec.get());','''                if (const char * control = getenv("MS_CONTROL")) {
                    for (auto * s : drafting) {
                        static std::vector<int> ids;
                        static int width, reject;
                        int offset = s->stats.n_gen;
                        if (offset == 1) {
                            FILE * f = fopen(control, "r");
                            GGML_ASSERT(f && fscanf(f, "%d%d", &width, &reject) == 2);
                            ids.clear();
                            int id;
                            while (fscanf(f, "%d", &id) == 1) ids.push_back(id);
                            fclose(f);
                        }
                        int n = std::min(width, s->get_n_draft_max());
                        if (!n) continue;
                        GGML_ASSERT(offset > 0 && offset + n < (int)ids.size());
                        s->spec_draft.assign(ids.begin()+offset, ids.begin()+offset+n);
                        if (reject && reject <= n) {
                            auto & token = s->spec_draft[reject-1];
                            token = token == 42 ? 43 : 42;
                        }
                    }
                } else {
                    common_speculative_draft(spec.get());
                }'''),
('            ret = llama_process(ctx_tgt, LLAMA_PROCESS_TYPE_DECODE, batch.view.get());','''            const auto before = ggml_time_us();
            ret = llama_process(ctx_tgt, LLAMA_PROCESS_TYPE_DECODE, batch.view.get());'''),
('                llama_synchronize(ctx_tgt);\n            }\n        });','''                llama_synchronize(ctx_tgt);
                fprintf(stderr,"MSD %lld %d %lld\\n",(long long)ggml_time_us(),(int)batch.view.size(),(long long)(ggml_time_us()-before));
            }
        });'''),
('                GGML_ASSERT(accepted.size() >= 1);','''                fprintf(stderr,"MSA %d %d %d %d\\n",(int)slot.stats.n_gen,(int)n_draft,(int)accepted.size(),(int)slot.spec_is_replay);
                if (getenv("MS_MARGIN") && accepted.size() <= n_draft) {
                    const int j = accepted.size()-1;
                    auto * l = llama_get_logits_ith(slot.ctx_tgt, spec_i_batch[j]);
                    fprintf(stderr,"MSM %d %d %f %f\\n",slot.spec_draft[j],accepted.back(),l[slot.spec_draft[j]],l[accepted.back()]);
                }
                GGML_ASSERT(accepted.size() >= 1);'''),
('            slot.mem.seq_rm(slot.id, slot.prompt.tokens.pos_next(), -1);','''            const auto before_rm = ggml_time_us();
            slot.mem.seq_rm(slot.id, slot.prompt.tokens.pos_next(), -1);
            fprintf(stderr,"MSR %lld\\n",(long long)(ggml_time_us()-before_rm));''')])
edit('tools/server/server-context.cpp',[
('                common_speculative_accept(spec.get(), slot.id, accepted.size() - 1);','''                // No stateful proposal engine in replay mode.
                if (!getenv("MS_CONTROL")) common_speculative_accept(spec.get(), slot.id, accepted.size() - 1);''')])
edit('ggml/src/ggml-backend.cpp',[
('        // ensure the previous split\'s async work has completed before we start','''        static const bool profile = getenv("MS_SPLIT") != nullptr;
        auto ms0 = profile ? ggml_time_us() : 0;
        // ensure the previous split's async work has completed before we start'''),
('            enum ggml_status ec = ggml_backend_graph_compute_async(split_backend, &split->graph);','''            auto ms1 = profile ? ggml_time_us() : 0;
            enum ggml_status ec = ggml_backend_graph_compute_async(split_backend, &split->graph);
            if (profile) {
                auto ms2 = ggml_time_us();
                ggml_backend_synchronize(split_backend);
                fprintf(stderr, "MSS %s %lld %lld %lld\\n", ggml_backend_name(split_backend),
                    (long long)(ms1-ms0),(long long)(ms2-ms1),(long long)(ggml_time_us()-ms2));
                for (int j=0; j<split->graph.n_nodes; j++) {
                    auto * op = split->graph.nodes[j];
                    if (op->op != GGML_OP_MUL_MAT_ID) continue;
                    auto * ids = op->src[2];
                    if (ids->ne[1]>17 || ids->ne[0]>64) continue;
                    int32_t buf[64];
                    fprintf(stderr, "MSE %s %lld %lld",op->src[0]->name,(long long)ids->ne[0],(long long)ids->ne[1]);
                    for (int k=0;k<ids->ne[1];k++) {
                        ggml_backend_tensor_get(ids,buf,k*ids->nb[1],ids->ne[0]*4);
                        for (int h=0;h<ids->ne[0];h++) fprintf(stderr," %d",buf[h]);
                    }
                    fprintf(stderr,"\\n");
                }
            }''')])
edit('common/common.cpp',[
('cparams.n_rs_seq          = params.speculative.need_n_rs_seq();','''cparams.n_rs_seq          = params.speculative.need_n_rs_seq();
    if (getenv("MS_RS")) cparams.n_rs_seq = atoi(getenv("MS_RS"));''')])

"""Apply once in a clean archive of deployed e22e09ea4."""
from pathlib import Path
here = Path(__file__).resolve().parent
def patch(name, edits):
    p = Path(name)
    src = p.read_text()
    for before, after in edits:
        assert src.count(before) == 1, before
        src = src.replace(before, after)
    p.write_text(src)

patch("common/common.cpp", [("cparams.n_rs_seq          = params.speculative.need_n_rs_seq();",
    "cparams.n_rs_seq = getenv(\"RS7\") ? 7 : params.speculative.need_n_rs_seq();")])
p = Path("common/speculative.cpp")
src = p.read_text()
i = src.index("struct common_speculative_impl_draft_mtp")
j = src.index("if (cur_p->data[0].p < params.p_min)", i)
p.write_text(src[:j] + r'''fprintf(stderr,"CONF %d %d %.6f %zu\n", i,id,cur_p->data[0].p,cur_p->size);
                ''' + src[j:])
# Context proposals still need MTP process() and accept() for the retained hidden row.
patch(p, [("    auto & dparams = spec->dparams;\n\n    {", """    auto & dparams = spec->dparams;
    if (dparams.size()==1 && dparams[0].drafting && !dparams[0].result->empty()) {
        spec->impl_last[0] = spec->impls.front().get();
        dparams[0].drafting = false;
        return;
    }

    {""")])
patch("tools/server/server-context.cpp", [
("struct server_slot {", (here/"span.hpp").read_text()+"\nstruct server_slot {"),
("                common_speculative_draft(spec.get());", r'''                GGML_ASSERT(drafting.size()==1);
                auto & s=*drafting.front();
                int off=s.stats.n_gen;
                auto t0=ggml_time_us();
                if (off==1) {
                    FILE * f=fopen(getenv("TURN_CONTROL"),"r");
                    GGML_ASSERT(f && fscanf(f,"%d",&policy)==1);
                    truth.clear();
                    int id;
                    while (fscanf(f,"%d",&id)==1) truth.push_back(id);
                    fclose(f);
                }
                if (policy==1 || policy==2 || policy==4) spans.choose(s,policy);
                if (policy==3) {
                    int w=std::min(7,s.get_n_draft_max());
                    GGML_ASSERT(off+w < (int)truth.size());
                    s.spec_draft.assign(truth.begin()+off,truth.begin()+off+w);
                }
                bool copy=!s.spec_draft.empty();
                if (policy!=1 && policy!=3) common_speculative_draft(spec.get());
                fprintf(stderr,"PROP %d %d %lld",off,(int)copy,(long long)(ggml_time_us()-t0));
                for (auto id:s.spec_draft) fprintf(stderr," %d",id);
                fprintf(stderr,"\n");'''),
("                GGML_ASSERT(accepted.size() >= 1);",r'''                if (policy==3) {
                    int off=slot.stats.n_gen;
                    for (int j=0;j<=(int)n_draft;++j) {
                        int ref=truth[off+j];
                        auto * l=llama_get_logits_ith(slot.ctx_tgt,spec_i_batch[j]);
                        int top=std::max_element(l,l+llama_vocab_n_tokens(llama_model_get_vocab(llama_get_model(slot.ctx_tgt))))-l;
                        if (top!=ref) fprintf(stderr,"DIFF %d %d %d %.5f\n",off+j,ref,top,l[top]-l[ref]);
                    }
                    accepted.assign(truth.begin()+off,truth.begin()+off+n_draft+1);
                }
                fprintf(stderr,"ACC %d %zu %zu\n",(int)slot.stats.n_gen,n_draft,accepted.size()-1);
                GGML_ASSERT(accepted.size() >= 1);'''),
("                common_speculative_accept(spec.get(), slot.id, accepted.size() - 1);",
 "                if (policy!=1 && policy!=3) common_speculative_accept(spec.get(), slot.id, accepted.size() - 1);"),
("            ret = llama_process(ctx_tgt, LLAMA_PROCESS_TYPE_DECODE, batch.view.get());",
 "            auto began=ggml_time_us();\n            ret = llama_process(ctx_tgt, LLAMA_PROCESS_TYPE_DECODE, batch.view.get());"),
("                llama_synchronize(ctx_tgt);\n            }\n        });", r'''                llama_synchronize(ctx_tgt);
                fprintf(stderr,"EVAL %d %lld\n",(int)batch.view.size(),(long long)(ggml_time_us()-began));
            }
        });''')])
# Reserve eight logits rows but generate only three learned proposals.
p = Path('common/speculative.cpp')
s = p.read_text()
i = s.index('struct common_speculative_impl_draft_mtp')
needle = 'if (params.n_max <= (int) result.size())'
assert needle in s[i:]
p.write_text(s[:i]+s[i:].replace(needle,'if (std::min(3, params.n_max) <= (int) result.size())',1))

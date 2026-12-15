"""Add a separate diagnostic callback before intermediate storage is recycled."""
from pathlib import Path
p=Path('common/common.cpp')
src=p.read_text()
key='cparams.cb_eval_user_data = params.cb_eval_user_data;'
assert src.count(key)==1
p.write_text(src.replace(key,key+r'''
    if (getenv("MS_ROUTES")) {
        cparams.cb_eval = [](ggml_tensor * t, bool ask, void *) -> bool {
            if (ask) return strncmp(t->name,"ffn_moe_topk",12)==0 && t->ne[1]<=17;
            GGML_ASSERT(t->ne[0]==8 && t->type==GGML_TYPE_I32);
            fprintf(stderr,"MSI %s %lld",t->name,(long long)t->ne[1]);
            for (int i=0; i<t->ne[1]; i++) {
                int32_t ids[8];
                ggml_backend_tensor_get(t,ids,i*t->nb[1],sizeof(ids));
                for (auto id : ids) {
                    GGML_ASSERT(id>=0 && id<256);
                    fprintf(stderr," %d",id);
                }
            }
            fprintf(stderr,"\n");
            return true;
        };
    }'''))
p=Path('tools/server/server-context.cpp')
src=p.read_text()
key='int n = std::min(width, s->get_n_draft_max());'
assert src.count(key)==1
p.write_text(src.replace(key,'''static int lengths[128], stops[128];
                        if (width == -1) {
                            if (offset == 1) {
                                FILE * f = fopen(getenv("MS_LENGTHS"), "r");
                                int i,n,c;
                                std::fill_n(lengths,128,0);
                                while (fscanf(f,"%d%d%d",&i,&n,&c)==3) {
                                    GGML_ASSERT(i>0 && i<128 && n<=3 && c<=n+1);
                                    lengths[i]=n;
                                    stops[i]=c<=n ? c : 0;
                                }
                                fclose(f);
                            }
                            reject=stops[offset];
                        }
                        int n = std::min(width==-1 ? lengths[offset] : width, s->get_n_draft_max());'''))

"""Apply once to a disposable e22e09ea4 archive."""
from pathlib import Path
p = Path('tools/server/server-context.cpp')
s = p.read_text()
def sub(a,b):
    global s
    assert s.count(a)==1, a
    s=s.replace(a,b)
sub('{4 + n_ubatch, 4}', '{getenv("TAIL128") ? 128 : 4 + n_ubatch, 4}')
for name,begin,end in [
    ('save','create_checkpoint(slot, n_tokens_cur, pos_min, pos_max);',''),
    ('restore','if (!cur.load_tgt','SLT_TRC(slot, "restored context checkpoint'),
    ('target','ret = llama_process(ctx_tgt, LLAMA_PROCESS_TYPE_DECODE, batch.view.get());',''),
    ('draft','ok = common_speculative_process(spec.get(), batch.view);','')]:
    i=s.index(begin)
    j=s.index(end,i) if end else i+len(begin)
    sync='llama_synchronize(ctx_'+('tgt' if name=='target' else 'dft')+');' if name in ('target','draft') else ''
    if name=='draft': sync='if(ctx_dft) '+sync
    s=s[:i]+'auto stamp26 = ggml_time_us();\n'+s[i:j]+f'''
        {sync}
        fprintf(stderr,"MS26 {name} %d %lld\\n", (int)batch.view.size(), (long long)(ggml_time_us()-stamp26));
        '''+s[j:]
p.write_text(s)
p=Path('src/llama-context.cpp')
s=p.read_text()
a='ggml_backend_tensor_set_async(backend, dst, (const uint8_t *) src->data + offset, offset, size);'
sub(a,'''auto t26 = ggml_time_us();
            '''+a+'''
            fprintf(stderr,"MS26 upload %s %lld %lld %zu %lld\\n",src->name,(long long)next,(long long)last,size,(long long)(ggml_time_us()-t26));''')
p.write_text(s)

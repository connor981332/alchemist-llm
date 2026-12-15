"""Extract only counters and kernel summaries for publication."""
import gzip,re,json
from pathlib import Path
for mode in sorted({x['mode'] for x in map(json.loads,open('runs.jsonl'))}):
    path=Path('/tmp/'+mode+'.log24')
    if not path.exists():continue
    with gzip.open(mode+'.gz','wt') as dest:
        for line in path.open(errors='replace'):
            if line.startswith('MSE '):continue # post-split buffers can already have been reused
            if re.search('processing task, is_child|stop processing: n_tokens|n_rs_seq + =|rs_replay + =|model buffer size|RS buffer size|common_params_fit_impl: set ngl_per_device|KV buffer size|^MS[ADMRIS] |^Total time:|^[A-Z].*: [0-9]+ x .* us = ',line):
                assert '/home/' not in line
                dest.write(line)
for name in ['test24','dense-test24']:
    path=Path('/tmp/'+name)
    if path.exists():
        with gzip.open(name+'.gz','wt') as dest:
            for line in path.open(errors='replace'):
                if '/home/' not in line and not re.search(r'\d+\.\d+\.\d+\.\d+',line):
                    dest.write(re.sub(r'\x1b\[[\d;]*m','',line))

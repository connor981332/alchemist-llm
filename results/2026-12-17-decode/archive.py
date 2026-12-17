"""Keep per-action timings and outcomes. Drop third-party source, tool text and model patches."""
import gzip,json,sys
with gzip.open('eval.jsonl.gz','wt') as dst:
    for line in open(sys.argv[1]):
        row=json.loads(line)
        for key in ['diff','check_tail']: row.pop(key)
        for t in row['trace']:
            t['truncated']='Your answer was truncated' in t.pop('out')
            t.pop('raw')
        print(json.dumps(row),file=dst)

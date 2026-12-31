import sys; sys.path.insert(0, sys.argv[1]); from ink import *
a = parse(sys.argv[3]); out = {}
with server(a, '-greedy') as s:
    for p in json.load(open(IN + '/heldout.json'))[:8]: out[p['name']] = chat([dict(role='user', content=p['prompt'])], 256, cache_prompt=False)['text']
json.dump(out, open(sys.argv[2], 'w'), indent=1)

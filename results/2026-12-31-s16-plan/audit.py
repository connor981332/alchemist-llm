"""Check Session 15 records without counting diagnostic runs as scored repeats."""
import gzip
import json
from pathlib import Path

raw = Path(__file__).resolve().parents[1] / '2026-12-31-s15' / 'raw'


def rows(name):
    with gzip.open(raw / (name + '.jsonl.gz'), 'rt') as f:
        return list(map(json.loads, f))


for name, repeats in [('agent', 2), ('diag', 1)]:
    records = rows(name)
    keys = {(r['task'], r['step']) for r in records}
    assert len(keys) == 21 and len(records) == 42 * repeats
    rates = []
    for arm in ['layers', 'split']:
        group = [r for r in records if r['inf'] == arm]
        solved = []
        for rep in sorted({r['rep'] for r in group}):
            run = [r for r in group if r['rep'] == rep]
            assert len(run) == 21 and {(r['task'], r['step']) for r in run} == keys
            solved.append({(r['task'], r['step']) for r in run if r['correct']})
        assert len(solved) == repeats and all(s == solved[0] for s in solved)
        passed = sum(r['reported'] for r in group)
        missed = sum(r['reported'] and not r['correct'] for r in group)
        correct = sum(r['correct'] for r in group)
        seconds = sum(r['total'] for r in group)
        rates.append(correct * 3600 / seconds)
        print(name, arm, f'{len(solved[0])}/21 solved per run, {missed}/{passed} visible passes failed hidden checks, '
              f'{seconds:.2f} s, {rates[-1]:.2f} correct/hour')
    print(name, f'ratio {rates[1]/rates[0]:.3f}')

fixed = [r for r in rows('soak') if r['phase'] == 'fixed']
assert len(fixed) == 33 and all(r['same'] for r in fixed)
print('soak', len(fixed), 'fixed checks stable, peak MiB', max(r['peak'] for r in fixed))
depth = list(map(json.loads, (raw / 'mem-depth.jsonl').read_text().splitlines()))
print('depth peak MiB', max(r['peak'] for r in depth), 'resident system MiB', max(r['pinned'] for r in depth))

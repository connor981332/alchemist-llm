"""Run with the same first three arguments as bench.py."""
import time
import bench
from unittest.mock import patch

with patch('urllib.request.urlopen', side_effect=lambda *a, **k: time.sleep(2)):
    start = time.monotonic()
    try:
        bench.post('completion', deadline=start+.1)
    except bench.Deadline:
        assert .09 <= time.monotonic()-start < .5
    else:
        raise AssertionError('missed deadline')
print('deadline passed')

# Force a truncated dev turn, inspect the next prompt and stop before validation.
class Checked(Exception):
    pass

def fake(path, **body):
    if path == 'apply-template':
        return dict(prompt=str(body['messages']))
    if 'truncated' in body['prompt']:
        assert 'smaller edits' in body['prompt']
        raise Checked
    return dict(content='["edit"', stop_type='limit',
                timings=dict(prompt_n=50,prompt_ms=30,predicted_n=4096,predicted_ms=100))
with patch.object(bench,'post',fake):
    try:
        bench.task(None,'dev-moreit','guided',0)
    except Checked:
        print('truncation passed')
    else:
        raise AssertionError('missing correction')

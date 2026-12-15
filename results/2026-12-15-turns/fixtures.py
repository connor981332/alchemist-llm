"""Public synthetic dispatch service. Every task is included in the short suite."""
source = '''"""Queue selection for dispatch/workers.py."""
from collections import Counter


def eligible(job, now):
    return job["ready_at"] < now and not job.get("paused")


def select(jobs, now, limit):
    ready = [job for job in jobs if eligible(job, now)]
    ready.sort(key=lambda job: (-job["priority"], job["ready_at"], job["id"]))
    return ready[:limit]


def totals(jobs):
    counts = Counter(job["queue"] for job in jobs)
    return dict(sorted(counts.items()))


def by_owner(jobs):
    counts = Counter(job["owner"] for job in jobs)
    return dict(sorted(counts.items()))


def report(jobs, now):
    ready = [job for job in jobs if eligible(job, now)]
    return {
        "ready": len(ready),
        "queues": totals(ready),
        "owners": by_owner(ready),
        "paused": sum(bool(job.get("paused")) for job in jobs),
    }
'''
fixed = source.replace(' < now',' <= now')
schema = 'Available tool: {"name":"read_file","arguments":{"path":"relative string","line":"integer"}}. Return just one JSON object with name and arguments.'
failure = '''$ python -m unittest tests.test_workers
FAIL test_exact_deadline (tests.test_workers.WorkerTests)
  File "tests/test_workers.py", line 31, in test_exact_deadline
    self.assertTrue(eligible({"ready_at": 150}, 150))
AssertionError: False is not true'''
fields = 'id owner queue priority region attempt paused ready_at deadline trace_id'.split()
tasks = {
'new': ('novel',768,'Create a single new module dispatch/retry.py. Return its raw Python contents only, no headings or fences. Implement retry_delays(base, cap, attempts) yielding attempts exponentially doubled delays beginning at base, clamped to cap. Reject any negative input with ValueError. Include four unittest tests.'),
'edit': ('mixed',256,'Return only select, adding optional owner=None to filter by exact owner before sorting and applying the limit. Preserve existing sort and eligibility.'),
'rewrite': ('copy',512,'Make jobs eligible at equality too. Return the entire file, preserving every other byte including blank lines.'),
'fix': ('mixed',128,'Make jobs eligible at equality too. Return only the corrected eligible function.'),
'refactor': ('mixed',384,'Extract one shared _counts(jobs, key) helper for totals and by_owner. Return those three functions, including necessary imports. Keep sorted keys.'),
'diff': ('copy',256,'Make jobs eligible at equality too. Return only a valid git unified diff with three context lines for dispatch/workers.py.'),
'boiler': ('novel',768,'Implement JobView with __init__(self, record) and an explicit read-only @property returning the corresponding record item for each field: '+', '.join(fields)+'.'),
'failure': ('mixed',192,failure+'\nReturn only the corrected eligible function.'),
'tool': ('novel',96,'$ rg -n "def select" dispatch\ndispatch/workers.py:9:def select(jobs, now, limit):\nInspect this definition next. '+schema),
'conversation': ('mixed',256,'Return only eligible updated to ignore paused jobs as before and require job.get("enabled", True) to be truthy. Preserve the previous deadline fix.'),
'adapt': ('copy',384,'Adapt your previous function to group by owner instead of queue. Rename it owner_report. Keep all other behavior and formatting. Return only the function.'),
'json': ('novel',96,'$ python -m unittest\nRan 18 tests in 0.045s\nFAILED (failures=2, errors=1)\nReturn only JSON with integer values for ran, failed, errors, passed. Use failed for failures only.'),
}
prior = '''def queue_report(jobs, now):
    result = {}
    for job in jobs:
        if job.get("paused") or job["ready_at"] > now:
            continue
        key = job["queue"]
        if key not in result:
            result[key] = {"count": 0, "highest": 0}
        row = result[key]
        row["count"] += 1
        row["highest"] = max(row["highest"], job["priority"])
    return dict(sorted(result.items()))'''
def messages(name, body):
    chat = [dict(role='system',content='You are maintaining a Python 3 dispatch service. Output raw code without fences unless a different format is requested. No commentary.'),
            dict(role='user',content=body+'\n# dispatch/workers.py\n'+source)]
    if name in ('new','boiler','json','tool','merge','snapshot','replace'):
        chat[-1]['content'] = body
    if name in ('conversation','adapt'):
        chat[-1]['content'] += ('\nWrite queue_report grouping ready jobs by queue with count and highest priority.' if name=='adapt' else '\nFix the deadline equality bug. Return eligible only.')
        chat.append(dict(role='assistant',content=prior if name=='adapt' else fixed[fixed.index('def eligible'):fixed.index('def select')].strip()))
        chat.append(dict(role='user',content=''))
    chat[-1]['content'] += '\n'+tasks[name][2]
    return chat

def context():
    for i in range(1500):
        yield f'''# tests/integration/test_shard_{i:04}.py
from dispatch.workers import select, totals

def test_unpaused_{i}():
    jobs = [dict(id=j, ready_at={i*17}+j, queue="shard_{i}", owner="team_{i%31}", priority=j%5) for j in range(12)]
    assert len(select(jobs, {i*17+21}, 5)) == 5
    assert totals(jobs) == {{"shard_{i}": 12}}

'''


# An independent task added after the first new-code trace hit the length cap.
tasks['merge']=('novel',384,'Create dispatch/windows.py. Write a single Python function merge_windows(windows, gap=0) taking an iterable of integer (start, end) tuples. Merge overlapping or touching windows and those separated by at most gap. Return a sorted list of tuples. Raise ValueError on negative gap or reversed endpoints. Do not mutate the input. Include a docstring with complexity. No tests, imports, usage or explanations. Return only the function.')

# Held-out file and selector test. Keep the source header outside the file.
archive = '''from pathlib import Path
import json


class Snapshot:
    def __init__(self, root):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def load(self, key):
        path = self.root / (key + ".json")
        if not path.exists():
            return {}
        return json.loads(path.read_text(encoding="utf-8"))

    def store(self, key, data):
        path = self.root / (key + ".json")
        temp = path.with_suffix(".tmp")
        temp.write_text(json.dumps(data), encoding="utf-8")
        temp.replace(path)

    def keys(self):
        return sorted(path.stem for path in self.root.glob("*.json"))

    def remove(self, key):
        path = self.root / (key + ".json")
        path.unlink(missing_ok=True)
'''
tasks['snapshot']=('copy',384,'File dispatch/snapshot.py follows in triple backticks. Return only the complete Python file contents with sorted JSON keys by adding sort_keys=True to json.dumps. Preserve all other lines. No filename, no explanation.\n```python\n'+archive+'```')
tasks['replace']=('copy',128,'File dispatch/snapshot.py follows in triple backticks. Enable sorted JSON keys by adding sort_keys=True to json.dumps. Return only a JSON object with string fields "old" and "new" containing one exact substring and its replacement. Use the smallest unambiguous edit.\n```python\n'+archive+'```')

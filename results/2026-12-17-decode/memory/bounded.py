"""Opt-in Session 7 research configuration. Import after bench has set up W."""
def configure(bench):
    binary, env, args = bench.INFER['ubatch']
    bench.INFER['bounded'] = binary, dict(env, LLAMA_UBATCH_MAX='4096'), args
    assert '--fit-target 1024 ' in bench.COMMON
    return bench.COMMON.replace('--fit-target 1024 ', '--fit-target 5376 ')

if __name__ == '__main__':
    # Use the frozen task runner without changing its prior evaluation cells.
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    if len(sys.argv) < 6 or sys.argv[3] != 'bounded':
        sys.exit('bounded.py WORK OUT bounded TASKS ARMS [REPS]')
    import bench
    bench.COMMON = configure(bench)
    with bench.Server() as srv:
        for rep in map(int, (sys.argv[6] if len(sys.argv) > 6 else '0').split(',')):
            for name in sys.argv[4].split(','):
                for arm in sys.argv[5].split(','):
                    bench.task(srv, name, arm, rep)

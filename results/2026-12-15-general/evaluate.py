from fixtures import *
if "Chain" in sys.argv[1]:
    from chain import Chain as Trial
# Apply fixture and telemetry adapters to the pinned driver.
src=(prior/'agent.py').read_text()
def change(old,new):
    global src
    assert src.count(old)==1,old
    src=src.replace(old,new)
change('r=Repo(name)','r=Trial(name)')
change(next(line for line in src.splitlines() if line.startswith('    initial=')),'    initial=r.initial()')
change("P('actions.gbnf')","(prior/'actions.gbnf')")
change("guided='Guide' in mode","guided=arm not in ('patch','auto')")
change("fast=arm in ('fast','check')", "fast=arm in ('fast','check','auto')")
change('success=reported and r.passed and r.evaluate()',"""tree=r.tool(['test'])=='pass' and r.evaluate()
    success=reported and tree""")
change('record=dict(key=', 'record=dict(tree=tree,reported=reported,key=')
change("for name in (held", "for name in ([k+'-full-0' for k in suite] if names=='suite' else held")
exec(src)

"""Three successive migrations per tree. Later tasks retain prior public contracts."""
from fixtures import *

def series():
    for component,base in [('fleet',7),('courier',12),('rail',23)]:
        mod=component+'.tariff'
        path=component+'/tariff.py'
        source=f'RATE={base}\ndef bill(n): return RATE*n\n'
        user=component+'/api.py'
        defs=f'from {mod} import bill\ndef price(n): return bill(n)\n'
        imports=f'from {component}.api import price\n'
        tests=imports+f'assert price(2)=={base*2}\n'
        cases=[
            (f'{path} bill must reject negative quantities with ValueError. Preserve the public API.',
             '''try: price(-1)
except ValueError: pass
else: raise AssertionError
''', 'assert price(0)==0',
             source.replace('return RATE*n','\n    if n<0: raise ValueError\n    return RATE*n'),defs),
            (f'Rename bill in {path} to charge, remove the old symbol and update {user}.',
             f'from {mod} import charge\nassert charge(1)=={base}\n',
             f'import {mod} as m\nassert not hasattr(m,"bill") and price(3)=={base*3}',None,None),
            (f'Add optional rebate=0 to both charge and price in {component}. Subtract the absolute rebate once, flooring the result at zero.',
             f'assert price(2,3)=={base*2-3}\n',
             'assert price(0,rebate=1)==0 and charge(1,1000)==0',None,None)]
        for j,(goal,test,hidden,ref,caller) in enumerate(cases):
            if j==1:
                ref=source.replace('bill','charge')
                caller=defs.replace('bill','charge')
            if j==2:
                ref=source.replace('charge(n)','charge(n,rebate=0)').replace('return RATE*n','return max(0,RATE*n-rebate)')
                caller=defs.replace('(n)','(n,rebate=0)',1).replace('charge(n)','charge(n,rebate)')
            tests+=test
            key=component+str(j)
            suite[key]=(goal,{path:source,user:defs,public:tests},{path:ref,user:caller},tests+hidden)
            source,defs=ref,caller

series()
state={}
class Chain(Trial):
    def __init__(self,name):
        super().__init__(name)
        project=name.split('-')[0][:-1]
        self.project=project
        if project in state:
            self.files.update(state[project])
            self.base=self.files.copy()

    def evaluate(self):
        passed=super().evaluate()
        if passed:
            state[self.project]={p:s for p,s in self.files.items() if p!=public}
        return passed

if __name__=='__main__':
    for key,(_,files,patch,hidden) in list(suite.items())[-9:]:
        for test in (files[public],hidden):
            assert validate(files,test)!='pass',key
            assert validate(files|patch,test)=='pass',key
        print(key,'red/green')

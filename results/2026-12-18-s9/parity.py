import json, os, socket, subprocess, time, urllib.request
from pathlib import Path
model = next((Path.home()/'.local/share/models').glob('qwen4*/*00001*.gguf'))
bin = os.environ['BIN']
loopback = os.environ['S9_LOOPBACK_NAME']
out = Path(os.environ['OUT']); out.mkdir(exist_ok=True)
prompts = ['Write a Python function that finds the first duplicate in a list.\n',
           'Review this code and propose a precise fix:\n' + '\n'.join(f'item_{i} = {i} * 3' for i in range(100)) + '\nFind the largest value.\n']
for speculative in (False, True):
  for iteration, mode in enumerate((0, 1, 3, 3, 1, 0)):
    with socket.socket() as sock:
      sock.bind((loopback, 0)); port=sock.getsockname()[1]
    env=os.environ.copy(); env['GGML_MOONSHOT_PLAN']=str(mode)
    name=f'{"mtp" if speculative else "serial"}-{iteration}-{mode}'
    args=[bin,'-m',str(model),'-ngl','99','-ncmoe','20','-fa','on','-t','8','-c','4096','-ctk','q8_0','-ctv','q8_0','--fit','off','--host',loopback,'--port',str(port),'--no-webui','-lv','5']
    if speculative: args += ['--spec-type','draft-mtp','--spec-draft-n-max','3']
    with (out/(name+'.log')).open('w') as log:
      proc=subprocess.Popen(args,stdout=log,stderr=subprocess.STDOUT,env=env)
      try:
        base=f'http://{loopback}:{port}'
        for _ in range(240):
          if proc.poll() is not None: raise RuntimeError(f'{name}: server exited {proc.returncode}')
          try:
            with urllib.request.urlopen(base+'/health',timeout=1) as r:
              if r.status==200: break
          except Exception: time.sleep(.5)
        else: raise RuntimeError(f'{name}: server timeout')
        responses=[]
        for prompt in prompts:
          req=urllib.request.Request(base+'/completion',data=json.dumps({'prompt':prompt,'n_predict':48,'temperature':0,'seed':42,'n_probs':5,'cache_prompt':False}).encode(),headers={'Content-Type':'application/json'})
          with urllib.request.urlopen(req,timeout=240) as response: responses.append(json.load(response))
        (out/(name+'.json')).write_text(json.dumps(responses,indent=2)+'\n')
      finally:
        proc.terminate()
        try: proc.wait(timeout=30)
        except subprocess.TimeoutExpired: proc.kill(); proc.wait()
print('done')

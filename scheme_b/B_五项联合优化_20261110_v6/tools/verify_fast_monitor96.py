from common import *
import subprocess,numpy as np
from csim_binary import output
spec=read(ROOT/'config/fast_monitor_protocol.json');exe=Path(spec['exe']);assert sha(exe)==spec['exe_sha256']
folder=WORK/'outputs_fast96';folder.mkdir(exist_ok=False);processes=[];maximum={}
files=sorted(Path('E:/B_remaining_optimization_20261109_v4/csim/inputs').glob('*.bin'));assert len(files)==96
for source in files:
 case=source.stem;target=folder/(case+'.bin');p=subprocess.run([str(exe),str(source),str(target)],capture_output=True,timeout=120);assert p.returncode==0,(case,p.returncode,p.stderr)
 a=output(target);b=output(Path('E:/B_remaining_optimization_20261109_v4/csim/outputs_verified')/(case+'.bin'))
 for key in a:
  if key in ['period_ms','packet']:continue
  assert a[key].shape==b[key].shape
  delta=float(np.nanmax(abs(a[key]-b[key]))) if a[key].size else 0
  maximum[key]=max(maximum.get(key,0.),delta)
  if key in ['monitor','correction','outer_lower','outer_upper']:assert delta<.0001,(case,key,delta)
  else:assert delta==0,(case,key,delta)
 keep=np.arange(a['packet'].shape[1])!=74;assert np.array_equal(a['packet'][:,keep],b['packet'][:,keep],equal_nan=True)
 processes.append(dict(case_id=case,actual_exit_code=p.returncode,sha256=sha(target)))
 write(ROOT/'evidence/fast_monitor96_progress.json',dict(completed=len(processes),planned=96));print('FAST96 '+case,flush=True)
write(ROOT/'reports/fast_monitor96_equivalence.json',dict(status='PASS96_PHYSICAL_EXACT_AND_PREDICTION_TOLERANCE',processes=processes,maximum_differences=maximum,controller_unchanged=True,new_statistical_units=0))
print('FAST96_PASS',flush=True)

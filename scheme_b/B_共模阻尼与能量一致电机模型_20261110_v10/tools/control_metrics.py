import numpy as np
from independent_validation import raw_metrics
from v6_numeric import result
def row_from_signals(a,b,cfg,case,variant,scenario_class):
 metrics,energy=raw_metrics(result(a,b,cfg));t=b['t'];dt=b['dt'];angle=(a['x'][:,12]-b['ref'])*180/np.pi;nu=a['x'][:,13];refend=cfg['scenario']['reference_start']+cfg['scenario']['reference_duration'];ok=(abs(angle)<=.05)&(abs(nu*180/np.pi)<=.05)
 after=ok[:-1]&(t[:-1]>=refend);edges=np.diff(np.r_[False,after,False].astype(int));starts=np.flatnonzero(edges==1);ends=np.flatnonzero(edges==-1)-1;eligible=np.flatnonzero((ends-starts+1)*dt>=.2)
 complete=None if not len(eligible) else float(t[starts[eligible[0]]]+.2)
 start=int(np.flatnonzero(t>=refend)[0]);bad=np.flatnonzero((t>=refend)&~ok)
 if len(bad):start=max(start,int(bad[-1])+1)
 tail=None if start>=len(t) or t[-1]-t[start]<.2 else float(t[start]+.2)
 assert metrics['completion_observed']==int(complete is not None) and metrics['tail_settled_observed']==int(tail is not None)
 row=dict(case_id=case,variant=variant,scenario_class=int(scenario_class),**metrics,numeric_failure_steps=0,candidate_numeric_failures=0,completion_confirmed_s=complete,tail_settled_confirmed_s=tail,
  C_period_p99_ms=float(np.quantile(a['period_ms'],.99)),C_period_max_ms=float(a['period_ms'].max()))
 return row,energy

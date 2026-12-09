from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1]
p=json.loads((ROOT/'config/protocol_terminal.json').read_text(encoding='utf-8'));p['terminal_stopping_lag_s']=max(p['nodes_s'])
(ROOT/'config/protocol_terminal.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
s=(ROOT/'src/+g1e/controller_step.m').read_text(encoding='utf-8')
s=s.replace("{'blade_3','blade_5'}","{'blade_terminal'}").replace("index=1;if strcmp(variant,'blade_5'),index=2;end",'index=2;')
s=s.replace("'credit_Nms',0,'previous'","'credit_Nms',0,'ever_high',false,'terminal_on',false,'terminal_blend',0,'previous'")
old='activation=max(0,min(1,s.activation));'
new='''activation=max(0,min(1,s.activation));
if s.mode_on,s.ever_high=true;end
terminal_error=ref.beta-y.beta;
terminal_band=min(o.terminal_exit_multiplier*o.terminal_band_rad,max(o.terminal_band_rad,y.beta_dot^2/P.governor_accel+o.terminal_stopping_lag_s*abs(y.beta_dot)));
if abs(ref.speed)>o.terminal_ref_speed_tol||util>=o.util_start||abs(terminal_error)>o.terminal_exit_multiplier*o.terminal_band_rad
 s.terminal_on=false;
elseif s.ever_high&&util<=o.util_off&&abs(terminal_error)<=terminal_band&&terminal_error*y.beta_dot>=0
 s.terminal_on=true;
end
s.terminal_blend=s.terminal_blend+max(-dt/o.terminal_ramp,min(dt/o.terminal_ramp,double(s.terminal_on)-s.terminal_blend));
terminal_blend=max(0,min(1,s.terminal_blend));'''
assert old in s;s=s.replace(old,new)
old='request=J*(accel+P.common_wc*(vref-s.z1)-z2command)+friction;'
new='''request=J*(accel+P.common_wc*(vref-s.z1)-z2command)+friction;
terminal_accel=o.terminal_omega^2*terminal_error-2*o.terminal_omega*y.beta_dot-o.terminal_excess_gain*sign(y.beta_dot)*max(0,abs(y.beta_dot)-o.terminal_omega*abs(terminal_error));
terminal_accel=max(-P.governor_accel,min(P.governor_accel,terminal_accel));
terminal_request=s.blade_load+friction+J*terminal_accel;
request=(1-terminal_blend)*request+terminal_blend*terminal_request;
predictor_load=(1-terminal_blend)*(-J*z2command)+terminal_blend*s.blade_load;'''
assert old in s;s=s.replace(old,new)
s=s.replace('[at,av]=bweek2.predict_nodes(y,tauhat,-J*z2command,P,s.nodes);','[at,av]=bweek2.predict_nodes(y,tauhat,predictor_load,P,s.nodes);')
s=s.replace('if activation==0,undamped=base;','if activation==0&&terminal_blend==0,undamped=base;')
s=s.replace('[~,undamped]=bweek2.allocate_window(', '[Uundamped,undamped]=bweek2.allocate_window(')
s=s.replace('if activation==0,U=Ub;a=base;','if terminal_blend>0,U=Uundamped;a=undamped;\nelseif activation==0,U=Ub;a=base;')
# The peak-mode credit applies only in peak mode. Terminal regulation uses raw task feedback.
s=s.replace('d.g1_raw_cap_total_Nm=raw_cap_total;', 'd.g1_raw_cap_total_Nm=raw_cap_total;d.g1_predictor_load_Nm=predictor_load;d.g1_terminal_blend=terminal_blend;d.g1_terminal_accel_rad_s2=terminal_accel;d.g1_terminal_request_Nm=terminal_request;d.g1_ever_high=s.ever_high;d.g1_credit_account_active=activation>0&&terminal_blend==0;')
(ROOT/'src/+g1term/controller_step.m').write_text(s,encoding='utf-8')
print('Independent MATLAB terminal reference prepared; no case identity or future event inputs')

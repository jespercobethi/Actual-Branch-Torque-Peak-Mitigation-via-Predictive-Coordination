"""Reuse actual postprocessor with explicit steady-period/current validation."""
from pathlib import Path
import ast
ROOT=Path(__file__).resolve().parents[1];source=(ROOT/'em/complete_serial_transient.py').read_text(encoding='utf-8');tree=ast.parse(source)
node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='extract_point');text=ast.get_source_segment(source,node)
text=text.replace('def extract_point(point):','def extract_point(app,point,root,plan,axis_d):\n    ROOT=root;R=plan["phase_R20_total_ohm"];Ra=plan["phase_R20_active_ohm"];phi_d=math.atan2(axis_d[1],axis_d[0]);we=2*math.pi*10;r={}\n    end=point["stop_s"];begin=end-.1')
text=text.replace("x[-1]>=.3-1e-8","x[-1]>=end-1e-8").replace("t>=.2-1e-9","t>=begin-1e-9").replace("x>=.2-1e-9","x>=begin-1e-9")
needle="row['object_loss_average_W']={q:mean(q) for q in objects if q in traces}"
add='''
    angle=plan['excitation_q_angle_rad'];current_errors={}
    for ph,shift in zip('ABC',[0,-2*math.pi/3,2*math.pi/3]):
        key=f'InputCurrent(Phase{ph})';assert key in values,'Actual winding current trace is required'
        expected=point['current']*np.cos(we*t+angle+shift);error=float(abs(values[key]-expected).max());assert error<1e-5,(ph,error)
        current_errors[ph]=error
    row['actual_current_reference_max_difference_A']=current_errors
'''
text=text.replace(needle,needle+add)
needle="if point['current']:row['mean_torque_flux_relative_difference']"
text=text.replace(needle,"values['verified_lambda_d_Wb']=ld;values['verified_lambda_q_Wb']=lq;values['verified_id_A']=id_;values['verified_iq_A']=iq;values['verified_flux_torque_Nm']=dqtorque\n        "+needle)
text=text.replace("f'em/{name}_serial_waveforms.csv'","f'em/{name}_verified_waveforms.csv'")
assert 'begin=end-.1' in text and 'actual_current_reference' in text
(ROOT/'em/verified_em_post.py').write_text('import math,csv\nimport numpy as np\n'+text+'\n',encoding='utf-8')

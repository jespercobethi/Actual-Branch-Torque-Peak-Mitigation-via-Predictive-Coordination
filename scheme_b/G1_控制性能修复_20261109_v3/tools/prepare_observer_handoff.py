from pathlib import Path
import json
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'G1_控制性能修复_20261108_v2';folder=ROOT/'src/+g1switch';folder.mkdir(exist_ok=True)
assert not (folder/'controller_reference.m').exists(),'Refuse to replace a prepared behavioral revision'
layout=json.loads((OLD/'config/native_layout.json').read_text(encoding='utf-8'))
layout['parameters'].append(dict(name='HANDOFF_FRACTION',source='o.handoff_fraction',count=1))
layout['state_layout'].append(dict(name='HANDOFF_ARMED',start=29,count=1))
layout['diagnostic_layout'].extend([dict(name='COMP_BLEND',start=75,count=1),dict(name='PREDICTOR_LOAD',start=76,count=1),dict(name='CREDIT_ACTIVE',start=77,count=1)])
header=['#ifndef G1_HANDOFF_LAYOUT_H','#define G1_HANDOFF_LAYOUT_H']
for prefix,items in [('PG',layout['parameters']),('ST',layout['state_layout']),('DG',layout['diagnostic_layout'])]:
    pos=0;result=[]
    for x in items:
        header.append(f'#define {prefix}_{x["name"]} {pos}');result.append(dict(name=x['name'],start=pos,count=x['count']));pos+=x['count']
    header.append(f'#define {prefix}_COUNT {pos}')
    if prefix=='PG':layout['parameter_layout']=result
header.append('#endif')
(ROOT/'config/handoff_layout.json').write_text(json.dumps(layout,indent=2),encoding='utf-8');(ROOT/'native/handoff_layout.h').write_text('\n'.join(header),encoding='utf-8')
c=(OLD/'native/controller_mex.c').read_text(encoding='utf-8').replace('"controller_layout.h"','"handoff_layout.h"')
c=c.replace('double shapeK,maxCredit,', 'double compensationBlend;double shapeK,maxCredit,')
needle='activation=g1_clip(s[ST_ACTIVATION],0,1);'
assert needle in c
c=c.replace(needle,needle+'''\n if(activation>=1-1e-12)s[ST_HANDOFF_ARMED]=1;
 compensationBlend=activation;
 if(s[ST_HANDOFF_ARMED])compensationBlend=fmax(activation,g1_clip(fabs(s[ST_LOAD_LPF]+J*s[ST_Z2])/(p[PG_HANDOFF_FRACTION]*fmax(capSum,1)),0,1));''')
c=c.replace('zcmd=s[ST_Z2]+activation*(-s[ST_LOAD_LPF]/J-s[ST_Z2]);','zcmd=s[ST_Z2]+compensationBlend*(-s[ST_LOAD_LPF]/J-s[ST_Z2]);')
c=c.replace('if(activation==0)undamped=base;','if(compensationBlend==0)undamped=base;')
c=c.replace('if(activation==0)chosen=base;','if(activation==0)chosen=undamped;')
c=c.replace('s[ST_INITIALIZED]=1;s[ST_STEP]+=1;', 'd[DG_COMP_BLEND]=compensationBlend;d[DG_PREDICTOR_LOAD]=-J*zcmd;d[DG_CREDIT_ACTIVE]=activation>0;\n s[ST_INITIALIZED]=1;s[ST_STEP]+=1;')
(ROOT/'native/handoff_controller_mex.c').write_text(c,encoding='utf-8')
c=(OLD/'native/current_mex.c').read_text(encoding='utf-8').replace('"controller_layout.h"','"handoff_layout.h"')
(ROOT/'native/handoff_current_mex.c').write_text(c,encoding='utf-8')
for name in ['make_cache.m','format_diag.m','controller_step.m','current_controller.m','step_frame.m','simulate.m']:
    s=(OLD/'src/+g1native'/name).read_text(encoding='utf-8').replace('g1native.','g1switch.').replace('g1_controller_mex','g1_handoff_controller_mex').replace('g1_current_mex','g1_handoff_current_mex')
    s=s.replace('config/native_layout.json','config/handoff_layout.json')
    if name=='make_cache.m':s=s.replace("assert(ismember(variant,{'blade_3','blade_5'}));index=1;if strcmp(variant,'blade_5'),index=2;end", "assert(strcmp(variant,'blade_handoff'));index=2;")
    if name=='controller_step.m':s=s.replace("strcmp(variant,'blade_5')","strcmp(variant,'blade_handoff')")
    if name=='format_diag.m':s=s.replace("\nend", "\nd.g1_compensation_blend=z(g.COMP_BLEND);d.g1_predictor_load_Nm=z(g.PREDICTOR_LOAD);d.g1_credit_account_active=logical(z(g.CREDIT_ACTIVE));\nend")
    (folder/name).write_text(s,encoding='utf-8')
s=(OLD/'src/+g1e/controller_step.m').read_text(encoding='utf-8').replace("{'blade_3','blade_5'}","{'blade_handoff'}").replace("index=1;if strcmp(variant,'blade_5'),index=2;end",'index=2;')
s=s.replace("'credit_Nms',0,'previous'","'credit_Nms',0,'handoff_armed',false,'previous'")
needle='activation=max(0,min(1,s.activation));';s=s.replace(needle,needle+'''\nif activation>=1-1e-12,s.handoff_armed=true;end
compensation_blend=activation;
if s.handoff_armed,compensation_blend=max(activation,min(1,abs(s.blade_load+J*s.z2)/(o.handoff_fraction*max(sum(cap.upper),1))));end''')
s=s.replace('z2command=s.z2+activation*(-s.blade_load/J-s.z2);','z2command=s.z2+compensation_blend*(-s.blade_load/J-s.z2);')
s=s.replace('if activation==0,undamped=base;','Uundamped=Ub;\nif compensation_blend==0,undamped=base;').replace('[~,undamped]=bweek2.allocate_window(','[Uundamped,undamped]=bweek2.allocate_window(')
s=s.replace('if activation==0,U=Ub;a=base;','if activation==0,U=Uundamped;a=undamped;')
s=s.replace('d.g1_raw_cap_total_Nm=raw_cap_total;', 'd.g1_raw_cap_total_Nm=raw_cap_total;d.g1_compensation_blend=compensation_blend;d.g1_predictor_load_Nm=-J*z2command;d.g1_credit_account_active=activation>0;')
(folder/'controller_reference.m').write_text(s.replace('function [iq,s,d]=controller_step(', 'function [iq,s,d]=controller_reference(',1),encoding='utf-8')
p=json.loads((OLD/'config/frozen_algorithm.json').read_text(encoding='utf-8'))
p.update(version='G1_observer_handoff_revision_v3_development',selected_variant='blade_handoff',validation_status='LOCKED',observer_handoff_fraction=.05,behavioral_parameters_frozen=False,revision_reason='Separate high-load actuator shaping from observer transfer. After full high-load activation, retain fast compensation while fast/slow support estimates disagree; do not hand a falling load back to the still-lagging slow ESO. Original collocated common loop and all gains retained; no endpoint PD added.',mode_separation='Shaping activation a is unchanged. Compensation b=max(a,clip(abs(Mfast-Mslow)/(0.05*reported_capacity),0,1)) after first a=1. Low-load mode uses undamped estimated task supply and does not claim the peak-mode command-credit guarantee.',old_terminal_PD_rejected=True,observed_development_tasks=56,new_calibration_tasks=24,independent_validation_tasks=80,old_calibration_not_reused=True)
(ROOT/'config/protocol_handoff.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
s=(ROOT/'src/+g1term/run_development.m').read_text(encoding='utf-8').replace('config/protocol_terminal.json','config/protocol_handoff.json').replace('g1term.options(p)','g1switch.options(p)').replace('g1native.simulate(','g1switch.simulate(')
s=s.replace("row.terminal_updates=sum([r.motion.g1_terminal_blend]>0);","row.observer_handoff_updates=sum([r.motion.g1_compensation_blend]>[r.motion.g1_activation]+.001);")
s=s.replace('row.terminal_updates,row.wall_seconds','row.observer_handoff_updates,row.wall_seconds')
s=s.replace('row.terminal_updates);','row.observer_handoff_updates);')
(folder/'run_development.m').write_text(s,encoding='utf-8')
print('Observer-handoff revision prepared; original collocated loop and peak-phase behavior retained')

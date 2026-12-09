from pathlib import Path
import json,shutil,hashlib,datetime
ROOT=Path(__file__).resolve().parents[1];OLD=ROOT.parent/'G1_控制性能修复_20261109_v3'
assert not (ROOT/'src/+g4/step_frame.m').exists()
def write(rel,s): (ROOT/rel).write_text(s,encoding='utf-8')
for path in (ROOT/'src/+g1switch').glob('*.m'):
    text=path.read_text(encoding='utf-8').replace('g1switch','g4').replace('g1_handoff_controller_mex','g4_controller_mex').replace('g1_handoff_current_mex','g4_current_mex').replace("'blade_handoff'","'modal_credit'")
    dst=ROOT/'src/+g4'/path.name;dst.parent.mkdir(exist_ok=True);dst.write_text(text,encoding='utf-8')
o=(ROOT/'src/+g4/options.m').read_text();o=o.replace('o.handoff_fraction=p.observer_handoff_fraction;','o.handoff_fraction=p.observer_handoff_fraction;o.credit_deficit_deg_s=p.credit_deficit_deg_s;o.modal_delay_scale=p.modal_delay_scale;')
write('src/+g4/options.m',o)
mc=(ROOT/'src/+g4/make_cache.m').read_text().replace("'config/handoff_layout.json'","'config/g4_layout.json'")
mc=mc.replace("round(pi/(wn*sqrt(1-zeta^2))/dt)","round(o.modal_delay_scale*pi/(wn*sqrt(1-zeta^2))/dt)")
mc=mc.replace("'RESERVE_NMS',J*o.credit_reserve_speed_deg_s*pi/180,","'NEGATIVE_CREDIT',J*o.credit_deficit_deg_s*pi/180,'RESERVE_NMS',J*o.credit_reserve_speed_deg_s*pi/180,")
write('src/+g4/make_cache.m',mc)
layout=json.loads((ROOT/'config/handoff_layout.json').read_text(encoding='utf-8'))
start=sum(x['count'] for x in layout['parameters'])
layout['parameters'].append(dict(name='NEGATIVE_CREDIT',source='derived.NEGATIVE_CREDIT',count=1))
layout['parameter_layout'].append(dict(name='NEGATIVE_CREDIT',start=start,count=1))
write('config/g4_layout.json',json.dumps(layout,indent=2))
header=(ROOT/'native/handoff_layout.h').read_text().replace(f'#define PG_COUNT {start}',f'#define PG_NEGATIVE_CREDIT {start}\n#define PG_COUNT {start+1}')
write('native/g4_layout.h',header)
c=(ROOT/'native/handoff_controller_mex.c').read_text().replace('handoff_layout.h','g4_layout.h')
c=c.replace('double compensationBlend;', 'double mincap,maxcap,allowance;int imbalanced;double compensationBlend;')
c=c.replace('maxCredit=J*p[PG_MAX_RATE];reserve=p[PG_RESERVE_NMS];loTotal=base.T-fmax(0,s[ST_CREDIT]-reserve)/dt;',
'''maxCredit=J*p[PG_MAX_RATE];mincap=fmin(cap[0],fmin(cap[1],cap[2]));maxcap=fmax(cap[0],fmax(cap[1],cap[2]));
  imbalanced=mincap<.75*maxcap;allowance=imbalanced?p[PG_NEGATIVE_CREDIT]:0;
  reserve=imbalanced?0:p[PG_RESERVE_NMS];loTotal=base.T-fmax(0,s[ST_CREDIT]-reserve+allowance)/dt;''')
c=c.replace('if(credit<-1e-7||credit>maxCredit+1e-7)','if(credit<-p[PG_NEGATIVE_CREDIT]-1e-7||credit>maxCredit+1e-7)').replace('g1_clip(credit,0,maxCredit)','g1_clip(credit,-p[PG_NEGATIVE_CREDIT],maxCredit)')
assert 'imbalanced=mincap' in c
write('native/g4_controller_mex.c',c)
write('native/g4_current_mex.c',(ROOT/'native/handoff_current_mex.c').read_text().replace('handoff_layout.h','g4_layout.h'))
r=(ROOT/'src/+g4/controller_reference.m').read_text()
r=r.replace('round(pi/(wn*sqrt(1-zeta^2))/dt)','round(o.modal_delay_scale*pi/(wn*sqrt(1-zeta^2))/dt)')
r=r.replace('reserve=J*o.credit_reserve_speed_deg_s*pi/180;','imbalanced=min(cap.upper)<.75*max(cap.upper);allowance=J*o.credit_deficit_deg_s*pi/180*imbalanced;reserve=J*o.credit_reserve_speed_deg_s*pi/180*(~imbalanced);')
r=r.replace('s.credit_Nms-reserve)/dt','s.credit_Nms-reserve+allowance)/dt')
r=r.replace('credit>=-1e-7','credit>=-J*o.credit_deficit_deg_s*pi/180-1e-7').replace('s.credit_Nms=max(0,min(J*P.max_pitch_rate,credit));','s.credit_Nms=max(-J*o.credit_deficit_deg_s*pi/180,min(J*P.max_pitch_rate,credit));')
write('src/+g4/controller_reference.m',r)
p=json.loads((ROOT/'config/frozen_algorithm.json').read_text(encoding='utf-8'))
p.update(version='B_v4_bounded_causal_deficit_development',selected_variant='modal_credit',credit_deficit_deg_s=0.,modal_delay_scale=1.)
for name,delta,scale in [('release',0.,1.),('deficit025',.025,1.),('deficit05',.05,1.),('deficit10',.1,1.)]:
    q=dict(p,pilot_name=name,credit_deficit_deg_s=delta,modal_delay_scale=scale)
    write(f'config/pilot_{name}.json',json.dumps(q,ensure_ascii=False,indent=2))
plan=dict(status='PREDECLARED_BEFORE_V4_DEVELOPMENT',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    observed_parent=str(OLD),old_V80_K24_S16_now_observed=True,pilot_cases=['S001','S005','S009','S013','V039','V067'],
    pilot_parameters=dict(deficit_deg_s=[0,.025,.05,.1],modal_delay_scale=[1]),new_development_trajectory_cap=128,
    resource_or_reference_changes=False,negative_credit_scope='Nominal command-impulse budget, only on received capacity imbalance; not a measured velocity certificate',
    fresh_calibration_base=3384200,fresh_validation_base=3384300,fresh_stress_base=3384400,
    thermal_and_em_scope='Conditional source-library material/cooling assumptions; no measured rating or physical identification claim',
    raw_storage_actual='E:/B_remaining_optimization_20261109_v4/results',raw_storage_visible='results/ (NTFS junction)',
    targets=['fresh stress heavy reduction>=5% with original noninferiority','retain random primary gate>=5%','all30k predeclared warm serial-stack timing samples<=1ms andp99<=.8ms','fresh policy-specific held-node audit zero observed misses; no probabilistic safety claim','conditional G2 transient/dq/loss and linked thermal numerical checks'])
write('config/optimization_protocol.json',json.dumps(plan,ensure_ascii=False,indent=2))
write('passport.md','## Material Passport\n\n- Origin Skill: academic-research-suite / experiment-agent\n- Origin Mode: run\n- Origin Date: 2026-11-09\n- Verification Status: UNVERIFIED\n- Version Label: B_remaining_v4\n\nOld frozen evidence remains unchanged. User authorized optimization of the annotated remaining items. Full new raw output is stored under the explicitly recorded E: results junction.\n')
print('G4 prepared; original methods and results preserved')

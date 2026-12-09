from pathlib import Path
import json,datetime
ROOT=Path(__file__).resolve().parents[1]
dst=ROOT/'src/+g4s';dst.mkdir(exist_ok=False)
for p in (ROOT/'src/+g1switch').glob('*.m'):
    text=p.read_text(encoding='utf-8').replace('g1switch','g4s')
    if p.name=='options.m':text=text.replace('o.handoff_fraction=p.observer_handoff_fraction;','o.handoff_fraction=p.observer_handoff_fraction;o.delay_scale=p.delay_scale;')
    if p.name=='make_cache.m':text=text.replace('round(pi/(wn*sqrt(1-zeta^2))/dt)','round(o.delay_scale*pi/(wn*sqrt(1-zeta^2))/dt)')
    if p.name=='controller_reference.m':text=text.replace('round(pi/(wn*sqrt(1-zeta^2))/dt)','round(o.delay_scale*pi/(wn*sqrt(1-zeta^2))/dt)')
    (dst/p.name).write_text(text,encoding='utf-8')
base=json.loads((ROOT/'config/frozen_algorithm.json').read_text(encoding='utf-8'))
conditions=[('d075',.60,.75),('d125',.60,1.25),('u65',.65,1.),('d050',.60,.5)]
for name,util,scale in conditions:
    p=dict(base,version='B4_measured_activation_nominal_modal_delay_screen',activation_utilization_start=util,activation_utilization_off=util-.1,delay_scale=scale)
    (ROOT/f'config/modal_{name}.json').write_text(json.dumps(p,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'evidence/modal_screen_plan.json').write_text(json.dumps(dict(utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),conditions=conditions,cases=['S001','S005','S009','S013','V039','V067'],
    source_native_binary_unchanged=True,total_development_cap=128,full_observed_screen_if_eligible=dict(stress_indices=list(range(1,17)),validation_indices=list(range(1,33))),
    no_more_tuning_after_this_family=True),indent=2),encoding='utf-8')
print('Prepared last predeclared nominal-mode family; original resource/task gates unchanged')

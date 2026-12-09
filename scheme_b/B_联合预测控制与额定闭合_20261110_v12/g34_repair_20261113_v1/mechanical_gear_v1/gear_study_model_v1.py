"""Isolated builds of the two frozen G1 controllers with an explicit gear plant."""
import json
import os
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import ROOT, W34, guard, read, sha, utc

G1=ROOT/'g1_reverse_repair_20261112_v36'
PROTO=ROOT/'config/g1_v37_validation_protocol.json'
SIZES=(60001,6000)
BYTES=48+8*(60001*14+60000*6+6000*3)


def src(p):
    return dict(path=str(p),sha256=sha(p))


def save(path,data):
    with Path(path).open('x',encoding='utf-8',newline='\n') as f:
        json.dump(data,f,ensure_ascii=False,indent=2,allow_nan=False)
        f.write('\n')


def derive(src_path):
    text=src_path.read_text(encoding='utf-8-sig')
    assert text.count('static void rhs(')==1 and text.count('static volatile uint64_t csim_numeric_sink;')==1
    text=text[:text.index('static volatile uint64_t csim_numeric_sink;')]
    for line in text.splitlines():
        if line.startswith('#include "../'):
            include=(src_path.parent/line.split('"')[1]).resolve().as_posix()
            assert text.count(line)==1
            text=text.replace(line,f'#include "{include}"')
    old='tau[i]=p->k[i]*delta[i]+p->c[i]*dv[i];'
    contact='''double spring=delta[i];
  if(gear_gap_rad==0.){tau[i]=p->k[i]*delta[i]+p->c[i]*dv[i];}
  else if(fabs(delta[i])<=gear_gap_rad){spring=0.;tau[i]=0.;}
  else {
    double sign=delta[i]>0.?1.:-1.;
    spring=delta[i]-sign*gear_gap_rad;
    tau[i]=sign*fmax(0.,sign*(p->k[i]*spring+p->c[i]*dv[i]));
  }
  '''
    for a,b in [
        ('static void rhs(','static double gear_gap_rad,gear_blade_J,gear_motor_J;\nstatic void rhs('),
        (old,contact),
        ('sK+=p->k[i]*delta[i]*delta[i]','sK+=p->k[i]*spring*spring'),
        ('sC+=p->c[i]*dv[i]*dv[i]','sC+=(gear_gap_rad==0.?p->c[i]*dv[i]*dv[i]:(tau[i]-p->k[i]*spring)*dv[i])')
    ]:
        assert text.count(a)==1,(src_path,a)
        text=text.replace(a,b)
    return text+(HERE/'gear_study_loop_v1.inc').read_text(encoding='utf-8')


def build(folder):
    guard()
    p=read(PROTO)
    csets={
        'window':(Path(p['baseline']['command'][-3]),p['baseline']['command']),
        'risk':(G1/'csim/v37_pipeline.c',p['build']['command'])}
    assert csets['window'][0].name=='early_refined_simulator.c'
    approved_sources=[]
    for role,(original,cmd) in csets.items():
        folder0=original.parent.parent
        for b in ('runtime','native'):
            approved_sources.extend(src(path) for path in sorted((folder0/b).glob('*')) if path.suffix in ('.c','.h'))
        approved_sources.extend((src(original),src(Path(cmd[0]))))
    items=[]
    for role,(original,cmd) in csets.items():
        output=folder/(role+'_compact.c');exe=folder/(role+'_gear.exe')
        with output.open('x',encoding='utf-8',newline='\n') as f:f.write(derive(original))
        env=dict(os.environ,ZIG_GLOBAL_CACHE_DIR=str(W34/'_temp/zig_gear_global'),
                 ZIG_LOCAL_CACHE_DIR=str(W34/'_temp/zig_gear_local'))
        args=cmd[:-3]+[str(output),'-o',str(exe)]
        log=folder/(role+'_compile.log')
        with log.open('xb') as f:
            run=subprocess.run(args,cwd=folder,env=env,stdout=f,stderr=subprocess.STDOUT,timeout=300,
                               creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
        item=dict(role=role,command=args,exit_code=run.returncode,source=src(output),original_source=src(original),
                  log=src(log),exe=src(exe) if exe.exists() else None)
        items.append(item)
        if run.returncode: break
    save(folder/'build_receipt.json',dict(utc=utc(),original_sources=approved_sources,
         original_compile_protocol=src(PROTO),new_models=items,contact_model_source=src(HERE/'gear_study_loop_v1.inc'),
         original_public_contract_fields=['raw14','reference2','received_capacity3'],
         actor_current_PI_and_predictor_unchanged=True,formal_G4=False))
    assert len(items)==2 and all(r['exit_code']==0 for r in items),items
    guard()
    return {row['role']:row['exe'] for row in items}

"""Read-only, streaming 96-task range audit; never generates or changes tasks."""
import json
from pathlib import Path
import struct
import sys
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT, R34, E34, guard, read, write, utc, event
from g4_bridge import read_mf_header


def input_arrays(path):
    with Path(path).open('rb') as f:
        assert f.read(8)==b'B4SIM001'
        n,no,sub,pg,nm,nw=struct.unpack('<6I',f.read(24))
        dt=struct.unpack('<d',f.read(8))[0]
    offset=40+(31+pg+nm+10+10+14)*8
    fields=[('time',(n,)),('beta_ref',(n,)),('beta_speed_ref',(no,)),('noise',(n,14)),
            ('load',(n,)),('capacity_true',(n,3)),('capacity_reported',(n,3)),('b_profile',(n,3))]
    a={}
    for name,shape in fields:
        a[name]=np.memmap(path,dtype='<f8',mode='r',offset=offset,shape=shape,order='F')
        offset+=int(np.prod(shape))*8
    assert Path(path).stat().st_size==offset+nw*4
    return a,dt


def output_arrays(path):
    with Path(path).open('rb') as f:
        assert f.read(8)==b'B41OUT01'
        n,no,nd,nw=struct.unpack('<4I',f.read(16))
    assert n-1==10*no and nd==80
    s=n-1
    fields=[('x',(n,14)),('tau',(n,3)),('Te',(n,3)),('energy',(n,1)),('y',(n,14)),
            ('voltage',(s,6)),('raw_voltage',(s,6)),('iq_requested',(s,3)),('iq_applied',(s,3)),
            ('saturated',(s,3)),('power',(n,3)),('packet',(no,nd)),('monitor',(no,15)),
            ('correction',(no,15)),('outer_lower',(no,15)),('outer_upper',(no,15)),
            ('period_ms',(no,1)),('held_tau',(301,3,nw)),('held_current_check',(nw,1)),
            ('narrowlo',(no,15)),('narrowhi',(no,15)),('domain',(no,10))]
    a={};offset=24
    for name,shape in fields:
        if name in ('x','y','iq_requested','iq_applied','tau','Te','voltage'):
            a[name]=np.memmap(path,dtype='<f8',mode='r',offset=offset,shape=shape,order='F')
        offset+=int(np.prod(shape))*8
    assert Path(path).stat().st_size==offset
    return a


def extrema(value):
    return dict(min=float(np.min(value)),max=float(np.max(value)),max_abs=float(np.max(np.abs(value))))


def main():
    guard()
    controller=read(ROOT/'config/active_controller_current.json')
    folder=Path(controller['accepted_inputs']);outputs=Path(controller['accepted_reference'])
    out=R34/'g4_frozen96_range_audit.json'
    assert not out.exists()
    rows=[]
    for prefix,count in [('V',80),('S',16)]:
        for index in range(1,count+1):
            case=f'{prefix}{index:03d}';source=folder/(case+'_calibrated_input.bin');reference=outputs/(case+'.bin')
            h=read_mf_header(source);a,dt=input_arrays(source);b=output_arrays(reference)
            x=b['x'];y=b['y'];N=np.asarray(h['actual']['N'])
            idq=x[:,[2,6,10]];iqq=x[:,[3,7,11]];omega=x[:,[1,5,9]]
            md=y[:,[2,6,10]];mq=y[:,[3,7,11]]
            ref_motor=a['beta_speed_ref'][:,None]*N[None,:]*60/(2*np.pi)
            dq=np.hypot(idq,iqq);m_dq=np.hypot(md,mq)
            at=np.unravel_index(np.argmax(dq),dq.shape)
            ranges={
                'beta_reference_rad':extrema(a['beta_ref']),
                'beta_reference_speed_rad_s':extrema(a['beta_speed_ref']),
                'reference_required_motor_rpm':extrema(ref_motor),
                'actual_motor_rpm':extrema(omega*60/(2*np.pi)),
                'actual_Id_A':extrema(idq),'actual_Iq_A':extrema(iqq),'actual_dq_A':extrema(dq),
                'measured_Id_A':extrema(md),'measured_Iq_A':extrema(mq),'measured_dq_A':extrema(m_dq),
                'controller_Iq_requested_A':extrema(b['iq_requested']),
                'controller_Iq_applied_A':extrema(b['iq_applied']),
                'capacity_true_A':extrema(a['capacity_true']),
                'capacity_reported_A':extrema(a['capacity_reported']),
                'external_load_Nm':extrema(a['load']),
                'actual_branch_torque_Nm':extrema(b['tau']),
                'actual_em_torque_Nm':extrema(b['Te']),
            }
            row=dict(case=case,group='primary80' if prefix=='V' else 'stress16',
                     ranges=ranges,actual_parameters=h['actual'],nominal_parameters=h['nominal'],
                     max_dq_locator=dict(time_s=at[0]*dt,branch=int(at[1]+1),Id_A=float(idq[at]),Iq_A=float(iqq[at])),
                     input=str(source),input_sha256=h['source_sha256'],output=str(reference),read_only=True)
            rows.append(row)
            if len(rows)%16==0:event('g4_ranges','READ_FROZEN_ONLY',completed=len(rows),planned=96,last=case)
            del a,b,x,y,idq,iqq,omega,md,mq,dq,m_dq
    groups={}
    for group in ['primary80','stress16','all96']:
        part=[r for r in rows if group=='all96' or r['group']==group]
        metrics={}
        for key in part[0]['ranges']:
            metrics[key]={}
            for stat in ['min','max','max_abs']:
                chosen=(min if stat=='min' else max)(part,key=lambda r:r['ranges'][key][stat])
                metrics[key][stat]=chosen['ranges'][key][stat]
                metrics[key][stat+'_case']=chosen['case']
        params={}
        for key in part[0]['actual_parameters']:
            vals=[np.asarray(r['actual_parameters'][key]).reshape(-1) for r in part]
            params[key]=extrema(np.concatenate(vals))
        groups[group]=dict(count=len(part),ranges=metrics,actual_parameter_ranges=params)
    report=dict(utc=utc(),status='COMPLETE_READ_ONLY_EXISTING_G1_96_RANGE_AUDIT',
                groups=groups,rows=rows,new_statistical_units=0,formal_G4_tasks_started=0,
                interpretation='Observed ranges guide a proposed new FEA domain; they do not certify extrapolation or authorize new limits.',
                no_C_writes=True,existing_physics_or_gates_changed=False)
    guard();write(out,report)
    event('g4_ranges','COMPLETE',report=str(out),groups=groups)

if __name__=='__main__':main()

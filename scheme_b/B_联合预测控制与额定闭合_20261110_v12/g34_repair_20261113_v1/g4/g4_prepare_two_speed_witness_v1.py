"""Preregister a second-speed Maxwell experiment with the same angular sampling resolution."""
import argparse
import importlib
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import guard,read,utc
from g4_native_queue_runner_v4 import WORK,check_sources,source,write_new


def freeze(accepted_path,output):
    guard()
    accepted=read(accepted_path);view=read(accepted['execution_view']['path'])
    assert accepted['same_threshold_pass'] and accepted['complete_numeric_cases']==8
    assert accepted['finite_thermal_witness_only'] and not accepted['continuous_domain_bound']
    check_sources([accepted['execution_view']]+view['source_manifest'])
    built=[]

    def derive(before,after,patches):
        p=HERE/before;q=HERE/after
        assert source(p) in view['source_manifest']
        text=p.read_text(encoding='utf-8-sig')
        for a,b,n in patches:
            assert text.count(a)==n,(a,n,text.count(a))
            text=text.replace(a,b)
        compile(text,str(q),'exec')
        if q.exists():assert q.read_text(encoding='utf-8-sig')==text
        else:
            with q.open('x',encoding='utf-8',newline='\n') as stream:stream.write(text)
        built.append(source(q))

    derive('g4_rotating_loss_worker_v3.py','g4_rotating_loss_worker_two_speed_v1.py',[
        ('    mask=times>=stop-.04-1e-10','    mask=times>=stop*.5-1e-10',1),
        ('stop-.04','stop*.5',6),('stop-.02','stop*.75',2),
        ('assert abs(rpm)==500 and abs(Iq)<=82','assert abs(rpm) in (200,500) and abs(Iq)<=82 and point["id_A"]==0',1),
        ('dt=job[\'dt_s\'];stop=.08;',"dt=job['dt_s'];stop=.08*500/abs(rpm);assert round(stop/dt) in (800,1600);",1)])
    derive('g4_loss_watchdog_v3.py','g4_loss_watchdog_two_speed_v1.py',[
        ("worker=HERE/'g4_rotating_loss_worker_v3.py'","worker=HERE/'g4_rotating_loss_worker_two_speed_v1.py'",1)])
    derive('g4_native_evidence_v4.py','g4_native_evidence_two_speed_v1.py',[
        ('    assert stop == 0.08 and abs(row["rpm"]) == 500',
         '    assert abs(row["rpm"]) in (200, 500) and stop == .08*500/abs(row["rpm"])\n    assert round(stop/dt) in (800,1600)',1),
        ('    begin = round(0.04 / dt)\n    middle = round(0.06 / dt)\n    end = round(0.08 / dt)',
         '    begin = round((stop*.5) / dt)\n    middle = round((stop*.75) / dt)\n    end = round(stop / dt)',1),
        ('time_window_s=[0.04, 0.08]','time_window_s=[stop*.5,stop]',1)])
    audit=importlib.import_module('g4_native_evidence_two_speed_v1')
    for cases in accepted['cases']:
        inspected=audit.signed_loss_case(Path(cases['worker_result']['path']),Path(cases['watchdog_result']['path']))
        assert inspected==cases, cases['label']
    jobs=[]
    for job in view['jobs']:
        source_params=read(job['params']['path']); step=source_params['dt_s']*2.5
        rpm=200 if source_params['points'][0]['rpm']==500 else -200
        usec=round(step*1e6); tilt=source_params['tilt_deg']
        assert usec in (125,250)
        assert round(abs(rpm)*360*step/60,10)==round(500*360*source_params['dt_s']/60,10)
        label=f"g4_extra_V{tilt}_T120_Q82_{'P' if rpm>0 else 'N'}200_dt{usec}_M1_v1"
        p=output.parent/(output.stem+'_jobs')/(label+'.json')
        write_new(p,dict(source_params,label=label,points=[dict(id_A=0,iq_A=82,rpm=rpm)],dt_s=step,
                         purpose='prospective_second_speed_thermal_and_loss_shape_only',native_cores=1))
        jobs.append(dict(job,label=label,group='extra_signed200_'+('coarse' if usec==250 else 'fine'),
            params=source(p),watchdog=source(HERE/'g4_loss_watchdog_two_speed_v1.py'),
            native_result=str(WORK/'native_loss_v2'/label/'worker_result.json'),
            watchdog_result=str(WORK/'loss_control_v2'/label/'watchdog_result.json'),
            source_paired_500rpm_parameters=job['params']))
    assert len(jobs)==8
    assert output.resolve().parent==(WORK/'evidence_v3').resolve()
    write_new(output,dict(schema='B_G4_PROSPECTIVE_TWO_SPEED_NATIVE_WITNESS_V1',utc=utc(),source=source(__file__),
        accepted_500rpm=source(accepted_path),new_worker_sources=built,expected_new_cases=8,jobs=jobs,
        old_eight_cases_exact_after_generalization=True,time_step_approved_angular_levels_mech_deg=[.3,.15],
        time_step_s_at_200rpm=[.00025,.000125],stop_s=0.2,settled_final_cycle_s=0.1,
        scope='Same terminal current and M1. A later release needs actual native solutions, saved-setup reread, '
              'a 200-rpm step-pair test, negative current and temperature/mesh/independent intermediate speed coverage.',
        native_jobs_started=0,full_map_or_thermal_release=False,G4_pass=False,real_thermal_rating_pass=False))
    print('SECOND_SPEED_NATIVE_WITNESS_FROZEN eight_preserved+eight_prospective',output,flush=True)
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--accepted',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();freeze(a.accepted,a.out)

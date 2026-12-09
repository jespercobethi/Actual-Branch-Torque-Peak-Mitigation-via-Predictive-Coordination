"""Create a hash-bound motion-repair build and a bounded serial reverse-only recovery queue."""
import argparse
import csv
import importlib
from pathlib import Path
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from g34_common import guard, read, utc
from g4_native_queue_runner_v3 import WORK, check_sources, loss_time_anchor_gate, source, write_new
from g4_native_evidence_v3 import digest
from g4_signed_motion_wrap_v1 import validate_native_motion

SUFFIX = '_wrapfix_20261118j'


def build(parent):
    files = []

    def derive(old_name, new_name, changes):
        old=HERE/old_name;new=HERE/new_name
        assert source(old) in parent['source_manifest']
        script=old.read_text(encoding='utf-8-sig')
        for pattern,replacement in changes:
            assert script.count(pattern)==1,(old_name,pattern)
            script=script.replace(pattern,replacement)
        compile(script,str(new),'exec')
        if new.exists():
            assert new.read_text(encoding='utf-8-sig')==script
        else:
            with new.open('x',encoding='utf-8',newline='\n') as fp:fp.write(script)
        files.append(source(new))

    derive('g4_rotating_loss_worker_v2.py','g4_rotating_loss_worker_v3.py',[
      ('from g4_sector_motion_builder import make_motion','from g4_sector_motion_builder import make_motion\nfrom g4_signed_motion_wrap_v1 import validate_native_motion'),
      ("    assert np.max(abs(values['Moving1.Position']-omega*times))<1e-7\n    theta=3*values['Moving1.Position']+math.atan2(axis[1],axis[0])",
       "    position,motion_validation=validate_native_motion(values['Moving1.Position'],times,rpm)\n    theta=3*position+math.atan2(axis[1],axis[0])"),
      ('native_axes_complete=True,axes=axes,quantities=summary,',
       'native_axes_complete=True,axes=axes,quantities=summary,native_motion_validation=motion_validation,')])
    derive('g4_loss_watchdog_v2.py','g4_loss_watchdog_v3.py',[("worker=HERE/'g4_rotating_loss_worker_v2.py'", "worker=HERE/'g4_rotating_loss_worker_v3.py'")])
    derive('g4_native_evidence_v3.py','g4_native_evidence_v4.py',[
      ('def signed_loss_case(native_result, watchdog_result):',
       'from g4_signed_motion_wrap_v1 import validate_native_motion\n\n\ndef signed_loss_case(native_result, watchdog_result):'),
      ('    position = columns["Moving1.Position"]\n    position_error = float(np.max(np.abs(position - omega * times)))',
       '    position, motion_validation = validate_native_motion(columns["Moving1.Position"], times, row["rpm"])\n'
       '    position_error = motion_validation["position_error_rad"]\n'
       '    if row["rpm"] < 0:\n        assert row["native_motion_validation"] == motion_validation'),
      ('position_error_rad=position_error, dq_command_error_max_A=current_error.tolist(),',
       'position_error_rad=position_error, native_motion_validation=motion_validation, dq_command_error_max_A=current_error.tolist(),')])
    derive('g4_native_queue_runner_v3.py','g4_native_queue_runner_v4.py',[
      ('from g4_native_evidence_v3 import signed_loss_case, source, write_new',
       'from g4_native_evidence_v4 import signed_loss_case, source, write_new')])
    derive('g4_reverse_thermal_witness_v1.py','g4_reverse_thermal_witness_v2.py',[
      ('from g4_native_queue_runner_v3 import (CONTROL', 'from g4_native_queue_runner_v4 import (CONTROL')])
    return files


def prepare(oldview, diagnosis, out):
    parent, diagnostic=map(read,(oldview,diagnosis))
    assert parent['finite_thermal_witness_only'] and not parent['static_gate_replaced']
    check_sources(parent['source_manifest']+parent['independently_reused_sources'])
    check_sources([diagnostic[k] for k in ('receipt','failed_worker','original_project','exact_raw_export','axes')])
    assert diagnostic['modulo_periodicity_diagnostics']['1']['modulo_match_error_rad']<1e-7
    assert diagnostic['raw_position_expected_signed_max_error_rad']>6
    waveform=diagnostic['exact_raw_export']['path']
    with Path(waveform).open(encoding='utf-8',newline='') as fp:
        data=list(csv.DictReader(fp))
    vals=lambda key:np.array([float(row[key]) for row in data])
    time, angle=map(vals,('time_s','Moving1.Position')); original_angle=angle.copy()
    angle_ref=next(row for row in read(diagnostic['axes']['path']) if row['quantity']=='Moving1.Position')
    assert digest(angle)==angle_ref['native_values_sha256']
    _, stats = validate_native_motion(angle,time,-500)
    assert stats['full_turn_jumps']==1 and (angle==original_angle).all()
    negatives=dict(opposite_speed=angle,wrong_scale_or_synthetic_jump=angle.copy())
    negatives['wrong_scale_or_synthetic_jump'][len(angle)//2]+=.01
    for name,series in negatives.items():
        try:
            validate_native_motion(series,time,500 if name=='opposite_speed' else -500)
        except ValueError:
            pass
        else:
            raise ValueError('Signed motion regression failed to reject '+name)
    generated=build(parent)
    queue=importlib.import_module('g4_native_queue_runner_v4')
    assert queue.loss_time_anchor_gate(parent)==loss_time_anchor_gate(parent) and queue.loss_time_anchor_gate(parent)['passed']
    jobs=[]
    job_folder=out.parent/(out.stem+'_jobs')
    for job in parent['jobs']:
        if job['group']=='loss_temporal_anchor':
            jobs.append(job);continue
        params=read(job['params']['path']); label=job['label']+SUFFIX
        path=job_folder/(label+'.json');write_new(path,dict(params,label=label))
        assert job['group'] in ('loss_corner_coarse','loss_corner_fine')
        jobs.append(dict(job,label=label,params=source(path),watchdog=source(HERE/'g4_loss_watchdog_v3.py'),
            native_result=str(WORK/'native_loss_v2'/label/'worker_result.json'),
            watchdog_result=str(WORK/'loss_control_v2'/label/'watchdog_result.json'),
            preserved_original_job=job['params']))
    report=dict(parent,utc=utc(),jobs=jobs,source_manifest=parent['source_manifest']+generated+[
        source(p) for p in (HERE/'g4_signed_motion_wrap_v1.py',Path(__file__),oldview,diagnosis)],
        worker_build_recipe=source(__file__),wrapped_saved_native_motion_regression=stats,
        all_original_signed_geometry_current_mesh_timestep_physics_unmodified=True,
        inputs_and_axes_preserved=True,old_exit_failure_preserved=True,static_gate_replaced=False, G4_pass=False)
    write_new(out,report)
    print('SIGNED_MOTION_WRAP_BUILD_READY',out,flush=True)


if __name__=='__main__':
    p=argparse.ArgumentParser()
    for item in ('previous','diagnosis','view'):
        p.add_argument('--'+item,type=Path,required=True)
    a=p.parse_args();guard()
    assert a.view.resolve().parent==(WORK/'evidence_v3').resolve()
    prepare(a.previous,a.diagnosis,a.view)
    guard()

"""Read only the two verified reverse coarse endpoints and the four sealed positive endpoints."""
import argparse
from pathlib import Path
import sys

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import guard,read,utc
from g4_native_queue_runner_v4 import WORK, audit_completed_job,check_sources,previous_attempt,source,write_new


def main(view_path,output):
    guard()
    view=read(view_path); assert view['finite_thermal_witness_only'] and not view['static_gate_replaced']
    check_sources(view['source_manifest']+view['independently_reused_sources'])
    rows=[]
    for job in view['jobs']:
        if job['group'] not in {'loss_temporal_anchor','loss_corner_coarse'}:
            continue
        assert previous_attempt(job)[0]=='COMPLETED', job['label']
        audit=audit_completed_job(job); assert audit['passed']
        rows.append(audit['loss'])
    design={(row['tilt_deg'],row['rpm'],row['time_step_s']) for row in rows}
    assert len(rows)==6 and design=={(m,r,dt) for m in (20,21) for r,dt in ((500,.0001),(500,.00005),(-500,.0001))}
    for row in rows:
        if row['rpm']<0:
            assert row['native_motion_validation']['signed_rpm_from_raw_angle']<0 and row['H_snapshot_bound']['coverage_pass']
            print(row['label'],{k:row['samples'][k]['mean'] for k in ('stator_core_W','rotor_core_W','PM_eddy_W')},flush=True)
    assert output.resolve().parent==(WORK/'evidence_v3').resolve()
    write_new(output,dict(schema='B_G4_NATIVE_SIGNED_LOSS_READONLY_AUDIT_V3',utc=utc(),execution_view=source(view_path),
        auditor=source(__file__),cases=rows,comparison_scope='Both directions at exactly T120/Id0/Iq82 and abs rpm500. '
                    'Reverse coarse evidence only; no reverse timestep pass and no signed interpolation claim.',
        reverse_time_gate_pass=False,G4_pass=False,real_thermal_rating_pass=False))
    guard()


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--view',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();main(a.view,a.out)

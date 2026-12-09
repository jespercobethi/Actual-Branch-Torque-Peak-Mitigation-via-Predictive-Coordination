"""Pre-candidate-outcome clarification: the reference is excluded from selection."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import R34,E34,read,write,sha,guard,utc,event
HERE=Path(__file__).resolve().parent
guard()
partial=read(R34/'g4_candidate_periodic_v1_partial.json')
assert all(p['tilt_deg']==20 for p in partial['points']),'Do not claim pre-candidate-outcome clarification after a candidate was observed'
prior=HERE/'g4_independent_candidate_protocol_v2.json';plan=read(prior)
plan.update(schema='B_G4_INDEPENDENT_MOTOR_CANDIDATE_PROTOCOL_V3',utc=utc(),
            previous_protocol_sha256=sha(prior),pre_candidate_outcome=True,
            reference_only_deg=20,M_new_candidate_pool_deg=[18,19,21],
            clarification='Reference20degrees is excluded from M_new pool. Its torque is used only for comparison. Negative or inconclusive motor gain is retained.')
worker=HERE/'g4_candidate_periodic_v1.py';text=worker.read_text(encoding='utf-8')
assert "m['tilt_deg']!=20 and m['eligible_at_coarse_screen']" in text
plan['selection']['reference_excluded_from_candidate_pool']=True
plan['selection']['candidate_pool_deg']=[18,19,21]
plan['selection']['tie_rule']='Among18/19/21 only: smallest abs(tilt-20), then smallest angle'
plan['unchanged_running_worker']=dict(path=str(worker),sha256=sha(worker),already_excludes_reference=True)
plan['observed_before_clarification']=dict(reference_point_count=len(partial['points']),new_candidate_point_count=0)
target=HERE/'g4_independent_candidate_protocol_v3.json';assert not target.exists();write(target,plan)
write(E34/'g4_candidate_pool_v3_freeze_receipt.json',dict(protocol=str(target),sha256=sha(target),
      new_candidate_outcomes_before_freeze=0,worker_unchanged=True))
guard();event('g4_candidate','REFERENCE_EXCLUSION_EXPLICITLY_FROZEN',protocol=str(target),candidate_outcomes_before_freeze=0)

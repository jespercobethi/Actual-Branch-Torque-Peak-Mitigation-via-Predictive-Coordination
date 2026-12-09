from common import *
base=(ROOT/'native/qp5.h').read_text(encoding='utf-8')
old='if(step<alpha-1e-12||(fabs(step-alpha)<=1e-12&&(blocker<0||i<blocker))){alpha=step;blocker=i;}'
assert base.count(old)==1
target=ROOT/'native/qp5_feasible.h';assert not target.exists();target.write_text(base.replace(old,'if(step<alpha){alpha=step;blocker=i;}'),encoding='utf-8')
(ROOT/'tests/qp5_feasible_export.c').write_text((ROOT/'tests/qp5_export.c').read_text(encoding='utf-8').replace('../native/qp5.h','../native/qp5_feasible.h'),encoding='utf-8')
test=(ROOT/'tools/test_qp5.py').read_text(encoding='utf-8').replace('qp5_test.dll','qp5_feasible_test.dll').replace('tests/qp5_export.c','tests/qp5_feasible_export.c').replace('config/qp5_test_protocol.json','config/qp5_feasible_test_protocol.json').replace('qp5_failed_case.json','qp5_feasible_failed_case.json').replace('qp5_independent_validation.json','qp5_feasible_independent_validation.json').replace("ROOT/'native/qp5.h'","ROOT/'native/qp5_feasible.h'")
(ROOT/'tools/test_qp5_feasible.py').write_text(test,encoding='utf-8')
fixture=(ROOT/'tools/diagnose_failed_qp.py').read_text(encoding='utf-8').replace('qp5_test.dll','qp5_feasible_test.dll')
fixture=fixture.replace("write(ROOT/'reports/failed_qp_numeric_diagnosis.json',report);print(json.dumps(report,indent=2),flush=True)","write(ROOT/'reports/failed_fixture_feasible_verification.json',report);print(json.dumps(report,indent=2),flush=True);assert code==1 and pr.value<=2e-10 and st.value<=1e-7 and abs(report['objective_gap'])<=2e-6")
(ROOT/'tools/test_failed_fixture_feasible.py').write_text(fixture,encoding='utf-8')
write(ROOT/'reports/exact_step_fix_reason.json',dict(status='EXACT_MINIMUM_STEP_NOT_RELAXED_TOLERANCE',utc=utc(),old_issue='An absolute1e-12step tie tolerance can ignore a tighter inequality when the Newton direction is very large; physical feasibility error scales with direction magnitude',fix='Always take the numerically smallest feasible step; ascending constraint scan breaks exact ties deterministically',previous_equality_projection_attempt_failed_and_retained=True,primal_tolerance=2e-10,KKT_tolerance=1e-7,policy_parameters_unchanged=True))
print('EXACT_FEASIBLE_STEP_QP_PREPARED')

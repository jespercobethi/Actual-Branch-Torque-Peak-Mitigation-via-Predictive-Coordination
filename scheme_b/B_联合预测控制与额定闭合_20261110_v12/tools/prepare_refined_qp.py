from common import *
source=(ROOT/'native/qp5.h').read_text(encoding='utf-8')
anchor='  if(!q5_basis(A,active,m,Q,R))return -2;';assert source.count(anchor)==1
projection='''
  /* Correct accumulated floating-point drift on active equalities before
     calculating the next tangent step. No feasibility tolerance is relaxed. */
  for(int refine=0;refine<2&&m;refine++){
   double correction[5]={0};
   for(int j=0;j<m;j++){
    double residual=b[active[j]]-q5_dot(A+5*active[j],x,5);
    for(int k=0;k<j;k++)residual-=R[5*j+k]*correction[k];
    correction[j]=residual/R[5*j+j];
   }
   for(int i=0;i<5;i++)for(int j=0;j<m;j++)x[i]+=Q[5*j+i]*correction[j];
  }
  for(int i=0;i<nc;i++)if(q5_dot(A+5*i,x,5)>b[i]+2e-10)return -9;
'''
target=ROOT/'native/qp5_refined.h';assert not target.exists();target.write_text(source.replace(anchor,anchor+projection),encoding='utf-8')
(ROOT/'tests/qp5_refined_export.c').write_text((ROOT/'tests/qp5_export.c').read_text(encoding='utf-8').replace('../native/qp5.h','../native/qp5_refined.h'),encoding='utf-8')
test=(ROOT/'tools/test_qp5.py').read_text(encoding='utf-8').replace('qp5_test.dll','qp5_refined_test.dll').replace('tests/qp5_export.c','tests/qp5_refined_export.c').replace('config/qp5_test_protocol.json','config/qp5_refined_test_protocol.json').replace('qp5_failed_case.json','qp5_refined_failed_case.json').replace('qp5_independent_validation.json','qp5_refined_independent_validation.json').replace("ROOT/'native/qp5.h'","ROOT/'native/qp5_refined.h'")
(ROOT/'tools/test_qp5_refined.py').write_text(test,encoding='utf-8')
fix=(ROOT/'tools/diagnose_failed_qp.py').read_text(encoding='utf-8').replace('qp5_test.dll','qp5_refined_test.dll').replace("write(ROOT/'reports/failed_qp_numeric_diagnosis.json',report);","assert code==1 and pr.value<=2e-10 and st.value<=1e-7 and abs(report['objective_gap'])<=2e-6;write(ROOT/'reports/failed_fixture_refined_verification.json',report);")
(ROOT/'tools/test_failed_fixture_refined.py').write_text(fix,encoding='utf-8')
write(ROOT/'reports/qp_refinement_reason.json',dict(status='IMPLEMENTATION_FIX_NO_POLICY_RETUNING_OR_TOLERANCE_RELAXATION',utc=utc(),original_failure_code=-5,original_primal=3.737319492769231e-8,required_primal=2e-10,original_stationarity=1.1102230246251565e-16,fix='QR active-equality iterative refinement before each tangent step',failed_controller_sources_outputs_and_problem_preserved=True))
print('REFINED_QP_PREPARED')

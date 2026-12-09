from common import *
certificate=read(ROOT/'reports/80A_200rpm_200V_设计级条件仿真验收证书_v3.json');checks=[]
for row in certificate['source_hashes']:
 p=Path(row['path']);checks.append(dict(path=str(p),exists=p.exists(),sha256_matches=p.exists() and sha(p)==row['sha256']))
projects=[]
for receipt in ['em/local_angle_validation_receipt.json','em/incremental_mesh_receipt_v2.json']:
 for row in read(ROOT/receipt)['points']:
  p=Path(row['project']);results=p.with_suffix('.aedtresults');projects.append(dict(path=str(p),exists=p.exists(),sha256_matches=p.exists() and sha(p)==row['project_sha256'],native_field_results_present=results.is_dir() and any(q.is_file() for q in results.rglob('*'))))
passed=all(q['sha256_matches'] for q in checks) and all(q['sha256_matches'] and q['native_field_results_present'] for q in projects)
write(ROOT/'reports/cleanup_design_evidence_integrity.json',dict(utc=utc(),status='PASS_DESIGN_CERTIFICATE_SOURCES_AND_NATIVE_PROJECTS_UNCHANGED' if passed else 'FAIL_DESIGN_EVIDENCE_CHECK',all_pass=passed,source_hash_checks=checks,native_projects=projects,physical_real_rating_claim=False,operation='READ_ONLY_NO_NEW_FEA_SOLVE'));assert passed,'Nativeevidencemissingorchanged';print('DESIGN_EVIDENCE_AFTER_CLEANUP_PASS',flush=True)

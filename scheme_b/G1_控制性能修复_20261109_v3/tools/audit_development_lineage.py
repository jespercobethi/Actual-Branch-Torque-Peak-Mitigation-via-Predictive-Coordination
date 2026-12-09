"""Report actual development effort and retained failures without hiding old caps."""
from pathlib import Path
import csv,json,datetime
ROOT=Path(__file__).resolve().parents[1]
OLD=ROOT.parent/'G1_控制性能修复_20261108_v2'
rows=[]
for version,folders in [(OLD,['pilot_round1b','pilot_round2','modal_pilot','shaper_fix_pilot','blade_support_pilot','blade_support_full','reserve_development','calibration','numerical_refinement']),
                        (ROOT,['terminal_counterexample','terminal_full','handoff_probe','handoff_full'])]:
    for name in folders:
        directory=version/'results'/name;files=sorted(directory.glob('*.mat'))
        summary=directory/'summary.csv';records=list(csv.DictReader(summary.open(encoding='utf-8-sig'))) if summary.exists() else []
        assert len(files)==len(records),(name,len(files),len(records))
        rows.append(dict(root=version.name,stage=name,executed_six_second_trajectories=len(files),
            independent_task_count=len({r['case_id'] for r in records}),
            policy_counts={v:sum(r['variant']==v for r in records) for v in sorted({r['variant'] for r in records})},
            role='old_calibration_now_observed_development' if version==OLD and name=='calibration' else 'old_numerical_refinement' if name=='numerical_refinement' else 'development',
            retained=True))
refs=json.loads((ROOT/'config/development_references.json').read_text(encoding='utf-8'))
report=dict(status='ACTUAL_DEVELOPMENT_LINEAGE_DISCLOSED_BEFORE_NEW_V80',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),
    stages=rows,actual_development_trajectories=sum(r['executed_six_second_trajectories'] for r in rows if r['role']=='development'),
    old_calibration_and_refinement_trajectories=sum(r['executed_six_second_trajectories'] for r in rows if r['role']!='development'),
    new_version_baseline_byte_copies=len(refs),copies_not_counted_as_new_experiments=True,
    observed_unique_tasks_in_v3=56,fresh_calibration_tasks_in_v3=24,unseen_validation_tasks_in_v3=80,
    budget_note='Historical two-round/192-trajectory development limits were extended across structural revisions; do not claim strict adherence to the original development cap. The actual stage counts and failed candidates are retained. Fresh K24 and V80 roles, information contract, resources and numeric performance gates remain unchanged.',
    protocol_metadata_note='Some fields in the frozen protocol are retained v2 design-history metadata (comparison_variants, development caps and date_jst). Effective v3 policies and roles are the selected_variant, stage manifests, split registry and timestamped process/freeze receipts. No outdated field is used to claim a fresh result.')
(ROOT/'evidence/development_lineage.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps({k:v for k,v in report.items() if k!='stages'},ensure_ascii=True,indent=2))

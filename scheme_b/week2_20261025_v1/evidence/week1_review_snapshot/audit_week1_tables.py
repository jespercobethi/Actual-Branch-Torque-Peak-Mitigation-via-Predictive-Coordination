from pathlib import Path
import csv,json,hashlib,statistics,math,sys
sys.stdout.reconfigure(encoding="utf-8")
SRC=Path("D:/三电机设计与实际支路峰值约束")
OUT=Path("E:/ChatGPT/第二论文/b_week1_review_20261024");OUT.mkdir(exist_ok=True)
def loadcsv(p):
    with p.open(encoding="utf-8-sig",newline="") as f:return list(csv.DictReader(f))
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
events=loadcsv(SRC/"data/week1_tau_peak_events.csv")
cases=loadcsv(SRC/"data/week1_peak_case_summary.csv")
pairs=loadcsv(SRC/"data/week1_peak_pair_comparison.csv")
frozen=loadcsv(Path("D:/Three motors journal/results/s6_formal_20261008_153032_765/paired_metrics.csv"))
branches=loadcsv(Path("E:/ChatGPT/第二论文/motor_design_stage1/results_v1/branch_requirements.csv"))
receipt=json.loads((SRC/"evidence/source_receipts.json").read_text(encoding="utf-8-sig"))
receipt_checks=[]
for section in ["inputs","outputs"]:
    for r in receipt[section]:
        p=Path(r["path"]);exists=p.exists();current=sha(p) if exists else None
        receipt_checks.append({"kind":section,"path":str(p),"exists":exists,"expected":r["sha256"],"actual":current,"equal":current==r["sha256"]})
fl={(r["case_id"],r["method_id"]):r for r in frozen}
bl={(r["case_id"],r["method_id"],int(r["branch"])):r for r in branches}
assert len(events)==1200 and len(cases)==400 and len(pairs)==200
assert len({(r["case_id"],r["method_id"],int(r["branch"])) for r in events})==1200
case_errors=[abs(float(r["case_tau_abs_peak_Nm"])-float(fl[(r["case_id"],r["method_id"])]["tau_peak_Nm"])) for r in cases]
te_errors=[abs(float(r["Te_abs_peak_Nm"])-float(bl[(r["case_id"],r["method_id"],int(r["branch"]))]["Te_abs_peak_Nm"])) for r in events]
assert max(case_errors)<1e-6 and max(te_errors)<1e-6
pct=[float(r["pct_diff"]) for r in pairs]
maxpair=max(pairs,key=lambda r:float(r["pct_diff"]));minpair=min(pairs,key=lambda r:float(r["pct_diff"]))
static=[float(r["static_case_tau_peak_Nm"]) for r in pairs];dyn=[float(r["dynamic_case_tau_peak_Nm"]) for r in pairs]
summary={"status":"CSV_READBACK_PASS","rows":{"events":1200,"cases":400,"pairs":200},
 "source_checks":{"max_tau_peak_vs_original_csv_error_Nm":max(case_errors),"max_Te_peak_vs_stage1_error_Nm":max(te_errors)},
 "percent_differences":{"mean_of_pair_percentages":statistics.mean(pct),"percentage_of_means":100*(statistics.mean(dyn)/statistics.mean(static)-1),
   "minimum":float(minpair["pct_diff"]),"minimum_case_index":int(minpair["sample_index"]),"maximum":float(maxpair["pct_diff"]),"maximum_case_index":int(maxpair["sample_index"]),
   "dynamic_greater":sum(float(r["dynamic_greater"]) for r in pairs)},
 "recorded_peak_ratio":{"mean":statistics.mean(float(r["tau_peak_over_Uact_peak"]) for r in events),"max":max(float(r["tau_peak_over_Uact_peak"]) for r in events)},
 "zero_crossing_flag":{"positive_count":sum(float(r["tau_zero_crossed_before_peak"]) for r in events),"definition":"Any sign change before peak; zeros replaced by +1; no amplitude or recent-time gate."},
 "slopes":{"max_20ms_secant_Nms":max(abs(float(r["tau_prepeak_slope_20ms_Nms"])) for r in events),
           "max_grid_derivative_Nms":max(float(r["tau_rise_rate_abs_peak_Nms"]) for r in events)},
 "receipts":receipt_checks,"interpretation_scope":"No new simulation. CSV reconciliation and source-code definition audit only. Causal and predictive claims not established by these checks."}
(OUT/"week1_readback_audit.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2),encoding="utf-8")
baseline=[{"path":str(p),"sha256":sha(p),"bytes":p.stat().st_size} for p in sorted(SRC.rglob("*")) if p.is_file()]
(OUT/"user_folder_before_manifest.json").write_text(json.dumps(baseline,ensure_ascii=False,indent=2),encoding="utf-8")
print(json.dumps({k:v for k,v in summary.items() if k!="receipts"},ensure_ascii=False,indent=2))
print(json.dumps({"receipt_mismatches":[r for r in receipt_checks if not r["equal"]]},ensure_ascii=False,indent=2))


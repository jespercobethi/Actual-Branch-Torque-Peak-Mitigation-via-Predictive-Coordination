from pathlib import Path
import sys,csv,json,numpy as np
ROOT=Path(__file__).resolve().parents[1];stage=sys.argv[1]
rows=list(csv.DictReader((ROOT/'results'/stage/'summary.csv').open(encoding='utf-8-sig')))
base={x['case_id']:x for x in rows if x['variant']=='window_cost'};pairs=[]
for r in rows:
    if r['variant']=='window_cost' or r['case_id'] not in base:continue
    b=base[r['case_id']];f=lambda row,key:float(row[key])
    yes=lambda row,key:bool(int(float(row[key])))
    item=dict(case=r['case_id'],variant=r['variant'],heavy=int(f(r,'scenario_class'))==3,peak_reduction_pct=100*(1-f(r,'tau_peak_Nm')/f(b,'tau_peak_Nm')),rmse_harm_pct=100*(f(r,'angle_rmse_deg')/f(b,'angle_rmse_deg')-1),current_harm_pct=100*(f(r,'current_peak_A')/f(b,'current_peak_A')-1),share_harm_pct=100*(f(r,'capacity_share_rms_Nm')/f(b,'capacity_share_rms_Nm')-1),reverse_extra_s=f(r,'reverse_duration_s')-f(b,'reverse_duration_s'),reverse_speed_worsening_deg_s=f(b,'minimum_blade_speed_deg_s')-f(r,'minimum_blade_speed_deg_s'),new_failure=not yes(b,'failure') and yes(r,'failure'),new_completion_loss=yes(b,'completion_observed') and not yes(r,'completion_observed'),new_tail_loss=yes(b,'tail_settled_observed') and not yes(r,'tail_settled_observed'),actual_activations=int(f(r,'fast_activation_updates')),excess_integral_change_Nms=f(r,'common_excess_integral_Nms')-f(b,'common_excess_integral_Nms'))
    pairs.append(item)
summary=[]
for variant in sorted({p['variant'] for p in pairs}):
    p=[x for x in pairs if x['variant']==variant];heavy=[x['peak_reduction_pct'] for x in p if x['heavy']]
    summary.append(dict(variant=variant,paired_tasks=len(p),heavy_tasks=len(heavy),heavy_mean_peak_reduction_pct=float(np.mean(heavy)) if heavy else None,worst_peak_harm_pct=max(-x['peak_reduction_pct'] for x in p),worst_rmse_harm_pct=max(x['rmse_harm_pct'] for x in p),worst_current_harm_pct=max(x['current_harm_pct'] for x in p),worst_share_harm_pct=max(x['share_harm_pct'] for x in p),worst_reverse_extra_s=max(x['reverse_extra_s'] for x in p),worst_reverse_speed_worsening_deg_s=max(x['reverse_speed_worsening_deg_s'] for x in p),new_failure=sum(x['new_failure'] for x in p),new_completion_loss=sum(x['new_completion_loss'] for x in p),new_tail_loss=sum(x['new_tail_loss'] for x in p),actual_activations=sum(x['actual_activations'] for x in p)))
out=dict(stage=stage,committed_summary_rows=len(rows),pairs=pairs,summary=summary,final_independent_validation=False)
(ROOT/'reports'/f'{stage}_paired.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(summary,ensure_ascii=True,indent=2))

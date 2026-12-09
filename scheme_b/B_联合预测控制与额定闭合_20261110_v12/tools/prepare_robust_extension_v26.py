from common import *
text=(ROOT/'tools/run_recovery_extension.py').read_text(encoding='utf-8').replace('recovery','robust')
anchor=';assert builds';assert anchor in text;text=text.replace(anchor,";regression={q['variant'] for q in read(ROOT/'reports/robust_failed_case_decisions.json')['decisions'] if q['observed_non_degradation_pass']};builds=[q for q in builds if q['name'] in regression];assert builds")
text=text.replace("folder=WORK/'robust_extension'","folder=Path(read(ROOT/'evidence/robust_build.json')['work'])/'robust_extension'")
old="joint=[d for d in decisions if d['joint_pass']];selected=max(joint,key=lambda d:d['groups']['stress']['heavy_mean_peak_reduction_percent']) if joint else None";assert old in text
new="""def slack(d):
 values=[]
 for cohort in d['groups'].values():
  w=cohort['worst'];values.extend([(cohort['heavy_mean_peak_reduction_percent']-5)/5,(1-w['current_harm_pct']),(5-w['RMSE_harm_pct'])/5,(5-w['share_harm_pct'])/5,(.05-w['reverse_speed_worsening_deg_s'])/.05,(.01-w['reverse_extra_s'])/.01])
 return min(values)
for d in decisions:d['minimum_normalized_slack']=slack(d)
joint=[d for d in decisions if d['joint_pass']];selected=max(joint,key=lambda d:(d['minimum_normalized_slack'],d['groups']['stress']['heavy_mean_peak_reduction_percent'])) if joint else None"""
text=text.replace(old,new);(ROOT/'tools/run_robust_extension.py').write_text(text,encoding='utf-8')

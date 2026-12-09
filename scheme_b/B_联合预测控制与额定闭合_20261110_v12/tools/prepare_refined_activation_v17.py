from common import *
text=(ROOT/'tools/build_early_credit_v16.py').read_text(encoding='utf-8').replace('early_credit','early_refined').replace('v16_protocol','v17_protocol').replace('V16_','V17_').replace('B16OUT01','B17OUT01')
start=text.index("write(ROOT/'config/");end=text.index("\ntext=(V10",start)
text=text[:start]+"write(ROOT/'config/early_refined_v17_protocol.json',dict(utc=utc(),before_outcomes=True,reason='Observed96 startutil0.70 improvedstress to4.887percent, all other gates passed; startutil0.55 harmedtracking in6taskpilot. Refine between these observed endpoints, no holdout consulted.',activation_util_start=[.6,.65,.675],lead_fractions=[.5,1.],charge_rate=0,maximum_changed_pilot=36,maximum_extension=576,all_original_information_physics_ledger_and_thresholds_unchanged=True,independent_seeds_locked=True))"+text[end:]
start=text.index('variants=');end=text.index('\ncompiler=',start)
text=text[:start]+"variants=[('early_refined_off',.85,0,1.,False)]+[(f'early_refined_u{round(u*1000)}_f{round(e*10)}',u,0,e,True) for u in [.6,.65,.675] for e in [.5,1.]]"+text[end:]
text=text.replace('planned=73','planned=37').replace('ALL12_EARLY_CREDIT','ALL6_EARLY_REFINED')
# Generated drivers use the already frozen extended-lead template.
text=text.replace(".replace('planned=61','planned=37')",".replace('planned=61','planned=37')")
(ROOT/'tools/build_early_refined_v17.py').write_text(text,encoding='utf-8')
print('REFINED_ACTIVATION_PREPARED',flush=True)

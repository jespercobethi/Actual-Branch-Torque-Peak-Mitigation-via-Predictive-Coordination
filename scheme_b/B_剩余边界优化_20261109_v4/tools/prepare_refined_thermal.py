from pathlib import Path
root=Path(__file__).resolve().parents[1]
source=(root/'thermal/optimize_conditional_thermal.py').read_text(encoding='utf-8')
source=source.replace("choices=['historical','field_coarse','field']","choices=['field_v7']")
source=source.replace("args.source=='field'","args.source=='field_v7'")
source=source.replace("'em/verified_loaded_receipt_v6.json'","'em/verified_refinement_receipt_v7.json'")
source=source.replace("'B6_Q80_MeshFine'","'B7_Q80_dt0125_MeshFine'")
target=root/'thermal/optimize_refined_thermal.py';assert not target.exists();target.write_text(source,encoding='utf-8')
print(target)

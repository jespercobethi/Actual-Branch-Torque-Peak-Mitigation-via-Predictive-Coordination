from pathlib import Path
import ast
root=Path(__file__).resolve().parents[1]
source=(root/'thermal/optimize_conditional_thermal.py').read_text(encoding='utf-8').replace("choices=['historical','field_coarse','field']","choices=['field_joint_refined']").replace("args.source=='field'","args.source=='field_joint_refined'").replace("'em/verified_loaded_receipt_v6.json'","'em/verified_joint_refinement_receipt.json'").replace("'B6_Q80_MeshFine'","'B8_Q80_dt0125_MeshFine'")
ast.parse(source);target=root/'thermal/optimize_joint_refined_thermal.py';assert not target.exists();target.write_text(source,encoding='utf-8');print(target)

"""Build an explicit v2 driver from the retained v1 source without changing it."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import E34,sha,write,guard

here=Path(__file__).resolve().parent
source=here/'g4_fourway_driver.py';target=here/'g4_fourway_driver_v2.py'
guard();assert not target.exists()
text=source.read_text(encoding='utf-8')
replacements=[
('    field_model_sha256: str\n','    field_model_sha256: str\n    motor_design_id: str\n    nominal_model_sha256: str\n    actual_realization_sha256: str\n    actual_parameter_contract_sha256: str\n'),
('    tuning_budget_sha256: str\n','    tuning_budget_sha256: str\n    motor_design_id: str\n'),
("    if controller.nominal_model_sha256!=plant.field_model_sha256:raise ValueError('Nominal/actual model provenance mismatch')",
 "    if controller.nominal_model_sha256!=plant.nominal_model_sha256:raise ValueError('NOMINAL_MODEL_BINDING_MISMATCH')\n    if controller.motor_design_id!=plant.motor_design_id:raise ValueError('DESIGN_BINDING_MISMATCH')\n    if not plant.actual_realization_sha256 or not plant.actual_parameter_contract_sha256:raise ValueError('FROZEN_ACTUAL_REALIZATION_CONTRACT_REQUIRED')\n    if not np.all(task.temperatures_C==task.temperatures_C[0,0]):raise ValueError('V2_G4_REQUIRES_FIXED_UNIFORM_TEMPERATURE_PER_TASK')"),
("                motor_model_sha256=plant.field_model_sha256,completed=failure is None,failure=failure,",
 "                motor_model_sha256=plant.field_model_sha256,nominal_model_sha256=plant.nominal_model_sha256,actual_realization_sha256=plant.actual_realization_sha256,actual_parameter_contract_sha256=plant.actual_parameter_contract_sha256,motor_design_id=plant.motor_design_id,thermal_assumption='Fixed uniform PM and winding temperature per task; not fully coupled electrothermal validation',completed=failure is None,failure=failure,"),
]
for old,new in replacements:
    assert text.count(old)==1,old
    text=text.replace(old,new)
text='"""V2: nominal design and actual frozen realization are distinct; fixed uniform T scenarios."""\n'+text.replace('"""Independent four-combination driver skeleton','"""Independent four-combination driver skeleton',1)
target.write_text(text,encoding='utf-8')
receipt=E34/'g4_driver_v2_source_generation.json';assert not receipt.exists()
write(receipt,dict(source=str(source),source_sha256=sha(source),target=str(target),target_sha256=sha(target),source_modified=False))
guard();print('G4_DRIVER_V2_NEW_NAMESPACE_CREATED')

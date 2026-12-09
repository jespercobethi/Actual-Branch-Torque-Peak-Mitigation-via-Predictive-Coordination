from pathlib import Path
import ast
root=Path(__file__).resolve().parents[1]
source=(root/'em/reopen_fine_project_readonly.py').read_text(encoding='utf-8')
bad="assert 'B4_Ipk*cos' in str(props['Current']) and str(props['Resistance'])=='0ohm' and not props['IsSolid']"
good="assert str(props['Type'])=='Current' and 'B4_Ipk*cos' in str(props['Current']) and str(props['IsSolid']).lower() in ['false','0']"
assert source.count(bad)==1;source=source.replace(bad,good)
source=source.replace("receipt['design_variables']=", "receipt['inactive_resistance_field_interpretation']='SavedResistance1ohm is an inactive Current-type field, NOT the geometricmotorphaseR; see v242officialwindingtype table. TotalmotorR/loss/voltagecome from independentlycheckedgeometry.'\n    receipt['official_winding_type_fields']='https://ansyshelp.ansys.com/public/Views/Secured/Electronics/v242/en/Subsystems/Maxwell/Content/AssigningaWindingSetupforaTransientSolver.htm'\n    receipt['design_variables']=")
source=source.replace('native_fine_project_readback.json','native_fine_project_readback_v2.json');ast.parse(source)
target=root/'em/reopen_fine_project_readonly_v2.py';assert not target.exists();target.write_text(source,encoding='utf-8');print(target)

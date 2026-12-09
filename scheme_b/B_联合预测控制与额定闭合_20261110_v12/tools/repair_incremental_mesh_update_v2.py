from common import *
text=(ROOT/'em/validate_incremental_mesh.py').read_text(encoding='utf-8')
text=text.replace("assert mesh['MotorLength'].update()","mesh['MotorLength'].update()").replace("assert mesh['AirgapLength'].update()","mesh['AirgapLength'].update()")
for before,after in [('incremental_mesh_protocol','incremental_mesh_protocol_v2'),("WORK/'em/incremental_mesh'","WORK/'em/incremental_mesh_v2'"),('incremental_mesh_progress','incremental_mesh_progress_v2'),('incremental_mesh_partial','incremental_mesh_partial_v2'),('incremental_mesh_receipt','incremental_mesh_receipt_v2')]:text=text.replace(before,after)
anchor='   vectors=native_vectors(project)';assert anchor in text
new='''   native=project.read_text(encoding='utf-8')
   for mesh_name,expected in [('MotorLength',steel),('AirgapLength',gap)]:
    block=re.search(r"\\$begin\\s+'"+mesh_name+r"'(.+?)\\$end\\s+'"+mesh_name+r"'",native,re.S);assert block
    value=re.search(r"MaxLength='([^']+)'",block.group(1)).group(1);assert value.endswith('mm') and abs(float(value[:-2])-expected)<1e-12
''';text=text.replace(anchor,new+anchor)
(ROOT/'em/validate_incremental_mesh_v2.py').write_text(text,encoding='utf-8')
write(ROOT/'reports/incremental_mesh_interface_fix.json',dict(utc=utc(),previous_attempt='Preserved FAILED_OR_PARTIAL before first field solve',cause='MeshOperation.update() does not provide a true-valued success return in this installed version. Property update itself must be checked through native saved project.',repair='Call update and require exact native MaxLength readback before each field solve. No physical or acceptance changes.'))

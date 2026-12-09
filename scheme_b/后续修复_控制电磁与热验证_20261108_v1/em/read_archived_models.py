from pathlib import Path
import json,os,hashlib,math
import numpy as np
os.environ['ANSYSEM_ROOT242']=r'E:\AnsysEM\v242\Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1]
receipt=json.loads((ROOT/'evidence/ansys_archive_receipt.json').read_text(encoding='utf-8'))
rows=[]
for model in receipt['models']:
    app=Maxwell2d(project=model['restore_project'],design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    row=dict(tag=model['tag'],design_id=model['design_id'])
    try:
        objects=app.modeler.object_names
        coils=[n for n in objects if n.startswith('Coil')];magnets=[n for n in objects if n.startswith('PM')]
        assert len(coils)==72 and len(magnets)==12 and len(objects)==88
        assert all(app.modeler[n].solve_inside for n in coils+magnets)
        assert all(abs(app.modeler[n].faces[0].area-79.2)<1e-3 for n in coils)
        phase=[b for b in app.boundaries if b.name in ['PhaseA','PhaseB','PhaseC']];assert len(phase)==3
        coil_bounds=[b for b in app.boundaries if b.type=='Coil'];assert len(coil_bounds)==72
        q=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=model['expected_setup']+' : LastAdaptive')
        _,yy=q.get_expression_data('RotorTorque.Torque',convert_to_SI=True);torque=float(np.ravel(yy)[0])
        assert abs(torque-model['expected_torque_Nm'])<1e-9
        if model['tag']=='nonlinear_library':
            actual=app.materials['DW465_50_installed_library'].permeability.value
            expected=json.loads((ROOT/'em/material_library_receipt.json').read_text(encoding='utf-8'))['BH_points']
            assert np.allclose(np.asarray(actual,dtype=float),expected);row['BH_points_verified']=len(expected)
        row.update(status='PASS',objects=len(objects),coils=len(coils),magnets=len(magnets),windings=len(phase),coil_boundaries=len(coil_bounds),solved_torque_Nm=torque,setup_names=app.setup_names)
    finally:app.release_desktop(close_projects=True,close_desktop=True)
    rows.append(row)
    (ROOT/'em/archive_reopen_progress.json').write_text(json.dumps(rows,indent=2),encoding='utf-8')
# Reopening only ASCII restores must leave all D-drive archived original bytes intact.
for model in receipt['models']:
    directory=Path(model['archive_directory'])
    for item in json.loads((directory/'CONTENT_MANIFEST.json').read_text(encoding='utf-8')):
        assert hashlib.sha256((directory/item['path']).read_bytes()).hexdigest()==item['sha256']
out=dict(status='PASS_FULL_MOTOR_AND_SAVED_FIELD_RESULTS_ARCHIVE_RESTORE_READBACK',models=rows,archive_bytes_unchanged=True,full_G2_pass=False)
(ROOT/'em/archive_reopen_receipt.json').write_text(json.dumps(out,ensure_ascii=False,indent=2),encoding='utf-8')
print(json.dumps(out,ensure_ascii=True,indent=2))

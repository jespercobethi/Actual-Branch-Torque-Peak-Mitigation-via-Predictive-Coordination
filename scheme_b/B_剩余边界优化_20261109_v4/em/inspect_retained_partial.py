"""Read a copied, clean-stopped probe; do not touch the running new solve."""
from pathlib import Path
import os,json,shutil,traceback,numpy as np
os.environ['ANSYSEM_ROOT242']='E:/AnsysEM/v242/Win64'
from ansys.aedt.core import Maxwell2d
ROOT=Path(__file__).resolve().parents[1];source=Path('E:/B_remaining_optimization_20261109_v4/em/transient_losses_v3/B4_rotating_loss.aedt')
folder=Path('E:/B_remaining_optimization_20261109_v4/em/retained_partial_readback_v2');folder.mkdir(exist_ok=False)
project=folder/source.name;shutil.copy2(source,project);shutil.copytree(source.with_suffix('.aedtresults'),project.with_suffix('.aedtresults'),ignore=shutil.ignore_patterns('*.semaphore','*.lock'))
app=None;r=dict(status='READING_RETAINED_CLEAN_STOPPED_PROBE',source=str(source),running_v4_touched=False,usable_for_acceptance=False)
try:
    app=Maxwell2d(project=str(project),design='H36P6',version='2024.2',non_graphical=True,new_desktop=True)
    r['setups']=app.setup_names;r['report_types']=app.post.available_report_types;r['solution_type']=app.solution_type
    categories=app.post.available_quantities_categories(report_category='Transient',solution='B4_NoLoad : Transient')
    groups={cat:app.post.available_report_quantities(report_category='Transient',solution='B4_NoLoad : Transient',quantities_category=cat) for cat in categories};r['quantities']=groups
    names=sorted(set(q for values in groups.values() for q in values));wanted=[q for q in names if q.endswith('.Torque')]+[q for q in ['CoreLoss','SolidLoss','FluxLinkage(PhaseA)','InducedVoltage(PhaseA)'] if q in names]
    data=app.post.get_solution_data(expressions=wanted,setup_sweep_name='B4_NoLoad : Transient',report_category='Transient');assert data
    rows=[]
    for name in wanted:
        x,y=data.get_expression_data(name,convert_to_SI=True);x=np.asarray(x).ravel();y=np.asarray(y).ravel();rows.append(dict(quantity=name,points=len(x),min_time=float(x.min()),max_time=float(x.max()),nonzero=int(np.sum(abs(y)>1e-12)),finite=bool(np.isfinite(y).all()),last_ten_values=y[-10:].tolist()))
    r['traces']=rows;r['status']='RETAINED_PARTIAL_SCALAR_DATA_READBACK_COMPLETE'
except Exception as e:r.update(status='PARTIAL_READBACK_FAILED',error=str(e),traceback=traceback.format_exc())
finally:
    if app:
        try:app.release_desktop(close_projects=True,close_desktop=True)
        except Exception as e:r['release_error']=str(e)
    (ROOT/'em/retained_partial_readback.json').write_text(json.dumps(r,ensure_ascii=False,indent=2),encoding='utf-8');print(json.dumps({k:v for k,v in r.items() if k not in ['quantities','traceback']},ensure_ascii=True,indent=2))

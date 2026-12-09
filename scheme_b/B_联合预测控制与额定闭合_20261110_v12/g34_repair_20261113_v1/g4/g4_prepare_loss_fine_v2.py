"""Create a separate fine-loss version with finite saved-snapshot PM H bounds."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import R34,E34,read,write,sha,guard,event,utc
HERE=Path(__file__).resolve().parent
guard();source=HERE/'g4_rotating_loss_worker_v1.py';target=HERE/'g4_rotating_loss_worker_v2.py';assert not target.exists()
text=source.read_text(encoding='utf-8')
function='''
def finite_saved_H(app,setup,folder,T,dt,stop):
    boundary=read(Path(f'E:/B_G2_em_20261113_v1/materials/N38AH_{T}C.json'))['linearity_boundary_1percent_Br_H_A_m']
    variables=app.available_variations.nominal_variation(dependent_params=False);flat=[]
    for key,value in variables.items():
        if app.variable_manager.variables[key].sweep:flat.extend([key+':=',value])
    begin=round((stop-.04)/dt);end=round(stop/dt);indices=list(range(begin,end+1,25))
    rows=[];f=app.ofieldsreporter
    for index in indices:
        timestamp=index*dt
        for pm in [n for n in app.modeler.object_names if n.startswith('PM')]:
            path=folder/(pm+f'_Hnorm_{index:05d}.fld')
            f.CalcStack('clear');f.EnterQty('H');f.CalcOp('Mag');f.EnterSurf(pm);f.CalcOp('Maximum')
            f.CalculatorWrite(str(path),['Solution:=',setup+' : Transient'],[*flat,'Time:=',f'{timestamp:.16g}s'])
            assert path.is_file()
            value=float(path.read_text(encoding='utf-8-sig').splitlines()[-1].strip());assert np.isfinite(value) and value>=0
            rows.append(dict(object=pm,time_s=timestamp,max_H_norm_A_m=value,Hparallel_lower_bound_A_m=-value,
                             recoil_linearity_boundary_A_m=boundary,sufficient_margin_A_m=-value-boundary,
                             sufficient_pass=bool(-value>=boundary),field_file=str(path),sha256=sha(path)))
    f.CalcStack('clear')
    return dict(rows=rows,all_pass=all(r['sufficient_pass'] for r in rows),
                scope='Finite savedtime snapshots and native FEM extrema only; sufficient norm failure is inconclusive, not demagnetization proof')

'''
text=text.replace('\ndef main(job,report):',function+'\ndef main(job,report):')
text=text.replace("setup.props['N Steps']='100'","setup.props['N Steps']='25'")
needle="stage('EXPORT_NATIVE_AXES');row=postprocess(APP,'G4Signed500',folder,axis,rpm,Iq,T,dt,stop)"
assert text.count(needle)==1
text=text.replace(needle,needle+"\n    stage('PM_H_SAVED_SNAPSHOTS');row['saved_snapshot_H_sufficient_bound']=finite_saved_H(APP,'G4Signed500',folder,T,dt,stop)")
text=text.replace('native_loss_v1','native_loss_v2')
target.write_text(text,encoding='utf-8')
base=HERE/'g4_loss_watchdog_v1.py';watch=HERE/'g4_loss_watchdog_v2.py';assert not watch.exists()
controller=base.read_text(encoding='utf-8').replace('g4_rotating_loss_worker_v1.py','g4_rotating_loss_worker_v2.py').replace('native_loss_v1','native_loss_v2').replace('loss_control_v1','loss_control_v2')
watch.write_text(controller,encoding='utf-8')
folder=HERE/'loss_jobs_v2';folder.mkdir(exist_ok=False)
choice=read(R34/'g4_candidate_selection_after24_v2.json')
for tilt in [20,choice['selected_tilt_deg']]:
    label=f'g4_loss_V{tilt}_T120_Q82_P500_dt50_M1_v2'
    write(folder/(label+'.json'),dict(label=label,tilt_deg=tilt,temperature_C=120,points=[dict(id_A=0,iq_A=82,rpm=500)],
          dt_s=.00005,steel_mm=5,gap_mm=.5,purpose='Matchedangle temporalrefinement plus finite saved PM H bound',
          physical_or_acceptance_gate_changes=False))
receipt=E34/'g4_loss_fine_v2_source_generation.json';assert not receipt.exists()
write(receipt,dict(utc=utc(),old_source=dict(path=str(source),sha256=sha(source)),
      new_source=dict(path=str(target),sha256=sha(target)),watchdog=dict(path=str(watch),sha256=sha(watch)),old_source_modified=False))
guard();event('g4_loss','FINE_V2_PREPARED_NO_SOLVE',jobs=str(folder))

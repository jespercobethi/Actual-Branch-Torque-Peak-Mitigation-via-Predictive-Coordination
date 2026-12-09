from g2_common import *
import math,re,numpy as np

def current_frame(app,id_A,iq_A,axis):
 ed=np.asarray(axis);eq=np.array([-ed[1],ed[0]]);ab=id_A*ed+iq_A*eq
 abc=[ab[0],-.5*ab[0]+math.sqrt(3)/2*ab[1],-.5*ab[0]-math.sqrt(3)/2*ab[1]]
 assert math.hypot(id_A,iq_A)<=80+1e-9
 for ph,value in zip('ABC',abc):app['I_'+ph]=f'{value:.16g}A'
 return dict(zip('ABC',map(float,abc)))

def solve_static(app,name,folder):
 setup=app.create_setup(name);setup.props['MaximumPasses']=16;setup.props['MinimumPasses']=2;setup.props['PercentError']=.1;assert setup.update()
 assert app.validate_simple()==1;app.save_project();begin=time.monotonic();assert app.analyze_setup(name,cores=4,tasks=1,blocking=False)
 while app.desktop_class.are_there_simulations_running:
  elapsed=time.monotonic()-begin
  if elapsed>900:app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Per-point900s budget')
  progress('STATIC_SOLVING',setup=name,elapsed_s=elapsed);time.sleep(5)
 convergence=folder/(name+'_convergence.txt');app.export_convergence(name,output_file=str(convergence))
 text=convergence.read_text(encoding='utf-8',errors='replace');m=re.search(r'Current\s*:\s*\(([^,]+),\s*([^\)]+)\)',text)
 assert m,'No native convergence criteria exported'
 energy=[float(x.strip()) for x in m.groups()];assert all(x<=.1 for x in energy),('Adaptive target not met',energy)
 return dict(solve_elapsed_s=time.monotonic()-begin,convergence=str(convergence),native_energy_criteria=energy,energy_converged=True)

def scalar_write(app,setup,path,variation):
 app.ofieldsreporter.CalculatorWrite(str(path),['Solution:=',setup+' : LastAdaptive'],variation)
 return float(path.read_text(encoding='utf-8-sig').splitlines()[-1].strip())

def extract_static(app,setup,folder,axis,geometry,config,with_demag=True):
 f=app.ofieldsreporter;variation=[]
 for ph in 'ABC':variation.extend(['I_'+ph+':=',str(app['I_'+ph])])
 phase={ph:0. for ph in 'ABC'};raw=[];length=config['geometry']['stack_length_mm']*.001
 for coil in geometry['coils']:
  area=app.modeler[coil['name']].faces[0].area*1e-6
  f.CalcStack('clear');f.EnterQty('A');f.CalcOp('ScalarZ');f.EnterSurf(coil['name']);f.CalcOp('Integrate')
  path=folder/(setup+'_'+coil['name']+'.fld');integral=scalar_write(app,setup,path,variation)
  contribution=integral/area*length*coil['turns']*coil['polarity'];phase[coil['phase']]+=contribution
  raw.append(dict(coil=coil['name'],area_m2=area,Az_integral=integral,phase_flux_contribution_Wb=contribution))
 abc=np.array([phase[p] for p in 'ABC']);ab=np.array([2/3*(abc[0]-.5*abc[1]-.5*abc[2]),(abc[1]-abc[2])/math.sqrt(3)])
 ed=np.asarray(axis);eq=np.array([-ed[1],ed[0]])
 data=app.post.get_solution_data(expressions=['RotorTorque.Torque'],setup_sweep_name=setup+' : LastAdaptive');assert data
 _,values=data.get_expression_data('RotorTorque.Torque',convert_to_SI=True);torque=float(np.ravel(values)[0])
 result=dict(phase_flux_Wb=phase,flux_alpha_beta_Wb=ab.tolist(),lambda_dq_Wb=[float(ab@ed),float(ab@eq)],torque_Nm=torque,raw_coil_integrals=raw)
 if with_demag:
  try:
   extrema=[]
   for magnet in geometry['magnets']:
    v=magnet['magnetization_direction'];f.CalcStack('clear');f.EnterQty('H');f.EnterVector(v);f.CalcOp('Dot');f.EnterSurf(magnet['name']);f.CalcOp('Minimum')
    H=scalar_write(app,setup,folder/(setup+'_'+magnet['name']+'_Hparallel_min.fld'),variation)
    extrema.append(dict(object=magnet['name'],minimum_H_parallel_A_m=H))
   result.update(PM_H_parallel_minima=extrema,minimum_H_parallel_A_m=min(x['minimum_H_parallel_A_m'] for x in extrema),demag_postprocessing_complete=True)
  except Exception as exc:result.update(demag_postprocessing_complete=False,demag_postprocessing_error=str(exc))
 return result

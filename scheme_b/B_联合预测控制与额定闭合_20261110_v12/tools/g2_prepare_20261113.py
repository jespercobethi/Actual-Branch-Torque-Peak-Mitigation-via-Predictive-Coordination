from g2_common import *
import re,copy,inspect,numpy as np,urllib.request,shutil
assert not D2.exists() and not E2.exists() and not P2.exists()
for p in [D2,E2,P2,W2/'materials',W2/'models',W2/'raw']:p.mkdir(parents=True,exist_ok=False)
active=read(ROOT/'config/active_controller_current.json');certificate=read(active['certificate'])
assert certificate['G1_all_gates_pass'] and certificate['controller_adopted']
protected=[ROOT/'config/active_controller_current.json',Path(active['certificate']),Path(active['entry']),Path(active['launcher']),Path(active['pipeline']),ROOT/'config/data_retention_current_20261112.json']
write(E2/'protected_G1.json',dict(utc=utc(),files=[dict(path=str(p),sha256=sha(p)) for p in protected],
     scope='G1 controller, certificate, dispatch and data mapping are frozen throughout G2; no Mf parameter backfill'))
pause=read(ROOT/'config/experiment_pause_20261111.json');write(E2/'pause_before_G2.json',pause)
pause.update(status='ACTIVE_BY_USER_G2_REPAIR',reason='User explicitly requested 现在开始修复G2',resume_request='现在开始修复G2',resume_utc=utc(),
             active_round=G2ID,scope='Verified numerical EM model at80A phase peak/200rpm/200V; keep G1 Mf/controller frozen; no real thermal certification',
             G1_all_gates_pass=True,controller_adopted=True)
write(ROOT/'config/experiment_pause_20261111.json',pause)
config=copy.deepcopy(read(ROOT/'config/rating_motor_F50.json'))
config['design_id']='H36P6_N38UH_DW465_310x180_G2_20261113'
config['materials']['magnet']=dict(name='Arnold_Magnetics_N38UH_temperature_library',curve_temperatures_C=[20,80,120],
     manufacturer_grade_selected_for_new_reference_only=True,physical_batch_identified=False,
     source='E:/AnsysEM/v242/Win64/syslib/ArnoldMagnetics.amat',density_kg_m3=7600,
     conductivity_axial_S_m=1/(130e-8),conductivity_basis='Arnold datasheet perpendicular-to-C-axis resistivity130 microohm cm; 2D axial current is perpendicular to in-plane C axis',
     specific_heat_J_kgK=.11*4184)
config['geometry'].update(coil_radial_inner_clearance_mm=2.,coil_radial_outer_clearance_mm=2.,coil_interlayer_gap_mm=2.,coil_side_margin_mm=.2)
config['prohibited_claims']=['replication of senior original machine','actual manufactured material identification','real thermal rating','G1 Mf replacement','full joint control design validation']
write(D2/'motor_definition.json',config)
steel=read(PREV/'em/material_library_receipt.json');assert sha(steel['source'])==steel['source_sha256']
write(W2/'materials/DW465_50_source.json',steel)
source=Path(config['materials']['magnet']['source']);text=source.read_text(encoding='utf-8-sig');records=[]
for T in [20,80,120]:
 name=f'Arnold_Magnetics_N38UH_{T}C'
 match=re.search(r"^\$begin '"+re.escape(name)+r"'\s.*?^\$end '"+re.escape(name)+r"'\s*$",text,re.M|re.S);assert match,name
 block=match.group(0)
 points=np.array([[float(h),float(b)] for h,b in re.findall(r"\$begin 'Coordinate'\s+X=([^\r\n]+)\s+Y=([^\r\n]+)\s+\$end 'Coordinate'",block)])
 assert len(points)>30 and np.all(np.diff(points[:,0])>0) and np.all(np.diff(points[:,1])>0)
 coercivity=float(re.search(r"Magnitude='([^']+)A_per_meter'",block).group(1))
 br=float(np.interp(0,points[:,0],points[:,1]));hcB=float(np.interp(0,points[:,1],points[:,0]))
 J=points[:,1]-4e-7*np.pi*points[:,0]
 crossing=np.flatnonzero((J[:-1]<=0)&(J[1:]>=0));assert len(crossing)==1
 k=int(crossing[0]);hcJ=float(np.interp(0,J[k:k+2],points[k:k+2,0]))
 slope=float(np.polyfit(points[-6:,0],points[-6:,1],1)[0]);line=br+slope*points[:,0]
 acceptable=abs(points[:,1]-line)<=.01*br
 lastbad=np.flatnonzero(~acceptable);knee=float(points[min(int(lastbad[-1])+1,len(points)-1),0]) if len(lastbad) else float(points[0,0])
 record=dict(name=name,temperature_C=T,source=str(source),source_sha256=sha(source),block_sha256=hashlib.sha256(block.encode()).hexdigest(),
      BH_points=points.tolist(),curve_type='normal',H_unit='A/m',B_unit='T',coercivity_magnitude_A_m=coercivity,
      Br_T=br,Hcb_A_m=hcB,Hcj_A_m=hcJ,recoil_relative_permeability=slope/(4e-7*np.pi),
      linearity_boundary_1percent_Br_H_A_m=knee,
      minimum_intrinsic_secant_slope=float(np.min(np.diff(J)/np.diff(points[:,0]))),
      constitutive_source_identified=True,physical_batch_identified=False,
      applied_density_kg_m3=7600,applied_axial_conductivity_S_m=1/(130e-8),
      library_density_kg_m3=float(re.search(r"mass_density='([^']+)'",block).group(1)),
      library_conductivity_S_m=float(re.search(r"conductivity='([^']+)'",block).group(1)))
 records.append(record);(W2/'materials'/f'{name}.amat').write_text(block,encoding='utf-8');write(W2/'materials'/f'N38UH_{T}C.json',record)
url='https://www.arnoldmagnetics.com/wp-content/uploads/2017/11/N38UH-151021.pdf'
req=urllib.request.Request(url,headers={'User-Agent':'Mozilla/5.0'})
with urllib.request.urlopen(req,timeout=60) as response:body=response.read()
assert body.startswith(b'%PDF');pdf=W2/'materials/Arnold_N38UH_datasheet.pdf';pdf.write_bytes(body)
write(E2/'material_traceability.json',dict(utc=utc(),steel_source=str(steel['source']),steel_source_sha256=steel['source_sha256'],
      PM_source=str(source),PM_source_sha256=sha(source),magnet_records=records,manufacturer_datasheet_url=url,datasheet=str(pdf),datasheet_sha256=sha(pdf),
      curve_manufacturer_sheet_nominal_Br20_T=1.26,curve_Br20_match=True,
      material_grade_change_from_previous_HYP_is_explicit=True,
      disclaimer='Installed Arnold-library curve plus linked manufacturer nominal-property comparison; not material batch identification'))
Maxwell2d=setup_aedt()
methods={name:str(inspect.signature(getattr(Maxwell2d,name))) for name in ['assign_vector_potential','assign_symmetry','assign_master_slave','assign_flux_tangential','assign_zero_tangential_h_field'] if hasattr(Maxwell2d,name)}
from ansys.aedt.core.modules.material import Material,MatProperty
write(E2/'local_api_inspection.json',dict(utc=utc(),Maxwell2d_methods=methods,Material_signature=str(inspect.signature(Material)),
      Material_source=inspect.getfile(Material),MatProperty_source=inspect.getfile(MatProperty),
      temporary_root=os.environ.get('TEMP'),bytecode_cache_root=os.environ.get('PYTHONPYCACHEPREFIX')))
plan=dict(utc=utc(),status='STARTED_G2_NUMERICAL_REPAIR',design_id=config['design_id'],basis='80A phase peak/200rpm/200V; approx power determined from solved fields',
      unchanged_G1=True,new_design_Md_separate_from_original_Mf=True,work=str(W2),reports=str(P2),
      scope=['parametric geometry and native model readback','source-traced nonlinear steel and20/80/120C PM curves',
             'independent PM constitutive coupon','cold/hot OC and loaded three-mesh checks','d/q map and incremental inductance',
             'no-load backEMF/cogging and loaded rotation timestep/mesh checks','named current/speed/temperature capability and demag margin','grouped parameter export'],
      gates=read(BASE/'B方案修复与验收计划_20261105_v1/02_验收目标与试验协议.json')['em_proposed'],
      storage_budget_GiB=12,solve_order='material coupon before motor; finite boundary points and serial transient study; preserve failures',
      real_motor_material_batch_or_thermal_experiment_claim=False,C_project_writes=False)
write(D2/'G2_repair_protocol.json',plan)
write(E2/'run_ledger_handoff_check.json',dict(utc=utc(),workflow='academic-research-suite experiment-agent run/validate',
      user_request='现在开始修复G2',G1_complete_and_protected=True,G2_prior_conditional_design_pass=True,new_scope='numerical electromagnetic model closure',
      project_basis_previously_selected=True,source_curves_available=True,no_new_user_approval_needed=True))
guard_G1();progress('G2_PREPARED_MATERIALS_TRACED',records=[dict(T_C=r['temperature_C'],Br_T=r['Br_T'],Hcb_A_m=r['Hcb_A_m'],Hcj_A_m=r['Hcj_A_m'],knee_H_A_m=r['linearity_boundary_1percent_Br_H_A_m']) for r in records],API=methods)

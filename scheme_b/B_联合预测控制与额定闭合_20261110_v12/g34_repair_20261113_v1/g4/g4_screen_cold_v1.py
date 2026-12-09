"""First independent same-resource FEA batch, not a motor-gain certificate."""
import copy
import json
import math
from pathlib import Path
import sys
import time
import traceback
import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT,D34,R34,E34,W34,read,write,sha,guard,event,utc
HERE=Path(__file__).resolve().parent


def main():
    guard()
    source=ROOT/'g2_em_repair_20261113_v1/motor_geometry_v2.py'
    target=HERE/'g4_geometry_snapshot.py'
    assert not target.exists();target.write_bytes(source.read_bytes())
    from g4_geometry_snapshot import build_geometry,derive
    from g4_native import make_static,current_frame,solve_static,extract_static
    base=read(ROOT/'g2_em_repair_20261113_v1/motor_definition_v2_AH.json')
    axis=read(ROOT/'g2_em_repair_20261113_v1/frozen_dq_axis_AH.json')['axis_d']
    configs=[]
    for tilt in [20,18,19,21]:
        c=copy.deepcopy(base);c['geometry']['magnet_pair_tilt_deg']=tilt
        c['design_id']=f'G4_H36P6_N38AH_310x180_V{tilt}_20261113'
        geom=build_geometry(c);d=derive(c,geom)
        configs.append(dict(config=c,geometry=geom,derived=d,tilt_deg=tilt))
    reference=configs[0]['derived']
    same=['Rs_phase_20C_ohm','copper_mass_kg','stator_steel_mass_kg','rotor_steel_mass_kg','magnet_mass_kg']
    for q in configs:
        assert q['geometry']['minimum_geometric_bridge_mm']>=1.5
        assert all(abs(q['derived'][k]-reference[k])<=1e-10 for k in same)
    protocol=dict(utc=utc(),status='FROZEN_BEFORE_G4_CANDIDATE_FIELD_OUTCOMES',
        hypothesis='Independent same-resource V-angle candidate screening; no G1 task metric used',
        variables={'magnet_pair_tilt_deg':[18,19,21],'reference':20},
        fixed_geometry_winding_material_cooling_and_resource_fields=base,
        geometry_checks=[dict(tilt_deg=q['tilt_deg'],bridge_mm=q['geometry']['minimum_geometric_bridge_mm'],
                              derived=q['derived']) for q in configs],
        copper_loss_20C_80A_W=1.5*reference['Rs_phase_20C_ohm']*80**2,
        first_batch=dict(temperature_C=20,IdIq_A=[[0,0],[0,80]],mechanical_angle_deg=0,
                         full_circle=True,steel_mesh_mm=5,airgap_mesh_mm=.5,adaptive_energy_percent=.1,
                         cores=4,point_timeout_s=900),
        selection_rule=dict(eligible='same resource + bridge>=1.5mm + finite native convergence + positive sampled H recoil margin',
                            objective='largest periodic mean torque per same 80A copper loss at20C; ties within1percent choose smallest departure from20degrees',
                            minimum_angle_grid_mech_deg=[0,20/6,40/6,10,80/6,100/6],
                            independent_midpoint_grid_mech_deg=[(i+.5)*20/6 for i in range(6)],
                            require_all_four_12angle_results_before_selecting=True,
                            refinement='winner and reference torque/flux mesh changes<=2percent; ranking uncertainty remains explicit',
                            theta0_single_point_may_select=False),
        future_map=dict(Id_A=[-2,0,2],Iq_A=[-20,0,20,40,60,80,82],temperature_C=[20,120],
                        angle_count=12,static_points_per_motor=504,rotating_required_rpm=[-500,500],
                        current_probe_coverage_not_new_current_limit=True),
        geometry_source=dict(path=str(source),sha256=sha(source),new_snapshot=str(target)),
        code_sources=[dict(path=str(p),sha256=sha(p)) for p in [Path(__file__),HERE/'g4_native.py',target]],
        formal80_started=False,G4_pass=False)
    ppath=HERE/'g4_independent_candidate_protocol_v1.json'
    assert not ppath.exists();write(ppath,protocol)
    out=R34/'g4_candidate_cold_v1.json';assert not out.exists()
    folder=W34/'g4/native/candidate_cold_v1';folder.mkdir(parents=True,exist_ok=False)
    report=dict(utc=utc(),status='RUNNING',points=[],projects=[],selection_frozen=False,G4_pass=False)
    app=None;started=time.monotonic()
    try:
        for q in configs:
            c=q['config'];sub=folder/f"V{q['tilt_deg']}_T20_A0";sub.mkdir()
            project=sub/(sub.name+'.aedt')
            event('g4_native','BUILDING',tilt=q['tilt_deg'],project=str(project))
            app,geom,receipt=make_static(project,c,20)
            write(sub/'geometry_and_resources.json',dict(config=c,geometry=geom,derived=q['derived'],receipt=receipt))
            for name,id_A,iq_A in [('OC',0,0),('Q80',0,80)]:
                currents=current_frame(app,id_A,iq_A,axis)
                conv=solve_static(app,name,sub)
                fields=extract_static(app,name,sub,axis,geom,c)
                curve=read(Path('E:/B_G2_em_20261113_v1/materials/N38AH_20C.json'))
                margin=fields['minimum_H_parallel_A_m']-curve['linearity_boundary_1percent_Br_H_A_m']
                row=dict(design_id=c['design_id'],tilt_deg=q['tilt_deg'],temperature_C=20,mesh_level=1,
                         rotor_mechanical_angle_deg=0,point=name,id_A=id_A,iq_A=iq_A,phase_currents_A=currents,
                         native_project=str(project),same_resource=True,recoil_margin_A_m=margin,**conv,**fields)
                report['points'].append(row);write(R34/'g4_candidate_cold_v1_partial.json',report)
                event('g4_native','POINT_COMPLETE',tilt=q['tilt_deg'],point=name,torque_Nm=row['torque_Nm'],
                      completed=len(report['points']),planned=8,recoil_margin_A_m=margin)
            app.save_project();app.release_desktop(close_projects=True,close_desktop=True);app=None
            report['projects'].append(dict(project=str(project),sha256=sha(project)))
            guard()
        report.update(status='COMPLETE_COLD_SAME_ANGLE_PREFLIGHT_ONLY',
                      all_native_energy_converged=all(p['energy_converged'] for p in report['points']),
                      all_sampled_recoil_margins_nonnegative=all(p['recoil_margin_A_m']>=0 for p in report['points']),
                      candidate_selected=False,
                      next='12angle periodic means for all4 candidates required before selecting M_new')
    except BaseException as exc:
        report.update(status='FAILED_OR_PARTIAL',error=str(exc),traceback=traceback.format_exc())
        raise
    finally:
        if app:
            try:app.save_project()
            except Exception:pass
            app.release_desktop(close_projects=True,close_desktop=True)
        report['elapsed_s']=time.monotonic()-started;write(out,report);guard()
    event('g4_native','COLD_PREFLIGHT_COMPLETE',report=str(out),elapsed_s=report['elapsed_s'])

if __name__=='__main__':main()

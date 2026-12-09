"""Optional independent C template: true circular band + 0.15deg mapping.

Prepares/validates a NEW project only. No solve is launched. Run only if the
completed tight-residual B control indicates a mapping diagnostic is necessary.
The physical AH motor and all acceptance thresholds remain unchanged.
"""
from g2_common import *
import math
import numpy as np
import shutil
import traceback

TAG = 'agent_C_true_band_v2'
SOURCE = W2 / 'models/AHAnchorSector/AHAnchorSector.aedt'
FOLDER = W2 / 'models' / TAG
PROJECT = FOLDER / (TAG + '.aedt')
RESULT = P2 / (TAG + '_template.json')
APP = None


def main(report):
    global APP
    assert guard_G1() and read(P2 / 'AH_anchor.json')['all_pass']
    assert not FOLDER.exists() and not RESULT.exists()
    protocol = dict(utc=utc(), before_C_outcomes=True,
                    purpose='Independent interface-mapping diagnostic, no new physical motor',
                    design_id=read(D2 / 'motor_definition_v2_AH.json')['design_id'],
                    source_project=str(SOURCE), source_sha256=sha(SOURCE),
                    band_radius_mm=104.5, circle_num_sides=0, UseBandMappingAngle=True,
                    BandMappingAngle='0.15deg', nonlinear_residual=1e-7,
                    first_diagnostic_dt_s=[.00025, .000125], first_diagnostic_T_C=20,
                    source='Ansys2024R2/2DBandMappingAngleMesh.htm; genuine curved band required',
                    original_all_acceptance_limits_unchanged=True, no_solver_run_by_template_builder=True)
    write(D2 / (TAG + '_protocol.json'), protocol)
    report['protocol'] = protocol
    FOLDER.mkdir()
    shutil.copyfile(SOURCE, PROJECT)
    APP = setup_aedt()(project=str(PROJECT), design='G2Sector', version='2024.2',
                       non_graphical=True, new_desktop=True)
    app = APP
    for name in list(app.setup_names):
        assert app.delete_setup(name)
    for boundary in list(app.boundaries):
        if boundary.name.startswith('AP'):
            assert boundary.delete()
    app.solution_type = 'TransientXY'
    assert app.solution_type.startswith('Transient')
    assert app.change_symmetry_multiplier(6) and app.symmetry_multiplier == 6
    geometry = read(D2 / 'geometry_AH.json')
    axis = read(D2 / 'frozen_dq_axis_AH.json')['axis_d']
    coils = [name for name in app.modeler.object_names if name.startswith('Coil')]
    magnets = [name for name in app.modeler.object_names if name.startswith('PM')]
    assert set(magnets) == {'PM0_R', 'PM1_L'}
    copper = app.materials.add_material('C_AH_CuFill50_20C')
    copper.permeability = 1
    copper.conductivity = .5 * 58e6
    copper.mass_density = .5 * 8960
    assert app.assign_material(coils, copper.name)
    for name in coils:
        app.modeler[name].solve_inside = True
    directions = {m['name']: np.asarray(m['magnetization_direction']) for m in geometry['magnets']}
    material = read(W2 / 'materials/N38AH_20C.json')
    frames = []
    for name in magnets:
        obj = app.modeler[name]
        center = np.asarray(obj.faces[0].center)
        desired = directions[name]
        longest = sorted(obj.edges, key=lambda edge: edge.length, reverse=True)[:2]
        edge = max(longest, key=lambda item: float((np.asarray(item.midpoint) - center) @ desired))
        vector = np.asarray(edge.midpoint) - center
        vector /= np.linalg.norm(vector)
        assert vector @ desired > .99999
        cs = app.modeler.create_face_coordinate_system(face=obj.faces[0], origin=obj.faces[0],
                        axis_position=edge, axis='X', name='G2_CS_' + name)
        assert cs
        obj.part_coordinate_system = cs.name
        pm = app.materials[obj.material_name]
        assert pm.set_magnetic_coercivity(material['coercivity_magnitude_A_m'], 1, 0, 0)
        frames.append(dict(object=name, body_coordinate_system=cs.name,
                           initial_global_axis=vector.tolist(), dot_desired=float(vector @ desired)))
    app.modeler.set_working_coordinate_system('Global')
    steel = app.materials[app.modeler['Stator'].material_name]
    losses = read(W2 / 'materials/DW465_50_source.json')['core_loss_coefficients_library_raw']
    assert steel.set_electrical_steel_coreloss(kh=losses['kh'], kc=losses['kc'], ke=losses['ke'], kdc=0, cut_depth='0mm')
    assert app.set_core_losses(['Stator', 'RotorSteel'], core_loss_on_field=False)
    assert app.eddy_effects_on(magnets, True)
    # Key C change: a true circular edge, not a many-sided circle/polygon.
    band = app.modeler.create_circle([0, 0, 0], 104.5, num_sides=0,
                                     name='G2_MotionBand', material='vacuum')
    crop = app.modeler.create_polyline([[0, 0, 0], [1000, 0, 0], [500, 500 * math.sqrt(3), 0]],
                                     cover_surface=True, close_surface=True, name='C_BandCrop', material='vacuum')
    assert app.modeler.intersect([band.name, crop.name], keep_originals=False)
    band = app.modeler['G2_MotionBand']
    assert app.modeler.subtract('AirGap', band, keep_originals=True)
    assert app.modeler.subtract('OuterAir', band, keep_originals=True)
    assert app.assign_rotate_motion(band.name, coordinate_system='Global', axis='Z',
                                    start_position='0deg', has_rotation_limits=False, angular_velocity='200rpm')
    gaps = [operation for operation in app.mesh.meshoperations if operation.type in ['CylindricalGap', 'Cylindrical Gap Based']]
    assert len(gaps) == 1
    gap = gaps[0]
    gap.props['UseBandMappingAngle'] = True
    gap.props['BandMappingAngle'] = '.15deg'
    assert gap.update()
    # Rebuild the sector edge constraints on the new true-curve partition.
    sides = [{}, {}]
    for name in app.modeler.object_names:
        if name in {'RotorSteel', *magnets}:
            continue
        for edge in app.modeler[name].edges:
            vertices = [vertex.position for vertex in edge.vertices]
            if len(vertices) != 2:
                continue
            for side, angle in enumerate([0., math.pi / 3]):
                ex, ey = math.cos(angle), math.sin(angle)
                if all(abs(ex * v[1] - ey * v[0]) < 1e-5 and ex * v[0] + ey * v[1] >= -1e-6 for v in vertices):
                    radii = [math.hypot(*v[:2]) for v in vertices]
                    key = tuple(round(radius, 5) for radius in sorted(radii))
                    if radii[0] != radii[1]:
                        sides[side].setdefault(key, dict(id=edge.id, radii=radii))
    assert set(sides[0]) == set(sides[1])
    pairs = []
    for index, key in enumerate(sorted(sides[0])):
        primary, secondary = sides[0][key], sides[1][key]
        assert app.assign_master_slave(primary['id'], secondary['id'],
                    reverse_master=primary['radii'][0] > primary['radii'][1],
                    reverse_slave=secondary['radii'][0] > secondary['radii'][1],
                    same_as_master=False, boundary=f'G2AP{index:02d}')
        pairs.append(key)
    app['G2_Ipk'], app['G2_fe'] = '80A', '10Hz'
    app['G2_thetaq'] = f'{math.atan2(axis[1], axis[0]) + math.pi/2:.16g}rad'
    for phase, shift in zip('ABC', ['', '-120deg', '+120deg']):
        boundary = next(b for b in app.boundaries if b.name == 'Phase' + phase)
        boundary.props['Type'], boundary.props['IsSolid'] = 'Current', False
        boundary.props['Current'] = f'G2_Ipk*cos(2*pi*G2_fe*time+G2_thetaq{shift})'
        boundary.props['Resistance'], boundary.props['Inductance'] = '0ohm', '0H'
        assert boundary.update()
    meshes = {operation.name: operation for operation in app.mesh.meshoperations}
    meshes['MotorLength'].props['MaxLength'] = '3mm'
    meshes['AirgapLength'].props['MaxLength'] = '.33mm'
    assert meshes['MotorLength'].update() and meshes['AirgapLength'].update()
    # A template setup permits native validation; it is never solved here.
    setup = app.create_setup('C_Template_Unsolved')
    setup.auto_update = False
    setup.props['NonlinearSolverResidual'] = '1e-7'
    setup.props['TimeStep'], setup.props['StopTime'] = '.000125s', '.2s'
    assert setup.update()
    setup.auto_update = True
    app.save_project()
    assert app.validate_simple() == 1
    report.update(status='PASS_TRUE_CURVE_MAPPED_BAND_TEMPLATE_VALIDATION_NO_SOLVE',
                   project=str(PROJECT), frames=frames, periodic_radial_intervals_mm=pairs,
                   mapping_operation=dict(gap.props), all_geometry_and_source_AH_physics_preserved=True,
                   field_solve_executed=False, G2_final_pass=False)
    app.release_desktop(close_projects=True, close_desktop=True)
    APP = None
    report['project_sha256'] = sha(PROJECT)
    assert sha(SOURCE) == protocol['source_sha256']


if __name__ == '__main__':
    report = dict(utc=utc(), status='RUNNING')
    try:
        main(report)
    except Exception as exc:
        report.update(status='FAILED_TEMPLATE_NO_G2_PASS', error=str(exc), traceback=traceback.format_exc())
    finally:
        if APP:
            APP.release_desktop(close_projects=True, close_desktop=True)
        report['G1_unchanged'] = guard_G1()
        if not RESULT.exists():
            write(RESULT, report)
    print(json.dumps(report, ensure_ascii=False), flush=True)
    if not report['status'].startswith('PASS'):
        raise SystemExit(1)

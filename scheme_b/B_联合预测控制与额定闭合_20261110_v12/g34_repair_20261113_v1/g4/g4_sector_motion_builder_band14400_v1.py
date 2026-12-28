"""Build a new candidate sector, then apply the verified G2 rotating-band layout with band_sides=14400 (v1)."""
import math
import numpy as np
from g4_native import MATERIALS, read
from g4_sector_static_snapshot import make_sector_static


def make_motion(project, config, T, axis):
    app, geometry, receipt = make_sector_static(project, T, config)
    try:
        for name in list(app.setup_names):
            assert app.delete_setup(name)
        for boundary in list(app.boundaries):
            if boundary.name.startswith('AP'):
                assert boundary.delete()
        app.solution_type = 'TransientXY'
        assert app.solution_type.startswith('Transient')
        assert app.change_symmetry_multiplier(6) and app.symmetry_multiplier == 6
        coils = [n for n in app.modeler.object_names if n.startswith('Coil')]
        pms = [n for n in app.modeler.object_names if n.startswith('PM')]
        copper = app.materials.add_material(f'G4_CuFill50_{T}C')
        copper.permeability = 1
        copper.conductivity = .5 * 58e6 / (1 + .00393 * (T - 20))
        copper.mass_density = .5 * 8960
        assert app.assign_material(coils, copper.name)
        for coil in coils:
            app.modeler[coil].solve_inside = True
        directions = {m['name']: np.asarray(m['magnetization_direction']) for m in geometry['magnets']}
        material = read(MATERIALS / f'N38AH_{T}C.json')
        frames = []
        for name in pms:
            obj = app.modeler[name]
            center = np.asarray(obj.faces[0].center)
            desired = directions[name]
            longest = sorted(obj.edges, key=lambda e: e.length, reverse=True)[:2]
            edge = max(longest, key=lambda e: float((np.asarray(e.midpoint) - center) @ desired))
            vector = np.asarray(edge.midpoint) - center
            vector /= np.linalg.norm(vector)
            assert vector @ desired > .99999
            cs = app.modeler.create_face_coordinate_system(
                face=obj.faces[0], origin=obj.faces[0], axis_position=edge, axis='X', name='G4_CS_' + name
            )
            assert cs
            obj.part_coordinate_system = cs.name
            assert app.materials[obj.material_name].set_magnetic_coercivity(material['coercivity_magnitude_A_m'], 1, 0, 0)
            frames.append(dict(object=name, body_CS=cs.name, dot_desired=float(vector @ desired)))
        app.modeler.set_working_coordinate_system('Global')
        steel = app.materials[app.modeler['Stator'].material_name]
        losses = read(MATERIALS / 'DW465_50_source.json')['core_loss_coefficients_library_raw']
        assert steel.set_electrical_steel_coreloss(kh=losses['kh'], kc=losses['kc'], ke=losses['ke'], kdc=0, cut_depth='0mm')
        assert app.set_core_losses(['Stator', 'RotorSteel'], core_loss_on_field=False)
        assert app.eddy_effects_on(pms, True)
        band = app.modeler.create_circle([0, 0, 0], 104.5, num_sides=14400, name='G4_MotionBand', material='vacuum')
        crop = app.modeler.create_polyline(
            [[0, 0, 0], [1000, 0, 0], [500, 500 * math.sqrt(3), 0]],
            cover_surface=True, close_surface=True, name='G4_BandCrop', material='vacuum'
        )
        assert app.modeler.intersect([band.name, crop.name], keep_originals=False)
        band = app.modeler['G4_MotionBand']
        assert app.modeler.subtract('AirGap', band, keep_originals=True)
        assert app.modeler.subtract('OuterAir', band, keep_originals=True)
        assert app.assign_rotate_motion(
            band.name, coordinate_system='Global', axis='Z', start_position='0deg',
            has_rotation_limits=False, angular_velocity='0rpm'
        )
        sides = [{}, {}]
        for name in app.modeler.object_names:
            if name in {'RotorSteel', *pms}:
                continue
            for edge in app.modeler[name].edges:
                verts = [v.position for v in edge.vertices]
                if len(verts) != 2:
                    continue
                for side, angle in enumerate([0., math.pi / 3]):
                    ex, ey = math.cos(angle), math.sin(angle)
                    if all(abs(ex * v[1] - ey * v[0]) < 1e-5 and ex * v[0] + ey * v[1] >= -1e-6 for v in verts):
                        radii = [math.hypot(*v[:2]) for v in verts]
                        if radii[0] != radii[1]:
                            sides[side].setdefault(tuple(round(r, 5) for r in sorted(radii)), dict(id=edge.id, radii=radii))
        assert set(sides[0]) == set(sides[1])
        for i, key in enumerate(sorted(sides[0])):
            a, b = sides[0][key], sides[1][key]
            assert app.assign_master_slave(
                a['id'], b['id'], reverse_master=a['radii'][0] > a['radii'][1],
                reverse_slave=b['radii'][0] > b['radii'][1], same_as_master=False, boundary=f'G4AP{i:02d}'
            )
        app.save_project()
        return app, geometry, dict(
            static_receipt=receipt, PM_frames=frames, periodic_pairs=len(sides[0]),
            moving_band_segments_full_equivalent=14400, temperature_C=T
        )
    except BaseException:
        try:
            app.save_project()
        except Exception:
            pass
        app.release_desktop(close_projects=True, close_desktop=True)
        raise

"""Independent AH geometry/winding/unit arithmetic; no AEDT or G1 writes."""
from g2_common import *
import math
import numpy as np

target = P2 / 'root_AH_geometry_crosscheck_v2.json'
assert not target.exists()
c = read(D2 / 'motor_definition_v2_AH.json')
shape = read(D2 / 'geometry_AH.json')
export = read(D2 / 'geometric_export_AH.json')
g, w, m = c['geometry'], c['winding'], c['materials']
assert c['design_id'] == shape['design_id'] == export['design_id']
assert m['magnet']['grade'] == 'N38AH'
assert m['magnet']['density_kg_m3'] == 7500
assert abs(m['magnet']['conductivity_axial_S_m'] - 1 / (180e-8)) < 1e-8
checks = []

def compare(label, computed, stored, rtol=1e-10, atol=1e-10):
    error = abs(float(computed) - float(stored))
    passed = error <= atol + rtol * abs(float(stored))
    checks.append(dict(quantity=label, independent=float(computed), stored=float(stored),
                       absolute_difference=error, passed=bool(passed)))
    assert passed, checks[-1]

# Rectangle centroid theorem, independent of the generator's polygon-polar formula.
area_pm_mm2 = 0.
polar_pm_mm4 = 0.
for magnet in shape['magnets']:
    p = np.array(magnet['points'], dtype=float)[:, :2]
    center = p.mean(axis=0)
    a, b = np.linalg.norm(p[1] - p[0]), np.linalg.norm(p[2] - p[1])
    assert abs(np.dot(p[1] - p[0], p[2] - p[1])) < 1e-9
    area = a * b
    area_pm_mm2 += area
    polar_pm_mm4 += area * ((a*a + b*b) / 12 + np.dot(center, center))
    compare(magnet['name'] + '_area_mm2', area, g['magnet_length_mm'] * g['magnet_thickness_mm'])
length = g['stack_length_mm'] * 1e-3
r, ri = g['rotor_outer_radius_mm'] * 1e-3, g['rotor_shaft_radius_mm'] * 1e-3
pm_volume = area_pm_mm2 * 1e-6 * length
pm_area_polar = polar_pm_mm4 * 1e-12
rotor_mass = (math.pi * (r*r - ri*ri) * length - pm_volume) * m['steel']['density_kg_m3']
inertia = length * (m['steel']['density_kg_m3'] * math.pi / 2 * (r**4 - ri**4)
                   + (m['magnet']['density_kg_m3'] - m['steel']['density_kg_m3']) * pm_area_polar)
compare('magnet_mass_kg', pm_volume * m['magnet']['density_kg_m3'], export['magnet_mass_kg'])
compare('rotor_steel_mass_kg', rotor_mass, export['rotor_steel_mass_kg'])
compare('rotor_inertia_kg_m2', inertia, export['rotor_inertia_kg_m2'])

# Integrate the bore/slot-opening union numerically instead of using its antiderivative.
x, weights = np.polynomial.legendre.leggauss(32)
half_opening = g['slot_opening_width_mm'] / 2
y = half_opening * x
opening_area = half_opening * np.sum(weights * (g['slot_inner_radius_mm'] - np.sqrt(g['stator_bore_radius_mm']**2 - y*y)))
slot_union_area = (g['slot_outer_radius_mm'] - g['slot_inner_radius_mm']) * g['slot_width_mm'] + opening_area
stator_area = math.pi * (g['stator_outer_radius_mm']**2 - g['stator_bore_radius_mm']**2) - g['slots'] * slot_union_area
compare('stator_steel_mass_kg', stator_area * 1e-6 * length * m['steel']['density_kg_m3'], export['stator_steel_mass_kg'])

# Count phase coil sides and get copper cross-section directly from polygon edges.
assert len(shape['coils']) == 2 * g['slots']
areas = []
for coil in shape['coils']:
    p = np.array(coil['points'], dtype=float)[:, :2]
    u, v = p[1]-p[0], p[3]-p[0]
    areas.append(abs(u[0]*v[1]-u[1]*v[0]))
assert np.max(np.abs(np.array(areas)-areas[0])) < 1e-9
wire_area = areas[0] * 1e-6 * w['fill_factor_assumed'] / w['turns_per_coil']
compare('wire_area_m2', wire_area, export['wire_area_m2'])
phase_turns = []
for phase in 'ABC':
    coils = [coil for coil in shape['coils'] if coil['phase'] == phase]
    assert len(coils) == 24 and sum(coil['polarity'] for coil in coils) == 0
    turns = sum(coil['turns'] for coil in coils) / 2 / w['parallel_paths']
    phase_turns.append(turns)
    compare(phase + '_phase_series_turns', turns, export['phase_series_turns'])
    contribution = 0j
    for coil in coils:
        center = np.array(coil['points'], dtype=float)[:, :2].mean(axis=0)
        electrical_angle = g['poles'] / 2 * math.atan2(center[1], center[0])
        contribution += coil['polarity'] * coil['turns'] * np.exp(1j * electrical_angle)
    kw = abs(contribution) / sum(coil['turns'] for coil in coils)
    compare(phase + '_winding_factor', kw, export['winding_factor'][phase])
assert len(set(phase_turns)) == 1
wire_length = phase_turns[0] * (2 * length + w['end_turn_extra_length_per_turn_m'])
resistance = wire_length / (m['copper']['conductivity_S_m'] * wire_area)
compare('phase_wire_length_m', wire_length, export['phase_wire_length_m'])
compare('Rs_phase_20C_ohm', resistance, export['Rs_phase_20C_ohm'])
compare('copper_mass_kg', 3 * wire_length * wire_area * m['copper']['density_kg_m3'], export['copper_mass_kg'])
assert export['eligible_for_controller_parameter_replacement'] is False
report = dict(utc=utc(), status='PASS_INDEPENDENT_AH_GEOMETRY_WINDING_ARITHMETIC', all_pass=True,
              design_id=c['design_id'], checks=checks,
              methods=['rectangle centroid theorem', '32-point Gaussian quadrature of slot-opening union',
                       'actual coil polygon and phase side count', 'actual-position winding phasors'],
              G2_overall_pass=False, G1_unchanged=guard_G1(),
              scope='Geometric/assumed-copper calculation only; no native field solve, manufacture or thermal validation',
              sources=[dict(path=str(path), sha256=sha(path)) for path in
                       [D2/'motor_definition_v2_AH.json', D2/'geometry_AH.json', D2/'geometric_export_AH.json']])
write(target, report)
progress('ROOT_AH_GEOMETRY_CROSSCHECK_PASS', checks=len(checks), report=str(target))

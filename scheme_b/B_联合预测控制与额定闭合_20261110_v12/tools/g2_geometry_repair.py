from g2_common import *
import copy,importlib.util,math,numpy as np
assert read(P2/'material_coupon.json')['all_pass'];guard_G1()
source=PREV/'em/motor_geometry.py';text=source.read_text(encoding='utf-8').split("if __name__=='__main__':")[0]
old='g=c[\'geometry\'];w=c[\'winding\'];polygons=[];coils=[];magnets=[]'
new='''g=c['geometry'];w=c['winding'];polygons=[];coils=[];magnets=[]
    assert g['slots']==36 and g['poles']==6 and w['layers']==2 and w['parallel_paths']==1
    assert g['rotor_outer_radius_mm']<g['stator_bore_radius_mm']<g['slot_inner_radius_mm']<g['slot_outer_radius_mm']<g['stator_outer_radius_mm']
    coil_inner=g['slot_inner_radius_mm']+g['coil_radial_inner_clearance_mm']
    coil_outer=g['slot_outer_radius_mm']-g['coil_radial_outer_clearance_mm']
    coil_gap=g['coil_interlayer_gap_mm'];coil_height=(coil_outer-coil_inner-coil_gap)/2
    coil_width=g['slot_width_mm']-2*g['coil_side_margin_mm']
    assert coil_height>0 and coil_width>0 and 1<=w['coil_pitch_slots']<=6
'''
assert old in text;text=text.replace(old,new)
replacements={
 "rectangle(107,137,7,th)":"rectangle(g['slot_inner_radius_mm'],g['slot_outer_radius_mm'],g['slot_width_mm'],th)",
 "rectangle(104.9,108,3,th)":"rectangle(g['stator_bore_radius_mm']-.1,g['slot_opening_outer_radius_mm'],g['slot_opening_width_mm'],th)",
 "('T',s,sign,109,121),('B',(s+5)%36,-sign,123,135)":"('T',s,sign,coil_inner,coil_inner+coil_height),('B',(s+w['coil_pitch_slots'])%36,-sign,coil_inner+coil_height+coil_gap,coil_outer)",
 "rectangle(r1,r2,6.6,2*math.pi*slot/36)":"rectangle(r1,r2,coil_width,2*math.pi*slot/36)",
 "assert abs(kw[ph]-.9330127018922193)<1e-10":"alpha=math.pi*g['poles']/g['slots'];q=g['slots']/(3*g['poles']);expected=math.sin(q*alpha/2)/(q*math.sin(alpha/2))*math.sin(w['coil_pitch_slots']*alpha/2)\n        assert abs(kw[ph]-expected)<1e-10",
 "pole_count=6)":"pole_count=6,coil_width_mm=coil_width,coil_height_mm=coil_height,coil_area_m2=coil_width*coil_height*1e-6,minimum_geometric_bridge_mm=g['rotor_outer_radius_mm']-max(math.hypot(*p[:2]) for m in magnets for p in m['points']))",
 "area_coil_m2=6.6*12*1e-6":"area_coil_m2=geometry['coil_area_m2']",
 "slot_area=(30*7+(107-105)*3)*1e-6":"a=g['slot_opening_width_mm']/2;rb=g['stator_bore_radius_mm'];opening_extra=2*a*g['slot_inner_radius_mm']-(a*math.sqrt(rb*rb-a*a)+rb*rb*math.asin(a/rb))\n    slot_area=((g['slot_outer_radius_mm']-g['slot_inner_radius_mm'])*g['slot_width_mm']+opening_extra)*1e-6",
}
for old,new in replacements.items():assert old in text,old;text=text.replace(old,new)
path=D2/'motor_geometry_v2.py';assert not path.exists();path.write_text(text,encoding='utf-8')
def load(name,p):
 spec=importlib.util.spec_from_file_location(name,p);mod=importlib.util.module_from_spec(spec);spec.loader.exec_module(mod);return mod
new=load('g2_geometry',path);prior=load('old_geometry',source);c=read(D2/'motor_definition.json');g=new.build_geometry(c);derived=new.derive(c,g)
reference=prior.build_geometry(c);assert all(np.array_equal(a['points'],b['points']) for key in ['slots','coils','magnets'] for a,b in zip(g[key],reference[key]))
assert abs(derived['Rs_phase_20C_ohm']-.03338557993730408)<1e-12
tests=[]
wide=copy.deepcopy(c);wide['geometry']['slot_width_mm']+=1;gw=new.build_geometry(wide)
polyarea=lambda p:abs(sum(a[0]*b[1]-a[1]*b[0] for a,b in zip(p,p[1:]+p[:1])))/2
assert abs(polyarea(gw['slots'][0]['points'])-polyarea(g['slots'][0]['points'])-30)<1e-9
assert abs(gw['coil_width_mm']-g['coil_width_mm']-1)<1e-12;tests.append('slot width changes actual slot and coil polygons')
long=copy.deepcopy(c);long['geometry']['stack_length_mm']*=1.1;dl=new.derive(long,new.build_geometry(long))
assert abs(dl['rotor_inertia_kg_m2']/derived['rotor_inertia_kg_m2']-1.1)<1e-12
assert abs(dl['magnet_mass_kg']/derived['magnet_mass_kg']-1.1)<1e-12
expected=(2*.198+.35)/(2*.18+.35);assert abs(dl['Rs_phase_20C_ohm']/derived['Rs_phase_20C_ohm']-expected)<1e-12;tests.append('stack length propagates to mass,inertia and phase resistance with end-turn length held')
pitch=copy.deepcopy(c);pitch['winding']['coil_pitch_slots']=6;gp=new.build_geometry(pitch)
assert all(abs(v-math.cos(math.pi/12))<1e-12 for v in gp['winding_factor'].values());tests.append('full-pitch winding matches independent distribution-factor formula')
write(D2/'geometry.json',g);write(D2/'geometric_export.json',derived)
write(P2/'geometry_repair_audit.json',dict(utc=utc(),status='PASS_PARAMETRIC_MAPPING_AND_NOMINAL_GEOMETRY_IDENTITY',
 original_source=str(source),original_sha256=sha(source),repaired_source=str(path),repaired_sha256=sha(path),
 nominal_polygons_bit_identical=True,meaningful_perturbation_checks=tests,Rs20_phase_ohm=derived['Rs_phase_20C_ohm'],
 rotor_inertia_kg_m2=derived['rotor_inertia_kg_m2'],magnet_mass_kg=derived['magnet_mass_kg'],
 coil_pack_width_mm=g['coil_width_mm'],coil_pack_height_per_layer_mm=g['coil_height_mm'],minimum_geometric_bridge_mm=g['minimum_geometric_bridge_mm'],
 mechanical_strength_validated=False,manufacturability_validated=False,G1_unchanged=guard_G1()))
progress('PARAMETRIC_GEOMETRY_REPAIRED',Rs20_ohm=derived['Rs_phase_20C_ohm'],J_kg_m2=derived['rotor_inertia_kg_m2'],tests=len(tests))

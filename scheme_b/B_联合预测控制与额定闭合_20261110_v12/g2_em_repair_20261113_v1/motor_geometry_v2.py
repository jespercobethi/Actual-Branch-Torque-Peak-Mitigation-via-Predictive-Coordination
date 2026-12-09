"""Deterministic 36-slot/6-pole conditional reference, independent of AEDT."""
from pathlib import Path
import json,math,cmath,hashlib
ROOT=Path(__file__).resolve().parents[1]
def rotate(points,angle):
    c,s=math.cos(angle),math.sin(angle)
    return [[c*x-s*y,s*x+c*y,0.] for x,y,*_ in points]
def rectangle(r1,r2,width,theta):
    return rotate([[r1,-width/2],[r2,-width/2],[r2,width/2],[r1,width/2]],theta)
def build_geometry(c):
    g=c['geometry'];w=c['winding'];polygons=[];coils=[];magnets=[]
    assert g['slots']==36 and g['poles']==6 and w['layers']==2 and w['parallel_paths']==1
    assert g['rotor_outer_radius_mm']<g['stator_bore_radius_mm']<g['slot_inner_radius_mm']<g['slot_outer_radius_mm']<g['stator_outer_radius_mm']
    coil_inner=g['slot_inner_radius_mm']+g['coil_radial_inner_clearance_mm']
    coil_outer=g['slot_outer_radius_mm']-g['coil_radial_outer_clearance_mm']
    coil_gap=g['coil_interlayer_gap_mm'];coil_height=(coil_outer-coil_inner-coil_gap)/2
    coil_width=g['slot_width_mm']-2*g['coil_side_margin_mm']
    assert coil_height>0 and coil_width>0 and 1<=w['coil_pitch_slots']<=6

    # Coil axes A=0, B=120, C=240 electrical degrees; two slots per belt.
    belts=[('A',1),('C',-1),('B',1),('A',-1),('C',1),('B',-1)]
    for s in range(36):
        th=2*math.pi*s/36
        polygons.append(dict(name=f'Slot{s:02}',points=rectangle(g['slot_inner_radius_mm'],g['slot_outer_radius_mm'],g['slot_width_mm'],th),kind='slot'))
        polygons.append(dict(name=f'Opening{s:02}',points=rectangle(g['stator_bore_radius_mm']-.1,g['slot_opening_outer_radius_mm'],g['slot_opening_width_mm'],th),kind='opening'))
        belt=int(math.floor((math.degrees(3*th)+30-1e-7)/60))%6
        phase,sign=belts[belt]
        for layer,slot,polarity,r1,r2 in [('T',s,sign,coil_inner,coil_inner+coil_height),('B',(s+w['coil_pitch_slots'])%36,-sign,coil_inner+coil_height+coil_gap,coil_outer)]:
            item=dict(name=f'Coil{s:02}{layer}',slot=slot,layer=layer,phase=phase,polarity=polarity,turns=w['turns_per_coil'],points=rectangle(r1,r2,coil_width,2*math.pi*slot/36))
            coils.append(item)
    tilt=math.radians(g['magnet_pair_tilt_deg']);length=g['magnet_length_mm'];thick=g['magnet_thickness_mm']
    for p in range(6):
        theta=p*math.pi/3
        for arm in [-1,1]:
            start=[g['magnet_inner_joint_radius_mm'],arm*3.]
            axis=[math.sin(tilt),arm*math.cos(tilt)]
            normal=[math.cos(tilt),-arm*math.sin(tilt)]
            end=[start[i]+length*axis[i] for i in range(2)]
            pts=[[v[i]+sgn*thick/2*normal[i] for i in range(2)] for v,sgn in [(start,1),(end,1),(end,-1),(start,-1)]]
            pts=rotate(pts,theta);direction=rotate([[(-1)**p*x for x in normal]],theta)[0]
            assert max(math.hypot(q[0],q[1]) for q in pts)<g['rotor_outer_radius_mm']-g['bridge_minimum_mm'], 'Magnet breaches minimum bridge'
            magnets.append(dict(name=f'PM{p}_{"L" if arm<0 else "R"}',pole=p,points=pts,magnetization_direction=direction))
    assert len({(c['slot'],c['layer']) for c in coils})==72
    phasors={};kw={}
    for ph in 'ABC':
        items=[x for x in coils if x['phase']==ph]
        assert len(items)==24 and sum(x['polarity'] for x in items)==0
        v=sum(x['polarity']*x['turns']*cmath.exp(3j*2*math.pi*x['slot']/36) for x in items)
        phasors[ph]=[v.real,v.imag];kw[ph]=abs(v)/sum(x['turns'] for x in items)
        alpha=math.pi*g['poles']/g['slots'];q=g['slots']/(3*g['poles']);expected=math.sin(q*alpha/2)/(q*math.sin(alpha/2))*math.sin(w['coil_pitch_slots']*alpha/2)
        assert abs(kw[ph]-expected)<1e-10
    return dict(design_id=c['design_id'],slots=polygons,coils=coils,magnets=magnets,winding_factor=kw,winding_spatial_phasors=phasors,slot_count=36,coil_sides=72,pole_count=6,coil_width_mm=coil_width,coil_height_mm=coil_height,coil_area_m2=coil_width*coil_height*1e-6,minimum_geometric_bridge_mm=g['rotor_outer_radius_mm']-max(math.hypot(*p[:2]) for m in magnets for p in m['points']))
def derive(c,geometry):
    g=c['geometry'];w=c['winding'];m=c['materials'];l=g['stack_length_mm']*.001
    area_coil_m2=geometry['coil_area_m2'];wire=area_coil_m2*w['fill_factor_assumed']/w['turns_per_coil']
    turns_phase=12*w['turns_per_coil'];length_phase=turns_phase*(2*l+w['end_turn_extra_length_per_turn_m'])
    R=length_phase/(m['copper']['conductivity_S_m']*wire)
    copper_volume=3*length_phase*wire
    a=g['slot_opening_width_mm']/2;rb=g['stator_bore_radius_mm'];opening_extra=2*a*g['slot_inner_radius_mm']-(a*math.sqrt(rb*rb-a*a)+rb*rb*math.asin(a/rb))
    slot_area=((g['slot_outer_radius_mm']-g['slot_inner_radius_mm'])*g['slot_width_mm']+opening_extra)*1e-6
    stator_volume=(math.pi*((g['stator_outer_radius_mm']*.001)**2-(g['stator_bore_radius_mm']*.001)**2)-36*slot_area)*l
    # Exact planar polygon polar second moments, origin-centered, then extruded.
    def polygon_polar(pts):
        total=0.
        for a,b in zip(pts,pts[1:]+pts[:1]):
            x,y=a[:2];u,v=b[:2];cross=x*v-u*y
            total+=cross*(x*x+x*u+u*u+y*y+y*v+v*v)/12
        return abs(total)*1e-12
    magnet_area=12*g['magnet_length_mm']*g['magnet_thickness_mm']*1e-6
    r=g['rotor_outer_radius_mm']*.001;r0=g['rotor_shaft_radius_mm']*.001
    rotor_steel_volume=(math.pi*(r*r-r0*r0)-magnet_area)*l
    pm_J_area=sum(polygon_polar(x['points']) for x in geometry['magnets'])
    J=m['steel']['density_kg_m3']*l*(math.pi/2*(r**4-r0**4)-pm_J_area)+m['magnet']['density_kg_m3']*l*pm_J_area
    return dict(design_id=c['design_id'],evidence='CONDITIONAL_GEOMETRIC_CALCULATION_NOT_FE_PARAMETER_EXPORT',phase_series_turns=turns_phase,parallel_paths=1,wire_area_m2=wire,phase_wire_length_m=length_phase,Rs_phase_20C_ohm=R,copper_mass_kg=copper_volume*m['copper']['density_kg_m3'],stator_steel_mass_kg=stator_volume*m['steel']['density_kg_m3'],rotor_steel_mass_kg=rotor_steel_volume*m['steel']['density_kg_m3'],magnet_mass_kg=magnet_area*l*m['magnet']['density_kg_m3'],rotor_inertia_kg_m2=J,winding_factor=geometry['winding_factor'],Ld_H=None,Lq_H=None,psi_Wb=None,loss_maps=None,eligible_for_controller_parameter_replacement=False)

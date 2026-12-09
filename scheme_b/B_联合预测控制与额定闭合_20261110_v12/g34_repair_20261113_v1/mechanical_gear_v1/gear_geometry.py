"""Millimetre geometry of the split-reducer / internal rim pitch-drive concept."""
from dataclasses import dataclass
import itertools
import math
import numpy as np
from scipy.optimize import brentq


M=16.0
ALPHA=math.radians(20)
RE=80
J0=.68
A0=1248.0
AZ=(90,-30,-150)
RIM_OUT=1580.0
WIDTH_PINION,WIDTH_RING=140.,160.
RADIUS_TOL=.12
FORM_TOL=.03
COLD_CENTER_TOL=.15
COLD_BACKLASH=(.58,.78)
R_EIN=230.
RETRACT=45.
PULL=180.
Z_P=(-70.,70.)
Z_R=(-80.,80.)
Z_REDUCER=(120.,415.)
Z_MOTOR=(415.,735.)
Z_TOOLABLE=950.
Z_CABLE_MAX=765.


def inv(a):
    return math.tan(a)-a


def unit(t):
    return np.array([np.cos(t),np.sin(t)])


@dataclass(frozen=True)
class Tooth:
    z:int
    tip:float
    root:float
    thinning:float
    fillet:float
    internal:bool

    @property
    def ref(self): return M*self.z/2
    @property
    def base(self): return self.ref*math.cos(ALPHA)
    @property
    def thickness(self): return math.pi*M/2-self.thinning
    @property
    def sector(self): return math.pi/self.z
    @property
    def kind(self): return -1 if self.internal else 1

    def alpha_at(self,r):
        return np.arccos(np.clip(self.base/np.asarray(r),0.,1.))

    def half_thickness_angle(self,r):
        p=self.alpha_at(r)
        return self.thickness/(2*self.ref)+self.kind*(inv(ALPHA)-(np.tan(p)-p))

    def at(self,r):
        return r*unit(self.half_thickness_angle(r))

    def blend(self):
        # Tangent normal into the tooth gap: s*sin(alpha_r)*e_r+cos(alpha_r)*e_theta.
        # The internal root is the outside of the gap, so its fillet centre is inward.
        want=self.root+self.kind*self.fillet
        def gap(r):
            p=float(self.alpha_at(r))
            return math.hypot(r+self.kind*self.fillet*math.sin(p),self.fillet*math.cos(p))-want
        lo,hi=(self.tip,self.root) if self.internal else (self.base,self.tip)
        r=brentq(gap,lo,hi,xtol=1e-11)
        angle=float(self.half_thickness_angle(r))
        p=float(self.alpha_at(r));v=self.at(r)
        n=self.kind*math.sin(p)*unit(angle)+math.cos(p)*unit(angle+math.pi/2)
        c=v+self.fillet*n
        end=c*self.root/np.linalg.norm(c)
        fangle=math.atan2(end[1],end[0])
        assert 0<self.half_thickness_angle(self.tip)<angle<fangle<self.sector
        assert abs(np.linalg.norm(c-v)-self.fillet)<1e-9
        assert abs(np.linalg.norm(c-end)-self.fillet)<1e-9
        assert abs(np.dot(c-v,unit(angle)-self.kind*math.tan(p)*unit(angle+math.pi/2)))<1e-8
        assert abs(np.linalg.norm(end)-self.root)<1e-9
        return r,v,c,end

    def half_profile(self,density=1):
        """Angular interval 0..pi/z, from tooth centre tip to centre of tooth gap."""
        r,start,c,end=self.blend()
        rt=self.tip
        tip_end=float(self.half_thickness_angle(rt))
        tip=(rt*unit(np.linspace(0,tip_end,24*density+1))).T
        t1,t2=[math.sqrt(max(0,x*x-self.base*self.base)) for x in (rt,r)]
        rr=np.hypot(self.base,np.linspace(t1,t2,96*density+1))
        involute=(rr*unit(self.half_thickness_angle(rr))).T
        p,q=[math.atan2((x-c)[1],(x-c)[0]) for x in (start,end)]
        delta=math.atan2(math.sin(q-p),math.cos(q-p))
        arc=c+(self.fillet*unit(np.linspace(p,p+delta,64*density+1))).T
        assert np.linalg.norm(arc[0]-involute[-1])<1e-7 and np.linalg.norm(arc[-1]-end)<1e-7
        root=(self.root*unit(np.linspace(math.atan2(end[1],end[0]),self.sector,24*density+1))).T
        xy=np.concatenate([tip,involute[1:],arc[1:],root[1:]])
        polar=np.arctan2(xy[:,1],xy[:,0])
        assert (np.diff(polar)>0).all()
        return xy

    def sector_profile(self,density=1):
        half=self.half_profile(density)
        return np.vstack((half[:0:-1]*[1,-1],half))

    def all_points(self,density=1,indices=None):
        tooth=self.sector_profile(density)[:-1]
        ids=range(self.z) if indices is None else indices
        return np.vstack([rotate(tooth,2*math.pi*j/self.z) for j in ids])

    def report(self):
        r,v,c,q=self.blend()
        return dict(z=self.z,module_mm=M,pressure_angle_deg=math.degrees(ALPHA),reference_radius_mm=self.ref,
            base_diameter_mm=2*self.base,pitch_diameter_mm=2*self.ref,tip_diameter_mm=2*self.tip,
            root_diameter_mm=2*self.root,upper_involute_end_radius_mm=r,
            pitch_tooth_thickness_mm=self.thickness,tooth_thinning_mm=self.thinning,
            tip_tooth_chord_mm=2*self.tip*math.sin(float(self.half_thickness_angle(self.tip))),
            nominal_tangent_fillet_radius_mm=self.fillet,positive_flank_root_circle_center_mm=c.tolist(),
            tangent_to_involute_mm=v.tolist(),tangent_to_root_mm=q.tolist(),
            remaining_root_valley_arc_mm=2*self.root*(self.sector-math.atan2(q[1],q[0])))


PINION=Tooth(24,208.,172.,.46,9.,False)
RING=Tooth(180,1426.4,1460.,.22,5.,True)


def rotate(points,theta):
    c,s=math.cos(theta),math.sin(theta)
    return points @ np.array([[c,s],[-s,c]])


def aw(a):
    return math.acos((RING.base-PINION.base)/a)


def backlash(a,j_ref=J0):
    return j_ref*a/A0-2*a*(inv(aw(a))-inv(ALPHA))


def path(a,rap=PINION.tip,rar=RING.tip):
    ap=aw(a);base_step=math.pi*M*math.cos(ALPHA)
    u=a*math.sin(ap)
    start=math.sqrt(rar**2-RING.base**2)-u
    end=math.sqrt(rap**2-PINION.base**2)
    assert 0<start<end
    # u, start and end are roll lengths, not polar radii.
    return dict(a_mm=a,alpha_deg=math.degrees(ap),base_pitch_mm=base_step,contact_length_mm=end-start,
        transverse_contact_ratio=(end-start)/base_step,pinion_contact_start_roll_mm=start,pinion_contact_end_roll_mm=end,
        pinion_min_active_radius_mm=math.hypot(PINION.base,start),
        ring_max_active_radius_mm=math.hypot(RING.base,end+u),pitch_offset_roll_mm=u)


def tolerance_budget():
    # Differential growth refers to wheel and pinion relative to the hub material datum,
    # and common uniform expansion does not count as a first-order center error.
    delta_t=15.
    alpha=12e-6
    thermal=alpha*(PINION.ref+RING.ref)*delta_t
    loaded=.06
    other=.02
    a_dynamic=thermal+loaded+other
    uncertainty_j=.03
    minj,maxj=math.inf,-math.inf
    interval=[]
    for cold,travel,j_meas in itertools.product((-COLD_CENTER_TOL,COLD_CENTER_TOL),(-a_dynamic,a_dynamic),COLD_BACKLASH):
        ac=A0+cold
        # Reconstruct from the actual measured backlash at its cold center;
        # avoid counting the same cold runout/tooth thickness twice.
        j_ref=(j_meas+2*ac*(inv(aw(ac))-inv(ALPHA)))*A0/ac
        j=backlash(ac+travel,j_ref)
        minj=min(minj,j-uncertainty_j)
        maxj=max(maxj,j+uncertainty_j)
        interval.append(dict(cold_effective_a_mm=ac,j_measured_mm=j_meas,net_extra_center_mm=travel,
            mean_kinematic_backlash_mm=j))
    worst_a=COLD_CENTER_TOL+a_dynamic
    pairs=[path(A0+shift,PINION.tip+rp,RING.tip+rr) for shift,rp,rr in itertools.product(
        (-worst_a,worst_a),(-RADIUS_TOL,RADIUS_TOL),(-RADIUS_TOL,RADIUS_TOL))]
    form_p=PINION.blend()[0];form_r=RING.blend()[0]
    pclear=min(x['pinion_min_active_radius_mm']-form_p-FORM_TOL for x in pairs)
    rclear=min(form_r-FORM_TOL-x['ring_max_active_radius_mm'] for x in pairs)
    clear1=RING.root-(A0+PINION.tip)-worst_a-2*RADIUS_TOL
    clear2=RING.tip-(A0+PINION.root)-worst_a-2*RADIUS_TOL
    rwork_min=(A0-worst_a)/A0*RING.ref
    g_deg=math.degrees(maxj/rwork_min)
    reducer_out_arcmin=2.
    reducer_deg=reducer_out_arcmin/60/(RING.z/PINION.z)
    return dict(nominal=path(A0),thermal_differential_to_hub_K=delta_t,assumed_steel_CTE_per_K=alpha,
        thermal_equivalent_center_change_mm=thermal,incremental_loaded_center_change_limit_mm=loaded,
        incremental_other_center_limit_mm=other,incremental_total_center_limit_mm=a_dynamic,
        cold_center_tolerance_mm=COLD_CENTER_TOL,net_all_geometry_center_offset_mm=worst_a,
        cold_backlash_tangential_target_mm=J0,cold_backlash_acceptance_mm=list(COLD_BACKLASH),
        cold_acceptance_measured_per_drive=True,additional_tangential_allowance_mm=uncertainty_j,
        operating_tangential_backlash_interval_mm=[minj,maxj],corners=interval,
        tightest_pinion_tip_ring_root_clearance_mm=clear1,tightest_ring_tip_pinion_root_clearance_mm=clear2,
        minimum_contact_ratio=min(v['transverse_contact_ratio'] for v in pairs),
        minimum_pinion_open_involute_margin_mm=pclear,minimum_ring_open_involute_margin_mm=rclear,
        least_ring_working_radius_mm=rwork_min,worst_gear_reversal_travel_deg=g_deg,
        max_reducer_output_lost_motion_arcmin=reducer_out_arcmin,reducer_at_blade_deg=reducer_deg,
        bounded_total_reversal_travel_deg=g_deg+reducer_deg,
        limits=dict(minimum_operational_backlash_mm=.25,minimum_contact_ratio=1.5,minimum_root_clearance_mm=3.,
                    maximum_geometric_reversal_travel_deg=.05),mesh_tolerance_corners=pairs)


def sweep_once(a,density,phases,j_operating):
    # Polar independent check: ring hole is star-shaped and a repeated tooth period.
    pp=PINION.all_points(density)
    rr=RING.half_profile(density)
    theta_r=np.arctan2(rr[:,1],rr[:,0]);radii=np.linalg.norm(rr,axis=1)
    tau=2*math.pi/RING.z
    zratio=PINION.z/RING.z
    w_p=PINION.ref*a/A0
    delta_face=j_operating/(2*w_p)
    worst={}
    for name,offset in [('centered',0.),('positive_flank',delta_face),('negative_flank',-delta_face),('wrong_tooth_phase',math.pi/PINION.z)]:
        records=[]
        samples=1 if name=='wrong_tooth_phase' else phases
        for p in np.linspace(0,2*math.pi/PINION.z,samples):
            v=rotate(pp,p+offset)+[a,0.]
            ring_theta=zratio*p-math.pi/RING.z
            angle=np.arctan2(v[:,1],v[:,0])-ring_theta
            normalized=abs((angle+tau/2)%tau-tau/2)
            rmax=np.interp(normalized,theta_r,radii)
            minimum=float((rmax-np.linalg.norm(v,axis=1)).min())
            records.append(minimum)
        worst[name]=dict(min_radial_difference_mm=min(records),max_of_phase_minimum_mm=max(records))
    return worst


def packaging(tol):
    mount=[[A0*math.cos(math.radians(g)),A0*math.sin(math.radians(g))] for g in AZ]
    retracted=A0-RETRACT
    adjust=1.25
    service_residual=1.5
    min_gap=RING.tip-(retracted+adjust+PINION.tip)-service_residual-2*RADIUS_TOL
    axial_error=5.
    hub_window_R_at_rear=1510.
    return dict(number_of_units=3,angles_ccw_from_right_deg=list(AZ),
        gear_pitch_centres_xy_mm=mount,installation_azimuth_deg_clockwise_from_top=[0,120,240],
        nominal_interaxis_distance_mm=A0*math.sqrt(3),
        nominal_gear_center_distance_mm=A0,assembly_cartridge_radial_adjust_mm=[-adjust,adjust],
        service_radial_retraction_inward_mm=RETRACT,service_axial_pullout_mm=PULL,
        shaft_axis_relation_to_blade_axis='parallel',pinion_gear_box_diameter_max_mm=360.,
        user_fea_motor_stator_outer_diameter_mm=310.,motor_max_installed_body_diameter_mm=340.,
        local_service_tool_diameter_mm=2*R_EIN,minimum_service_inner_tip_gap_mm=min_gap,
        min_neighbor_tool_diameter_clearance_all_retracted_mm=retracted*math.sqrt(3)-2*R_EIN-2*(adjust+service_residual),
        ring_tooth_axial_z_mm=list(Z_R),pinion_tooth_axial_z_mm=list(Z_P),
        reducer_case_z_mm=list(Z_REDUCER),motor_body_z_mm=list(Z_MOTOR),connector_z_max_mm=Z_CABLE_MAX,
        per_direction_allowed_total_axial_error_mm=axial_error,
        minimum_axial_tooth_edge_margin_mm=(WIDTH_RING-WIDTH_PINION)/2-axial_error,
        minimum_ring_face_to_reducer_case_mm=Z_REDUCER[0]-Z_R[1]-axial_error,
        axial_after_pull_pinion_min_z_mm=Z_P[0]+PULL,
        minimum_axial_clearance_after_pullout_mm=Z_P[0]+PULL-Z_R[1]-axial_error,
        hub_rear_free_radius_required_mm=hub_window_R_at_rear,
        minimum_tool_outer_boundary_margin_mm=hub_window_R_at_rear-(A0+adjust+R_EIN+service_residual),
        minimum_hub_removable_cable_depth_mm=Z_TOOLABLE,
        minimum_service_depth_margin_mm=Z_TOOLABLE-(Z_CABLE_MAX+PULL),
        target_maximum_parallelism_deg=.02,
        lead_displacement_across_140mm_mm=140*math.tan(math.radians(.02)),
        central_plane_is_rolled=True,pinion_lead_crown_end_um_each_flank=60.,axial_end_face_chamfer_mm=.5,
        ring_gear_blank_outer_diameter_mm=2*RIM_OUT,root_rim_backing_mm=RIM_OUT-RING.root,
        outer_fixed_bearing_ring_shape_assumed_not_supplied=True,
        removable_cartridge_note='Drive-side keyed plate; radial service rails/jacks used only after unloading, seated and positively retained in operation.')


def load_screen(peak, Tol):
    torque=120000.
    K=1.5
    b_eff=125.
    E,nu=210000.,.3
    reduced_E=1/(2*(1-nu**2)/E)
    assert torque>=1.25*peak
    r_work=Tol['least_ring_working_radius_mm']
    Ft=torque*1000/r_work
    fr=Ft*math.tan(aw(A0+Tol['net_all_geometry_center_offset_mm']))
    Fn=math.hypot(Ft,fr)*K
    t_start=min(p['pinion_contact_start_roll_mm'] for p in Tol['mesh_tolerance_corners'])
    t_end=max(p['pinion_contact_end_roll_mm'] for p in Tol['mesh_tolerance_corners'])
    dmin=(RING.base-PINION.base)*math.tan(aw(A0-Tol['net_all_geometry_center_offset_mm']))
    dmax=(RING.base-PINION.base)*math.tan(aw(A0+Tol['net_all_geometry_center_offset_mm']))
    blendR=lambda p,d: p*(p+d)/d
    p_contact=lambda rho: math.sqrt(Fn*reduced_E/(math.pi*b_eff*rho))
    pinion_bending={}
    for name,g in [('pinion',PINION),('ring',RING)]:
        rf=g.blend()[0];s=2*rf*math.sin(float(g.half_thickness_angle(rf)))
        h=abs(g.tip-rf)
        bend=6*K*Ft*h/(b_eff*s*s)
        normal=K*fr/(b_eff*s)
        pinion_bending[name]=dict(root_form_tangency_radius_mm=rf,form_section_chord_mm=s,max_radial_lever_mm=h,
            simple_section_bending_MPa=bend,added_compression_magnitude_MPa=normal,
            nominal_section_sum_MPa=bend+normal)
    return dict(old_verified_G1_single_branch_peak_Nm=peak,default_branch_limit_for_gear_sizing_Nm=torque,
        ratio_to_old_peak=torque/peak,pitch_mesh_ratio=RING.z/PINION.z,reducer_ratio=RE,total_ratio=RE*RING.z/PINION.z,
        total_external_load_example_Nm=180000.,Ft_per_drive_N=Ft,Fr_per_drive_N=fr,contact_factored_normal_N=Fn,
        predesign_contact_load_factor=K,minimum_effective_loaded_face_for_screen_mm=b_eff,
        required_reducer_output_peak_torque_no_mesh_efficiency_assumed_Nm=torque/(RING.z/PINION.z),
        conservative_output_torque_interface_Nm=torque/(RING.z/PINION.z)*1.05,
        bearing_mesh_force_support_interface_factored_N=Fn,ring_rim_geometric_thickness_mm=RIM_OUT-RING.root,
        combined_modulus_MPa=reduced_E,nominal_pitch_line_Hertz_MPa=p_contact(blendR(PINION.ref*math.sin(ALPHA),(RING.ref-PINION.ref)*math.sin(ALPHA))),
        worst_all_mesh_force_at_one_pair_Hertz_MPa=p_contact(blendR(t_start,dmax)),
        unfactored_pair_coordinates_roll_mm=[t_start,t_end],form_bending_screen=pinion_bending,
        root_notch_contact_pattern_rim_compliance_and_life_explicitly_unassessed=True,
        screen_not_ISO6336_rating=True)

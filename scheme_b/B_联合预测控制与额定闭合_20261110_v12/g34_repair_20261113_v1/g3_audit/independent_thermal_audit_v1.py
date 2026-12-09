"""Independent G3 audit: no import or execution of the submitted G3 solver.

The finite-volume operator is assembled through Kronecker incidence Laplacians;
the time check uses sparse BDF, rather than the submitted modal propagator.
"""
from pathlib import Path
import os
for name in ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
    os.environ[name] = "1"
import sys
sys.dont_write_bytecode = True
import csv, hashlib, json, math, datetime, platform
import numpy as np
import scipy
from scipy.sparse import diags, eye, kron, block_diag, coo_matrix, csc_matrix
from scipy.sparse.linalg import spsolve, splu
from scipy.sparse.csgraph import connected_components
from scipy.integrate import solve_ivp
from scipy.optimize import brentq, root

D34 = Path(__file__).resolve().parents[1]
ROOT = D34.parent
R34 = ROOT / "reports/g34_repair_20261113_v1"
E34 = ROOT / "evidence/g34_repair_20261113_v1"
OUT = R34 / "g3_independent_audit_v1.json"
MD = R34 / "g3_independent_audit_v1.md"
assert not OUT.exists() and not MD.exists(), "Refuse overwrite"
assert Path(os.environ["TEMP"]).is_relative_to(Path("E:/B_G34_20261113_v1"))

def read(p):
    return json.loads(Path(p).read_text(encoding="utf-8-sig"))

def digest(p):
    h = hashlib.sha256()
    with Path(p).open("rb") as f:
        for piece in iter(lambda: f.read(1048576), b""):
            h.update(piece)
    return h.hexdigest()

model = read(ROOT / "g2_em_repair_20261113_v1/G2_N38AH_verified_model.json")
contract = read(ROOT / "g2_em_repair_20261113_v1/electrical_unit_contract.json")
old = read(R34 / "g3_thermal_v1.json")
duty = read(R34 / "g3_envelopes_v1.json")
cap = read(D34 / "G3_AH_conditional_envelope_v2.json")
geo = model["geometric_export"]
rho = model["definition"]["materials"]["copper"]["density_kg_m3"]
sigma = model["definition"]["materials"]["copper"]["conductivity_S_m"]
alpha = .00393
ambient = 40.
resistance = geo["Rs_phase_20C_ohm"]
width, height, conductivity = .0066, .012, .4
lengths, contacts = [.18, .175], [480., 30.]
fractions = np.array(lengths) / sum(lengths)
external_C = np.array([geo["stator_steel_mass_kg"] * 460.,
    (geo["rotor_steel_mass_kg"] + geo["magnet_mass_kg"]) * 460., 12000.])
ext_edges = [(0, 1, 4.), (0, 2, 35.), (1, 2, 3.)]

checks = []
def check(name, passed, **detail):
    checks.append(dict(name=name, passed=bool(passed), **detail))

protected = read(E34 / "protected_G1_G2.json")["files"]
protected_before = {x["path"]: digest(x["path"]) for x in protected}
check("protected_11_selected_G1_G2_hashes_before", all(protected_before[x["path"]] == x["sha256"] for x in protected), count=len(protected))
source_hashes = [{"path": x["path"], "sha256": digest(x["path"]), "matches": digest(x["path"]) == x["sha256"]} for x in cap["sources"]]
check("v2_package_all_source_hashes", all(x["matches"] for x in source_hashes), count=len(source_hashes))

total_pack_volume = 3 * 24 * width * height * sum(lengths)
cu_mass = total_pack_volume * .5 * rho
resin_mass = total_pack_volume * .5 * 1200.
pack_C = cu_mass * 385. + resin_mass * 1100.
Rcalc = geo["phase_wire_length_m"] / (sigma * geo["wire_area_m2"])
cu = dict(copper_mass_from_packs_kg=cu_mass, copper_mass_G2_kg=geo["copper_mass_kg"],
    active_copper_mass_kg=cu_mass*fractions[0], end_copper_mass_kg=cu_mass*fractions[1],
    resin_mass_assumed_kg=resin_mass, all_pack_capacity_J_K=pack_C,
    R20_from_wire_ohm=Rcalc, R20_G2_ohm=resistance,
    active_R20_phase_ohm=resistance*fractions[0], end_R20_phase_ohm=resistance*fractions[1],
    R120_phase_ohm=resistance*(1+alpha*100), active_fraction=float(fractions[0]),
    copper20_rotating_W=resistance*3*80**2/2,
    copper20_canonical_hold_W=resistance*(80**2+40**2+40**2),
    copper120_rotating_or_balanced_hold_W=resistance*3*80**2/2*(1+alpha*100))
check("mass_resistance_and_end_turn_consistency", abs(cu_mass-geo["copper_mass_kg"])<1e-12 and abs(Rcalc-resistance)<1e-14 and abs(fractions[0]-.36/.71)<1e-14, **cu)
check("current_RMS_DC_total_heat_consistency", abs(cu["copper20_rotating_W"]-contract["copper_loss_rotating80A_20C_W"])<1e-9 and abs(cu["copper20_canonical_hold_W"]-contract["holding_total_copper20C_W"])<1e-9,
    rotate_phase_RMS_A=[80/math.sqrt(2)]*3, canonical_DC_absolute_A=[80,40,40],
    exact_G2_DC_A=contract["holding_Id0_Iq80_phase_DC_and_RMS_A"])

losses, peaks = [], []
for item in old["native_loss_sources"]:
    with Path(item["source"]).open(encoding="utf-8-sig", newline="") as f:
        all_rows = list(csv.DictReader(f))
    final = max(float(r["time_s"]) for r in all_rows)
    rows = [r for r in all_rows if float(r["time_s"]) >= final-.1-1e-9]
    times = np.array([float(r["time_s"]) for r in rows])
    stator = np.array([float(r["CoreLoss(Stator)"]) for r in rows])
    rotor = np.array([float(r["CoreLoss(RotorSteel)"])+float(r["SolidLoss"]) for r in rows])
    avg = lambda v: float(np.sum(np.diff(times)*(v[1:]+v[:-1])*.5)/(times[-1]-times[0]))
    losses.append([avg(stator),avg(rotor),10.])
    peaks.append([float(stator.max()),float(rotor.max()),10.])
    check("native_mean_loss_T"+str(item["T_C"]), np.max(abs(np.array(losses[-1])-np.array([item[k] for k in ["stator_W","rotor_PM_W","mechanical_W"]])))<1e-10,
        final_cycle_duration_s=float(times[-1]-times[0]), samples=len(rows))
losses = np.asarray(losses)
source_max = np.max(np.asarray(peaks),axis=0)*1.05
check("native_sampled_noncu_source_envelope", np.max(abs(source_max-old["noncu_sampled_source_envelope_W"]))<1e-10,
    independent_W=source_max.tolist(), interpretation="Prescribed envelope in the conditional model; sampled endpoint maxima plus 5% are not a continuum or physical-source proof")

def one_pack(spacing, depth, contact, multiplicity):
    nx, ny = math.ceil(width/spacing), math.ceil(height/spacing)
    dx, dy = width/nx, height/ny
    # Incidence Laplacians: every edge contributes (T_i-T_j)^2 to dissipation.
    Dx = diags([-np.ones(nx-1), np.ones(nx-1)], [0,1], shape=(nx-1,nx),format="csc")
    Dy = diags([-np.ones(ny-1), np.ones(ny-1)], [0,1], shape=(ny-1,ny),format="csc")
    L = conductivity*depth*multiplicity*(dy/dx*kron(Dx.T@Dx,eye(ny)) + dx/dy*kron(eye(nx),Dy.T@Dy))
    gx = contact*depth*dy*multiplicity/(1+contact*dx/(2*conductivity))
    gy = contact*depth*dx*multiplicity/(1+contact*dy/(2*conductivity))
    boundary = np.zeros((nx,ny))
    boundary[0,:] += gx; boundary[-1,:] += gx
    boundary[:,0] += gy; boundary[:,-1] += gy
    b = boundary.ravel()
    heatcap = dx*dy*depth*multiplicity*(.5*rho*385.+.5*1200.*1100.)
    return csc_matrix(L+diags(b)), b, np.full(nx*ny,heatcap), [nx,ny,dx,dy]

def network(spacing,cooling,aggregate=False):
    phases = 1 if aggregate else 3
    mult = 72 if aggregate else 24
    packs = [one_pack(spacing,l,h,mult) for _ in range(phases) for l,h in zip(lengths,contacts)]
    sizes = [len(p[1]) for p in packs]
    offsets = np.r_[0,np.cumsum(sizes)]
    n = int(offsets[-1]); N=n+3
    base = block_diag([p[0] for p in packs]+[csc_matrix((3,3))],format="csc")
    b = np.concatenate([p[1] for p in packs])
    rr = np.r_[np.arange(n),np.full(n,n),[n,n+1,n,n+2,n+1,n+2],[n,n+1,n+2]]
    cc = np.r_[np.full(n,n),np.arange(n),[n+1,n,n+2,n,n+2,n+1],[n,n+1,n+2]]
    vv = np.r_[-b,-b,[-4.,-4.,-35.,-35.,-3.,-3.],[b.sum()+39.,7.,38.+24*cooling]]
    K = (base+coo_matrix((vv,(rr,cc)),shape=(N,N))).tocsc()
    C = np.r_[np.concatenate([p[2] for p in packs]),external_C]
    return K,C,[slice(int(offsets[i]),int(offsets[i+1])) for i in range(len(packs))],packs

def copper20(slices, currents, N, aggregate=False):
    q = np.zeros(N)
    for p,I in enumerate(currents):
        for j,f in enumerate(fractions):
            sl = slices[2*p+j]
            q[sl] = resistance*I*I*f*(3 if aggregate else 1)/(sl.stop-sl.start)
    return q

K,C,sl,packs = network(.00015,.5)
off = K-diags(K.diagonal())
row_sum = np.asarray(K.sum(axis=1)).ravel()
graph = off.copy(); graph.data=np.ones_like(graph.data)
components = connected_components(graph, directed=False,return_labels=False)
symerr = float(abs(K-K.T).max())
check("K_C_positive_substochastic_conditions", C.min()>0 and np.max(off.data)<=0 and row_sum.min()>-1e-9 and symerr<1e-12 and components==1 and row_sum[-1]>0,
    nodes=K.shape[0], minimum_C_J_K=float(C.min()), minimum_row_sum_W_K=float(row_sum.min()),
    maximum_offdiagonal_W_K=float(off.data.max()), symmetry_error=symerr, connected_components=int(components),
    sink_anchor_W_K=float(row_sum[-1]), actual_grid=packs[0][3],
    proof="Connected undirected positive-conductance graph with one positive ambient anchor => K SPD. C>0 => -C^-1 K Metzler with nonpositive row sums => positive substochastic semigroup.")
check("capacity_assembly_consistency", abs(C[:-3].sum()-pack_C)<1e-8, assembled_pack_capacity_J_K=float(C[:-3].sum()))

q20 = copper20(sl,[80/math.sqrt(2)]*3,len(C))
slopes = (losses[1]-losses[0])/100*1.2
native = q20*(1+alpha*20)
native[-3:] += (losses[0]+(losses[1]-losses[0])*.2)*1.2
coupling = coo_matrix((slopes,(np.arange(len(C)-3,len(C)),np.full(3,len(C)-2))),shape=K.shape).tocsc()
steady_operator = K-diags(alpha*q20)-coupling
theta = spsolve(steady_operator,native)
stored = next(x for x in old["rows"] if x["spacing_m"]==.00015 and x["cooling"]==.5 and x["mode"]=="rotate" and x["noncu_multiplier"]==1.2)
steady_delta = abs(40+theta.max()-stored["steady"]["winding_hotspot_C"])
check("independent_sparse_steady_match", steady_delta<1e-7,
    hotspot_C=float(40+theta.max()), recorded_C=stored["steady"]["winding_hotspot_C"], difference_C=float(steady_delta),
    residual_W=float(np.max(abs(steady_operator@theta-native))),
    driver="Rcu uses each local copper cell; loss interpolation uses common rotor/PM node; Ta=40C is boundary temperature")

# Independently rederive the Robin separation solution and close its external
# energy balances as three nonlinear equations (not the submitted linear closure).
def robin_response(depth,contact,I,count):
    arrays=[]
    for half in [width/2,height/2]:
        beta=contact*half/conductivity
        roots=np.array([brentq(lambda z:z*math.tan(z)-beta,n*math.pi+1e-9,n*math.pi+math.pi/2-1e-9,xtol=1e-13) for n in range(count)])
        wave=roots/half
        integ=2*np.sin(roots)/wave
        norm=half+np.sin(2*roots)/(2*wave)
        arrays.append((wave,integ,norm))
    power=resistance*I*I*depth/sum(lengths)
    q=power/(24*width*height*depth)
    (wx,ix,nx),(wy,iy,ny)=arrays
    eigen=conductivity*(wx[:,None]**2+wy[None,:]**2)-alpha*q
    assert eigen.min()>0
    coeff=ix[:,None]*iy[None,:]/(nx[:,None]*ny[None,:])/eigen
    average=float(np.sum(coeff*ix[:,None]*iy[None,:])/(width*height))
    center=float(coeff.sum())
    return dict(power=power,q=q,average=average,center=center)

def continuum(count):
    pp=[robin_response(l,h,80/math.sqrt(2),count) for l,h in zip(lengths,contacts)]*3
    ext=np.array([[39.,-4.,-35.],[-4.,7.,-3.],[-35.,-3.,50.]])
    def balances(x):
        heat=sum(p["power"]*(1+alpha*(ambient+x[0]-20))*(1+alpha*p["q"]*p["average"]) for p in pp)
        noncu=(losses[0]+(losses[1]-losses[0])*(ambient+x[1]-20)/100)*1.2
        return ext@x-noncu-np.array([heat,0,0])
    sol=root(balances,[53,48,40],tol=1e-11)
    assert sol.success and np.max(abs(balances(sol.x)))<1e-7
    centers=[ambient+sol.x[0]+p["q"]*(1+alpha*(ambient+sol.x[0]-20))*p["center"] for p in pp]
    return dict(hotspot_C=float(max(centers)),external_C=(ambient+sol.x).tolist(),count=count)

robin=[continuum(96),continuum(192)]
oldana=next(x for x in old["independent_checks"] if x["cooling"]==.5 and x["mode"]=="rotate" and x["scale"]==1.2)
check("independent_Robin_rederivation", abs(robin[-1]["hotspot_C"]-oldana["analytic"]["hotspot_C"])<1e-6 and abs(robin[1]["hotspot_C"]-robin[0]["hotspot_C"])<1e-5,
    independent=robin, recorded_C=oldana["analytic"]["hotspot_C"],
    FVM_vs_continuum_C=float(40+theta.max()-robin[-1]["hotspot_C"]))

qhold=copper20(sl,[80,40,40],len(C))*(1+alpha*100)
hold=spsolve(K,qhold)
limit=80*math.sqrt(79/hold.max())
check("canonical_hold_and_balanced_fixed_angle_limit", abs(limit-cap["zero_speed_unknown_electrical_angle_continuous_Iq_conservative_A"])<1e-7,
    Iq_A=float(limit), constant_R120_at80_hotspot_C=float(40+hold.max()),
    reason="Three identical phase subnetworks couple through their common stator node. At fixed balanced angle total copper source is constant, so all external temperatures are angle independent; each phase's local increment is maximized at its own 80A peak. This is the canonical 80/40/40 case up to phase permutation.")
mean=q20*(1+alpha*100)
mean[-3:]+=source_max*1.2
osc=np.zeros(len(C),complex)
for p,delta in enumerate([0,-2*math.pi/3,2*math.pi/3]):
    for part in sl[2*p:2*p+2]:
        osc[part]=mean[part]*complex(math.cos(2*delta),math.sin(2*delta))
dc=spsolve(K,mean)
amp=abs(spsolve(K+diags(1j*2*math.pi*20*C),osc))
rotation_upper=float(40+np.max(dc+amp))
check("rotation_harmonic_and_cold_start_dominance", abs(rotation_upper-cap["continuous_rotation_cold_upper_C"])<1e-7 and np.min(dc-amp)>0,
    maximum_C=rotation_upper, amplitude_C=float(amp.max()),
    minimum_periodic_temperature_C=float(40+np.min(dc-amp)),
    cold_start_proof="Any electrical phase has positive periodic temperature rise dc-amplitude>0; cold Ta state lies componentwise below that periodic state. Positive semigroup plus first-exit source comparison bounds cold startup by periodic dc+amplitude.")

def single_cycle(spacing):
    Km,Cm,slices,_=network(spacing,.5,aggregate=True)
    qbase=copper20(slices,[80],len(Cm),aggregate=True)
    inv=1/Cm
    Aoff=-diags(inv)@Km
    loss_slope=(losses[1]-losses[0])/100*1.2
    derivative=coo_matrix((loss_slope*inv[-3:],(np.arange(len(Cm)-3,len(Cm)),np.full(3,len(Cm)-2))),shape=Km.shape).tocsc()
    Aon=Aoff+diags(alpha*qbase*inv)+derivative
    frozen=qbase*(1+alpha*100)
    frozen[-3:]+=source_max*1.2
    sample=np.r_[np.linspace(0,6,121),np.linspace(6,60,217)[1:]]
    def actual_on(t,T):
        power=qbase*(1+alpha*(T-20))
        power[-3:]+=(losses[0]+(losses[1]-losses[0])*(T[-2]-20)/100)*1.2
        return (-Km@(T-ambient)+power)*inv
    def frozen_on(t,T):
        return (-Km@(T-ambient)+frozen)*inv
    def off_rhs(t,T):
        return (Aoff@(T-ambient))
    runs=[]
    for name,rhs,jac in [("actual_local_R_T",actual_on,Aon),("frozen_R120_prescribed_upper",frozen_on,Aoff)]:
        start=np.full(len(Cm),100.)
        a=solve_ivp(rhs,[0,6],start,method="BDF",jac=jac,rtol=1e-9,atol=1e-9,max_step=.25,dense_output=True)
        assert a.success,a.message
        b=solve_ivp(off_rhs,[6,60],a.y[:,-1],method="BDF",jac=Aoff,rtol=1e-9,atol=1e-9,max_step=.5,dense_output=True)
        assert b.success,b.message
        sampled=np.column_stack([a.sol(t) if t<=6 else b.sol(t) for t in sample])
        runs.append((name,sampled,dict(nfev=a.nfev+b.nfev,nlu=a.nlu+b.nlu,accepted_internal_steps=len(a.t)+len(b.t)-2)))
    actual,upper=runs[0][1],runs[1][1]
    reference=next(x for x in duty["rows"] if x["spacing_m"]==spacing and x["cooling"]==.5 and x["mode"]=="rotate" and x["step_s"]==.5)
    row=dict(spacing_m=spacing,nodes=len(Cm),initial_C=100.,on_s=6.,rest_s=54.,
        actual_peak_C=float(actual.max()),frozen_upper_peak_C=float(upper.max()),
        minimum_upper_minus_actual_C=float(np.min(upper-actual)),minimum_actual_C=float(actual.min()),
        PM_temperature_range_C=[float(actual[-2].min()),float(actual[-2].max())],
        recorded_all_cycles_bound_C=reference["uniform100C_start_all_cycles_upper_C"],
        all_cycle_bound_minus_independent_actual_peak_C=float(reference["uniform100C_start_all_cycles_upper_C"]-actual.max()),
        actual_stats=runs[0][2],upper_stats=runs[1][2],
        scope="One independently integrated ON/REST cycle; all-three-phase80A source is a conservative mathematical envelope, not a physical balanced current vector. Does not independently simulate infinitely many cycles.")
    check("independent_BDF_local_R_T_cycle_"+str(spacing), actual.max()<120 and np.min(upper-actual)>-2e-6 and reference["uniform100C_start_all_cycles_upper_C"]>actual.max() and actual[-2].min()>=20 and actual[-2].max()<=120, **row)
    return row

transient=[single_cycle(.0006),single_cycle(.0003)]
check("independent_BDF_spatial_comparison", abs(transient[0]["actual_peak_C"]-transient[1]["actual_peak_C"])<1., difference_peak_C=abs(transient[0]["actual_peak_C"]-transient[1]["actual_peak_C"]))

check("submitted_all_scenario_numerical_checks", all(x["passed"] for x in old["refinements"]+old["independent_checks"]+duty["refinement"]),
    steady_spatial_cases=len(old["refinements"]), Robin_cases=len(old["independent_checks"]), duty_refinement_cases=len(duty["refinement"]),
    maximum_steady_mesh_delta_C=max(x["delta_C"] for x in old["refinements"]),
    maximum_Robin_rise_relative_error=max(x["maximum_rise_relative_difference"] for x in old["independent_checks"]),
    maximum_duty_mesh_delta_C=max(x["space_delta_C"] for x in duty["refinement"]),
    maximum_duty_step_bound_delta_C=max(x["step_delta_C"] for x in duty["refinement"]),
    maximum_BE_modal_comparison_C=max(x["BE_vs_exact_C"] for x in duty["refinement"]))
check("negative_80A_hold_result_preserved", not cap["zero_speed80A_continuous_all_cooling_pass"] and not old["holding80_all_cases_below_assumed_limit"], independent_worst_cold_constant_R120_C=float(40+hold.max()))
check("real_rating_and_G4_remain_false", cap["G3_real_thermal_rating_pass"] is False and cap["G4_joint_validation_pass"] is False)
protected_after={x["path"]:digest(x["path"]) for x in protected}
check("protected_11_selected_G1_G2_hashes_after", protected_before==protected_after, count=len(protected_after),
    scope="Selected protected files plus package inputs only; this audit did not rehash the complete frozen9045-file G2 tree")

notes=[
    dict(id="G3-A01",severity="CONSUMER_AMBIGUITY",finding="v2 top-level balanced fixed-angle limit is76.082A, but inherited ratings still calls60.814A unknown_angle_hold; the earlier stage certificate and prose point to v1.",required_disposition="Keep v1/v2 immutable; publish new version that names generic independent-phase bound separately and adds balanced fixed-angle rows with source provenance."),
    dict(id="G3-A02",severity="BOUNDARY",finding="The1.05 times two-temperature sampled noncu maxima is not a proof that unsampled time peaks, arbitrary temperature states, starts/stops, speed, PWM or another design lie below it.",required_disposition="Use it only as a named prescribed source assumption at80A/200rpm; keep500rpm/M_new and real thermal-rating gates closed until separate evidence exists."),
    dict(id="G3-A03",severity="NUMERICAL_SCOPE",finding="The maximum-principle certificate is exact for the stated discrete K/C model;1C mesh/step checks are numerical convergence evidence and do not prove a continuum discretization-error enclosure.",required_disposition="State discrete-space conditional bound; do not label the mesh check as a rigorous continuum or hardware certificate."),
    dict(id="G3-A04",severity="INDEPENDENCE_DISCLOSURE",finding="Submitted BE and exact orbit share modal eigenvectors/eigenvalues; they are two temporal formulas with common spectral implementation, not independent solver stacks.",required_disposition="Disclose the common spectral basis. This audit adds a separate Kronecker operator assembly and sparse BDF time path; it covers one cycle only."),
    dict(id="G3-A05",severity="MODEL_SCOPE",finding="Zero-loss54s REST and fixed-angle zero-speed hold are ideal named conditions. The sharper76.082A limit requires fixed balanced electrical angle; it does not by itself admit time-varying current-angle motion or arbitrary phase currents.",required_disposition="Carry named duty, fixed-angle and balanced-three-wire qualifications into consumers."),
]
proofs=[
    "For C dtheta/dt=-Ktheta+q, positive C and connected anchored conductance K imply E(t)=exp(-C^-1 K t)>=0 and E(t)1<=1. This is an infinity-norm contraction with positive order preservation.",
    "Before a first cell reaches120C, p20_i(t)[1+alpha(T_i-20)]<=p20_i(t)[1+alpha(120-20)] for alpha>0 and p20_i>=0. With the named noncu source dominance, Duhamel positivity bounds actual temperatures by the frozen-R120 comparison solution. A comparison bound strictly below120C rules out that first exit.",
    "For a periodic comparison solution z_p and uniform start100C, initial difference is componentwise<=delta1, delta=max(0,max(100-z_p(0))). Then z(t)-z_p(t)=E(t)(z(0)-z_p(0))<=delta1. Consequently sup_t max z(t)<=periodic_global_upper+delta for every subsequent cycle.",
    "At any global thermal maximum, -C^-1 Ktheta<=0, so its upper Dini derivative is<=max_i(q_i/C_i). Sampled global maximum plus that rate times sampling interval bounds intersample global maxima. OFF global maxima cannot increase when q=0. The submitted padding is conservative for the named nonnegative frozen source.",
    "The rotating frozen source has DC plus20Hz heat harmonics. The computed dc-amplitude is positive in every component, so ambient initial conditions lie below a periodic trajectory for every harmonic phase. This supplies the omitted explicit cold-start comparison premise.",
]
fallacies=["Simpson's paradox","Ecological fallacy","Berkson's paradox","Collider bias","Base rate neglect","Regression to the mean","Survivorship bias","Look-elsewhere effect","Garden of forking paths","Correlation versus causation","Reverse causality"]
report=dict(material_passport=dict(origin_skill="academic-research-suite/experiment-agent",origin_mode="validate/reproducibility",verification_status="ANALYZED_WITH_INDEPENDENT_REIMPLEMENTATION",version_label="g3_independent_audit_v1",source_authority="frozen local hypothetical model and numerical records",permitted_use="finite-domain conditional discrete thermal-model audit; no measured rating"),
    utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),status="COMPLETE_CONDITIONAL_MODEL_AUDIT_WITH_SCOPE_NOTES",
    all_independent_numeric_checks_pass=all(x["passed"] for x in checks),failed_checks=[x for x in checks if not x["passed"]],checks=checks,
    findings=notes,proofs=proofs,independence=dict(submitted_solver_imported=False,Maxwell_used=False,independent_assembly="Kronecker incidence Laplacians and Robin face elimination",time_solver="SciPy sparse BDF, independent of submitted modal propagator",shared_elements="Same frozen geometry, material assumptions, source records and governing equations; reviewer saw submitted code/results",coverage="Independent recomputation concentrates on weakest cooling and maximum noncu scale; all other scenario rows inspected but not individually rerun"),
    reproducibility=dict(classification="deterministic numerical experiment",method="independent implementation plus hash checks, not byte-identical rerun",verdict="INDEPENDENT_VALUES_WITHIN_REPORTED_NUMERICAL_ERROR",full_original_replay="NOT_ATTEMPTED to preserve immutable original outputs"),
    statistics=dict(inferential_tests_present=False,fallacy_coverage="11/11 reviewed; N/A as statistical tests",fallacy_scan=[dict(name=n,status="N/A",reason="Deterministic assumed-model simulation; no sampled-population or causal hardware inference is accepted") for n in fallacies]),
    environment=dict(python=sys.version,scipy=scipy.__version__,numpy=np.__version__,platform=platform.platform(),temp=os.environ["TEMP"],threads=1,script_path=str(Path(__file__).resolve()),script_sha256=digest(__file__)),
    source_hashes=source_hashes,source_model_design_id=model["design_id"],G3_real_thermal_rating_pass=False,G4_release_pass=False)
OUT.write_text(json.dumps(report,ensure_ascii=False,indent=2,allow_nan=False),encoding="utf-8")
summary="""## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: validate / reproducibility
- Verification Status: ANALYZED_WITH_INDEPENDENT_REIMPLEMENTATION
- Version Label: g3_independent_audit_v1
- Evidence: conditional discrete numerical model; no measured thermal rating

## Result

Independent numeric checks: {passed}/{total}; original solver modules were not imported or run. New assembly uses Kronecker incidence Laplacians; transient comparison uses sparse BDF. The separate Robin derivation reproduces the recorded continuum comparison. The weakest-cooling steady/harmonic bounds and mass, resistance, capacity and RMS/DC source accounting match.

At the stated weakest cooling, the independently calculated balanced fixed-angle continuous limit is {limit:.9f} A. The 80 A fixed-angle frozen-R120 comparison reaches {hold:.6f} C and its negative result remains retained. The 80 A/200 rpm cold rotating comparison upper is {rotation:.6f} C.

One independent 6 s ON + 54 s REST calculation from uniform100 C, with actual local R(T) and rotor/PM-temperature-driven endpoint loss interpolation, gives maximum {actual:.6f} C on the finer audit grid. It remains below both the separately integrated frozen-source solution and the recorded all-cycle bound {cycle:.6f} C. This one-cycle integration is additional numerical verification; the all-cycle conclusion rests on the explicit positive-substochastic comparison proof below.

## Proof audit

{proofs}

## Findings and limits

{notes}

The existing mesh and time results support convergence: maximum steady grid change {mesh:.8f} C, Robin rise relative discrepancy {robin:.9f}, duty grid change {dmesh:.8f} C, duty bound step change {dt:.8f} C. The temporal step change largely reflects conservative intersample padding; it is not a local-R(T) integration error estimate.

All 11 statistical fallacy categories were reviewed as N/A: these are deterministic simulations with named assumptions, not inferential tests. The original 9045-file frozen G2 tree was not rehashed by this audit; 11 protected selected G1/G2 files and all v2 package source hashes were checked. No original source or result was edited, no Maxwell process was opened, and no real thermal rating or G4 release was granted.

Structured results: `{out}`
""".format(passed=sum(x["passed"] for x in checks),total=len(checks),limit=limit,hold=40+hold.max(),rotation=rotation_upper,actual=transient[-1]["actual_peak_C"],cycle=transient[-1]["recorded_all_cycles_bound_C"],proofs="\n\n".join(str(i+1)+". "+p for i,p in enumerate(proofs)),notes="\n\n".join("- **"+x["id"]+" / "+x["severity"]+"**: "+x["finding"]+" "+x["required_disposition"] for x in notes),mesh=max(x["delta_C"] for x in old["refinements"]),robin=max(x["maximum_rise_relative_difference"] for x in old["independent_checks"]),dmesh=max(x["space_delta_C"] for x in duty["refinement"]),dt=max(x["step_delta_C"] for x in duty["refinement"]),out=OUT)
MD.write_text(summary,encoding="utf-8")
print(json.dumps(dict(status=report["status"],checks=len(checks),failed=len(report["failed_checks"]),report=str(OUT),independent_transient=transient),ensure_ascii=False),flush=True)
if report["failed_checks"]:
    raise SystemExit("Independent audit failed; retained in output JSON")

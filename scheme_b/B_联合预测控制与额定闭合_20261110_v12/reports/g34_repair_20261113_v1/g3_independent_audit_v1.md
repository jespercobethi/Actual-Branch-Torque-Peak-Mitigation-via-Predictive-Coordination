## Material Passport

- Origin Skill: academic-research-suite / experiment-agent
- Origin Mode: validate / reproducibility
- Verification Status: ANALYZED_WITH_INDEPENDENT_REIMPLEMENTATION
- Version Label: g3_independent_audit_v1
- Evidence: conditional discrete numerical model; no measured thermal rating

## Result

Independent numeric checks: 20/20; original solver modules were not imported or run. New assembly uses Kronecker incidence Laplacians; transient comparison uses sparse BDF. The separate Robin derivation reproduces the recorded continuum comparison. The weakest-cooling steady/harmonic bounds and mass, resistance, capacity and RMS/DC source accounting match.

At the stated weakest cooling, the independently calculated balanced fixed-angle continuous limit is 76.082099415 A. The 80 A fixed-angle frozen-R120 comparison reaches 127.345813 C and its negative result remains retained. The 80 A/200 rpm cold rotating comparison upper is 116.213237 C.

One independent 6 s ON + 54 s REST calculation from uniform100 C, with actual local R(T) and rotor/PM-temperature-driven endpoint loss interpolation, gives maximum 101.048475 C on the finer audit grid. It remains below both the separately integrated frozen-source solution and the recorded all-cycle bound 106.990499 C. This one-cycle integration is additional numerical verification; the all-cycle conclusion rests on the explicit positive-substochastic comparison proof below.

## Proof audit

1. For C dtheta/dt=-Ktheta+q, positive C and connected anchored conductance K imply E(t)=exp(-C^-1 K t)>=0 and E(t)1<=1. This is an infinity-norm contraction with positive order preservation.

2. Before a first cell reaches120C, p20_i(t)[1+alpha(T_i-20)]<=p20_i(t)[1+alpha(120-20)] for alpha>0 and p20_i>=0. With the named noncu source dominance, Duhamel positivity bounds actual temperatures by the frozen-R120 comparison solution. A comparison bound strictly below120C rules out that first exit.

3. For a periodic comparison solution z_p and uniform start100C, initial difference is componentwise<=delta1, delta=max(0,max(100-z_p(0))). Then z(t)-z_p(t)=E(t)(z(0)-z_p(0))<=delta1. Consequently sup_t max z(t)<=periodic_global_upper+delta for every subsequent cycle.

4. At any global thermal maximum, -C^-1 Ktheta<=0, so its upper Dini derivative is<=max_i(q_i/C_i). Sampled global maximum plus that rate times sampling interval bounds intersample global maxima. OFF global maxima cannot increase when q=0. The submitted padding is conservative for the named nonnegative frozen source.

5. The rotating frozen source has DC plus20Hz heat harmonics. The computed dc-amplitude is positive in every component, so ambient initial conditions lie below a periodic trajectory for every harmonic phase. This supplies the omitted explicit cold-start comparison premise.

## Findings and limits

- **G3-A01 / CONSUMER_AMBIGUITY**: v2 top-level balanced fixed-angle limit is76.082A, but inherited ratings still calls60.814A unknown_angle_hold; the earlier stage certificate and prose point to v1. Keep v1/v2 immutable; publish new version that names generic independent-phase bound separately and adds balanced fixed-angle rows with source provenance.

- **G3-A02 / BOUNDARY**: The1.05 times two-temperature sampled noncu maxima is not a proof that unsampled time peaks, arbitrary temperature states, starts/stops, speed, PWM or another design lie below it. Use it only as a named prescribed source assumption at80A/200rpm; keep500rpm/M_new and real thermal-rating gates closed until separate evidence exists.

- **G3-A03 / NUMERICAL_SCOPE**: The maximum-principle certificate is exact for the stated discrete K/C model;1C mesh/step checks are numerical convergence evidence and do not prove a continuum discretization-error enclosure. State discrete-space conditional bound; do not label the mesh check as a rigorous continuum or hardware certificate.

- **G3-A04 / INDEPENDENCE_DISCLOSURE**: Submitted BE and exact orbit share modal eigenvectors/eigenvalues; they are two temporal formulas with common spectral implementation, not independent solver stacks. Disclose the common spectral basis. This audit adds a separate Kronecker operator assembly and sparse BDF time path; it covers one cycle only.

- **G3-A05 / MODEL_SCOPE**: Zero-loss54s REST and fixed-angle zero-speed hold are ideal named conditions. The sharper76.082A limit requires fixed balanced electrical angle; it does not by itself admit time-varying current-angle motion or arbitrary phase currents. Carry named duty, fixed-angle and balanced-three-wire qualifications into consumers.

The existing mesh and time results support convergence: maximum steady grid change 0.00523881 C, Robin rise relative discrepancy 0.000115742, duty grid change 0.00126330 C, duty bound step change 0.09247903 C. The temporal step change largely reflects conservative intersample padding; it is not a local-R(T) integration error estimate.

All 11 statistical fallacy categories were reviewed as N/A: these are deterministic simulations with named assumptions, not inferential tests. The original 9045-file frozen G2 tree was not rehashed by this audit; 11 protected selected G1/G2 files and all v2 package source hashes were checked. No original source or result was edited, no Maxwell process was opened, and no real thermal rating or G4 release was granted.

Structured results: `D:\方案B：电机参数化设计与实际支路转矩峰值约束协调\B_联合预测控制与额定闭合_20261110_v12\reports\g34_repair_20261113_v1\g3_independent_audit_v1.json`

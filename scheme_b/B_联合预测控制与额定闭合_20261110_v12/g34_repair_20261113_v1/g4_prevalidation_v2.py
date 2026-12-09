from g34_common import *
assert guard()
original=D34/'g4_experiment_protocol_root_v1.json'
protocol=read(original)
target=D34/'g4_experiment_protocol_root_v2.json';assert not target.exists()
protocol.update(utc=utc(),version=2,previous_protocol=str(original),previous_protocol_sha256=sha(original),
                change_reason='Before any new D/C generation or control outcome: cover both declared cold and hot contexts during development/calibration')
protocol['temperatures'].update(development_C=[40.,100.],calibration_C=[40.,100.],
                repeated_temperature_scenarios_are_not_independent_tasks=True,
                primary_statistical_unit='Original exogenous task; repeated temperatures remain within-task scenarios')
protocol['tuning'].update(temperature_scenarios_C=[40.,100.],
                equal_gain_trials_per_motor_controller=3,development_trajectories=32*2*3*4,
                same_three_gain_trials_at_both_temperatures=True,
                objective_order=['no original task/physics failures in either temperature',
                                 'no original tracking gate harm in either temperature',
                                 'lowest predefined heavy branch peak aggregated over both declared scenarios',
                                 'lowest all-case RMSE aggregated over both declared scenarios'])
protocol['calibration'].update(temperature_scenarios_C=[40.,100.],independent_exogenous_tasks=24,
                              trajectories=24*2*4,temperature_conditioned_or_union_envelope='Freeze implementation before seeing validation/stress')
protocol['evidence'].update(preserved_output_budget_GiB=30,
        assumed_output_plan='Exogenous files stored once; full physical trace for formal runs; development retains independently recomputable states/control and failures, no duplicated fourfold exogenous data')
protocol['model_coverage'].update(negative_capacity_contract_coverage='Direct signed FE samples; no unvalidated mirror/extrapolation atIq=-80')
write(target,protocol)
overlay=dict(utc=utc(),status='THERMAL_RESOURCE_SCREEN_PROTOCOL_BEFORE_NEW_LOSS_DATA',
             phase_current_or_dq_coverage_A=83.,actual_R20_ratio_max=1.1,
             actual_rotor_b_max_Nm_s_rad=.0026,maximum_abs_rpm=500.,
             maximum_b_omega2_W=.0026*(500*3.141592653589793/30)**2,
             mechanical_source_model_envelope_W=10.,
             source_loss_screen='For each motor use native signed-speed/current/temperature source records, preserve sampled-source assumptions and interpolation scope',
             ambient_C=40.,worst_cooling_multiplier=.5,noncu_multiplier=1.2,
             named_cycle_on_s=6.,named_cycle_rest_s=54.,uniform_initial_temperature_C=[40.,100.],
             temperature_limit_C=120.,no_measured_certification=True,thermal_G4_release=False)
write(D34/'g3_g4_resource_overlay_protocol_v1.json',overlay)
pointer=D34/'g4_protocol_current.json';assert not pointer.exists()
write(pointer,dict(utc=utc(),protocol=str(target),sha256=sha(target),formal_release=False))
event('g4_root','V2_TWO_TEMPERATURE_CONTEXTS_REGISTERED',protocol=str(target),formal_generated=False)

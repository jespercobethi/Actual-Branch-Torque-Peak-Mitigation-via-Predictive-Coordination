from pathlib import Path
import json,re
ROOT=Path(__file__).resolve().parents[1]
fields=[]
def add(name,source,count=1):fields.append(dict(name=name,source=source,count=count))
for name,src in [('N','N'),('J','J'),('K','k'),('C','c'),('B','b'),('PSI','psi'),('LD','Ld'),('LQ','Lq'),('KT','Kt'),('IMAX','Imax'),('SLEW','slew')]:add(name,'P.'+src,3)
for name,src in [('JBETA','Jbeta'),('BBETA','bbeta'),('COMMON_WO','common_wo'),('COMMON_WC','common_wc'),('OBSERVER_WO','observer_bandwidth'),('POSITION_GAIN','position_gain'),('MAX_RATE','max_pitch_rate'),('GOV_GAIN','governor_gain'),('GOV_RECOVERY','governor_recovery'),('GOV_ACCEL','governor_accel'),('SHARE_W','share_weight'),('TORQUE_W','torque_weight'),('VELOCITY_W','velocity_weight'),('MOVE_W','move_weight'),('VELOCITY_SCALE','velocity_scale'),('USE_MOVEMENT','use_movement'),('USE_AW','use_antiwindup'),('POLES','p'),('UDC','Udc'),('KAW_I','Kaw_i')]:add(name,'P.'+src)
add('KP_I','P.Kp_i',3);add('KI_I','P.Ki_i',3)
for name in ['DT','JEQ','SCALE','ALPHA_OBS','MOM_GAIN','ALPHA_LOAD','BETA_WINDOW','SHAPE_DELAY','SHAPE_K','RESERVE_NMS','GUARD_REVERSE_RAD','NODES']:add(name,'derived.'+name)
for name,src in [('UTIL_START','util_start'),('UTIL_OFF','util_off'),('ACT_RAMP','activation_ramp_s'),('LIMIT','limit_Nm'),('GUARD_ERROR','guard.raw_error_deg'),('GUARD_UTIL','guard.load_utilization_max'),('VECTOR_TOL','diagnostics.vector_tolerance_Nm'),('TOTAL_TOL','diagnostics.total_tolerance_Nm'),('OUTPUT_TOL','diagnostics.output_tolerance_Nm')]:add(name,'o.'+src)
for name,src in [('TERM_OMEGA','terminal_omega'),('TERM_EXCESS_GAIN','terminal_excess_gain'),('TERM_BAND','terminal_band_rad'),('TERM_EXIT_MULT','terminal_exit_multiplier'),('TERM_RAMP','terminal_ramp'),('TERM_REF_TOL','terminal_ref_speed_tol'),('TERM_LAG','terminal_stopping_lag_s')]:add(name,'o.'+src)
states=[('INITIALIZED',1),('Z1',1),('Z2',1),('BETA_G',1),('VG',1),('AUTHORITY',1),('PREVIOUS_U',3),('OBSERVER_P',3),('OBSERVER_F',3),('TAU',3),('ELASTIC_LPF',3),('LOAD_LPF',1),('MODE',1),('ACTIVATION',1),('CREDIT',1),('STEP',1),('PREVIOUS_PRED',3),('EVER_HIGH',1),('TERM_ON',1),('TERM_BLEND',1)]
diagnostics=[('U',3),('TAUHAT',3),('VREF',1),('REQUEST',1),('TOTAL',1),('RHO',3),('SHORTFALL',1),('SLEW_RELAXED',3),('SUM_RESIDUAL',1),('BOUND_VIOLATION',1),('BETA_G',1),('AUTHORITY',1),('Z2',1),('PREDICTIONS',15),('CURRENT_EST_EXCESS',1),('CONTEXT',1),('RAW_ERROR_DEG',1),('SPEED_DEG_S',1),('SLOW_SUPPORT',1),('CAPACITY_SUM',1),('SLOW_UTIL',1),('CONSISTENCY',1),('VG',1),('ACCEL',1),('CANDIDATE_TOTAL',1),('BASE_TOTAL',1),('ACTIVATION',1),('VECTOR_INTERVENED',1),('TOTAL_INTERVENED',1),('VECTOR_MAX',1),('DELTA_U',3),('DELTA_TOTAL',1),('NOMINAL_EXCESS',1),('SATISFIED',1),('CHECKED_COUNT',1),('FAST_SUPPORT',1),('BASE_REQUEST',1),('NEW_REQUEST',1),('DAMPING',3),('SHAPE_DELAY_S',1),('SHAPED_TARGET',1),('CREDIT',1),('RAW_CAP_TOTAL',1),('BLADE_ACCEL',1),('BLADE_LOAD',1),('TAU_TERMINAL',3),('SOLVE_SECONDS',1)]
diagnostics.extend([('PREDICTOR_LOAD',1),('TERM_BLEND',1),('TERM_ACCEL',1),('TERM_REQUEST',1),('EVER_HIGH',1),('CREDIT_ACTIVE',1)])
header=['/* Generated from config/native_layout.json. No plant truth or future data. */','#ifndef G1_LAYOUT_H','#define G1_LAYOUT_H']
def emit(prefix,items):
    pos=0;out=[]
    for name,count in items:
        header.append(f'#define {prefix}_{name} {pos}');out.append(dict(name=name,start=pos,count=count));pos+=count
    header.append(f'#define {prefix}_COUNT {pos}');return out
param_layout=emit('PG',[(f['name'],f['count']) for f in fields]);state_layout=emit('ST',states);diag_layout=emit('DG',diagnostics)
header.append('#endif')
layout=dict(parameters=fields,parameter_layout=param_layout,state_layout=state_layout,diagnostic_layout=diag_layout,state_dynamic_tail='BETA_WINDOW past velocities then SHAPE_DELAY+1 prior capacity-clipped commands',node_count_supported=5,measurement_order=['theta[3]','omega[3]','id[3]','iq[3]','beta','beta_dot'])
(ROOT/'config/native_layout.json').write_text(json.dumps(layout,ensure_ascii=False,indent=2),encoding='utf-8')
(ROOT/'native/controller_layout.h').write_text('\n'.join(header)+'\n',encoding='utf-8')
print('native layout generated',sum(f['count'] for f in fields),sum(c for _,c in states),sum(c for _,c in diagnostics))

#ifndef B4_RUNTIME_API_H
#define B4_RUNTIME_API_H
#include <stddef.h>
#define B4_PARAMETER_COUNT 81
#define B4_PROPAGATOR_COUNT 450
#define B4_STATE_CAPACITY 512
#define B4_NUMERIC_DIAGNOSTICS 78
/* Single-threaded serial prototype; caller owns each state buffer.
   Initial state lengths are zero. Frames are:
   [theta1,omega1,id1,iq1, theta2,omega2,id2,iq2,
    theta3,omega3,id3,iq3, beta,beta_dot] in rad,rad/s,A.
   Reference is [raw angle rad,raw speed rad/s]. Received capacity is A.
   Constant parameter/propagator layout is config/handoff_layout.json.
   This interface is not an embedded hardware/interrupt safety certificate. */
#ifdef __cplusplus
extern "C" {
#endif
void b4_control_update(double*frame,double*reference,double*received_capacity,double*parameters,double*propagators,double*actor_state,size_t*actor_state_length,double*monitor_state,size_t*monitor_state_length,double*iq_reference,double*numeric_diagnostics,double*monitor_forecast);
void b4_current_update(double*frame,double*local_limited_iq_reference,double*parameters,double*integral_state,double dt,double physical_bus_voltage,double*applied_dq_voltage);
#ifdef __cplusplus
}
#endif
#endif

#ifndef G34_COENERGY_BACKEND_V1_H
#define G34_COENERGY_BACKEND_V1_H
#include <stdint.h>
#ifdef _WIN32
#define G4_API __declspec(dllexport)
#else
#define G4_API __attribute__((visibility("default")))
#endif
#ifdef __cplusplus
extern "C" {
#endif
/* Model config: center[2], scale[2], id/iq/Tpm/omega bounds[8],
   dq_norm_max, minimum_H, pole_pairs, Rs20, alpha_R (17 doubles).
   Terms are row-major int32: id exponent, iq exponent, harmonic, sin flag.
   Field: F, lambda_d/q, Hdd/Hdq/Hqq, Ftheta, lambda_theta_d/q,
          FTpm, lambda_Tpm_d/q (12 doubles).
   Electrical: field[12], did/dt, diq/dt, Te, Wmag, Pcu, Pe,
               dWmag/dt, Ptemperature, energy residual (21 doubles). */
G4_API const char *g4_last_error(void);
G4_API void *g4_model_create(int32_t,int32_t,const int32_t*,const double*,const double*,const double*);
G4_API void g4_model_destroy(void*);
G4_API int g4_field(const void*,const double*,double*);
G4_API int g4_electrical(const void*,const double*,double*);
/* Field input: id,iq,theta_e,Tpm,omega.
   Electrical input: id,iq,vd,vq,theta_e,Tpm,omega,Tpm_dot,Twinding. */
/* Plant config: J[3], b[3], N[3], k[3], c[3], Jbeta, bbeta, bus (18).
   Plant owns copies of all three models; no caller model lifetime dependency.
   Diagnostic: branch torque[3], Te[3], total stored energy, Pe, Pcu,
               viscous loss, load power, Ptemperature, dWmag, residual (14). */
G4_API void *g4_plant_create(const void*,const void*,const void*,const double*);
G4_API void g4_plant_destroy(void*);
G4_API int g4_rhs(const void*,const double*,const double*,double,const double*,const double*,const double*,double*,double*);
G4_API int g4_rk4(const void*,const double*,const double*,double,const double*,const double*,const double*,double,int32_t,double*);
typedef int (*G4Outer)(const double*,const double*,const double*,double*,void*);
typedef int (*G4Current)(const double*,const double*,double,double,double*,void*);
typedef struct {
 int32_t n,substeps; double dt;
 const double *reference,*speed,*noise,*load,*true_capacity,*received_capacity,*Tpm,*Twinding,*friction,*x0;
} G4Task;
typedef struct {
 double *state,*diagnostic,*requested,*applied,*voltage;
 int32_t completed_states,completed_steps,failure_index;
} G4Trace;
/* Arrays are row-major. Private task arrays are never passed to callbacks.
   The outer callback gets exactly current measured14/reference2/received3.
   Current callback gets current measured14/applied3/dt/physical bus only.
   Actual dq states are never clipped. Failed RK4 updates do not commit. */
G4_API int g4_run(const void*,const G4Task*,G4Outer,G4Current,void*,G4Trace*);
#ifdef __cplusplus
}
#endif
#endif

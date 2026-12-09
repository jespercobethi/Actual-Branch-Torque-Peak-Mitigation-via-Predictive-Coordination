"""Version2: separate winding/PM temperatures and explicit gauge limitations.

The mathematical v1 implementation is preserved. A supplied zero datum fixes
a convention; it never establishes a physically identified thermal potential.
"""
import math
import numpy as np
from g4_coenergy import CoenergyMap as _MapV1,fit_flux_potential as _fit_v1


class CoenergyMap(_MapV1):
    def electrical_rhs(self,current_A,voltage_V,theta_e,Tpm_C,omega_rad_s,Tpm_dot_C_s=0,*,Twinding_C=None):
        if Tpm_dot_C_s!=0:
            raise ValueError('VARIABLE_PM_TEMPERATURE_REQUIRES_INDEPENDENT_PHYSICAL_POTENTIAL_DATUM')
        Tw=Tpm_C if Twinding_C is None else float(Twinding_C)
        if not math.isfinite(Tw):raise ValueError('Invalid winding temperature')
        # v1 with Tdot=0 gives the complete constant-PM-temperature identity.
        out=super().electrical_rhs(current_A,voltage_V,theta_e,Tpm_C,omega_rad_s,0)
        if Tw!=Tpm_C:
            i=np.asarray(current_A,dtype=float);v=np.asarray(voltage_V,dtype=float)
            field=out['field'];R=self.Rs20*(1+self.alpha_R*(Tw-20))
            if R<=0:raise ValueError('NONPOSITIVE_WINDING_RESISTANCE')
            we=self.pole_pairs*omega_rad_s
            Jlambda=np.array([-field.lambda_dq_Wb[1],field.lambda_dq_Wb[0]])
            didt=np.linalg.solve(field.differential_H,v-R*i-we*Jlambda-we*field.lambda_theta_Wb)
            dflux=field.differential_H@didt+we*field.lambda_theta_Wb
            denergy=1.5*(i@dflux-field.F_theta_AWb*we)
            out.update(dcurrent_A_s=didt,copper_W=float(1.5*R*(i@i)),magnetic_denergy_W=float(denergy))
            out['energy_identity_residual_W']=out['electrical_W']-out['copper_W']-out['torque_Nm']*omega_rad_s-denergy
        out.update(winding_temperature_C=Tw,PM_temperature_C=float(Tpm_C),
                   uniform_temperature_assumed=Twinding_C is None,
                   temperature_energy_gauge_identified=False,
                   fully_coupled_electrothermal_validation=False)
        return out


def fit_flux_potential(template,samples,temperature_C,potential_datum=None):
    result=_fit_v1(template,samples,temperature_C,potential_datum)
    result.update(potential_gauge_fixed=potential_datum is not None,
                  temperature_energy_gauge_identified=False,
                  temperature_physical_datum_source=None,
                  note='A caller-chosen potential datum fixes gauge only. No physical temperature-dependent magnetic energy datum has been identified.')
    return result

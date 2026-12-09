"""Explicit outer-Iq hold contract over the validated fast nominal port."""
from g4_fast_ports_v1 import *


class HeldIqNominalPort(FastNominalActorPort):
    def __init__(self,*args,**kwargs):
        super().__init__(*args,**kwargs)
        self.port=dataclasses.replace(self.port,source_sha256=canonical_hash(dict(
            fast_port_source_sha256=self.port.source_sha256,hold_contract_sha256=sha(__file__))))

    def provenance(self):
        return dict(super().provenance(),outer_period_s=.001,current_period_s=.0001,
            nonlinear_Iq_inverse_evaluated_only_at_outer_update=True,
            inverse_angle_anchor='current measured rotor angle at the outer update',
            Iq_requested_zero_order_hold_for_10_physical_steps=True,
            current_loop_reinverts_held_torque=False,
            inner_step_precise_nominal_torque_tracking_claimed=False,
            actual_actuator_reference='held Iq request clipped by current true capability at every physical step',
            nominal_effective_torque_for_audit='Te_nom(0,Iq_applied,theta_measured_current,Tnom)*N',
            outer_raw_U_not_relabelled_as_effective_torque=True)

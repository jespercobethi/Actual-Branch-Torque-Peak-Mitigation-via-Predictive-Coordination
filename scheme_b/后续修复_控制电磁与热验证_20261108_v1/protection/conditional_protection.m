function [ref,state,event]=conditional_protection(y,requested,state,dt,limits)
% Named model only: latched controlled-zero-current action, NOT open-circuit
% inverter/discrete diode or DC-link protection. Actual current is never clipped.
if isempty(state),state=struct('timer',zeros(1,3),'tripped',false(1,3));end
I=hypot(y.id,y.iq);over=I>limits.actual_dq_trip_A;
state.timer=(state.timer+dt).*over;
new=~state.tripped&over&state.timer>=limits.trip_delay_s;
state.tripped=state.tripped|new;
mechanical=y.beta<limits.beta_min_rad||y.beta>limits.beta_max_rad||any(abs(y.omega)*30/pi>limits.motor_speed_limit_rpm);
ref=max(min(requested,limits.dq_reference_limit_A),-limits.dq_reference_limit_A);
ref(state.tripped)=0;if mechanical,ref(:)=0;end
event=struct('new_current_trip',new,'latched_current_trip',state.tripped,...
 'mechanical_limit_event',mechanical,'actual_measured_dq_A',I,...
 'force_task_failure',any(state.tripped)||mechanical,'action','controlled_zero_current_reference',...
 'current_state_clipped',false,'DC_link_or_freewheel_model_complete',false);
end

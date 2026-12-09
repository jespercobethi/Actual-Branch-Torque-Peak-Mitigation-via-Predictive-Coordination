function o=options(p)
o=g1e.options(p);o.terminal_omega=p.terminal_omega_rad_s;
o.terminal_excess_gain=p.terminal_excess_rate_gain_s_inv;
o.terminal_band_rad=p.terminal_angle_band_deg*pi/180;
o.terminal_exit_multiplier=p.terminal_exit_multiplier;o.terminal_ramp=p.terminal_blend_ramp_s;
o.terminal_ref_speed_tol=p.terminal_ref_speed_tolerance_rad_s;
o.terminal_support_fraction=p.terminal_support_consistency_fraction;
o.terminal_stopping_lag_s=p.terminal_stopping_lag_s;
end

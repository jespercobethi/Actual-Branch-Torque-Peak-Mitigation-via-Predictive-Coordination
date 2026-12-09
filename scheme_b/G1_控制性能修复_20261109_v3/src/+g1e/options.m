function o=options(p)
o=g1.options(p);o.blade_window_s=p.blade_velocity_windows_s;
o.blade_load_bandwidth=p.blade_load_bandwidth_rad_s;
o.util_off=p.activation_utilization_off;o.activation_ramp_s=p.activation_ramp_s;
o.credit_reserve_speed_deg_s=p.credit_reserve_speed_deg_s;
end

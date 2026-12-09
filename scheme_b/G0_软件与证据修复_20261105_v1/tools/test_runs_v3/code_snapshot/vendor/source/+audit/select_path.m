function cleanup=select_path(root,variant)
old=path;
addpath(fullfile(root,'legacy',variant,'01_motor_design'),'-begin');
addpath(fullfile(root,'legacy',variant,'02_control'),'-begin');
clear sim_three_motors current_loop_pi control_params motor_parameters adrc_step pi_step pmsm_dq_model
cleanup=onCleanup(@()path(old));
end

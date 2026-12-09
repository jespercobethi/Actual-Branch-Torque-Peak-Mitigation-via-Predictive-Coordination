function torque=energy_torque(varargin)
% Deliberate capability boundary; do not turn an accurate flux fit into a rating.
error('energyModel:TorqueUnvalidated','The frozen flux model failed torque consistency at3of4newMaxwell points. A validated angle-dependent torque capability is not exposed.');
torque=[]; %#ok<UNRCH>
end

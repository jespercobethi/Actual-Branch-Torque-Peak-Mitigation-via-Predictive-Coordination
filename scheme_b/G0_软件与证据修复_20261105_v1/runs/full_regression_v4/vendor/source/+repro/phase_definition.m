function def=phase_definition(label)
%PHASE_DEFINITION Explicit scientific identities, never inferred from row order.
label=char(label);
switch label
    case 'phase94'
        ids={'static_capacity_ladrc','dynamic_capacity_ladrc','observer_torque_pi_v1'};
        specs=[pair('primary',ids{2},ids{3}),pair('secondary',ids{2},ids{1})];
        seed=941999;pattern='batch_observer_pi_confirmation_*';
        definition='Frozen static, dynamic and v1 direct-torque PI; primary is dynamic minus v1.';
    case 'phase95'
        ids={'dynamic_capacity_ladrc','observer_torque_pi_v1','observer_torque_pi_v2_ext'};
        specs=[pair('primary',ids{1},ids{3}),pair('secondary',ids{1},ids{2}),pair('v2_minus_v1',ids{3},ids{2})];
        seed=951999;pattern='batch_phase95_confirmation_*';
        definition=['v2_ext has zero torque-error gains when selected Kp=Ki=0, but retains constraint back-calculation memory. ',...
            'It is not a memoryless pure capacity feedforward endpoint. Historical labels and results are preserved.'];
    case 'phase96'
        ids={'dynamic_capacity_ladrc','observer_torque_pi_v2_ext','capacity_feedforward_v3'};
        specs=[pair('primary',ids{1},ids{3}),pair('secondary_pure_minus_memory',ids{3},ids{2}),...
            pair('secondary_dynamic_minus_memory',ids{1},ids{2})];
        seed=961999;pattern='batch_phase96_confirmation_*';
        definition=['New independent pure memoryless capacity-feedforward version versus dynamic and historical v2_ext memory version. ',...
            'This phase is separate from N200 and Phase94/95; no sample pooling.'];
    otherwise
        error('repro:phaseLabel','Supported explicit labels are phase94, phase95 and phase96.');
end
def=struct('label',label,'ids',{ids},'specs',specs,'seed',seed,'replicates',2000,...
    'batchPattern',pattern,'definition',definition);
end
function p=pair(kind,a,b),p=struct('kind',kind,'methodA',a,'methodB',b);end

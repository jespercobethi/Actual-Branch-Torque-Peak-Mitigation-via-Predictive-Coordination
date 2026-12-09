function test_g0_core(outdir)
base=fileparts(fileparts(mfilename('fullpath')));root=fullfile(base,'work');addpath(fullfile(root,'matlab'));bweek4.setup();rows={};
if nargin<1,outdir=fullfile(base,'evidence');end
if ~isfolder(outdir),mkdir(outdir);end
p=jsondecode(fileread(fullfile(root,'config/protocol.json')));P=pitch.parameters();P=P.controller;
q=bweek4.output_diagnostics([80100 79000;100 0;0 -81000],80000,zeros(3,2),.02);
add('independent_raw_violation',q.nominal_excess_Nm==1000&&~q.nominal_satisfied);
q=bweek4.output_diagnostics(79000*ones(3,5),80000,2000*ones(3,5),.02);
add('margin_only_violation',q.nominal_satisfied&&~q.tightened_satisfied&&q.tightened_excess_Nm==1000);
q=bweek4.output_diagnostics(zeros(3,5),80000,1000*ones(3,5),.02);
add('finite_output_check',q.nominal_satisfied&&q.tightened_satisfied&&q.checked_inequalities==30);
q=bweek4.intervention_metrics([1;-1;0],zeros(3,1),1,.02,.02);
add('pure_differential_action',q.vector_intervened&&~q.total_intervened&&q.vector_difference_max_Nm==1);
q=bweek4.intervention_metrics([.02;0;0],zeros(3,1),1,.02,.02);add('strict_boundary_no_action',~q.vector_intervened&&~q.total_intervened);
q=bweek4.intervention_metrics(zeros(3,1),zeros(3,1),0,.02,.02);add('zero_action',~q.vector_intervened&&~q.total_intervened);
y=struct('beta',0,'beta_dot',0,'omega',zeros(1,3));ref=struct('beta',.08*pi/180);guard=p.guard;
q=bweek4.context(y,ref,P,zeros(1,3),0,[],P.Imax,guard);add('old_rule_stress',q.id==2&&q.task_block);
guard.raw_error_deg=.10;q=bweek4.context(y,ref,P,zeros(1,3),0,[],P.Imax,guard);add('configured_point08_limit10',q.id==1&&~q.task_block);
ref.beta=0;y.beta_dot=-(guard.reverse_speed_deg_s+.001)*pi/180;
q=bweek4.context(y,ref,P,zeros(1,3),0,[],P.Imax,guard);add('negative_speed_units',q.id==2&&q.task_block);
signature=bweek4.validate_calibration_contract(root,p);add('original_binding_valid',numel(signature)==64);
bad=p;bad.guard.raw_error_deg=.10;add('modified_guard_requires_calibration',throws(@()bweek4.validate_calibration_contract(root,bad),'bweek4:calibrationContract'));
bad=p;bad.nodes_s(2)=.006;add('modified_nodes_require_calibration',throws(@()bweek4.validate_calibration_contract(root,bad),'bweek4:calibrationContract'));
fixture=fullfile(outdir,'contract_fixture');if ~isfolder(fixture),mkdir(fixture);end
if ~isfolder(fullfile(fixture,'config')),mkdir(fullfile(fixture,'config'));end
for file={'context_calibration.json','week3_margin.json','calibration_contract.json'},copyfile(fullfile(root,'config',file{1}),fullfile(fixture,'config',file{1}));end
f=fullfile(fixture,'config/context_calibration.json');fid=fopen(f,'a');fprintf(fid,' ');fclose(fid);
add('modified_calibration_hash_rejected',throws(@()bweek4.validate_calibration_contract(fixture,p),'bweek4:calibrationContract'));
T=struct2table([rows{:}]);writetable(T,fullfile(outdir,'core_unit_checks.csv'));
bweek2.write_json(fullfile(outdir,'core_unit_checks.json'),struct('checks',height(T),'passed',sum(T.passed),'all_passed',all(T.passed),'matlab_version',version,'matlab_root',matlabroot));
disp(T);assert(all(T.passed),'g0:checks','Core checks failed');
 function add(name,ok),rows{end+1}=struct('check',name,'passed',logical(ok));end
end
function yes=throws(f,id)
yes=false;try,f();catch ME,yes=strcmp(ME.identifier,id);end
end

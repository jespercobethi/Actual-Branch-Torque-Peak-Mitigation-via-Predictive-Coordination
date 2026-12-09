function plan=phase_plan(runDir,label)
%PHASE_PLAN Declare every frozen supplemental input before manifest hashing.
runDir=char(runDir);def=repro.phase_definition(label);
required={'SUCCESS.txt','metadata.json','tests.csv','frozen_selection.mat','paired_configs.mat',...
    'paired_metrics.csv','method_summary.csv','paired_comparisons.csv','paired_data.mat',...
    'source_snapshot.zip','code_manifest.csv','sample_manifest.csv'};
paths=cellfun(@(x)fullfile(runDir,x),required,'UniformOutput',false);
assert(all(cellfun(@isfile,paths)),'repro:phaseSource','Missing required frozen supplemental input in %s.',runDir);
c=load(fullfile(runDir,'paired_configs.mat'),'jobs','labels','N','split');
f=load(fullfile(runDir,'frozen_selection.mat'),'ids','methods','selected');
assert(c.N==40&&numel(c.jobs)==120&&numel(c.labels)==120&&strcmp(c.split,[def.label '_test']),...
    'repro:phaseScope','Expected separate frozen N40, three-method test configuration set.');
assert(isequal(sort(string(f.ids(:))),sort(string(def.ids(:))))&&numel(f.methods)==3&&numel(f.selected)==3,...
    'repro:phaseMethods','Frozen selection identities disagree with the explicit phase definition.');
caseIDs=unique(string(cellfun(@(x)x.scenario.name,c.jobs,'UniformOutput',false)),'stable');
assert(numel(caseIDs)==c.N,'repro:phaseCases','Frozen configuration cases must be unique paired samples.');
b=dir(fullfile(runDir,def.batchPattern));b=b([b.isdir]);
assert(numel(b)==1,'repro:phaseBatch','Exactly one confirmation batch is required; training/validation batches are not consumed.');
batchDir=fullfile(b.folder,b.name);
batchFiles={'jobs.mat','metadata.json','DONE.txt','code_manifest.csv','source_snapshot.zip'};
batchPaths=cellfun(@(x)fullfile(batchDir,x),batchFiles,'UniformOutput',false);
assert(all(cellfun(@isfile,batchPaths)),'repro:phaseBatchSource','Missing frozen confirmation batch artifact.');
rowPaths=cell(numel(c.jobs),1);
for k=1:numel(c.jobs)
    regular=fullfile(batchDir,'rows',sprintf('task_%06d.mat',k));
    failed=fullfile(batchDir,'rows',sprintf('task_%06d_FAILED.mat',k));
    assert(xor(isfile(regular),isfile(failed)),'repro:phaseAtomic','Exactly one atomic row or explicit failed row is required for job %d.',k);
    if isfile(regular),rowPaths{k}=regular;else,rowPaths{k}=failed;end
end
optional={'failure_counts.csv','statistics_summary.mat','summary.mat','statistical_notes.txt',...
    'candidate_grid.csv','frozen_seed_manifest.csv','prefrozen_protocol_inputs.mat','selection.csv',...
    'selection_frozen_sha256.csv','prefrozen_sha256.csv','prefrozen_sha256_after.csv','source_freeze_verified.txt',...
    'method_definitions.csv','phase94_selection.mat','phase95_selection.mat','prior_frozen_selection.mat',...
    'training_configs.mat','validation_configs.mat',[def.label '_protocol.md'],...
    'main_process_native_failure.json','recovery_input_manifest.csv','raw_trajectory_sha256.csv',...
    'tests_before_recovery.csv','RECOVERY_FAILURE_first_attempt.txt'};
optionalPaths=cellfun(@(x)fullfile(runDir,x),optional,'UniformOutput',false);
optionalPaths=optionalPaths(cellfun(@isfile,optionalPaths));
paths=[paths batchPaths rowPaths' optionalPaths];
metadata=jsondecode(fileread(fullfile(runDir,'metadata.json')));
if isfield(metadata,'recovered')&&metadata.recovered
    assert(isfield(metadata,'recovery_script_snapshot')&&isfield(metadata,'recovery_script_sha256'),...
        'repro:recoveryProvenance','Recovered run must retain script snapshot and SHA-256.');
    recoveryManifest=repro.source_manifest({metadata.recovery_script_snapshot});
    assert(strcmp(recoveryManifest.sha256,metadata.recovery_script_sha256),...
        'repro:recoveryScriptSHA','Recovery script snapshot does not match recorded hash.');
    paths=[paths {metadata.recovery_script_snapshot}];
end
plan=struct('runDir',runDir,'label',def.label,'batchDir',batchDir,'rowPaths',{rowPaths},...
    'sourcePaths',{paths},'N',c.N,'caseIDs',caseIDs(:),'ids',{def.ids},'specs',def.specs,'seed',def.seed,...
    'replicates',def.replicates,'definition',def.definition);
end

function run_refinement()
root=setup_g1();addpath(fullfile(root,'native/bin'));
c=jsondecode(fileread(fullfile(root,'config/calibration_stage.json')));
g1final.verify_manifest(root,c.algorithm_manifest);p=jsondecode(fileread(fullfile(root,'config/frozen_algorithm.json')));o=g1switch.options(p);
out=fullfile(root,'results/numerical_refinement');assert(~isfolder(out),'g1final:overwrite','Fresh refinement directory required');mkdir(out);
rows={};count=0;
for index=[3 7]
 for vv={'window_cost',p.selected_variant}
  variant=vv{1};label=sprintf('K%03d__%s',index,variant);source=fullfile(root,'results/calibration',[label '.mat']);
  q=load(source,'r');cfg=q.r.cfg;assert(cfg.numerics.substeps==1);
  source_sha=bweek4.sha256_file(source);
  for sub=[2 4]
   cfg.numerics.substeps=sub;fprintf('REFINE BEGIN %s sub%d\n',label,sub);
   r=g1switch.simulate(cfg,variant,p.nodes_s,o);row=bweek4.evaluate(r,variant,o);row.numerical_substeps=sub;
   name=[label '__sub' num2str(sub)];partial=fullfile(out,[name '.partial.mat']);file=fullfile(out,[name '.mat']);
   save(partial,'r','row','source_sha','-v7');movefile(partial,file);
   rows{end+1}=row;count=count+1;writetable(struct2table([rows{:}]),fullfile(out,'summary.csv'));
   bweek2.write_json(fullfile(out,[name '.DONE.json']),struct('status','COMMITTED','sha256',bweek4.sha256_file(file),'source_calibration_sha256',source_sha,'substeps',sub));
   bweek2.write_json(fullfile(root,'evidence/refinement_progress.json'),struct('status','RUNNING','completed',count,'current',name));
  end
 end
end
assert(count==8);g1final.verify_manifest(root,c.algorithm_manifest);
bweek2.write_json(fullfile(root,'evidence/refinement_progress.json'),struct('status','COMPLETE_NATURAL_EXIT_PENDING','completed',count));
end

function options=options(root,variant)
options=struct('margin_Nm',zeros(3,5),'margin_sha_source','','limit_Nm',80000);
if endsWith(variant,'60'),options.limit_Nm=60000;end
file=fullfile(root,'config/calibrated_margin.json');
if isfile(file)
 data=jsondecode(fileread(file));assert(strcmp(data.status,'FROZEN_FROM_CALIBRATION_ONLY'));
 options.audit_margin_Nm=repmat(data.margin_Nm(:)',3,1);
end
if contains(variant,'empirical')
 assert(isfile(file),'bweek3:margin','Calibration must be frozen first');
 options.margin_Nm=options.audit_margin_Nm;options.margin_sha_source=file;
end
end


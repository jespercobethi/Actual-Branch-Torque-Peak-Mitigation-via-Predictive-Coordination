function a=read_pipeline_output(path)
fid=fopen(path,'r','ieee-le');assert(fid>=0);c=onCleanup(@()fclose(fid));assert(strcmp(char(fread(fid,8,'*uint8')'),'B38OUT01'));h=fread(fid,4,'uint32');n=h(1);no=h(2);nd=h(3);nw=h(4);s=n-1;
names={'x','tau','Te','energy','measurements','voltage','raw_voltage','iq_requested','iq_applied','saturated','sampled_power','packet','monitor','correction','outer_lower','outer_upper','period_ms','held_tau','held_current_check','calibrated_lower','calibrated_upper','domain_code'};
sizes={[n 14],[n 3],[n 3],[n 1],[n 14],[s 6],[s 6],[s 3],[s 3],[s 3],[n 3],[no nd],[no 15],[no 15],[no 15],[no 15],[no 1],[301 3 nw],[nw 1],[no 15],[no 15],[no 10]};
for k=1:numel(names),v=fread(fid,prod(sizes{k}),'double');assert(numel(v)==prod(sizes{k}));a.(names{k})=reshape(v,sizes{k});end
assert(isempty(fread(fid,1,'uint8')));
end

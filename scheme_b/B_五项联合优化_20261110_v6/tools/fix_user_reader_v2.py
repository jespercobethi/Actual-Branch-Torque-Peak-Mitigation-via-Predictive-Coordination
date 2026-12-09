from common import *
old=ROOT/'src/load_optimization_case.m';text=old.read_text(encoding='utf-8');history=ROOT/'src/history';history.mkdir(exist_ok=False)
(history/'load_optimization_case_v1.m.txt').write_text(text,encoding='utf-8')
anchor=" b=jsondecode(fileread(fullfile(root,'evidence',build)));ix=find(strcmp({b.builds.name},variant),1);assert(~isempty(ix));info.algorithm_override=b.builds(ix);"
assert text.count(anchor)==1
replacement=""" b=jsondecode(fileread(fullfile(root,'evidence',build)));
 if iscell(b.builds)
  names=cellfun(@(item)item.name,b.builds,'UniformOutput',false);ix=find(strcmp(names,variant),1);assert(~isempty(ix));info.algorithm_override=b.builds{ix};
 else
  ix=find(strcmp({b.builds.name},variant),1);assert(~isempty(ix));info.algorithm_override=b.builds(ix);
 end"""
fixed=text.replace('function [a,cfg,info]=load_optimization_case(', 'function [a,cfg,info]=load_optimization_case_v2(',1).replace(anchor,replacement)
(ROOT/'src/load_optimization_case_v2.m').write_text(fixed,encoding='utf-8')
old.write_text("function varargout=load_optimization_case(varargin)\n% Stable entry; failed v1source is preserved in src/history.\n[varargout{1:nargout}]=load_optimization_case_v2(varargin{:});\nend\n",encoding='utf-8')
test=(ROOT/'tools/test_user_reader_entry.m').read_text(encoding='utf-8').replace('user_reader_numeric.mat','user_reader_numeric_v2.mat');(ROOT/'tools/test_user_reader_entry_v2.m').write_text(test,encoding='utf-8')
write(ROOT/'reports/user_reader_v1_fix.json',dict(status='FIXED_HETEROGENEOUS_JSON_BUILD_ARRAY_HANDLING',utc=utc(),v1_actual_exit=read(ROOT/'evidence/test_user_reader_v1_process.json')['actual_exit_code'],
 v1_source_preserved='src/history/load_optimization_case_v1.m.txt',v1_source_sha256=sha(history/'load_optimization_case_v1.m.txt'),v2_source_sha256=sha(ROOT/'src/load_optimization_case_v2.m'),scientific_algorithm_and_frozen_outputs_changed=False))
print('USER_READER_V2_FIXED')

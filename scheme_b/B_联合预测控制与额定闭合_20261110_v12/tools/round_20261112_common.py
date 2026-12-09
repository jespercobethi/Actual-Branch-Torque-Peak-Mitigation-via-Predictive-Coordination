from common import *
from storage_no_C import *
import os,shutil,time
RID='round_20261112_r1';PLAN=read(ROOT/'config'/f'{RID}.json');W=output_path(PLAN['work']);RP=Path(PLAN['reports']);EP=Path(PLAN['evidence']);POLICY=PLAN['policy']

def verify_policy():
 for q in read(PLAN['policy_source_freeze'])['files']:assert sha(q['path'])==q['sha256'],q['path']
 assert sha(PLAN['build']['exe'])==PLAN['build']['sha256'];assert sha(PLAN['baseline']['exe'])==PLAN['baseline']['sha256']
 for q in PLAN['frozen_context']:assert sha(q['path'])==q['sha256'],q['path']
 assert all(not Path(q['old']).exists() for q in storage_config()['path_mappings'])

def storage_guard():
 assert W.drive.upper()=='E:';assert shutil.disk_usage(W.anchor).free>PLAN['minimum_E_free_GiB']*2**30,'Keep10GiBfreeonE'

def completed_process(tag):return read(ROOT/'evidence'/(tag+'_process.json'))['actual_exit_code']==0

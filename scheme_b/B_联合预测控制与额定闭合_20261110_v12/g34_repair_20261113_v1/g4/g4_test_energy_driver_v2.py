"""Recheck the updated immutable-task driver and bind exact source hashes."""
import sys
from pathlib import Path
import numpy as np
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import R34,read,write,sha,guard,event
from g4_fourway_driver import Task
import g4_test_energy_driver_v1 as suite

suite.R34=R34/'g4_software_validation_v2'
suite.main()
report=read(suite.R34/'g4_energy_driver_software_tests_v1.json')
n=2
bad=Task('MUTATED_HASH_REJECT',np.arange(n)*.0001,np.zeros(n),np.zeros(n),np.zeros((n,14)),
         np.zeros(n),np.ones((n,3))*80,np.ones((n,3))*80,np.ones((n,3))*20,np.zeros(14),'not_the_content_hash')
try:bad.validate()
except ValueError as exc:
    assert str(exc)=='TASK_CONTENT_HASH_MISMATCH'
    report['tests'].append(dict(name='mutated_task_content_hash_rejected',passed=True))
else:raise AssertionError('Mutated task must be rejected')
report['test_count']=len(report['tests'])
here=Path(__file__).resolve().parent
report['source_files']=[dict(path=str(here/name),sha256=sha(here/name)) for name in
                        ['g4_coenergy.py','g4_fourway_driver.py','g4_bridge.py','g4_test_energy_driver_v1.py','g4_test_energy_driver_v2.py']]
path=R34/'g4_energy_driver_software_tests_v2.json';assert not path.exists();write(path,report);guard()
event('g4_software','V2_SOURCE_BOUND_COMPLETE',report=str(path),tests=report['test_count'])

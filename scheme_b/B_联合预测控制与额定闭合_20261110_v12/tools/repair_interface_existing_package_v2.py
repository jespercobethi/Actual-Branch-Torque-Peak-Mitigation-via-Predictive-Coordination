from common import *
text=(ROOT/'tools/prepare_final_MATLAB_interface.py').read_text(encoding='utf-8').replace('folder.mkdir(exist_ok=False)','folder.mkdir(exist_ok=True)')
(ROOT/'tools/prepare_final_MATLAB_interface_v2.py').write_text(text,encoding='utf-8');write(ROOT/'reports/MATLAB_interface_package_fix.json',dict(utc=utc(),cause='The sourcepatch alreadycreated+bfinal withstep.m beforepreparation',repair='Allowexistingownedpackagefolder; no simulation or policychange. No MEX frame test hadrun.'))

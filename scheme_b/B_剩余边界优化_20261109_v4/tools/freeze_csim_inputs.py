from pathlib import Path
import json,hashlib,datetime
root=Path(__file__).resolve().parents[1];folder=Path('E:/B_remaining_optimization_20261109_v4/csim/inputs')
def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        for b in iter(lambda:f.read(2**20),b''):h.update(b)
    return h.hexdigest()
assert json.loads((root/'evidence/csim_input_export_process.json').read_text(encoding='utf-8-sig'))['actual_exit_code']==0
files=sorted(folder.glob('*.bin'));assert len(files)==96
protocol=root/'config/csim_equivalence_protocol.json';target=root/'evidence/csim_input_and_source_freeze.json';assert not target.exists()
paths=[root/'csim/closed_loop_simulator.c',root/'runtime/controller_runtime.c',root/'runtime/mex.h',root/'native/handoff_controller_mex.c',root/'native/handoff_current_mex.c',root/'native/monitor_mex.c',root/'native/handoff_layout.h',root/'native/qp_core.h',root/'tools/export_csim_inputs_entry.m',protocol,Path('E:/B_remaining_optimization_20261109_v4/csim/b4_closed_loop.exe')]
result=dict(status='FROZEN_BEFORE_FIRST_C_CLOSED_LOOP_OUTPUT',utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),inputs=[dict(path=str(p),sha256=sha(p),metadata_sha256=sha(p.with_name(p.stem+'_metadata.mat'))) for p in files],
    source=[dict(path=str(p),sha256=sha(p)) for p in paths],not_controller_input='Future true state/torque/current-command trajectories are absent frominputformat; only initialstate andexogenousprofiles/privateplantparameters included',additional_statistical_units=0)
target.write_text(json.dumps(result,indent=2),encoding='utf-8');print('Frozen96inputfilesandcontroller/plant/driver/executablehashes')

"""Replay the metric definitions against 192 frozen raw V37 trajectories, read-only."""
from pathlib import Path
import argparse
import csv
import json
import math
import sys
import numpy as np
from scipy.io import loadmat

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from g34_common import ROOT, R34, guard, read, sha, utc
sys.path.insert(0, str(ROOT/'tools'))
import common  # supplies the frozen baseline and V6 readers on sys.path
from early_refined_binary import output as baseline_output
from v36_binary import output as candidate_output
from v6_numeric import inputs
from g4_joint_metrics_v1 import reconstruct, compare_paired


def main(tag):
    guard()
    report = R34/(tag+'.json'); assert not report.exists()
    cfgpath = ROOT/'config/active_controller_current.json'
    active = read(cfgpath); policy = active['policy']
    old = Path(active['certificate']).parent
    assert sha(active['certificate']) == active['certificate_sha256']
    f = Path(active['accepted_inputs']); meta_folder = f.parent/'inputs'
    decision_file = old/'acceptance_decision.json'
    csvpath = old/'acceptance_metrics.csv'
    frozen = read(decision_file)
    config = {r['case']:r for r in frozen['input_cases']}
    outputs = {(r['case'],r['variant']):r for r in frozen['artifacts']}
    with csvpath.open(encoding='utf-8-sig', newline='') as stream:
        stored = {(r['case_id'],r['variant']):r for r in csv.DictReader(stream)}
    assert len(config) == 96 and len(outputs) == len(stored) == 192
    exits = {(r['case'],r['variant']):r['actual_exit_code'] for r in frozen['processes']}
    out = []; max_error = {}; groups = {}
    for case,row in sorted(config.items()):
        source = f/(case+'_calibrated_input.bin')
        metapath = meta_folder/(case+'_metadata.mat')
        source_hash = sha(source)
        assert source_hash == row['executed_sha256'], case
        b = inputs(source)
        cfg = loadmat(metapath, simplify_cells=True)['cfg']
        sc = cfg['scenario']; p = cfg['plant']
        assert int(cfg['sample']['seed']) == row['plant_seed'] and int(cfg['measurement']['seed']) == row['noise_seed']
        group = row['cohort']; pair = []
        for variant, reader in [('window_cost',baseline_output),(policy,candidate_output)]:
            key = case,variant
            path = f/(case+'__'+variant+'.bin'); hash_ = sha(path)
            assert hash_ == outputs[key]['sha256'] and exits[key] == 0, key
            a = reader(path)
            metrics,checks,tau = reconstruct(time=b['t'],state=a['x'],angle_ref=b['ref'],
                true_cap=b['capacity_true'],received_cap=b['capacity_reported'],
                voltage=a['voltage'].reshape(-1,3,2),iq_applied=a['iq_applied'],gear_ratio=p['N'],
                stiffness=p['k'],diffusion=p['c'],bus_V=p['Udc'],ref_end_s=sc['reference_start']+sc['reference_duration'],
                cap_events_s=np.atleast_2d(sc['capacity_schedule'])[1:,0],fallback_steps=0,
                excess_limit_Nm=cfg['w3_eval_limit_Nm'])
            torque_error = float(abs(tau-a['tau']).max()); assert torque_error < 1e-8, (key,torque_error)
            old_metrics = stored[key]
            assert int(cfg['sample']['class']) == int(old_metrics['scenario_class'])
            for name,value in metrics.items():
                csv_value = old_metrics[name]
                if value is None:
                    assert csv_value in ('','None','nan'), (key,name,value,csv_value)
                    continue
                err = abs(float(csv_value)-value)
                max_error[name] = max(max_error.get(name,0),err)
                assert math.isclose(float(csv_value),value,rel_tol=1e-13,abs_tol=1e-11), (key,name,value,csv_value)
            full = dict(case_id=case,scenario_class=int(cfg['sample']['class']),variant=variant,**metrics)
            pair.append(full)
            out.append(dict(group=group,input_sha256=source_hash,output_sha256=hash_,raw_output=str(path),
                            metadata_sha256=sha(metapath),metrics=full,max_tau_readback_error_Nm=torque_error,
                            checks=checks))
        groups.setdefault(group,[]).append(tuple(pair))
        if (len(out)//2)%16 == 0:
            print(f'G4_METRIC_READBACK {len(out)//2}/96',flush=True)
    decisions = {group:compare_paired(pairs) for group,pairs in groups.items()}
    for q in frozen['decisions']:
        expected = q['decision']; d = decisions[q['cohort']]
        assert d['gates'] == {**expected['primary_existing_gates'],**expected['additional_performance_gates']}
        assert abs(d['heavy_mean_peak_reduction_percent']-expected['heavy_mean_peak_reduction_percent']) < 1e-11
    guard()
    with report.open('x',encoding='utf8') as stream:
        json.dump(dict(utc=utc(),status='PASS_READ_ONLY_G1_RAW_METRIC_REGRESSION',recalculated=192,
            task_pairs=96,all_rows_match_frozen_csv=True,all_decisions_match=True,max_field_difference=max_error,
            source_files={str(p):sha(p) for p in [Path(__file__),Path(__file__).with_name('g4_joint_metrics_v1.py'),
                                                 cfgpath,csvpath,decision_file]},
            decisions=decisions,rows=out,formal_G4_trajectories=0,G4_pass=False),stream,ensure_ascii=False,indent=2,allow_nan=False)
    print(f'G4_METRIC_READBACK_PASS {report}',flush=True)


if __name__ == '__main__':
    p = argparse.ArgumentParser(); p.add_argument('--tag',required=True); args = p.parse_args()
    assert args.tag.isascii() and args.tag.replace('_','').isalnum()
    main(args.tag)

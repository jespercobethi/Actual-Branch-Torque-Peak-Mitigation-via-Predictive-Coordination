"""Generate the frozen D/C profiles in one MATLAB batch and audit before exit."""
import argparse
import subprocess
import time

import numpy as np
import psutil

from g4_cpp_common import D34, EVIDENCE, HERE, ROOT, WORK, guard, read, sha, utc, write_new
from g4_dc_exogenous import load_profile


def record(path):
    return {'path': str(path), 'sha256': sha(path)}


def held(schedule, timestamps):
    table = np.atleast_2d(np.asarray(schedule, dtype=float))
    indices = np.searchsorted(table[:, 0], timestamps, side='right') - 1
    return table[np.maximum(indices, 0), 1:]


def verify_profile(metadata):
    profile = load_profile(metadata)
    row = profile.metadata
    time_s = profile.times
    scenario = row['scenario']
    np.testing.assert_array_equal(time_s, np.arange(60001) * .0001)
    unit = np.clip((time_s - scenario['reference_start']) / scenario['reference_duration'], 0., 1.)
    reference = scenario['reference_amplitude'] * (10*unit**3 - 15*unit**4 + 6*unit**5)
    speed = scenario['reference_amplitude'] / scenario['reference_duration'] * (30*unit**2 - 60*unit**3 + 30*unit**4)
    np.testing.assert_allclose(profile.reference, reference, rtol=0, atol=1e-13)
    np.testing.assert_allclose(profile.reference_speed[:-1:10], speed[:-1:10], rtol=0, atol=1e-13)
    np.testing.assert_array_equal(profile.load, held(scenario['load_schedule'], time_s).ravel())
    np.testing.assert_array_equal(profile.true_capacity, held(scenario['capacity_schedule'], time_s))
    np.testing.assert_array_equal(profile.received_capacity,
                                  held(scenario['capacity_schedule'], np.maximum(0, time_s - scenario['report_delay'])))
    friction = np.broadcast_to(np.asarray(row['transferred_ratios']['b_initial']), (len(time_s), 3)).copy()
    if 'friction_time' in scenario:
        friction[time_s >= scenario['friction_time']] *= scenario['friction_factor']
    np.testing.assert_allclose(profile.friction_ratio, friction, rtol=0, atol=1e-12)
    if row['temperature_scenarios_C'] != [40, 100] or row['maximum_vector_reference_difference'] >= 1e-13:
        raise ValueError('Unexpected scene or reference comparison')


def verify_stage(entry, tag, inputs, prefs, protocol, seed_path):
    stage = entry['stage']
    destination = WORK / 'tasks' / f'{stage}_{tag}'
    draft = read(destination / 'matlab_draft_manifest.json')
    if draft['schema'] != 'B_G4_PRIVATE_EXOGENOUS_DC_DRAFT_V3' or draft['count'] != entry['count']:
        raise ValueError('MATLAB stage manifest shape')
    if not (destination.resolve().is_relative_to(WORK.resolve()) and
            type(WORK)(draft['tempdir']).resolve() == (WORK/'_temp').resolve() and
            type(WORK)(draft['prefdir']).resolve() == prefs.resolve()):
        raise ValueError('MATLAB workspace readback')
    known = {str(type(WORK)(source['path']).resolve()): source['sha256'] for source in inputs}
    for source in draft['sources']:
        resolved = str(type(WORK)(source['path']).resolve())
        if resolved not in known or sha(resolved) != known[resolved]:
            raise ValueError(f'Unexpected or changed MATLAB source: {resolved}')
    verified = destination / 'verified_metadata'
    verified.mkdir(exist_ok=False)
    result = []
    for expected in entry['cases']:
        index = expected['index']
        label = f'{stage[0].upper()}{index:03d}'
        raw = destination / f'{label}.bin'
        row = read(destination / f'{label}_draft.json')
        if (row['case_id'] != label or row['stage'] != stage or row['index'] != index or
                row['source_class'] != expected['original_class'] or row['plant_seed'] != expected['plant_seed'] or
                row['noise_seed'] != expected['noise_seed'] or row['formal_G4_pass'] or
                str(type(WORK)(row['path']).resolve()) != str(raw.resolve()) or raw.stat().st_size != row['bytes']):
            raise ValueError(f'Profile identity mismatch {label}')
        row['sha256'] = sha(raw)
        metadata = verified / f'{label}_metadata.json'
        write_new(metadata, row)
        verify_profile(metadata)
        result.append(dict(metadata=record(metadata), raw=record(raw), case_id=label,
                           plant_seed=row['plant_seed'], noise_seed=row['noise_seed'], bytes=row['bytes']))
    manifest = verified / 'manifest.json'
    write_new(manifest, dict(draft, schema='B_G4_PRIVATE_EXOGENOUS_DC_AUDITED_V3', cases=result,
                             protocol=record(protocol), seed_registry=record(seed_path), formal_V_or_S_generated=False))
    return dict(stage=stage, count=len(result), bytes=sum(row['bytes'] for row in result), manifest=record(manifest))


def run(tag):
    import re
    if not re.fullmatch('[A-Za-z0-9_]+', tag):
        raise ValueError('Invalid tag')
    guard()
    if psutil.virtual_memory().available < 3 * 2**30 or any(
            (process.info['name'] or '').lower() in {'matlab.exe', 'ansysedt.exe'}
            for process in psutil.process_iter(['name'])):
        raise RuntimeError('MATLAB requires a quiet memory window')
    matlab = type(WORK)('E:/matlab/bin/matlab.exe')
    prefs = WORK / '_matlabprefs' / tag
    prefs.mkdir(parents=True, exist_ok=False)
    protocol = D34 / 'g4_experiment_protocol_root_v2.json'
    seed_path = EVIDENCE / 'g4_new_seed_registration_root_v1.json'
    g1 = ROOT.parent / 'G1_控制性能修复_20261109_v3'
    producer = HERE / 'g4_export_dc_v3.m'
    vendor = g1 / 'source_g0/vendor/source'
    sources = [producer, g1/'src/setup_g1.m', g1/'source_g0/dependency/week3_matlab/+bweek3/sample.m',
               vendor/'+coord/case_config.m', vendor/'+pitch/parameters.m', vendor/'+pitch/reference.m',
               vendor/'+pitch/scenario_at.m', protocol, seed_path, type(WORK)(__file__), HERE/'g4_dc_exogenous.py']
    inputs = [record(source) for source in sources]
    entries = [entry for entry in read(protocol)['random_seeds'] if entry['stage'] in ('development','calibration')]
    if {entry['stage']: entry['count'] for entry in entries} != {'development': 32, 'calibration': 24}:
        raise ValueError('Unexpected D/C registration')
    import os
    env = dict(os.environ, MATLAB_PREFDIR=str(prefs), TEMP=str(WORK/'_temp'), TMP=str(WORK/'_temp'))
    command = "g4_settings=settings;addpath('" + HERE.as_posix().replace("'", "''") + f"');g4_export_dc_v3('{tag}');"
    log = ROOT/'logs'/f'{tag}.matlab.log'
    stdout_path = WORK/f'{tag}_matlab_stdout.log'
    stdout_path.parent.mkdir(parents=True, exist_ok=True)
    argv = [str(matlab), '-wait', '-batch', command, '-logfile', str(log)]
    plan = dict(start_utc=utc(), command=argv, inputs=inputs, environment={name:env[name] for name in
                ('TEMP','TMP','MATLAB_PREFDIR')}, formal_V_S_generation_permitted=False,
                development_controller_or_motor_outcomes_generated=False,
                supersedes_failed_export_source=record(HERE/'g4_export_dc_v2.m'))
    write_new(EVIDENCE/f'{tag}_export_plan.json', plan)
    start = time.monotonic()
    stages = []
    failure = None
    timed_out = False
    with stdout_path.open('xb') as stream:
        process = subprocess.Popen(argv, cwd=WORK, env=env, stdout=stream, stderr=subprocess.STDOUT,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        print('G4_D_C_BATCH_STARTED', process.pid, flush=True)
        try:
            while process.poll() is None and not all((WORK/'tasks'/f"{entry['stage']}_{tag}"/
                                                       'matlab_draft_manifest.json').is_file() for entry in entries):
                if time.monotonic()-start > 600:
                    raise TimeoutError('MATLAB producer exceeded 600 s')
                time.sleep(.25)
            if process.poll() is not None:
                raise RuntimeError('MATLAB exited before audit authorization')
            stages = [verify_stage(entry, tag, inputs, prefs, protocol, seed_path) for entry in entries]
            if not all(sha(source['path']) == source['sha256'] for source in inputs):
                raise ValueError('Frozen export input changed')
            guard()
            if process.poll() is not None:
                raise RuntimeError('MATLAB exited during audit')
            with (WORK/'tasks'/f'{tag}_audit_ok.flag').open('x', encoding='ascii') as marker:
                marker.write('independent D/C row and raw audit passed\n')
        except Exception as exc:
            failure = f'{type(exc).__name__}: {exc}'
            (WORK/'tasks').mkdir(exist_ok=True)
            with (WORK/'tasks'/f'{tag}_audit_failed.flag').open('x', encoding='utf-8') as marker:
                marker.write(failure)
        try:
            process.wait(timeout=45)
        except subprocess.TimeoutExpired:
            timed_out = True
            if process.poll() is None:
                parent = psutil.Process(process.pid)
                for child in parent.children(recursive=True):
                    try:
                        child.kill()
                    except psutil.NoSuchProcess:
                        pass
                process.kill()
            process.wait(timeout=15)
    passed = not failure and not timed_out and process.returncode == 0 and len(stages) == 2
    write_new(EVIDENCE/f'{tag}_matlab_receipt.json', dict(plan, end_utc=utc(), pid=process.pid, actual_exit_code=process.returncode,
              elapsed_s=time.monotonic()-start, timed_out=timed_out, audit_failure=failure, stages=stages,
              native_log=record(log) if log.is_file() else None, stdout=record(stdout_path), D_C_profile_export_pass=passed,
              formal_G4_pass=False))
    print('G4_D_C_BATCH_FINISHED', passed, process.returncode, failure, flush=True)
    if not passed:
        raise RuntimeError('D/C export or process exit failed')


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--tag', required=True)
    run(cli.parse_args().tag)

"""Solve new current points from an independent geometry-only copy of the known cold .aedt."""
import argparse
import shutil
from pathlib import Path
import sys
import traceback

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import W34,guard,read,sha,utc,write
from g4_native import setup_aedt
from h22_cold_voltage_recovery_v1 import FAILED,verify_artifacts
import h22_rotating_worker_v1 as original


def same_cold_geometry(project,config,T,axis):
    assert T==20 and config['geometry']['stack_length_mm']==180
    assert project.resolve().is_relative_to((W34/'g4/h22_20261119_v1/rotating').resolve())
    ref=read(FAILED)
    verify_artifacts(ref)
    src=Path(ref['case']['native_project']['path'])
    expected=ref['case']['native_project']['sha256']
    assert src!=project and not project.exists() and not project.with_suffix('.aedtresults').exists()
    assert sha(src)==expected
    shutil.copyfile(src,project)
    assert sha(project)==expected
    app=None
    try:
        app=setup_aedt()(project=str(project),design='G2Sector',solution_type='TransientXY',
                        version='2024.2',non_graphical=True,new_desktop=True)
        assert app.solution_type.startswith('Transient') and app.symmetry_multiplier==6
        assert {'Stator','RotorSteel','G4_MotionBand'}.issubset(app.modeler.object_names)
        assert 'G4Signed500' in app.setup_names
        assert app.delete_setup('G4Signed500') and 'G4Signed500' not in app.setup_names
        write(project.parent/'h22_geometry_copy_receipt.json',dict(parent=ref['case']['native_project'],
            native_desktop_opened=True,old_setup_removed_in_copy_only=True,source_project_unchanged=(sha(src)==expected),
            results_copied=False))
        assert sha(src)==expected
        return app,None,{}
    except BaseException:
        if app:
            app.release_desktop(close_projects=True,close_desktop=True)
        raise


def main(job):
    original.make_motion=same_cold_geometry
    report=dict(utc=utc(),status='RUNNING',points=[],G4_pass=False)
    try:
        original.main(job,report)
    except BaseException as exc:
        report.update(status='FAILED_OR_PARTIAL_LOSS_CASE',error=str(exc),traceback=traceback.format_exc())
        if original.APP:
            try:original.APP.save_project()
            except Exception:pass
            original.APP.release_desktop(close_projects=True,close_desktop=True)
        path=W34/'g4/h22_20261119_v1/rotating'/job['label']
        if path.exists():write(path/'worker_result.json',report)
    if report['status']!='COMPLETE_H22_PRESCRIBED_CURRENT_1160_CASE':raise SystemExit(1)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--job',required=True)
    a=p.parse_args();guard()
    main(read(a.job))

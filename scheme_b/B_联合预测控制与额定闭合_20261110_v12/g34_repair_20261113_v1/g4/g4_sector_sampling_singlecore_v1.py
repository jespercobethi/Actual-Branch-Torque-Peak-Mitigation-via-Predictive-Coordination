"""Independent 1-core performance probe; all field equations/accuracy settings unchanged."""
from g4_sector_sampling import *

def solve_one_step(app,name,folder,timeout_s=900):
    setup=app.create_setup(name);setup.auto_update=False
    setup.props['NonlinearSolverResidual']='1e-7';setup.props['TimeIntegrationMethod']='BackwardEuler'
    setup.props['TimeStep']='.000125s';setup.props['StopTime']='.000125s'
    setup.props['OutputError']=True;setup.props['OutputPerObjectSolidLoss']=True
    setup.props['SaveFieldsType']='Every N Steps';setup.props['N Steps']='1'
    setup.props['Steps From']='0s';setup.props['Steps To']='.000125s'
    assert setup.update();setup.auto_update=True;assert app.validate_simple()==1
    app.save_project();begin=time.monotonic()
    assert app.analyze_setup(name,cores=1,tasks=1,blocking=False)
    time.sleep(2)
    while app.desktop_class.are_there_simulations_running:
        elapsed=time.monotonic()-begin
        if elapsed>timeout_s:
            app.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Owned G4 one-step budget')
        event('g4_singlecore','SOLVING',setup=name,elapsed_s=elapsed);time.sleep(5)
    return time.monotonic()-begin


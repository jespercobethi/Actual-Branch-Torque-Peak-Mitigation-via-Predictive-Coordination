"""Exercise both the domain rejection and a causal in-domain cycle of the new DLL."""
import inspect
from pathlib import Path
import sys

import h22_contact_loss_port_v1 as p
from g4_cpp_common import guard,read,sha


def run():
    guard()
    receipt=p.OUT/'compile_receipt.json'
    src=read(receipt)
    assert src['actual_exit_code']==0 and sha(src['dll']['path'])==src['dll']['sha256']
    for pair in src['saved_sources']:
        assert all(sha(x['path'])==x['sha256'] for x in pair.values())
    assert sha(p.CP_PARENT)==src['original_cycle_receipt']['sha256']
    original=Path(read(p.CP_PARENT)['dll'])
    text=inspect.getsource(p.check_port)
    mark='''    @CURRENT
    def current(raw,iq,dt,bus,out,ctx):
        np.ctypeslib.as_array(out,(6,))[:]=0.
        return 0
'''
    assert text.count(mark)==1
    text=text.replace(mark,'''    keep_flux_balanced=False
    callback_failures=[]
    @CURRENT
    def current(raw,iq,dt,bus,out,ctx):
        try:
            voltage=np.zeros((3,2))
            if keep_flux_balanced:
                x_measured=np.ctypeslib.as_array(raw,(14,))[:12].reshape(3,4)
                for i,(theta,w,id_,iq_) in enumerate(x_measured):
                    km=flank.base.maps[i]
                    # Apply only causal same-sample voltage balancing for the
                    # fixture. The actual S current actor is not set by this.
                    result=km.electrical_rhs((id_,iq_),(0.,0.),km.pole_pairs*theta,T[i],w)
                    voltage[i]=-(result['field'].differential_H @ result['dcurrent_A_s'])
                assert np.linalg.norm(voltage,axis=1).max()<=bus/math.sqrt(3)
            np.ctypeslib.as_array(out,(6,))[:]=voltage.ravel()
            return 0
        except Exception as exc:
            callback_failures.append(repr(exc));return 1
''')
    invoke='    back.check(back.lib.g4_loss_run_timed(flank.handle,ct.byref(a),outer,current,None,ct.byref(trace),ptr(cy),ncycle))'
    assert text.count(invoke)==1
    text=text.replace(invoke,'''    rejected=back.lib.g4_loss_run_timed(flank.handle,ct.byref(a),outer,current,None,ct.byref(trace),ptr(cy),ncycle)
    rejection=back.error()
    assert rejected and 'SIGNED_LOSS_DOMAIN_AXIS_1' in rejection and not callback_failures
    assert 0<trace.failure_index<n and trace.completed_steps<trace.completed_states
    early=dict(failure_index=trace.failure_index,message=rejection,untouched_no_projection=True)
    keep_flux_balanced=True
    frames.clear();cy.fill(np.nan)
'''+invoke+'''
    assert not callback_failures
''')
    assert text.count('new_S_cases_evaluated=0')==1
    text=text.replace('new_S_cases_evaluated=0','native_out_of_grid_fixture_rejection=early, verification_source=source(Path(CHECK_SRC)), new_S_cases_evaluated=0')
    g=dict(p.__dict__,CHECK_SRC=__file__)
    exec(compile(text,'<h22 contact cycle alternate check>','exec'),g)
    g['check_port'](Path(src['dll']['path']),original,receipt)
    guard()


if __name__=='__main__':
    run()

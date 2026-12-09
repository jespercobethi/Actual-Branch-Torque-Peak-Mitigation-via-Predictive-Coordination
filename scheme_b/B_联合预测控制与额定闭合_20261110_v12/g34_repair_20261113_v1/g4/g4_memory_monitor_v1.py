"""Reject unverifiable memory for a live worker, but refresh after a disappearing PID."""
import subprocess

MONITORED = frozenset(('python.exe','ansysedt.exe','maxwell2dcomengine.exe','maxwell2d.exe'))
QUERY_ERRORS = (OSError, ValueError, TypeError, KeyError, AssertionError, subprocess.SubprocessError)
UNKNOWN = 'OWNED_MEMORY_COUNTER_UNAVAILABLE_AFTER_3_READS'


def memory_sample(child, snapshot, descendants, read_memory):
    """A null/missing counter is never silently added as zero for a live process."""
    telemetry = []
    owned = []
    for attempt in range(3):
        if child.poll() is not None:
            return None, owned, telemetry, 'CHILD_EXITED'
        try:
            rows = snapshot()
            assert isinstance(rows,list)
            owned = descendants(rows, child.pid)
            targets = {r['ProcessId']:r for r in owned if r['Name'].lower() in MONITORED}
            if child.poll() is not None:
                return None, owned, telemetry, 'CHILD_EXITED'
            assert child.pid in targets, 'worker PID absent from live process snapshot'
            counters = read_memory(sorted(targets))
            good = {}
            for row in counters:
                pid, count = row['Id'], row['PrivateMemorySize64']
                if pid in targets and type(count) is int and count >= 0 and (
                        row['ProcessName'].casefold()+'.exe' == targets[pid]['Name'].casefold()):
                    assert pid not in good
                    good[pid] = count
            missing = sorted(set(targets)-set(good))
            if not missing:
                return sum(good.values()), owned, telemetry, None
            telemetry.append(dict(attempt=attempt+1, missing_owned_pid_counters=missing))
        except QUERY_ERRORS as exc:
            telemetry.append(dict(attempt=attempt+1, query_error=repr(exc)))
    if child.poll() is not None:
        return None, owned, telemetry, 'CHILD_EXITED'
    return None, owned, telemetry, UNKNOWN


def regress():
    class Child:
        pid=10
        def __init__(self,done=False): self.done=done
        def poll(self): return 0 if self.done else None
    child=dict(ProcessId=10,Name='python.exe')
    engine=dict(ProcessId=20,Name='MAXWELL2DCOMENGINE.exe')
    row=lambda pid,name,n:dict(Id=pid,ProcessName=name,PrivateMemorySize64=n)
    tree=lambda rows,_: rows
    def run(s, m, done=False):
        return memory_sample(Child(done),lambda:next(s),tree,lambda _:next(m))
    good=run(iter([[child,engine]]),iter([[row(10,'python',100),row(20,'maxwell2dcomengine',400)]]))
    assert good[0]==500 and good[-1] is None
    # Replicate the failure: still live worker, transient null counter as helper exits.
    gone=run(iter([[child,engine],[child]]),
             iter([[row(10,'python',100),row(20,'MAXWELL2DCOMENGINE',None)],[row(10,'python',102)]]))
    assert gone[0]==102 and gone[-1] is None and gone[2][0]['missing_owned_pid_counters']==[20]
    persists=run(iter([[child,engine]]*3),iter([[row(10,'python',100),row(20,'MAXWELL2DCOMENGINE',None)]]*3))
    assert persists[0] is None and persists[-1]==UNKNOWN and len(persists[2])==3
    oversized=run(iter([[child,engine]]),iter([[row(10,'python',1),row(20,'MAXWELL2DCOMENGINE',3*2**30)]]))
    assert oversized[0]>2.5*2**30
    assert run(iter([]),iter([]),True)[-1]=='CHILD_EXITED'
    return ['complete memory counted','vanishing helper refreshed','persistent live null stops',
            'over-limit memory is not hidden','process exit remains observable']

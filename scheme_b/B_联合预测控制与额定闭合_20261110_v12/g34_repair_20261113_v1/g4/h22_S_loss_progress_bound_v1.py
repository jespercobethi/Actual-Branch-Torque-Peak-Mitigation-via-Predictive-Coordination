"""Derive precision-worker copies with actual native-progress monitoring."""
from pathlib import Path

from g4_native_queue_runner_two_speed_v1 import source


HERE=Path(__file__).resolve().parent


def bind_worker(old,new,changes):
    text=old.read_text(encoding="utf-8-sig")
    for before,after in changes:
        assert text.count(before)==1,(old,before)
        text=text.replace(before,after)
    compile(text,str(new),"exec")
    if new.exists():
        assert new.read_text(encoding="utf-8")==text
    else:
        with new.open("x",encoding="utf-8",newline="\n") as f:
            f.write(text)
    return source(new)


def progress_workers():
    active=HERE/"h22_S_loss_precision_progress_worker_v1.py"
    keeper=HERE/"h22_S_loss_precision_progress_watchdog_v1.py"
    target="""    while APP.desktop_class.are_there_simulations_running:
        if time.monotonic()-started>4200:
            APP.desktop_class.stop_simulations(clean_stop=True);raise TimeoutError('Owned H22 M3 precision solve exceeds 4200 seconds')
        stage('NATIVE_SOLVING',elapsed_s=time.monotonic()-started);time.sleep(10)"""
    fixed="""    last_growth=started
    previous_size=-1
    while APP.desktop_class.are_there_simulations_running:
        size=sum(f.stat().st_size for f in project.with_suffix('.aedtresults').rglob('*.profile'))
        now=time.monotonic()
        if size>previous_size:
            last_growth=now
            previous_size=size
        if now-last_growth>360:
            APP.desktop_class.stop_simulations(clean_stop=True)
            raise TimeoutError('No growth in owned native solver profile for 360 seconds')
        stage('NATIVE_SOLVING',elapsed_s=now-started,native_profile_bytes=size)
        time.sleep(10)"""
    w=bind_worker(HERE/"h22_S_loss_precision_worker_v1.py",active,[(target,fixed)])
    v=bind_worker(HERE/"h22_S_loss_precision_watchdog_v1.py",keeper,[
        ("h22_S_loss_precision_worker_v1.py",active.name),
        ("            if now-started>4800:reason='LOSS_TOTAL_HARD_TIMEOUT_4800S'\n",""),
    ])
    return w,v

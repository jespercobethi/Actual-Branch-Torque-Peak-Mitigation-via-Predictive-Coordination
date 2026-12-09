"""Plot an original settled cycle and separate its average rated shaft check."""
import math
from pathlib import Path
import sys

import numpy as np
HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE/'g4'),str(HERE/'mechanical_gear_v1')]
from g34_common import BASE,guard,read
from h22_initial_protocol_v1 import H
from g4_native_evidence_v3 import raw_columns
from gear_drawings import Figure


def main():
    guard()
    p=H/'h22_rated_1160_q102_20261119i_h22_hot_m1_coarse_rated_readback.json'
    d=read(p)
    assert d['conditional_22kW_point_on_charged_shaft_screen']
    r=d['case']; u=read(r['worker_result']['path'])['points'][0]
    n=round(u['stop_s']/u['dt_s'])
    base=raw_columns(Path(r['raw_waveform']['path']),u['axes'],np.arange(n+1)*u['dt_s'])
    time=(base['time_s'][n//2:]-base['time_s'][n//2])*1000
    torque=base['Moving1.Torque'][n//2:]
    target=BASE/'B_22kW额定设计与核验_20261119/H22_热态1160稳态周期.svg'
    f=Figure(target,1240,716);f.text(43,55,'H22｜1,160 r/min 热态转矩','lead')
    f.text(43,91,'120 ℃，Id = −52 A，Iq = 102 A · 原生 Maxwell 2D · 800 步试验中的最后一个电周期','sub')
    xl,xr,yh,yl=100.,804.,163.,566.
    ymin,ymax=155.,222.
    xp=lambda x:xl+(xr-xl)*x/time[-1]
    yp=lambda y:yl-(yl-yh)*(y-ymin)/(ymax-ymin)
    f.rect(xl,yh,xr-xl,yl-yh,'#b0c1cf','#fff',sw='1')
    for val in [160,170,180,190,200,210,220]:
        y=yp(val);f.line(xl,y,xr,y,'#d8e4eb',sw='1')
        f.text(xl-14,y+5,str(val),'small','end')
    f.text(59,144,'N·m','sub')
    for val in (0.,4.,8.,12.,16.):
        x=xp(val);f.line(x,yh,x,yl,'#e3edf3',sw='1')
        f.text(x,yl+25,f'{val:g}','small','middle')
    f.text((xl+xr)/2,yl+56,'末电周期内的时间 / ms','label','middle')
    avg=u['quantities']['Moving1.Torque']['mean']
    lower=d['test_conditions']['conservative_conditional_shaft_Nm']
    rated=22000/(1160*math.pi/30)
    f.line(xl,yp(avg),xr,yp(avg),'#547f92',sw='1.5',dash='6 4')
    f.line(xl,yp(rated),xr,yp(rated),'#be8a51',sw='1.7',dash='8 4')
    samples=' '.join(f'{xp(t):.3f},{yp(s):.3f}' for t,s in zip(time,torque,strict=True))
    f.s.append('<polyline points="'+samples+'" fill="none" stroke="#0d6596" stroke-width="2.5"/>')
    f.rect(849,160,349,405,'#bdd0de','#f1f8fc',rx='12',sw='1')
    f.text(875,205,'平均输出判据','label')
    f.text(875,243,'平均电磁转矩','sub');f.text(875,273,f'{avg:.2f} N·m','num')
    f.text(875,312,'扣预留损耗后的平均轴转矩','sub');f.text(875,343,f'{lower:.2f} N·m','num')
    f.text(875,383,'条件平均轴功率','sub');f.text(875,414,f'{d["test_conditions"]["conservative_conditional_shaft_W"]/1000:.2f} kW','num')
    f.text(875,456,'棕虚线：22 kW 对应 181.11 N·m','small')
    f.text(875,494,'蓝实线为电磁转矩波形。','small')
    f.text(875,523,'功率按整周期平均量判定。','sub')
    f.text(43,673,'数值点通过功率与最低电压初检；图中转矩峰值和脉动仍待细时步、网格及传动验证。','sub')
    f.done();print('H22_SETTLED_CYCLE_DRAWN',target,flush=True);guard()


if __name__=='__main__':
    main()

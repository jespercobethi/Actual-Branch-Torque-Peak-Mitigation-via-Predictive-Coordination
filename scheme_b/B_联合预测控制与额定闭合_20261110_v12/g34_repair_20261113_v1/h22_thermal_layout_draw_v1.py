"""Draw the dimensioned cooling concept from H22 interface inputs."""
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path[:0]=[str(HERE/'g4'),str(HERE/'mechanical_gear_v1')]
from g34_common import BASE,guard,read
from h22_initial_protocol_v1 import H
from gear_drawings import Figure


def main():
    guard()
    path=H/'h22_interface_preliminary_20261119f.json'
    c=read(path)['planned_cooling']
    assert c['body_base_stator_diameter_mm']==310 and c['jacket_body_outside_diameter_mm']==334
    target=BASE/'B_22kW额定设计与核验_20261119/H22_水套与端绕组导热示意.svg'
    f=Figure(target,1220,724)
    f.text(39,59,'H22｜水套与端绕组导热方案','lead')
    f.text(39,91,'保留原 310 mm 定子外径和 180 mm 叠长 · 图示为条件设计，尺寸单位 mm','sub')
    f.rect(39,134,485,514,'#bfd1df','#f5f9fd',rx='12',sw='1')
    f.rect(548,134,631,514,'#bfd1df','#f5f9fd',rx='12',sw='1')
    f.text(66,179,'径向截面','label')
    f.text(576,179,'轴向与冷却路径','label')
    X,Y,scale=260.,377.,1.05
    def cx(r,stroke,fill):
        f.circle(X,Y,r*scale,stroke,fill)
    cx(170,'#a6b6c0','none')
    cx(167,'#1b4e6e','#91b2c9')
    cx(164,'#17608a','#8ed6f3')
    cx(158,'#2b7193','#a9c5d8')
    cx(155,'#3c566b','#dbe3ec')
    cx(105,'#526c81','#f7fafb')
    cx(104,'#396666','#dcebdc')
    cx(37.5,'#668282','#bacdcb')
    f.text(X,Y+44,'转子','label','middle')
    f.text(X,Y-124,'定子','small','middle')
    f.line(86,572,434,572,both=True)
    f.text(260,606,'水套体 Φ334；装配包络 Φ340','small','middle')
    f.text(260,630,'图外接头需单独核对','sub','middle')
    # Profile of the active length and both illustrative winding extension zones.
    l,r=729.,998.
    f.rect(l,259,r-l,225,'#3b5f70','#e3edf4')
    f.rect(l,245,r-l,32,'#138ab7','#b7eaff')
    f.rect(l,468,r-l,32,'#138ab7','#b7eaff')
    f.rect(l-38,293,38,141,'#b47837','#ffdfaa',rx='5')
    f.rect(r,293,38,141,'#b47837','#ffdfaa',rx='5')
    f.text((l+r)/2,355,'有效叠长','label','middle')
    f.text((l+r)/2,387,'180 mm','num','middle')
    for s in range(6):
        a=754+40*s
        f.line(a,247,a,275,stroke='#2087b0',sw='2.4')
        f.line(a,469,a,498,stroke='#2087b0',sw='2.4')
    f.line(l+10,222,r-6,222,stroke='#2b7896',sw='1.5',arrow=True)
    f.text((l+r)/2,214,'6 匝单路螺旋流道','small','middle')
    f.line(l-19,289,l+7,265,stroke='#816449',sw='1.6',arrow=True)
    f.line(r+20,287,r-6,265,stroke='#816449',sw='1.6',arrow=True)
    f.text(675,444,'端绕组','small','middle')
    f.text(1045,446,'端绕组','small','middle')
    f.text(863,537,'端部通过灌封和冷却端盖形成导热路径','label','middle')
    f.text(863,575,'水槽 12×6，节距 24；候选每台 8 L/min','small','middle')
    f.text(863,611,'名义通道压差约 43 kPa；待水路与压降实测','sub','middle')
    f.text(39,692,'电机主体示意不包含密封、实际轴向延伸、接头尺寸或压力定级。','sub')
    f.done()
    print('H22_COOLING_SECTION_SVG',target,flush=True)
    guard()


if __name__=='__main__':
    main()

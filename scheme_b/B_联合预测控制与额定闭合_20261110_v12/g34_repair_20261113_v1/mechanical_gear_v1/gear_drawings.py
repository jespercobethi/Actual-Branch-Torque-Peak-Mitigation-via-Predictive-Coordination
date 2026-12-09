"""Original CAD/SVG drawings from the checked tooth geometry. Coordinates are mm."""
from contextlib import contextmanager
from html import escape
import csv
import math
import numpy as np

from gear_geometry import (A0, AZ, M, PINION, RING, RIM_OUT, J0, R_EIN, RETRACT,
    rotate, unit, Z_R, Z_P, Z_REDUCER, Z_MOTOR, PULL, Z_TOOLABLE)


def dxf(out, profile_p, profile_r, xy):
    def record(stream, items):
        stream.write(''.join(f'{code}\n{value}\n' for code,value in items))
    with out.open('x',encoding='ascii',newline='\n') as f:
        group=lambda *values:record(f,zip(values[::2],values[1::2]))
        group(0,'SECTION',2,'HEADER',9,'$ACADVER',1,'AC1015',9,'$INSUNITS',70,4,0,'ENDSEC')
        group(0,'SECTION',2,'TABLES',0,'TABLE',2,'LAYER',70,11)
        layers={'RING_TOOTH':5,'RING_BLANK':5,'PINION':4,'PITCH_CIRCLE':4,'AXIS':8,'INSTALL_TOOLS':8,
                'SERVICE_POS':9,'FIXED_HUB_WINDOW':9,'NOTE':7,'MOTOR_HOUSING':3,'REDUCER_HOUSING':82}
        for name,colour in layers.items():
            group(0,'LAYER',100,'AcDbSymbolTableRecord',100,'AcDbLayerTableRecord',2,name,70,0,62,colour,6,'CONTINUOUS')
        group(0,'ENDTAB',0,'ENDSEC',0,'SECTION',2,'ENTITIES')

        def circ(x,y,r,layer):
            group(0,'CIRCLE',100,'AcDbEntity',8,layer,100,'AcDbCircle',10,f'{x:.8f}',20,f'{y:.8f}',30,0,40,f'{r:.8f}')
        def poly(points,layer,closed=True):
            group(0,'LWPOLYLINE',100,'AcDbEntity',8,layer,100,'AcDbPolyline',90,len(points),70,int(closed))
            for x,y in points:
                group(10,f'{x:.8f}',20,f'{y:.8f}')
        def note(x,y,value,size=25):
            group(0,'TEXT',100,'AcDbEntity',8,'NOTE',100,'AcDbText',10,x,20,y,30,0,40,size,1,value)
        def centre(x,y):
            for vx,vy in ((20,0),(0,20)):
                poly([(x-vx,y-vy),(x+vx,y+vy)],'AXIS',False)
        poly(rotate(profile_r,-math.pi/RING.z),'RING_TOOTH')
        circ(0,0,RIM_OUT,'RING_BLANK')
        circ(0,0,RING.ref,'PITCH_CIRCLE')
        circ(0,0,1510,'FIXED_HUB_WINDOW')
        centre(0,0)
        for i,(angle,c) in enumerate(zip(AZ,xy),1):
            phase=math.radians(angle)
            x,y=c
            poly(rotate(profile_p,phase)+c,'PINION')
            poly([(0,0),(x,y)],'AXIS',False)
            circ(x,y,PINION.ref,'PITCH_CIRCLE')
            circ(x,y,R_EIN,'INSTALL_TOOLS')
            circ(x,y,170,'MOTOR_HOUSING')
            circ(x,y,180,'REDUCER_HOUSING')
            xr,yr=(A0-RETRACT)*unit(phase)
            circ(xr,yr,PINION.tip,'SERVICE_POS')
            centre(x,y)
            note(.7*x,.7*y,f'DRIVE {i} : ({x:.2f},{y:.2f}) mm')
        note(-1550,-1710,'CONCEPT REVIEW - NOT A MANUFACTURING OR BEARING DRAWING',29)
        note(-1550,-1770,'m=16  PA=20deg  z_p=24  z_r=180  a=1248 mm  gear ratio 7.5; total ratio 600',24)
        note(-1550,-1835,'Solid inner tooth + outer gear blank attached to ONE blade. Fixed outer bearing ring not dimensioned.',22)
        group(0,'ENDSEC',0,'EOF')


def write_coordinates(path,g,density):
    contour=g.sector_profile(density)
    with path.open('x',encoding='utf-8-sig',newline='') as stream:
        table=csv.writer(stream)
        table.writerow(['point','x_mm','y_mm','r_mm','theta_deg'])
        for j,(x,y) in enumerate(contour):
            table.writerow([j,f'{x:.9f}',f'{y:.9f}',f'{math.hypot(x,y):.9f}',f'{math.degrees(math.atan2(y,x)):.10f}'])


class Figure:
    def __init__(self,path,w,h):
        self.out=path
        self.s=[f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">',
            '<defs><marker id="arr" viewBox="0 0 10 10" refX="8.7" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">'
            '<path d="M0,0 L10,5 L0,10 Z" fill="#365467"/></marker></defs>',
            '<style>text{font-family:"Microsoft YaHei","Noto Sans CJK SC",sans-serif;fill:#102c42}'
            ' .small{font-size:16px} .label{font-size:20px;font-weight:600} .lead{font-size:32px;font-weight:700}'
            ' .sub{font-size:17px;fill:#4c6576} .num{font-size:24px;font-weight:bold;fill:#065882}</style>',
            f'<rect width="{w}" height="{h}" fill="#fcfdff"/>']

    def done(self):
        with self.out.open('x',encoding='utf-8',newline='\n') as f:
            f.write('\n'.join(self.s+['</svg>','']))

    def text(self,x,y,msg,cls='small',anchor='start'):
        self.s.append(f'<text x="{x:.3f}" y="{y:.3f}" text-anchor="{anchor}" class="{cls}">{escape(msg)}</text>')

    def circle(self,x,y,r,stroke='#7793a5',fill='none',sw='1.4',dash=None):
        flag=f' stroke-dasharray="{dash}"' if dash else ''
        self.s.append(f'<circle cx="{x:.3f}" cy="{y:.3f}" r="{r:.3f}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{flag}/>')

    def line(self,x,y,u,v,stroke='#9db0bd',sw='1.4',dash=None,arrow=False,both=False):
        flag=f' stroke-dasharray="{dash}"' if dash else ''
        end=' marker-end="url(#arr)"' if arrow or both else ''
        start=' marker-start="url(#arr)"' if both else ''
        self.s.append(f'<line x1="{x:.3f}" y1="{y:.3f}" x2="{u:.3f}" y2="{v:.3f}" stroke="{stroke}" stroke-width="{sw}"{flag}{start}{end}/>')

    def polygon(self,pts,stroke='#155b83',fill='none',sw='1.3'):
        values=' '.join(f'{x:.3f},{y:.3f}' for x,y in pts)
        self.s.append(f'<polygon points="{values}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"/>')

    def rect(self,x,y,w,h,stroke='#95adbf',fill='none',rx='0',sw='1.4'):
        self.s.append(f'<rect x="{x:.3f}" y="{y:.3f}" width="{w:.3f}" height="{h:.3f}" rx="{rx}" stroke="{stroke}" stroke-width="{sw}" fill="{fill}"/>')


def front(out, coords):
    f=Figure(out,1240,860)
    f.text(40,57,'方案 B｜单叶片三驱动布置','lead')
    f.text(40,90,'沿叶片变桨轴端视 · 单位 mm · 尺寸用于已声明包络的几何方案','sub')
    ox,oy,scale=458.,459.,.207
    sv=lambda v:np.asarray(v)*[scale,-scale]+[ox,oy]
    f.circle(ox,oy,(RIM_OUT+34)*scale,'#a4b1ba','#f5f8fa',sw='1.7',dash='8 6')
    f.circle(ox,oy,RIM_OUT*scale,'#32617e','#dceefa',sw='1.6')
    f.polygon(sv(rotate(RING.all_points()[::8],-math.pi/RING.z)),fill='#fbfdff')
    f.circle(ox,oy,RING.ref*scale,'#2a81af',dash='4 4',sw='1')
    f.line(ox-21,oy,ox+21,oy);f.line(ox,oy-21,ox,oy+21)
    f.circle(ox,oy,3.5,'#0f4d70','#0f4d70')
    f.text(ox,oy+35,'共同变桨中心','label','middle')
    f.text(ox,oy+63,'带齿内圈和同一片叶片一起转动','sub','middle')
    for i,(angle,c) in enumerate(zip(AZ,coords),1):
        p=math.radians(angle)
        x,y=sv(c)
        f.line(ox,oy,x,y,'#b1c1cc',dash='4 5')
        # Redo the centre segment so the common axis target remains legible.
        f.circle(x,y,R_EIN*scale,'#90aab6',dash='4 4',sw='1.2')
        f.polygon(sv(rotate(PINION.all_points()[::3],p)+c),fill='#c2e2f4')
        f.circle(x,y,PINION.ref*scale,'#3782a3',dash='4 4',sw='1')
        f.circle(x,y,12,'#7aa3bf','#fff',sw='1.2')
        f.text(x,y+6,str(i),'label','middle')
    f.text(458,130,'驱动 1','label','middle')
    f.text(738,675,'驱动 2','label','middle')
    f.text(178,675,'驱动 3','label','middle')
    turn=np.linspace(math.pi/2,-math.pi/6,62)
    xy=[(ox+105*math.cos(a),oy-105*math.sin(a)) for a in turn]
    for a,b in zip(xy[:-1],xy[1:]):
        f.line(*a,*b,stroke='#97a9b6',sw='1.3')
    f.text(ox+113,oy-63,'120°','small')
    f.rect(838,139,359,596,'#c5d9e6','#f2f8fd',rx='13',sw='1')
    for y,heading,lines in [
        (183,'齿轮副',['m16，直齿渐开线，压力角 20°','小齿轮 z24：分度圆 Φ384','内齿圈 z180：分度圆 Φ2880','齿圈毛坯外径 Φ3160']),
        (343,'三个相同安装半径',['轮齿中心距 1248','1：X=0，Y=+1248','2：X=+1080.80，Y=−624','3：X=−1080.80，Y=−624']),
        (500,'固定侧与拆装',['固定轴承外圈、减速器壳体','和电机支座位于轮毂侧','小齿轮先径向内退 45','再沿驱动轴抽出 180']),
        (657,'径向工具包络',['每套 Φ460（虚线圆）','实际轮毂障碍物须按此包络核对'])
    ]:
        f.text(863,y,heading,'label')
        for n,ln in enumerate(lines,1):f.text(863,y+26*n,ln)
    f.text(40,824,'蓝色带齿内圈为运动侧；最外灰色虚线只示意固定侧，未给轴承外圈尺寸。','sub')
    f.done()


def section(out):
    f=Figure(out,1240,735)
    f.text(39,57,'方案 B｜装配间隙与拆装路径','lead')
    f.text(39,90,'通过驱动轴的径向–轴向示意 · 轴向按 mm 比例 · 齿根及间隙在验收表中给出','sub')
    base,scale=248.,.91
    X=lambda z:base+scale*z
    f.line(X(-210),428,X(1000),428,stroke='#9eb2bd',dash='8 6')
    f.line(X(0),151,X(0),531,stroke='#b0c1cc',dash='4 4')
    f.text(X(0),537,'z=0 啮合中面','small','middle')
    f.rect(X(Z_R[0]),207,scale*(Z_R[1]-Z_R[0]),66,'#155b83','#bde0f1')
    f.rect(X(Z_P[0]),273,scale*(Z_P[1]-Z_P[0]),73,'#2d7295','#e3f1fa')
    f.text(X(-180),228,'随叶片转的内齿圈','label','middle')
    f.line(X(-132),244,X(-80),240,arrow=True)
    f.text(X(-133),316,'小齿轮','label','middle')
    f.line(X(-97),323,X(-70),315,arrow=True)
    f.rect(X(70),300,scale*60,18,'#537a8e','#e7eff3')
    f.rect(X(Z_REDUCER[0]),256,scale*(Z_REDUCER[1]-Z_REDUCER[0]),109,'#58798c','#e5ecef',rx='7')
    f.text(X((Z_REDUCER[0]+Z_REDUCER[1])/2),305,'80∶1 减速器','label','middle')
    f.text(X((Z_REDUCER[0]+Z_REDUCER[1])/2),334,'壳体 Φ360 上限','sub','middle')
    f.rect(X(Z_MOTOR[0]),265,scale*(Z_MOTOR[1]-Z_MOTOR[0]),91,'#195d7c','#c5e2f0',rx='8')
    f.text(X((Z_MOTOR[0]+Z_MOTOR[1])/2),305,'驱动电机','label','middle')
    f.text(X((Z_MOTOR[0]+Z_MOTOR[1])/2),334,'电机体 Φ340 上限','sub','middle')
    f.rect(X(105),370,scale*(Z_MOTOR[1]-105),25,'#829daa','#e5eef1')
    f.text(X(370),414,'轮毂侧固定座 / 可拆定位板','small','middle')
    f.line(X(-80),182,X(80),182,both=True)
    f.text(X(0),173,'齿圈齿宽 160','small','middle')
    f.line(X(-70),461,X(70),461,both=True)
    f.text(X(0),487,'小齿轮齿宽 140','small','middle')
    f.line(X(80),220,X(120),220,both=True)
    f.text(X(207),209,'端面到壳体：名义 40 ／最小 35','small','middle')
    f.line(X(89),334,X(89),502,arrow=True)
    f.text(X(178),517,'① 向叶根中心退 45','label','start')
    f.line(X(105),474,X(105+PULL),474,arrow=True)
    f.text(X(303),480,'② 沿 +z 抽出 180','label','start')
    f.line(X(0),605,X(Z_TOOLABLE),605,both=True)
    f.text(X(Z_TOOLABLE/2),594,'从啮合中面起预留可用轴向空间 950','label','middle')
    f.text(45,668,'冷态每副切向侧隙 0.58–0.78；齿宽中心允许轴向总偏差 ±5；后部工具净空 Φ3020。','small')
    f.text(45,703,'径向调整为 ±1.25；运行时由定位面和紧固件固定。45 mm 退让属于卸载后的装拆行程。','sub')
    f.done()


def profile_detail(out):
    f=Figure(out,1240,695)
    f.text(39,57,'方案 B｜齿形与齿根过渡','lead')
    f.text(39,90,'单齿局部展开示意 · 蓝色为工作渐开线，绿色为相切齿根圆弧 · 轮廓点和 DXF 使用精确径向坐标','sub')
    for g,left,name in ((PINION,319.,'24 齿小齿轮'),(RING,917.,'180 齿内齿圈')):
        f.rect(left-277,124,555,518,'#c6d8e2','#f4f9fd',rx='12')
        f.text(left,164,name,'label','middle')
        f.text(left,195,f'分度圆 Φ{2*g.ref:g}　齿顶圆 Φ{2*g.tip:g}　齿根圆 Φ{2*g.root:g}','small','middle')
        half=g.half_profile()
        rr=np.linalg.norm(half,axis=1)
        theta=np.arctan2(half[:,1],half[:,0])
        # Develop along the reference cylinder for clarity. Material extends to the root line.
        bottom=522.
        O=lambda r:bottom-7.0*g.kind*(r-g.root)
        xp=lambda a:left+7.*g.ref*a
        for ix,radius in enumerate((g.ref,g.blend()[0])):
            y=O(radius);f.line(left-220,y,left+220,y,'#a6b8c5',dash='6 6')
            label=('分度圆','工作轮廓与圆弧的切点高程')[ix]
            f.text(left-232,y-9,label,'small')
        v=np.column_stack((xp(theta),np.asarray([O(r) for r in rr])))
        xi=2*left-v[:0:-1,0]
        profile=np.vstack((np.column_stack((xi,v[:0:-1,1])),v))
        f.polygon(profile,stroke='#346c92',fill='#dceef9')
        for i in range(len(v)-1):
            color='#1e8b75' if 120<=i<184 else '#076ea2'
            f.line(*v[i],*v[i+1],stroke=color,sw='2.3')
            a,b=v[i].copy(),v[i+1].copy()
            a[0],b[0]=2*left-a[0],2*left-b[0]
            f.line(*a,*b,stroke=color,sw='2.3')
        f.line(left,214,left,548,'#7994a9',dash='7 5')
        f.text(left,574,f'分度圆齿厚 {g.thickness:.3f}　齿根过渡 R{g.fillet:g}','label','middle')
        f.text(left,610,f'齿宽 {140 if g is PINION else 160}；齿轮中截面对称','small','middle')
    f.done()

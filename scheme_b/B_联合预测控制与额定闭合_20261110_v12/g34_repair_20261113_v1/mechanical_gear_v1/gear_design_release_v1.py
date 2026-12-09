"""Release the reproducible conditional-geometry package; no actual machine or G4 release."""
import argparse
import itertools
import math
from pathlib import Path
import sys

import numpy as np
from scipy.optimize import brentq

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from g34_common import BASE, D34, R34, W34, guard, read, sha, utc
from g4.g4_native_evidence_v3 import write_new
from gear_geometry import (A0, ALPHA, AZ, J0, PINION, RING, RIM_OUT, RE, backlash, inv, load_screen,
    packaging, path, rotate, sweep_once, tolerance_budget, unit, aw)
from gear_drawings import dxf, front, profile_detail, section, write_coordinates


def src(p): return dict(path=str(p),sha256=sha(p))


def polygon_audit(a,n,density=1):
    import shapely
    from shapely.geometry import Polygon
    tooth=PINION.all_points(density)
    lip=RING.all_points(density,range(-10,11))
    A, B = np.arctan2(lip[[0,-1],1],lip[[0,-1],0])
    rim=np.vstack((lip, (RIM_OUT*unit(np.linspace(B,A,200))).T))
    assert Polygon(rim).is_valid and Polygon(tooth).is_valid
    areas=[]
    j=backlash(a)
    for theta in np.linspace(0.,2*math.pi/PINION.z,n):
        co=theta*PINION.z/RING.z-math.pi/RING.z
        sector=Polygon(rotate(rim,co))
        for load,delta in {'neutral':0.,'forward':j/(2*PINION.ref*a/A0),
                           'reverse':-j/(2*PINION.ref*a/A0)}.items():
            gear=Polygon(rotate(tooth,theta+delta)+[a,0.])
            areas.append((load,gear.intersection(sector).area))
    wrong=Polygon(rotate(tooth,math.pi/PINION.z)+[a,0.])
    bad=wrong.intersection(Polygon(rotate(rim,-math.pi/RING.z))).area
    result=dict(shapely_version=shapely.__version__,tested_each_rotation_direction_and_mid_backlash=n,
        evaluated_intersection_count=len(areas),max_neutral_intersection_mm2=max(v for k,v in areas if k=='neutral'),
        max_loaded_intersection_mm2=max(v for k,v in areas if k!='neutral'),
        wrong_phase_reference_intersection_mm2=bad)
    assert result['max_neutral_intersection_mm2']==0 and result['max_loaded_intersection_mm2']<.005
    assert bad>1.
    return result


def angular_phase_check():
    # 120-degree placement is an integer tooth-pitch spacing on this 180-tooth ring.
    spacing=(120/360)*RING.z
    assert spacing==int(spacing) and (120/360)*PINION.z==int((120/360)*PINION.z)
    # Fix the DXF ring phase in global XY even though the first mesh uses the +Y station.
    return dict(layout_positions_deg_from_top_clockwise=[0,120,240],ring_tooth_pitch_count_per_120_deg=int(spacing),
                pinion_tooth_pitch_count_per_120_deg=int((120/360)*PINION.z),
                centreline_requires_ring_tooth_space=True,local_template_phase_relative_to_global_pinion_at_mesh='derived per mesh',
                motor_electrical_phase_offset_assumed_from_mount=False)


def sensitivity(tol):
    def interval(T):
        r=tol['assumed_steel_CTE_per_K']*(PINION.ref+RING.ref)*T
        r+=tol['incremental_loaded_center_change_limit_mm']+tol['incremental_other_center_limit_mm']
        most=tol['additional_tangential_allowance_mm']
        values=[]
        for cold,extra,jm in itertools.product((-tol['cold_center_tolerance_mm'],tol['cold_center_tolerance_mm']),(-r,r),tol['cold_backlash_acceptance_mm']):
            ac=A0+cold
            jref=(jm+2*ac*(inv(aw(ac))-inv(ALPHA)))*A0/ac
            values.append(backlash(ac+extra,jref))
        jmin,jmax=min(values)-most,max(values)+most
        move=math.degrees(jmax/(RING.ref*(A0-r-tol['cold_center_tolerance_mm'])/A0))+tol['reducer_at_blade_deg']
        return dict(gap_min_mm=jmin,gap_max_mm=jmax,max_geometric_reversal_deg=move)
    jlimit=tol['limits']['minimum_operational_backlash_mm']
    vlimit=tol['limits']['maximum_geometric_reversal_travel_deg']
    T_gap=brentq(lambda x:interval(x)['gap_min_mm']-jlimit,15,35)
    T_lash=brentq(lambda x:interval(x)['max_geometric_reversal_deg']-vlimit,15,35)
    return dict(equal_worst_absolute_ring_and_pinion_differential_K=15.,
        admissible_equal_differential_K_with_all_other_terms_at_limits=min(T_gap,T_lash),
        controlling_case='minimum 0.25 mm reserve' if T_gap<T_lash else 'combined reversal',
        at_30K_alternative_not_qualified=interval(30.))


def dimension_check(t,g):
    a=t['operating_tangential_backlash_interval_mm']
    tested=dict(
        contact_ratio=t['minimum_contact_ratio']>=1.5,
        tip_and_root_clearance=min(t['tightest_pinion_tip_ring_root_clearance_mm'],
                                   t['tightest_ring_tip_pinion_root_clearance_mm'])>=3.0,
        contact_only_on_involute=min(t['minimum_pinion_open_involute_margin_mm'],
                                     t['minimum_ring_open_involute_margin_mm'])>0.,
        operating_backlash=a[0]>=.25 and a[1]>a[0],
        total_geometric_reversal=t['bounded_total_reversal_travel_deg']<=.05,
        shaft_tool_retraction=g['minimum_service_inner_tip_gap_mm']>10.,
        full_face_coverage=g['minimum_axial_tooth_edge_margin_mm']>=5.,
        reducer_face_gap=g['minimum_ring_face_to_reducer_case_mm']>=35.,
        tool_radial_and_axial=g['minimum_tool_outer_boundary_margin_mm']>20. and g['minimum_service_depth_margin_mm']>=5.,
        neighbor_tool_space=g['min_neighbor_tool_diameter_clearance_all_retracted_mm']>100.,
        axial_gear_removal=g['minimum_axial_clearance_after_pullout_mm']>=20.,
        lower_bound_ring_rim_thickness=g['root_rim_backing_mm'] >= 3*(PINION.tip-PINION.root))
    assert all(tested.values()),tested
    return tested


def gear_mass_estimate(g):
    # Approximate areas through the nominal XY profile; gear rim is not the entire bearing.
    rho=7850
    ang=np.linspace(0.,math.pi/g.z,2049)
    poly=g.half_profile(4)
    r=np.interp(ang,np.arctan2(poly[:,1],poly[:,0]),np.linalg.norm(poly,axis=1))
    to_si=lambda x,n:x/1000**n
    if g.internal:
        b=.160
        A=g.z*np.trapezoid(RIM_OUT**2-r*r,ang)
        I=.5*g.z*np.trapezoid(RIM_OUT**4-r**4,ang)
    else:
        b=.140
        # Solid blank upper estimate, not a selected shaft or spline interface.
        A=g.z*np.trapezoid(r*r,ang)
        I=.5*g.z*np.trapezoid(r**4,ang)
    return dict(steel_density_assumption_kg_m3=rho,nominal_blank_mass_kg=float(rho*b*to_si(A,2)),
                own_rotation_polar_inertia_kg_m2=float(rho*b*to_si(I,4)),
                blank_excludes_bolts_bearings_holes_and_webs=True)


def verify_dxf(out):
    l=out.read_text(encoding='ascii').splitlines()
    assert len(l)%2==0
    pairs=list(zip(l[::2],l[1::2]))
    body=[];shape=None
    for code,value in pairs:
        if code=='0':
            if shape: body.append(shape)
            shape=[] if value=='LWPOLYLINE' else None
        elif shape is not None:shape.append((code,value))
    assert ('70','4') in pairs and ('9','$INSUNITS') in pairs
    parsed={}
    for p in body:
        d=dict(p)
        x=[float(v) for k,v in p if k=='10'];y=[float(v) for k,v in p if k=='20']
        assert len(x)==len(y)==int(d['90'])
        if d['8'] in ('RING_TOOTH','PINION'):
            assert d['70']=='1'
            parsed.setdefault(d['8'],[]).append(np.asarray([x,y]).T)
    assert {k:len(v) for k,v in parsed.items()}=={'RING_TOOTH':1,'PINION':3}
    radii=np.linalg.norm(parsed['RING_TOOTH'][0],axis=1)
    assert abs(min(radii)-RING.tip)<1e-6 and abs(max(radii)-RING.root)<1e-6
    # Independent check of exported outlines, including real assembly phasing at each axis.
    from shapely.geometry import Polygon
    bore=Polygon(parsed['RING_TOOTH'][0])
    for p,g in zip(parsed['PINION'],AZ,strict=True):
        c=A0*unit(math.radians(g))
        radii=np.linalg.norm(p-c,axis=1)
        assert abs(min(radii)-PINION.root)<1e-6 and abs(max(radii)-PINION.tip)<1e-6
        assert bore.covers(Polygon(p)), 'Export has assembled interference'
    return dict(named_gear_contours=4,ring_profile_vertices=len(parsed['RING_TOOTH'][0]),
                pinion_profile_vertices=len(parsed['PINION'][0]),unit='millimetres',
                zero_overlap_no_load_in_exported_assembly_all_three=True)


def markdown(q):
    g=q['assembly'];t=q['mesh_and_backlash'];ls=q['mechanical_screen'];s=q['sensitivity']
    ring=q['ring'];p=q['pinion']
    return f"""# 方案 B：单叶片三驱动齿形与装配间隙初步设计

已完成**给定包络下可复算的齿形和几何装配方案**。端视1号上、2号右下、3号左下，相隔120°；三套电机、减速器、外小齿轮驱动同一带齿内圈，内圈与叶片固定。轴承外圈、三套驱动的固定座和减速器壳体均在轮毂侧。设计用于本项目仿真与布置复核，现场轮毂、承载轴承和减速机接口需按所列包络复核。

![端视布局](G4_单叶片三驱动端视.svg)

## 齿形和安装坐标

齿面是直齿渐开线，模数 16 mm，压力角 20°，中截面不变位；以减少分度圆齿厚分配侧隙。内齿圈齿顶从标准齿顶量 16 mm 缩短至 13.6 mm，使工作接触留在两条渐开线内；根部圆弧和齿根圆、渐开线均相切。

| 参数 | 24齿外小齿轮 | 180齿内齿圈 |
|---|---:|---:|
| 分度圆直径 / mm | {p['pitch_diameter_mm']:.0f} | {ring['pitch_diameter_mm']:.0f} |
| 基圆直径 / mm | {p['base_diameter_mm']:.3f} | {ring['base_diameter_mm']:.3f} |
| 齿顶圆直径 / mm | {p['tip_diameter_mm']:.1f} | {ring['tip_diameter_mm']:.1f} |
| 齿根圆直径 / mm | {p['root_diameter_mm']:.0f} | {ring['root_diameter_mm']:.0f} |
| 分度圆齿厚 / mm | {p['pitch_tooth_thickness_mm']:.3f} | {ring['pitch_tooth_thickness_mm']:.3f} |
| 齿根过渡半径 / mm | {p['nominal_tangent_fillet_radius_mm']:.0f} | {ring['nominal_tangent_fillet_radius_mm']:.0f} |
| 齿宽 / mm | 140 | 160 |

内齿圈毛坯外径 3160 mm，此尺寸不代表整个轴承组件外径。中心距 1248 mm，从叶根中心取 X 向右、Y 向上：X/Y 分别为 (0,1248)、(1080.800,−624)、(−1080.800,−624) mm。传动链为 80∶1 减速器 × 180/24 = 600∶1；80∶1 是每台减速器的接口要求，未指定商品型号。装配中截面以齿相对齿槽的中间位置交付；每 120° 恰隔 60 个内齿圈齿距。安装角不作为电机电角度或实机齿隙初态。

小齿轮两齿面各预留轴向抛物修形 60 μm（中截面为零，到两个端面最大），端面棱边去锐 0.5 mm。给出的 DXF 和坐标是最大材料量中截面；制造所用插齿刀/成形加工路线必须复核能得到规定相切圆弧、根底宽度和齿形。齿轮轴线对叶片轴线的偏斜设计目标 ≤0.02°，相当于在 140 mm 齿宽两端错开 {g['lead_displacement_across_140mm_mm']:.3f} mm。

![齿形](G4_齿形和齿根过渡.svg)

## 齿隙、装配与拆出

在 20 ℃ 基准状态逐副测切向侧隙，目标 0.68 mm，验收 0.58–0.78 mm。测点按齿圈供应商检验标记、径向最大偏心点及全工作转角实际扫掠范围登记；固定齿圈或小齿轮，用另一端切向百分表或高分辨率编码器双向读数，不把减速器空回混入齿轮副侧隙。安装后状态的等效冷态中心距允许 ±0.15 mm，径向位置用 ±1.25 mm 的调整机构修正，调好后通过定位面、固定键/销和紧固件承载。按齿宽分中，轴向合计允许 ±5 mm。实际工作温差、环挠曲和侧隙须根据实机测量重新确认。

| 校核项 | 已声明几何与容差下的结果 |
|---|---:|
| 最小横向重合度（标称 {t['nominal']['transverse_contact_ratio']:.3f}） | {t['minimum_contact_ratio']:.3f} |
| 小齿轮齿顶对内齿圈齿根最小净距 | {t['tightest_pinion_tip_ring_root_clearance_mm']:.3f} mm |
| 内齿圈齿顶对小齿轮齿根最小净距 | {t['tightest_ring_tip_pinion_root_clearance_mm']:.3f} mm |
| 小齿轮／内齿圈工作渐开线离根圆弧最小径向余量 | {t['minimum_pinion_open_involute_margin_mm']:.3f}／{t['minimum_ring_open_involute_margin_mm']:.3f} mm |
| 运行切向侧隙（条件区间） | {t['operating_tangential_backlash_interval_mm'][0]:.3f}–{t['operating_tangential_backlash_interval_mm'][1]:.3f} mm |
| 叶片侧最大总反向几何空程（减速器输出≤2角分） | {t['bounded_total_reversal_travel_deg']:.5f}° |
| 齿宽轴向错位后的最小齿缘余量 | {g['minimum_axial_tooth_edge_margin_mm']:.1f} mm |
| 齿圈端面与减速器壳体最小距离 | {g['minimum_ring_face_to_reducer_case_mm']:.1f} mm |
| 内退 45 mm，已完全脱开时的齿顶最小径向间距 | {g['minimum_service_inner_tip_gap_mm']:.2f} mm |
| 再轴向抽出 180 mm 后，小齿轮与齿圈轴向净距 | {g['minimum_axial_clearance_after_pullout_mm']:.1f} mm |

运行侧隙区间只对以下差值成立：齿圈和小齿轮分别相对轮毂温差绝对值≤15 K，钢膨胀系数 12×10⁻⁶/K，工作受力引起的相对径向位移≤0.06 mm，余量 0.02 mm，另给测量及等效化模型 0.03 mm 的切向余量。等效中心位移按两个分度圆径向膨胀差的绝对值之和取界；它没有识别真实温度、齿圈椭圆化或齿宽载荷分布。温差同时增长到 {s['admissible_equal_differential_K_with_all_other_terms_at_limits']:.2f} K 时即用完最紧的尺寸余量；若取 30 K，本方案不能同时满足 0.25 mm 运行侧隙余量和 0.05° 总几何回差目标。**几何回差与 G4 的闭环跟踪门槛须分别核验。**

固定壳体、轴承和电机安装空间须满足：单套减速器外包 Φ360 mm、电机整机体 Φ340 mm（项目定子 Φ310 mm）、工具包络 Φ460 mm；啮合中面后部至少需要 Φ3020 mm 的无障碍包络和 950 mm 的维修深度。选用**正常定位面 + 拆装导向**分离的座架；满 45 mm 内退仅在解除载荷、定位紧固件放开后使用。金属件间空程由倾角、齿形和齿距、弹性变形共同约束；如果齿圈厂家实际尺寸、热变形或减速器回差超出表中边界，该装配设计要重新定寸。

![安装剖面](G4_装配间隙与维修剖面.svg)

## 承载接口和验证边界

冻结 G1 的 192 条控制轨迹中原始支路峰值最大 {ls['old_verified_G1_single_branch_peak_Nm']/1000:.3f} kN·m。暂按 120 kN·m 单支路叶片侧扭矩为选型载荷，包含比该峰值高约 {(ls['ratio_to_old_peak']-1)*100:.1f}% 的设计裕量；180 kN·m 是原工况总外载输入，不拿来代替单齿轮最大载荷。对应单小齿轮切向力约 {ls['Ft_per_drive_N']/1000:.2f} kN，径向力 {ls['Fr_per_drive_N']/1000:.2f} kN；在项目筛算局部载荷系数 1.5 下，支承法向界面按 {ls['bearing_mesh_force_support_interface_factored_N']/1000:.2f} kN 预留，减速器输出重复峰值接口至少 {ls['conservative_output_torque_interface_Nm']/1000:.1f} kN·m（在理想 16.0 kN·m 上预留 5%，后续用供应商效率和工况谱核算）。

用 125 mm 的假定有效接触宽做钢/钢弹性赫兹和名义截面弯曲筛算：节线约 {ls['nominal_pitch_line_Hertz_MPa']:.1f} MPa；把整副最大作用力全放在单个齿对最不利位置约 {ls['worst_all_mesh_force_at_one_pair_Hertz_MPa']:.1f} MPa；小齿轮与齿圈名义齿根截面应力量级分别为 {ls['form_bending_screen']['pinion']['nominal_section_sum_MPa']:.0f} 与 {ls['form_bending_screen']['ring']['nominal_section_sum_MPa']:.0f} MPa。这些是筛算需求，不是材料许用值、点蚀/齿根疲劳安全系数或寿命。需要实际载荷谱、材料与热处理许用值、齿根应力集中、齿圈变形及可靠润滑条件才能按 ISO 6336 做强度与寿命放行。

实做校核包括两套独立算法：一整齿距的极坐标扫掠（正、反两侧贴合及齿槽中间位置），另用平面多边形求交，并用有意的错误齿相做反例。DXF 回读检查三副齿轮在同一真实位置无重叠。三个安装方位不改变各电机本地电角的定义。由齿圈毛坯估出的极惯量单列在 JSON，已有叶片侧名义惯量如包含既有齿圈，应按差值入账。

几何可以用于下一轮**带回差的机械仿真**：每支路使用自己的齿侧死区、支承柔度和装配误差，对反转与停机留出独立检验。当前冻结 G4 对象仍是无几何回差的弹簧阻尼口径，本方案的数值没有写入冻结对象，也没有给出新的 G4 性能结论。最终制造还须以实际轮毂轴承接口、疲劳与磨损验算和装配回读为准。

参考：[ISO 21771-1:2024 几何](https://www.iso.org/standard/84949.html) · [ISO 21771-2:2025 齿厚和侧隙](https://www.iso.org/standard/78378.html) · [KHK 内齿轮干涉分类](https://khkgears.net/pdf/internal-tech.pdf) · [ISO 6336-1:2019 承载计算适用范围](https://www.iso.org/standard/63819.html) · [NREL DG03 变桨滚动轴承](https://docs.nrel.gov/docs/fy24osti/89161.pdf)。

配套文件：[比例 DXF](pitch_gear_assembly_mm.dxf) · [小齿轮坐标](pinion_tooth_sector_mm.csv) · [内齿圈坐标](ring_tooth_sector_mm.csv) · [原始校核和哈希](gear_design_numeric.json)。
"""


def main(output):
    guard()
    assert output.resolve().parent == BASE.resolve() and not output.exists()
    layout_path=R34/'g4_common_blade_layout_audit_20261119f.json'
    layout=read(layout_path)
    assert sha(layout['image']['path'])==layout['image']['sha256'] and len(layout['three_branches'])==3
    prot=D34/'g4_experiment_protocol_root_v2.json'
    assert read(prot)['same_resource_contract']['gear_ratio']==RE*RING.z/PINION.z==600
    old_path=R34/'g4_recheck_g1_metrics_20261118a.json'
    old=read(old_path)
    assert old['all_rows_match_frozen_csv'] and len(old['rows'])==192 and old['formal_G4_trajectories']==0
    peak_row=max(old['rows'],key=lambda row:row['metrics']['tau_peak_Nm'])
    peak=peak_row['metrics']['tau_peak_Nm']
    mesh=tolerance_budget(); assembly=packaging(mesh); load=load_screen(peak,mesh)
    tests=dimension_check(mesh,assembly)
    angle_check=angular_phase_check()
    work=[]
    for a in (A0-mesh['net_all_geometry_center_offset_mm'],A0,A0+mesh['net_all_geometry_center_offset_mm']):
        stage=sweep_once(a,1,181,backlash(a))
        refined=sweep_once(a,2,361,backlash(a))
        for k in ('centered','positive_flank','negative_flank'):
            assert abs(stage[k]['min_radial_difference_mm']-refined[k]['min_radial_difference_mm'])<.005
        assert refined['centered']['min_radial_difference_mm']>0
        assert all(abs(refined[k]['min_radial_difference_mm']) < .002 for k in ('positive_flank','negative_flank'))
        assert refined['wrong_tooth_phase']['min_radial_difference_mm']<-25
        work.append(dict(centre_mm=a,coarse_181_positions=stage,refined_361_positions=refined,
                         independent_planar_intersection=polygon_audit(a,21,2)))
    output.mkdir(exist_ok=False)
    files=dict(front=output/'G4_单叶片三驱动端视.svg',section=output/'G4_装配间隙与维修剖面.svg',
              tooth=output/'G4_齿形和齿根过渡.svg',dxf=output/'pitch_gear_assembly_mm.dxf',
              pinion=output/'pinion_tooth_sector_mm.csv',ring=output/'ring_tooth_sector_mm.csv')
    coords=np.asarray(assembly['gear_pitch_centres_xy_mm'])
    front(files['front'],coords);section(files['section']);profile_detail(files['tooth'])
    dxf(files['dxf'],PINION.all_points(),RING.all_points(),coords)
    write_coordinates(files['pinion'],PINION,2)
    write_coordinates(files['ring'],RING,2)
    checks=verify_dxf(files['dxf'])
    data=dict(schema='B_G4_SINGLE_BLADE_THREE_PINION_MECHANICAL_PRE_DESIGN_V1',utc=utc(),
        early_design_not_released_for_manufacture=True,sources=dict(protocol=src(prot),g1_trace_recheck=src(old_path),
                    branch_layout=src(layout_path),source_image=layout['image']),
        source_scripts=[src(p) for p in sorted(Path(__file__).resolve().parent.glob('*.py'))],
        numeric_model_units={'geometry':'mm','angle':'degree except explicit rad','force':'N','torque':'N*m','stress':'MPa'},
        pinion=PINION.report(),ring=RING.report(),mesh_and_backlash=mesh,assembly=assembly,
        mechanical_screen=load,backlash_sweep=work,sensitivity=sensitivity(mesh))
    data.update(layout_phase=angle_check,geometry_gates=tests,export_validation=checks,
        old_highest_trace={'case_id':peak_row['metrics']['case_id'],'branch':peak_row['checks']['peak_locator']['branch'],
                           'at_s':peak_row['checks']['peak_locator']['t_s'],'actual_branch_peak_Nm':peak},
        gear_pinions_blank_and_rotating_rim_inertia={'single_pinion':gear_mass_estimate(PINION),'ring':gear_mass_estimate(RING)},
        artifacts={k:src(p) for k,p in files.items()},geometric_pre_design_pass=True,iso6336_fatigue_pass=False,
        actual_hub_CAD_readback=False,mechanical_data_integrated_into_frozen_G4=False,G4_pass=False)
    write_new(output/'gear_design_numeric.json',data)
    with (output/'齿形与装配间隙设计说明.md').open('x',encoding='utf-8',newline='\n') as f:f.write(markdown(data))
    guard()
    print('GEAR_GEOMETRY_AND_CLEARANCE_PRE_DESIGN_PASS',len(tests),checks,output,flush=True)


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    sys.path.insert(0,str(W34/'_temp/gear_deps_20261119'))
    main(args.out)

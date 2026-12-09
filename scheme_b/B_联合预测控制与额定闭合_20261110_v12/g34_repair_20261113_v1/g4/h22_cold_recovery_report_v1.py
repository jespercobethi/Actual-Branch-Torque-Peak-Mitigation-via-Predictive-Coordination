"""Bind the cold pass to its actual native solves and record the two current endpoints."""
import argparse
import math
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE.parent))
from g34_common import BASE, guard, read, utc
from h22_initial_protocol_v1 import H, OMEGA
from h22_cold_voltage_recovery_v1 import FAILED, HOT_FINE, NEW, verify_artifacts
from g4_native_queue_runner_v3 import check_sources, source, write_new


def actual(result):
    check_sources([result['manifest']])
    assert result['manifest']==source(NEW)
    assert result['cold_voltage_issue_resolved_at_20C_native_M1']
    assert result['time_refinement']['converged'] and len(result['operating_point_evidence'])==2
    assert not result['whole_motor_or_housing_frozen'] and not result['real_continuous_rating_pass']
    r=[]
    for w in result['operating_point_evidence']:
        check_sources([w['data']])
        a=read(w['data']['path'])
        verify_artifacts(a)
        assert a['conditional_22kW_point_on_charged_shaft_screen']
        assert a['test_conditions']==w['measured'] and all(a['numerical_work_point_checks'].values())
        r.append((w['data'],a))
    assert r[0][1]['case']['time_step_s']==2*r[1][1]['case']['time_step_s']
    return r


def summarize(result_path, out):
    guard()
    summary=read(result_path)
    records=actual(summary)
    c0,c1=[r[1] for r in records]
    old,hot=map(read,(FAILED,HOT_FINE))
    manifest=read(NEW);check_sources([manifest['h22_target']])
    t=read(manifest['h22_target']['path'])
    assert t['mechanical_rpm']==1160 and t['rated_output_W']==22000
    p=t['high_power_variant']
    vdc=p['minimum_DC_for_this_design_screen_V']
    gate=p['usable_modulation_fraction_of_Vdc_over_sqrt3']*vdc/math.sqrt(3)
    def info(doc):
        case,w=doc['case'],doc['test_conditions']
        pk=math.hypot(case['id_A'],case['iq_A']);v=w['required_minimum_DC_for_declared_fraction_V']
        U0=w['terminal_base_peak_V']
        return dict(T_C=case['temperature_C'],Id_A=case['id_A'],Iq_A=case['iq_A'],
            native_dt_microseconds=case['time_step_s']*1e6,
            conditional_shaft_kW=w['conservative_conditional_shaft_W']/1000,
            conditional_shaft_Nm=w['conservative_conditional_shaft_Nm'],
            participating_phase_peak_A=pk,phase_rms_A=pk/math.sqrt(2),
            conditional_required_bus_V=v,margin_to_minimum_bus_V=vdc-v,
            original_leakage_voltage_screen_unchanged=True,
            computed_leakage_term_headroom_mH_under_original_bound=1000*(gate-U0)/(3*OMEGA*pk))
    x,y,z,k=map(info,(old,c0,c1,hot))
    assert (x['T_C'],y['T_C'],z['T_C'],k['T_C'])==(20,20,20,120)
    assert y['native_dt_microseconds']==x['native_dt_microseconds']
    pmax=max(summary['time_refinement']['loss_mean_relative'].values())*100
    data=dict(schema='B_H22_COLD_VERIFIED_CURRENT_ENDPOINTS_V1',utc=utc(),cold_pass=source(result_path),
        cold_q102_retained_rejection=source(FAILED),unchanged_hot_q102=source(HOT_FINE),
        temperature_indexed_current_requests_only_at_measured_finite_points={'20C':[-52,94],'120C':[-52,102]},
        no_unverified_temperature_interpolation_or_control_release=True,
        expected_minimum_dc_bus_stays_V=vdc,source_of_voltage_reserve=manifest['h22_target'],
        comparison=dict(cold_original=x,cold_repaired_coarse=y,cold_repaired_fine=z,hot_baseline=k),
        matched_coarse_voltage_decrease_V=x['conditional_required_bus_V']-y['conditional_required_bus_V'],
        matched_coarse_shaft_kW_decrease=x['conditional_shaft_kW']-y['conditional_shaft_kW'],
        timestep_comparison_max_loss_difference_percent=pmax,
        real_continuous_rating_pass=False,G4_pass=False)
    write_new(out,data)
    report=BASE/'B_22kW额定设计与核验_20261119/03_H22冷态电压修正确认.md'
    def table_row(name,row):
        return (f"| {name} | {row['T_C']} | {row['Id_A']}/{row['Iq_A']} | {row['native_dt_microseconds']:.3f} | "
                f"{row['conditional_shaft_kW']:.4f} | {row['conditional_shaft_Nm']:.2f} | "
                f"{row['conditional_required_bus_V']:.3f} | {row['margin_to_minimum_bus_V']:+.3f} |")
    table='\n'.join(table_row(name,row) for name,row in (
        ('原冷态（电压未通过）',x),('修正冷态，粗步长',y),('修正冷态，细步长',z),('已验热态，细步长',k)))
    with report.open('x',encoding='utf-8',newline='\n') as f:
        f.write(f"""# H22：冷态 380 V 电压门槛修正确认

20 ℃ 的 1,160 r/min 数值点已在**原 380 V 最低母线、8% 调制余量和 0.30 mH 假设漏感**下通过：冷态把 \(I_q\) 从 102 A 降到 94 A，\(I_d\) 仍为 −52 A；120 ℃ 的已验点保留 −52／102 A。此次调整未改功率目标、电压条件、控制信息合同或旧实验结果。

| 工况 | 温度 / ℃ | Id/Iq / A | 步长 / μs | 条件轴功率 / kW | 条件轴转矩 / N·m | 最低母线需求 / V | 相对 380 V 的余量 / V |
|---|---:|---:|---:|---:|---:|---:|---:|
{table}

同样采用冷态粗步长时，需求降低 **{data['matched_coarse_voltage_decrease_V']:.3f} V**，轴功率下降 **{data['matched_coarse_shaft_kW_decrease']:.4f} kW**，仍高于 22 kW。细步长的相峰值为 **{z['participating_phase_peak_A']:.2f} A**，相有效值 **{z['phase_rms_A']:.2f} A**。粗细步长的最大分项平均损耗差 **{pmax:.3f}%**，小于 5% 门槛；平均转矩相对差 **{100*summary['time_refinement']['moving_torque_mean_relative']:.6f}%**。两次真实原生工程、原始相量和磁体场放行记录都已保存。

这里得到的是两个已量化的电流工作点，未指定温度中间点如何插值，也未把电流表写入旧 G4 主程序。完整新版仍需要空间网格、连续热源和实机工作制证据；S 组尚不采用本次修正结果跑正式整机验证。

[原冷态失败回执](<{FAILED.as_posix()}>) · [新版两次冷态读回](<{result_path.as_posix()}>) · [冷、热设计端点汇总](<{out.as_posix()}>)
""")
    print('H22_COLD_VOLTAGE_COMPARISON',z['conditional_shaft_kW'],z['conditional_required_bus_V'],report,flush=True)
    guard()


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--result',type=Path,required=True);parser.add_argument('--out',type=Path,required=True)
    a=parser.parse_args()
    assert a.out.resolve().parent==H.resolve()
    summarize(a.result,a.out)

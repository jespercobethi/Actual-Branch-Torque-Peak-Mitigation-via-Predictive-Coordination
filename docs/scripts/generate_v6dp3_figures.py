"""Generate 4 publication-grade 300-dpi thesis figures from verified H22 v1 & v6d_p3 receipts/waveforms."""
import json
import pathlib

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False
plt.rcParams["axes.linewidth"] = 0.9
plt.rcParams["xtick.direction"] = "in"
plt.rcParams["ytick.direction"] = "in"

OUT_DIRS = [
    pathlib.Path(r"E:\ChatGPT\第二论文\figures_v6dp3_20261229"),
    pathlib.Path(r"E:\二论文\figures_v6dp3_20261229"),
]
for d in OUT_DIRS:
    d.mkdir(parents=True, exist_ok=True)

AUDIT_V1 = json.loads(pathlib.Path(r"E:\ChatGPT\第二论文\h22_final_audit_v6dp2b_20261228.json").read_text(encoding="utf-8"))
AUDIT_P3 = json.loads(pathlib.Path(r"C:\Users\xuan1\.gemini\antigravity\brain\eb74a44d-c8fe-4c09-9a85-a359281f3cda\scratch\h22_final_audit_v6dp3.json").read_text(encoding="utf-8"))

SREL = pathlib.Path(r"E:\B_G34_20261113_v1\g4\h22_fullsuite_20261119ag\S_release")

# Colorblind-safe academic palette
C_BLUE = "#0072B2"
C_ORANGE = "#D55E00"
C_GREEN = "#009E73"
C_PURPLE = "#CC79A7"
C_GRAY = "#555555"
C_GOLD = "#E69F00"


def save_fig(fig, name):
    for d in OUT_DIRS:
        fig.savefig(d / name, dpi=300, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def make_fig1_v003():
    """Fig 1: V003 counter-phase torsional oscillation & gain-0.8 vs gain-1.0 recovery."""
    p_base = SREL / "H22_D_C_campaign_v1/validation/V003_T40_policy0_window_gain_1.00/state.npy"
    p_g08 = SREL / "H22_D_C_campaign_v1/validation/V003_T40_risk_s45_e1000_a10_gain_0.80/state.npy"
    p_g10 = SREL / "H22_D_C_campaign_v2_p3/ablation/posthoc_v1_risk_g1p0_validation/V003_T40.0_risk_s45_e1000_a10_gain_1.00/state.npy"

    st_b = np.load(p_base)
    st_08 = np.load(p_g08)
    st_10 = np.load(p_g10)

    tb = np.arange(len(st_b)) * 1e-4
    t08 = np.arange(len(st_08)) * 1e-4
    t10 = np.arange(len(st_10)) * 1e-4
    rpm = 60.0 / (2.0 * np.pi)

    fig, axes = plt.subplots(2, 2, figsize=(11.5, 7.2), dpi=300)
    fig.suptitle("V003（40 ℃ 极端重载突卸）反相扭振越界机理与同刚度恢复对照", fontsize=13, fontweight="bold", y=0.98)

    # (a) Branch 2 motor speed full 6 s
    ax = axes[0, 0]
    ax.plot(tb[::10], st_b[::10, 5] * rpm, color=C_GRAY, lw=1.2, label="policy0_window (gain=1.0, max 193 rpm)")
    ax.plot(t10[::10], st_10[::10, 5] * rpm, color=C_BLUE, lw=1.3, label="risk (gain=1.0, 完赛 max 334 rpm)")
    ax.plot(t08[::10], st_08[::10, 5] * rpm, color=C_ORANGE, lw=1.4, label="risk (gain=0.8, t=4.488 s 越界 -500.1 rpm)")
    ax.axhline(-500.0, color="red", ls="--", lw=1.0, label="场图速度域下界 (-500 rpm)")
    ax.axvline(4.446, color="black", ls=":", lw=0.9)
    ax.annotate("t=4.446 s 阶跃卸载\n(97→18 kN·m)", xy=(4.446, -260), xytext=(4.65, -350),
                fontsize=8.3, arrowprops=dict(arrowstyle="->", color="black", lw=0.8))
    ax.set_title("(a) 支路 2 电机转速全时程对比", fontsize=10.5)
    ax.set_xlabel("时间 (s)")
    ax.set_ylabel("电机转速 (r/min)")
    ax.set_ylim(-560, 320)
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=7.8, loc="lower left", framealpha=0.92)

    # (b) Zoomed 3.8..4.6 s counter-phase Branch 1 vs Branch 2 (gain 0.8 vs 1.0)
    ax = axes[0, 1]
    m08 = (t08 >= 3.8) & (t08 <= 4.55)
    m10 = (t10 >= 3.8) & (t10 <= 4.6)
    ax.plot(t08[m08][::5], st_08[m08][::5, 1] * rpm, color=C_GOLD, lw=1.3, ls="-", label="gain=0.8 支路 1 转速")
    ax.plot(t08[m08][::5], st_08[m08][::5, 5] * rpm, color=C_ORANGE, lw=1.5, ls="-", label="gain=0.8 支路 2 转速")
    ax.plot(t10[m10][::5], st_10[m10][::5, 5] * rpm, color=C_BLUE, lw=1.3, ls="--", label="gain=1.0 支路 2 转速")
    ax.axhline(-500.0, color="red", ls="--", lw=1.0)
    ax.axvline(4.446, color="black", ls=":", lw=0.9)
    ax.scatter([4.488], [-500.1], color="red", s=36, zorder=5)
    ax.annotate("-500.10 rpm\n越界保护", xy=(4.488, -500.1), xytext=(4.12, -485),
                fontsize=8.5, color="red", arrowprops=dict(arrowstyle="->", color="red", lw=0.9))
    ax.set_title("(b) 3.8–4.6 s 局部放大：支路 1/2 反相扭振与卸载叠加", fontsize=10.5)
    ax.set_xlabel("时间 (s)")
    ax.set_ylabel("电机转速 (r/min)")
    ax.set_ylim(-560, 420)
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=8, loc="upper left", framealpha=0.92)

    # (c) Branch 2 q-axis current iq
    ax = axes[1, 0]
    ax.plot(tb[::15], st_b[::15, 7], color=C_GRAY, lw=1.1, label="policy0_window (gain=1.0)")
    ax.plot(t10[::15], st_10[::15, 7], color=C_BLUE, lw=1.2, label="risk (gain=1.0)")
    ax.plot(t08[::15], st_08[::15, 7], color=C_ORANGE, lw=1.2, alpha=0.9, label="risk (gain=0.8)")
    ax.axhline(80.0, color="gray", ls=":", lw=0.8)
    ax.axhline(-80.0, color="gray", ls=":", lw=0.8)
    ax.set_title("(c) 支路 2 交轴电流 $i_{q,2}$ 响应", fontsize=10.5)
    ax.set_xlabel("时间 (s)")
    ax.set_ylabel("交轴电流 $i_q$ (A)")
    ax.set_ylim(-90, 90)
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=8, loc="lower left", framealpha=0.92)

    # (d) Blade pitch angle beta
    ax = axes[1, 1]
    ax.plot(tb[::15], np.degrees(st_b[::15, 12]), color=C_GRAY, lw=1.3, label="policy0_window (gain=1.0, RMSE=0.0597°)")
    ax.plot(t10[::15], np.degrees(st_10[::15, 12]), color=C_BLUE, lw=1.3, ls="--", label="risk (gain=1.0, RMSE=0.0499°)")
    ax.plot(t08[::15], np.degrees(st_08[::15, 12]), color=C_ORANGE, lw=1.3, ls=":", label="risk (gain=0.8, t=4.488 s 中止)")
    ax.set_title("(d) 桨距角 $\\beta$ 跟踪轨迹（无发散，仅单支路擦边）", fontsize=10.5)
    ax.set_xlabel("时间 (s)")
    ax.set_ylabel("桨距角 $\\beta$ (°)")
    ax.grid(True, alpha=0.25)
    ax.legend(fontsize=8, loc="lower right", framealpha=0.92)

    fig.tight_layout(rect=[0, 0, 1, 0.95])
    save_fig(fig, "Fig1_V003_Mechanism_Gain0p8_vs_1p0.png")


def make_fig2_cohorts():
    """Fig 2: Cohort comparison across v1 (gain mismatch) vs v2_p3 (matched gain 1.0)."""
    v1_v = AUDIT_V1["stage5_cohorts"]["validation"]["diagnostic_completed_pairs_performance"]
    v1_s = AUDIT_V1["stage5_cohorts"]["stress"]["official_performance"]
    p3_v = AUDIT_P3["p3_independent_cohorts"]["validation"]
    p3_s = AUDIT_P3["p3_independent_cohorts"]["stress"]
    blk_e = AUDIT_P3["blockE_hot_stress_large_V80_v2_T100"]

    labels = [
        "v1 V80\n40℃\n0.8 vs 1.0",
        "v1 S16\n100℃\n0.8 vs 1.0",
        "v2 V80\n40℃\n1.0 vs 1.0",
        "v2 S16\n100℃\n1.0 vs 1.0",
        "v2 V80热态\n100℃\n1.0 vs 1.0",
    ]
    heavy_red = [
        v1_v["heavy_mean_peak_reduction_percent"],
        v1_s["heavy_mean_peak_reduction_percent"],
        p3_v["heavy_mean_peak_reduction_pct"],
        p3_s["heavy_mean_peak_reduction_pct"],
        blk_e["heavy_mean_peak_reduction_pct"],
    ]
    exc_red = [
        (1 - v1_v["candidate"]["mean_common_excess_integral_Nms"] / v1_v["reference"]["mean_common_excess_integral_Nms"]) * 100,
        (1 - v1_s["candidate"]["mean_common_excess_integral_Nms"] / v1_s["reference"]["mean_common_excess_integral_Nms"]) * 100,
        (1 - p3_v["cand_excess_int_Nms"] / p3_v["base_excess_int_Nms"]) * 100,
        (1 - p3_s["cand_excess_int_Nms"] / p3_s["base_excess_int_Nms"]) * 100,
        (1 - blk_e["cand_excess_int_Nms"] / blk_e["base_excess_int_Nms"]) * 100,
    ]
    rmse_chg = [
        (v1_v["candidate"]["mean_angle_rmse_deg"] / v1_v["reference"]["mean_angle_rmse_deg"] - 1) * 100,
        (v1_s["candidate"]["mean_angle_rmse_deg"] / v1_s["reference"]["mean_angle_rmse_deg"] - 1) * 100,
        (p3_v["cand_mean_rmse_deg"] / p3_v["base_mean_rmse_deg"] - 1) * 100,
        (p3_s["cand_mean_rmse_deg"] / p3_s["base_mean_rmse_deg"] - 1) * 100,
        (blk_e["cand_mean_rmse_deg"] / blk_e["base_mean_rmse_deg"] - 1) * 100,
    ]

    x = np.arange(len(labels))
    fig, axes = plt.subplots(1, 3, figsize=(13.5, 4.6), dpi=300)
    fig.suptitle("H22 高保真独立队列性能对比：v1（增益错配 0.8 vs 1.0）与 v2_p3（同刚度 1.0 vs 1.0）", fontsize=12.5, fontweight="bold", y=1.01)

    colors_bar = [C_ORANGE, C_ORANGE, C_BLUE, C_BLUE, C_GREEN]
    # Panel 1: Heavy peak reduction
    ax = axes[0]
    bars = ax.bar(x, heavy_red, color=colors_bar, width=0.58, edgecolor="black", lw=0.6)
    ax.axhline(5.0, color="red", ls="--", lw=1.0, label="5% 原门槛")
    for b, val in zip(bars, heavy_red):
        ax.text(b.get_x() + b.get_width() / 2, val + 0.14, f"{val:.2f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_title("(a) 重载子集峰值转矩降幅 (%)", fontsize=10.5)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=7.6)
    ax.set_ylim(0, 5.8)
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(fontsize=8)

    # Panel 2: Excess integral reduction
    ax = axes[1]
    bars = ax.bar(x, exc_red, color=colors_bar, width=0.58, edgecolor="black", lw=0.6)
    for b, val in zip(bars, exc_red):
        ax.text(b.get_x() + b.get_width() / 2, val + 0.8, f"-{val:.1f}%", ha="center", va="bottom", fontsize=8.5, fontweight="bold")
    ax.set_title("(b) 公共超限积分降幅 (%)", fontsize=10.5)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=7.6)
    ax.set_ylim(0, 38)
    ax.grid(True, axis="y", alpha=0.25)

    # Panel 3: RMSE change
    ax = axes[2]
    c_rmse = [C_ORANGE if v > 0 else C_GREEN for v in rmse_chg]
    bars = ax.bar(x, rmse_chg, color=c_rmse, width=0.58, edgecolor="black", lw=0.6)
    ax.axhline(0.0, color="black", lw=0.8)
    ax.axhline(5.0, color="red", ls="--", lw=1.0, label="+5% 伤害上限")
    for b, val in zip(bars, rmse_chg):
        off = 1.0 if val >= 0 else -2.8
        ax.text(b.get_x() + b.get_width() / 2, val + off, f"{val:+.1f}%", ha="center", va="bottom" if val >= 0 else "top", fontsize=8.5, fontweight="bold")
    ax.set_title("(c) 桨距角跟踪 RMSE 相对变化 (%)", fontsize=10.5)
    ax.set_xticks(x)
    ax.set_xticklabels(labels, fontsize=7.6)
    ax.set_ylim(-14, 32)
    ax.grid(True, axis="y", alpha=0.25)
    ax.legend(fontsize=8, loc="upper right")

    fig.tight_layout()
    save_fig(fig, "Fig2_V1_vs_V2P3_Cohort_Comparison.png")


def make_fig3_gain_temp():
    """Fig 3: Block A Gain Ablation & Block B Full-Temperature Sweep on S16_v2."""
    p3_s = AUDIT_P3["p3_independent_cohorts"]["stress"]
    ba = AUDIT_P3["blockA_gain_ablation_S16_v2"]
    bb = AUDIT_P3["blockB_temp_sweep_S16_v2"]

    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.8), dpi=300)
    fig.suptitle("S16_v2 全高保真消融：外环增益尺度效应（Block A）与 20–120 ℃ 全温区敏感性（Block B）", fontsize=12, fontweight="bold", y=1.01)

    # Left: Gain ablation (0.8, 1.0, 1.2)
    gains = [0.8, 1.0, 1.2]
    g_heavy = [ba["0.8"]["heavy_mean_peak_reduction_pct"], p3_s["heavy_mean_peak_reduction_pct"], ba["1.2"]["heavy_mean_peak_reduction_pct"]]
    g_rmse_b = [ba["0.8"]["base_mean_rmse_deg"], p3_s["base_mean_rmse_deg"], ba["1.2"]["base_mean_rmse_deg"]]
    g_rmse_c = [ba["0.8"]["cand_mean_rmse_deg"], p3_s["cand_mean_rmse_deg"], ba["1.2"]["cand_mean_rmse_deg"]]

    ax1_r = ax1.twinx()
    b1 = ax1.bar([0, 1, 2], g_heavy, width=0.42, color=C_BLUE, alpha=0.82, edgecolor="black", lw=0.6, label="重载峰值转矩降幅 (%)")
    ax1.axhline(5.0, color="red", ls="--", lw=1.0, label="5.0% 降峰门槛")
    for idx, val in enumerate(g_heavy):
        lbl = f"{val:.3f}%" if val >= 5.0 else f"{val:.2f}%"
        ax1.text(idx, val + 0.16, lbl, ha="center", va="bottom", fontsize=8.8, fontweight="bold", color=C_BLUE)
    l1 = ax1_r.plot([0, 1, 2], g_rmse_b, color=C_GRAY, marker="s", lw=1.6, ls="--", label="policy0 RMSE (°)")
    l2 = ax1_r.plot([0, 1, 2], g_rmse_c, color=C_GREEN, marker="o", lw=1.8, label="risk RMSE (°)")
    ax1.set_xticks([0, 1, 2])
    ax1.set_xticklabels(["gain = 0.8", "gain = 1.0", "gain = 1.2"], fontsize=9.5)
    ax1.set_ylabel("重载峰值转矩降幅 (%)", color=C_BLUE)
    ax1_r.set_ylabel("全任务均值跟踪 RMSE (°)", color=C_GREEN)
    ax1.set_ylim(0, 6.4)
    ax1_r.set_ylim(0.035, 0.088)
    ax1.set_title("(a) Block A：同刚度外环增益扫描（100 ℃，16/16 全通）", fontsize=10.5)
    ax1.grid(True, axis="y", alpha=0.25)
    h1, lb1 = ax1.get_legend_handles_labels()
    h2, lb2 = ax1_r.get_legend_handles_labels()
    ax1.legend(h1 + h2, lb1 + lb2, fontsize=7.8, loc="upper center", bbox_to_anchor=(0.50, 0.99), framealpha=0.92)

    # Right: Full temperature sweep (20, 40, 60, 80, 100, 120 C)
    temps = [20, 40, 60, 80, 100, 120]
    t_heavy = [
        bb["T20"]["heavy_mean_peak_reduction_pct"],
        bb["T40"]["heavy_mean_peak_reduction_pct"],
        bb["T60"]["heavy_mean_peak_reduction_pct"],
        bb["T80"]["heavy_mean_peak_reduction_pct"],
        p3_s["heavy_mean_peak_reduction_pct"],
        bb["T120"]["heavy_mean_peak_reduction_pct"],
    ]
    t_rmse_b = [bb["T20"]["base_mean_rmse_deg"], bb["T40"]["base_mean_rmse_deg"], bb["T60"]["base_mean_rmse_deg"],
                bb["T80"]["base_mean_rmse_deg"], p3_s["base_mean_rmse_deg"], bb["T120"]["base_mean_rmse_deg"]]
    t_rmse_c = [bb["T20"]["cand_mean_rmse_deg"], bb["T40"]["cand_mean_rmse_deg"], bb["T60"]["cand_mean_rmse_deg"],
                bb["T80"]["cand_mean_rmse_deg"], p3_s["cand_mean_rmse_deg"], bb["T120"]["cand_mean_rmse_deg"]]

    ax2_r = ax2.twinx()
    ax2.plot(temps, t_heavy, color=C_ORANGE, marker="D", lw=2.0, markersize=6, label="重载峰值转矩降幅 (%)")
    ax2.axhline(0.0, color="black", lw=0.7, ls=":")
    for t, val in zip(temps, t_heavy):
        off = 0.28 if val >= 0 else -0.52
        ax2.text(t, val + off, f"{val:+.2f}%", ha="center", va="bottom", fontsize=8.2, color=C_ORANGE, fontweight="bold")
    ax2_r.plot(temps, t_rmse_b, color=C_GRAY, marker="s", lw=1.5, ls="--", label="policy0 RMSE (°)")
    ax2_r.plot(temps, t_rmse_c, color=C_GREEN, marker="o", lw=1.7, label="risk RMSE (°)")
    ax2.set_xticks(temps)
    ax2.set_xlabel("永磁体与绕组温度 (°C)")
    ax2.set_ylabel("重载峰值转矩降幅 (%)", color=C_ORANGE)
    ax2_r.set_ylabel("全任务均值跟踪 RMSE (°)", color=C_GREEN)
    ax2.set_ylim(-1.6, 5.2)
    ax2_r.set_ylim(0.032, 0.078)
    ax2.set_title("(b) Block B：20–120 ℃ 全温区扫描（gain=1.0，192/192 全通）", fontsize=10.5)
    ax2.grid(True, alpha=0.25)
    h1, lb1 = ax2.get_legend_handles_labels()
    h2, lb2 = ax2_r.get_legend_handles_labels()
    ax2.legend(h1 + h2, lb1 + lb2, fontsize=8, loc="upper left", framealpha=0.92)

    fig.tight_layout()
    save_fig(fig, "Fig3_Gain_and_Temperature_Sweep_S16v2.png")


def make_fig4_physics_ablation():
    """Fig 4: Block C Physics-Fidelity Causal Attribution on S16_v2 (100 C, gain=1.0)."""
    p3_s = AUDIT_P3["p3_independent_cohorts"]["stress"]
    bc = AUDIT_P3["blockC_physics_ablation_S16_v2"]

    labels = [
        "全高保真 H22\n(齿槽谐波+齿隙+损耗)",
        "消融 1：去齿隙\n(双边理想接触)",
        "消融 2：去动态损耗\n(铁耗/PM涡流=0)",
        "消融 3：去齿槽谐波\n(仅基波 harmonic=0)",
    ]
    heavy = [
        p3_s["heavy_mean_peak_reduction_pct"],
        bc["no_backlash_ideal_contact"]["heavy_mean_peak_reduction_pct"],
        bc["zero_dynamic_loss"]["heavy_mean_peak_reduction_pct"],
        bc["harmonic0_ideal_motor"]["heavy_mean_peak_reduction_pct"],
    ]
    exc_red = [
        (1 - p3_s["cand_excess_int_Nms"] / p3_s["base_excess_int_Nms"]) * 100,
        (1 - bc["no_backlash_ideal_contact"]["cand_excess_int_Nms"] / bc["no_backlash_ideal_contact"]["base_excess_int_Nms"]) * 100,
        (1 - bc["zero_dynamic_loss"]["cand_excess_int_Nms"] / bc["zero_dynamic_loss"]["base_excess_int_Nms"]) * 100,
        (1 - bc["harmonic0_ideal_motor"]["cand_excess_int_Nms"] / bc["harmonic0_ideal_motor"]["base_excess_int_Nms"]) * 100,
    ]
    gates = [
        p3_s["gates_passed_count"],
        bc["no_backlash_ideal_contact"]["gates_passed_count"],
        bc["zero_dynamic_loss"]["gates_passed_count"],
        bc["harmonic0_ideal_motor"]["gates_passed_count"],
    ]

    x = np.arange(len(labels))
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.7), dpi=300)
    fig.suptitle("Block C 物理高保真模块消融（S16_v2，100 ℃，gain=1.0）：齿槽谐波是削弱降峰与门禁的主导因素", fontsize=11.8, fontweight="bold", y=1.01)

    bar_colors = [C_GRAY, C_BLUE, C_GOLD, C_GREEN]
    # Panel 1: Heavy peak reduction + Excess integral reduction
    w = 0.35
    ax1_r = ax1.twinx()
    b1 = ax1.bar(x - w / 2, heavy, width=w, color=C_BLUE, edgecolor="black", lw=0.6, label="重载峰值转矩降幅 (%)")
    b2 = ax1_r.bar(x + w / 2, exc_red, width=w, color=C_GREEN, alpha=0.82, edgecolor="black", lw=0.6, label="公共超限积分降幅 (%)")
    for b, val in zip(b1, heavy):
        ax1.text(b.get_x() + b.get_width() / 2, val + 0.08, f"{val:.2f}%", ha="center", va="bottom", fontsize=8.3, color=C_BLUE, fontweight="bold")
    for b, val in zip(b2, exc_red):
        ax1_r.text(b.get_x() + b.get_width() / 2, val + 1.2, f"-{val:.1f}%", ha="center", va="bottom", fontsize=8.3, color=C_GREEN, fontweight="bold")
    ax1.set_xticks(x)
    ax1.set_xticklabels(labels, fontsize=8.0)
    ax1.set_ylabel("重载峰值转矩降幅 (%)", color=C_BLUE)
    ax1_r.set_ylabel("公共超限积分降幅 (%)", color=C_GREEN)
    ax1.set_ylim(0, 4.3)
    ax1_r.set_ylim(0, 66)
    ax1.set_title("(a) 峰值降幅与超限积分降幅随物理保真度变化", fontsize=10.3)
    ax1.grid(True, axis="y", alpha=0.25)
    h1, lb1 = ax1.get_legend_handles_labels()
    h2, lb2 = ax1_r.get_legend_handles_labels()
    ax1.legend(h1 + h2, lb1 + lb2, fontsize=8.2, loc="upper left", framealpha=0.92)

    # Panel 2: Hard gates passed out of 14
    bars = ax2.bar(x, gates, width=0.52, color=bar_colors, edgecolor="black", lw=0.6)
    ax2.axhline(14, color="gray", ls="--", lw=0.9, label="满额硬门槛 (14 项)")
    for b, g in zip(bars, gates):
        ax2.text(b.get_x() + b.get_width() / 2, g + 0.35, f"{g} / 14", ha="center", va="bottom", fontsize=9.5, fontweight="bold")
    ax2.set_xticks(x)
    ax2.set_xticklabels(labels, fontsize=8.0)
    ax2.set_ylabel("通过硬门槛数量 (项 / 14)")
    ax2.set_ylim(0, 15.8)
    ax2.set_title("(b) 14 项配对硬门槛通过数（去齿槽谐波跃升至 12/14）", fontsize=10.3)
    ax2.grid(True, axis="y", alpha=0.25)
    ax2.legend(fontsize=8.2, loc="upper left")

    fig.tight_layout()
    save_fig(fig, "Fig4_Physics_Fidelity_Ablation_S16v2.png")


if __name__ == "__main__":
    make_fig1_v003()
    make_fig2_cohorts()
    make_fig3_gain_temp()
    make_fig4_physics_ablation()
    print("ALL_4_FIGURES_GENERATED_OK")

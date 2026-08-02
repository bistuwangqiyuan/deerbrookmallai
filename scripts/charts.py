"""生成报告用图表（SVG，内联进 HTML，PDF 中保持矢量清晰）。

所有图表的数据一律来自 outputs/*.json，不在本文件内硬编码任何业务数值，
以保证"图与文用的是同一份数字"。
"""

from __future__ import annotations

import numpy as np
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

from common import (
    OUTPUT_DIR,
    PALETTE,
    SERIES_COLORS,
    apply_chart_theme,
    read_json,
    save_chart,
)

FULL = (7.1, 3.5)
HALF = (3.45, 2.9)
TALL = (7.1, 4.2)


def _usd_fmt(x, _pos):
    if abs(x) >= 1_000_000:
        return f"${x / 1_000_000:.1f}M"
    if abs(x) >= 1000:
        return f"${x / 1000:.0f}k"
    return f"${x:.0f}"


def _annotate(ax, text, xy, xytext, color=None):
    ax.annotate(
        text,
        xy=xy,
        xytext=xytext,
        fontsize=8.5,
        color=color or PALETTE["ink2"],
        arrowprops=dict(arrowstyle="-", color=PALETTE["gray2"], lw=0.8),
    )


# ------------------------------------------------------------------ 1. MRR 扇形图

def chart_mrr_fan() -> None:
    """MRR 分布 + 存活曲线。

    两个口径必须同框呈现，否则任一单独看都会误导：
    无条件分位数（已停止者记为 0）回答「一次尝试值多少」，
    幸存者条件中位数回答「撑住了的路径长什么样」——后者单独看就是幸存者偏差。
    """
    mc = read_json("monte_carlo")
    q = mc["mrr_quantiles_by_month"]
    sv = mc["survival_by_month"]
    months = np.arange(1, len(q["p50"]) + 1)

    fig, (ax, ax2) = plt.subplots(
        2, 1, figsize=(7.1, 4.6), sharex=True,
        gridspec_kw={"height_ratios": [2.6, 1.0], "hspace": 0.16},
    )
    bands = [("p5", "p95", 0.10), ("p10", "p90", 0.14), ("p25", "p75", 0.20)]
    for lo, hi, alpha in bands:
        ax.fill_between(months, q[lo], q[hi], color=PALETTE["blue"], alpha=alpha, linewidth=0)
    ax.plot(months, q["p50"], color=PALETTE["blue"], lw=2.2, label="中位数（含已停止者，记为 0）")
    ax.plot(months, sv["mrr_median_given_active"], color=PALETTE["green"], lw=1.6, ls="-.",
            label="中位数（仅统计仍在运营者）")
    ax.plot(months, q["p90"], color=PALETTE["orange"], lw=1.3, ls="--", label="p90")

    ax.set_ylabel("月度经常性收入 MRR")
    ax.yaxis.set_major_formatter(FuncFormatter(_usd_fmt))
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper left", fontsize=8.5)
    ax.set_title(
        f"MRR 结果分布与存活率（60 个月，{mc['simulation']['runs']:,} 次模拟）",
        loc="left", pad=10,
    )

    share = np.array(sv["share_still_active"]) * 100
    ax2.fill_between(months, share, color=PALETTE["gray"], alpha=0.22, linewidth=0)
    ax2.plot(months, share, color=PALETTE["ink2"], lw=1.6)
    ax2.set_ylabel("仍在运营 (%)")
    ax2.set_xlabel("月份")
    ax2.set_xlim(1, months[-1])
    ax2.set_ylim(0, 105)
    med = mc["outcomes"]["median_months_active"]
    ax2.axvline(med, color=PALETTE["red"], lw=1.0, ls=":")
    ax2.text(med + 1, 70, f"中位存活 {med:.0f} 个月", fontsize=8.5, color=PALETTE["red"])
    save_chart(fig, "mrr_fan")


# ------------------------------------------------------------------ 2. 结果分布

def chart_outcome_hist() -> None:
    """结果按经济意义分档。

    刻意不画 MOIC 直方图：该分布中位数约 0.01、上尾超过 1，
    直方图会退化为贴在零点的一根尖峰，读者读不出任何信息。
    分档柱状图能让「近乎全损」与「大胜」各自的概率直接可读。
    """
    rm = read_json("risk_metrics")
    bands = rm["moic_bands"]
    labels = [b["label"] for b in bands][::-1]
    vals = np.array([b["probability"] for b in bands][::-1]) * 100
    # 1 倍以上为盈利档用蓝色；0.5 倍以下为重大亏损用红色；其间用橙色。
    # low 为 None 表示下界为负无穷（负回报档），一并归入红色。
    def _band_colour(b: dict) -> str:
        lo = b["low"]
        if lo is None:
            return PALETTE["red"]
        if lo >= 1.0:
            return PALETTE["blue"]
        return PALETTE["red"] if lo < 0.5 else PALETTE["orange"]

    cols = [_band_colour(b) for b in bands][::-1]
    ys = np.arange(len(labels))

    fig, ax = plt.subplots(figsize=(7.1, 0.44 * len(labels) + 1.5))
    ax.barh(ys, vals, height=0.62, color=cols, linewidth=0)
    for y, v in zip(ys, vals):
        ax.text(v + max(vals) * 0.015, y, f"{v:.1f}%", va="center",
                fontsize=8.5, color=PALETTE["ink2"])
    ax.set_yticks(ys, labels, fontsize=9)
    ax.set_xlabel("概率 (%)　　MOIC = 总回报 ÷ 经济投入（含工时按影子时薪折算）")
    ax.set_xlim(0, max(vals) * 1.18)
    ax.grid(axis="y", visible=False)

    p = rm["primary"]
    ax.set_title(
        f"结果极度右偏：胜率 {p['win_rate']:.1%}，盈亏比 {p['payoff_ratio']:.2f}:1，"
        f"基金口径 MOIC {p['aggregate_moic']:.2f}x（中位仅 {p['median_moic']:.3f}x）",
        loc="left", pad=10,
    )
    save_chart(fig, "outcome_hist")


# ------------------------------------------------------- 2b. 影子时薪临界值
def chart_shadow_sweep() -> None:
    """本报告最关键的一张图：结论如何随「你如何为自己的时间定价」而翻转。

    影子时薪是唯一一个无法客观确定的关键输入，因此不给单一答案，
    而是画出全区间并标出临界点，把判断交回读者。
    """
    rm = read_json("risk_metrics")
    sweep = rm["shadow_rate_sweep"]
    rates = np.array([s["shadow_hourly_usd"] for s in sweep])
    moic = np.array([s["aggregate_moic"] for s in sweep])
    win = np.array([s["win_rate"] for s in sweep]) * 100
    be = rm["per_hour"]["breakeven_shadow_hourly_usd"]
    base_rate = rm["primary"]["shadow_hourly_usd"]

    fig, ax = plt.subplots(figsize=FULL)
    ax.plot(rates, moic, color=PALETTE["blue"], lw=2.2, label="基金口径 MOIC（左轴）")
    ax.axhline(1.0, color=PALETTE["ink"], lw=1.0, ls="--")
    ax.fill_between(rates, moic, 1.0, where=(moic < 1.0),
                    color=PALETTE["red"], alpha=0.10, linewidth=0)
    ax.fill_between(rates, moic, 1.0, where=(moic >= 1.0),
                    color=PALETTE["green"], alpha=0.10, linewidth=0)
    ax.axvline(be, color=PALETTE["red"], lw=1.4)
    ax.axvline(base_rate, color=PALETTE["gray"], lw=1.2, ls=":")
    ax.annotate(
        f"临界影子时薪 ${be:,.2f}/小时\n（此处期望经济利润为零）",
        xy=(be, 1.0), xytext=(be + 6, moic.max() * 0.55),
        fontsize=8.5, color=PALETTE["red"],
        arrowprops=dict(arrowstyle="-", color=PALETTE["gray2"], lw=0.8),
    )
    ax.text(base_rate, moic.max() * 0.92, f" 本报告基准 ${base_rate:,.0f}",
            fontsize=8, color=PALETTE["ink2"], rotation=90, va="top")

    ax2 = ax.twinx()
    ax2.plot(rates, win, color=PALETTE["orange"], lw=1.6, ls="--", label="胜率（右轴）")
    ax2.set_ylabel("胜率 (%)", color=PALETTE["orange"])
    ax2.tick_params(axis="y", colors=PALETTE["orange"])
    ax2.grid(False)
    ax2.set_ylim(bottom=0)

    ax.set_xlabel("影子时薪（美元/小时）——你如何为自己的时间定价")
    ax.set_ylabel("基金口径 MOIC")
    ax.set_ylim(bottom=0)
    ax.set_xlim(rates.min(), rates.max())
    lines = ax.get_lines()[:1] + ax2.get_lines()[:1]
    ax.legend(lines, [ln.get_label() for ln in lines], loc="upper right")
    ax.set_title(
        "结论随时间定价而翻转：这是本方案唯一真正的主观输入",
        loc="left", pad=10,
    )
    save_chart(fig, "shadow_sweep")


# ------------------------------------------------------------------ 3. Kelly 曲线

def chart_kelly_curve() -> None:
    rm = read_json("risk_metrics")
    curve = [(c["f"], c["g"]) for c in rm["kelly_curve"] if c["g"] is not None]
    f = np.array([c[0] for c in curve])
    g = np.array([c[1] for c in curve])
    kc = rm["kelly_committed_stake"]["base"]
    f_star = kc["kelly_fraction"]
    half = kc["fractional_kelly_half"]
    quarter = kc["fractional_kelly_quarter"]
    time_share = rm["time_kelly"]["share_of_time_budget_per_attempt"]

    fig, ax = plt.subplots(figsize=FULL)
    ax.plot(f * 100, g, color=PALETTE["blue"], lw=2.2)
    ax.axhline(0, color=PALETTE["gray2"], lw=0.9)
    ymax = max(g.max(), 1e-6)
    for x, lab, col in (
        (quarter, f"1/4 Kelly {quarter:.1%}", PALETTE["green"]),
        (half, f"1/2 Kelly {half:.1%}", PALETTE["orange"]),
        (f_star, f"全额 Kelly f*={f_star:.1%}", PALETTE["red"]),
    ):
        ax.axvline(x * 100, color=col, lw=1.2, ls="--")
        ax.text(x * 100, ymax, f" {lab}", rotation=90,
                va="top", ha="left", fontsize=8, color=col)
    # 当前 9 个月判定点对应的时间下注比例，用于显示过度下注的幅度
    if time_share <= f.max():
        ax.axvline(time_share * 100, color=PALETTE["ink"], lw=1.4)
        ax.text(time_share * 100, ymax, "  当前 9 个月判定点对应的下注比例",
                rotation=90, va="top", ha="left", fontsize=8, color=PALETTE["ink"])
    ax.set_xlabel("投注比例 f（占总风险承受能力的百分比）")
    ax.set_ylabel("对数增长率 E[ln(1+f·r)]")
    ax.set_title(
        f"Kelly 增长率曲线（事前承诺口径，注 ${kc['committed_stake_usd']:,.0f}）："
        f"最优 {f_star:.1%}，而当前判定点对应 {time_share:.1%}",
        loc="left", pad=10,
    )
    save_chart(fig, "kelly_curve")


# ------------------------------------------------------------------ 4. 原稿 Kelly 检验

def chart_audit_kelly() -> None:
    au = read_json("audit_original")
    curve = au["kelly_curve"]
    p = np.array([c["p"] for c in curve]) * 100
    f = np.array([c["f_star"] for c in curve]) * 100
    d = au["derived"]
    lo = au["claimed"]["win_rate_low"] * 100
    hi = au["claimed"]["win_rate_high"] * 100
    be = d["kelly_breakeven_win_rate"] * 100

    fig, ax = plt.subplots(figsize=FULL)
    ax.plot(p, f, color=PALETTE["blue"], lw=2.2)
    ax.axhline(0, color=PALETTE["ink"], lw=1.0)
    ax.fill_between(p, f, 0, where=(f < 0), color=PALETTE["red"], alpha=0.12, linewidth=0)
    ax.axvspan(lo, hi, color=PALETTE["orange"], alpha=0.18, linewidth=0)
    ax.axvline(be, color=PALETTE["green"], lw=1.3, ls="--")

    ax.text((lo + hi) / 2, ax.get_ylim()[0] * 0.55,
            f"原稿自报胜率\n{lo:.0f}%–{hi:.0f}%",
            ha="center", fontsize=8.5, color=PALETTE["ink2"])
    ax.text(be + 0.6, ax.get_ylim()[1] * 0.55,
            f"临界胜率 {be:.1f}%\n（f*=0）",
            fontsize=8.5, color=PALETTE["green"])
    ax.set_xlabel("胜率 p (%)")
    ax.set_ylabel("Kelly 最优投注比例 f* (%)")
    ax.set_title("以原稿自报盈亏比 7:1 计算：其胜率区间整体位于 f*<0 的不应下注区",
                 loc="left", pad=10)
    ax.set_xlim(0, 30)
    save_chart(fig, "audit_kelly")


# ------------------------------------------------------------------ 5. 评分矩阵

def chart_scoring() -> None:
    sc = read_json("scoring")
    ranking = sc["ranking"]
    crit = sc["criteria"]
    names = [r["name"] for r in ranking][::-1]
    ys = np.arange(len(names))

    fig, ax = plt.subplots(figsize=(7.1, 0.42 * len(names) + 1.5))
    left = np.zeros(len(names))
    for i, c in enumerate(crit):
        vals = np.array([r["scores"][c["id"]]["contribution"] for r in ranking][::-1])
        ax.barh(ys, vals, left=left, height=0.62,
                color=SERIES_COLORS[i % len(SERIES_COLORS)],
                label=f"{c['name']} ({c['weight']})", linewidth=0)
        left += vals
    for y, total in zip(ys, [r["total"] for r in ranking][::-1]):
        ax.text(total + 0.08, y, f"{total:.2f}", va="center", fontsize=8.5,
                color=PALETTE["ink"], fontweight="600")

    ax.set_yticks(ys, names, fontsize=9)
    ax.set_xlabel("加权总分（0–10）")
    ax.set_xlim(0, 10.6)
    ax.legend(loc="lower right", ncols=2, fontsize=7.5)
    ax.set_title("通过合规红线筛查后的候选加权评分（按维度贡献拆解）", loc="left", pad=10)
    ax.grid(axis="y", visible=False)
    save_chart(fig, "scoring")


# ------------------------------------------------------------------ 6. 稳健性

def chart_robustness() -> None:
    sc = read_json("scoring")
    ranking = sc["ranking"]
    names = [r["name"] for r in ranking][::-1]
    p1 = np.array([r["robustness"]["p_rank1"] for r in ranking][::-1]) * 100
    ys = np.arange(len(names))

    fig, ax = plt.subplots(figsize=(7.1, 0.40 * len(names) + 1.4))
    colors = [PALETTE["blue"] if v == max(p1) else PALETTE["gray2"] for v in p1]
    ax.barh(ys, p1, height=0.6, color=colors, linewidth=0)
    for y, v in zip(ys, p1):
        ax.text(v + 1.2, y, f"{v:.1f}%", va="center", fontsize=8.5, color=PALETTE["ink2"])
    ax.set_yticks(ys, names, fontsize=9)
    ax.set_xlabel("权重 ±30% 随机扰动 20,000 次后成为第一名的频率 (%)")
    ax.set_xlim(0, 108)
    ax.grid(axis="y", visible=False)
    ax.set_title("排名稳健性检验：结论是否依赖于权重的主观设定", loc="left", pad=10)
    save_chart(fig, "robustness")


# ------------------------------------------------------------------ 7. 敏感性龙卷风图

def chart_sensitivity() -> None:
    mc = read_json("monte_carlo")
    sens = mc["sensitivity_spearman"]
    labels = {
        "conv": "试用→付费转化率",
        "churn": "月流失率",
        "mkt_base": "应用市场自带月访问量",
        "seo_per_unit": "每单位内容带来的月访问量",
        "visitor_to_trial": "访客→试用转化率",
        "multiple": "退出时利润倍数",
    }
    names = [labels.get(s["driver"], s["driver"]) for s in sens][::-1]
    vals = np.array([s["spearman_rho"] for s in sens][::-1])
    ys = np.arange(len(names))

    fig, ax = plt.subplots(figsize=(7.1, 0.42 * len(names) + 1.3))
    colors = [PALETTE["blue"] if v >= 0 else PALETTE["red"] for v in vals]
    ax.barh(ys, vals, height=0.6, color=colors, linewidth=0)
    ax.axvline(0, color=PALETTE["ink"], lw=0.9)
    for y, v in zip(ys, vals):
        ha = "left" if v >= 0 else "right"
        off = 0.015 if v >= 0 else -0.015
        ax.text(v + off, y, f"{v:+.2f}", va="center", ha=ha, fontsize=8.5,
                color=PALETTE["ink2"])
    ax.set_yticks(ys, names, fontsize=9)
    ax.set_xlabel("与总回报的 Spearman 秩相关系数")
    ax.grid(axis="y", visible=False)
    ax.set_title("哪些假设真正决定结果（用于确定 90 天内最该验证什么）", loc="left", pad=10)
    save_chart(fig, "sensitivity")


# ------------------------------------------------------------------ 8. 终止原因

def chart_stop_reasons() -> None:
    mc = read_json("monte_carlo")
    shares = mc["outcomes"]["stop_reason_shares"]
    labels = {
        "reached_horizon": "坚持到 60 个月",
        "abandoned": "主动放弃（长期低于阈值）",
        "cash_ruin": "现金耗尽",
        "interrupted": "外部生活事件中断",
    }
    order = ["reached_horizon", "abandoned", "cash_ruin", "interrupted"]
    vals = [shares.get(k, 0) * 100 for k in order]
    names = [labels[k] for k in order]
    cols = [PALETTE["green"], PALETTE["orange"], PALETTE["red"], PALETTE["gray"]]

    fig, ax = plt.subplots(figsize=(7.1, 2.3))
    ax.barh(np.arange(len(names)), vals, height=0.6, color=cols, linewidth=0)
    for y, v in enumerate(vals):
        ax.text(v + 1.0, y, f"{v:.1f}%", va="center", fontsize=8.5, color=PALETTE["ink2"])
    ax.set_yticks(np.arange(len(names)), names, fontsize=9)
    ax.set_xlabel("占全部模拟的比例 (%)")
    ax.set_xlim(0, max(vals) * 1.22 + 4)
    ax.grid(axis="y", visible=False)
    ax.set_title("失败的主要形态是放弃，而不是破产", loc="left", pad=10)
    save_chart(fig, "stop_reasons")


# ------------------------------------------------------------------ 9. 单位经济瀑布

def chart_unit_waterfall() -> None:
    ue = read_json("unit_economics")
    pc = ue["scenarios"]["base"]["per_customer"]
    steps = [
        ("标价", pc["list_price_usd"], PALETTE["gray2"]),
        ("年付折扣后\n有效单价", pc["effective_price_usd"], PALETTE["blue"]),
        ("扣代收费用", pc["effective_price_usd"] - pc["billing_cost_usd"], PALETTE["indigo"]),
        ("扣推理成本\n= 贡献毛利", pc["contribution_usd"], PALETTE["green"]),
    ]
    fig, ax = plt.subplots(figsize=(7.1, 2.9))
    xs = np.arange(len(steps))
    vals = [s[1] for s in steps]
    ax.bar(xs, vals, width=0.55, color=[s[2] for s in steps], linewidth=0)
    for x, v in zip(xs, vals):
        ax.text(x, v + max(vals) * 0.025, f"${v:,.2f}", ha="center",
                fontsize=9, color=PALETTE["ink"], fontweight="600")
    ax.set_xticks(xs, [s[0] for s in steps], fontsize=8.5)
    ax.set_ylabel("每客户每月（美元）")
    ax.set_ylim(0, max(vals) * 1.18)
    ax.grid(axis="x", visible=False)
    ax.set_title(
        f"单客户月度贡献毛利 ${pc['contribution_usd']:,.2f}"
        f"（贡献毛利率 {pc['contribution_margin']:.0%}）",
        loc="left", pad=10,
    )
    save_chart(fig, "unit_waterfall")


# ------------------------------------------------------------------ 10. 产能天花板

def chart_capacity() -> None:
    ue = read_json("unit_economics")
    cap = ue["scenarios"]["base"]["capacity_ceiling"]
    price = ue["scenarios"]["base"]["per_customer"]["effective_price_usd"]
    maint_budget = cap["maintenance_hours_budget"]
    max_c = cap["max_customers_one_person"]

    customers = np.linspace(0, max_c * 1.35, 200)
    maint = cap["maintenance_hours_base"] + cap["maintenance_hours_per_customer"] * customers

    fig, ax = plt.subplots(figsize=FULL)
    ax.plot(customers, maint, color=PALETTE["orange"], lw=2.2, label="维护所需工时")
    ax.axhline(maint_budget, color=PALETTE["red"], lw=1.4, ls="--",
               label=f"维护工时上限 {maint_budget:.0f} 小时/月")
    ax.axvline(max_c, color=PALETTE["blue"], lw=1.4, ls=":",
               label=f"单人客户上限 ≈ {max_c:.0f} 家")
    ax.fill_between(customers, maint_budget, maint, where=(maint > maint_budget),
                    color=PALETTE["red"], alpha=0.10, linewidth=0)
    ax.set_xlabel("付费客户数")
    ax.set_ylabel("每月维护工时")
    ax.legend(loc="upper left")
    ax.set_title(
        f"产能天花板是涌现的：客户上限 ≈ {max_c:.0f} 家，对应 MRR 约 ${max_c * price:,.0f}",
        loc="left", pad=10,
    )
    save_chart(fig, "capacity")


# ------------------------------------------------------------------ 11. 外部校验

def chart_validation() -> None:
    mc = read_json("monte_carlo")
    checks = [
        c for c in mc["external_validation"]["checks"]
        if c["published_value"] is not None and c["model_value"] is not None
    ]
    names = [c["metric"] for c in checks]
    pub = np.array([c["published_value"] for c in checks]) * 100
    mod = np.array([c["model_value"] for c in checks]) * 100
    xs = np.arange(len(checks))
    w = 0.36

    fig, ax = plt.subplots(figsize=TALL)
    ax.bar(xs - w / 2, pub, width=w, color=PALETTE["gray2"],
           label="外部一手基准（多为全职样本）", linewidth=0)
    ax.bar(xs + w / 2, mod, width=w, color=PALETTE["blue"],
           label="本模型涌现结果（单人 20 小时/周）", linewidth=0)
    top = max(pub.max(), mod.max())
    for x, a, b in zip(xs, pub, mod):
        ax.text(x - w / 2, a + top * 0.02, f"{a:.1f}%", ha="center", fontsize=8.5,
                color=PALETTE["ink2"])
        ax.text(x + w / 2, b + top * 0.02, f"{b:.1f}%", ha="center", fontsize=8.5,
                color=PALETTE["blue"], fontweight="600")
    ax.set_xticks(xs, names, fontsize=8.5)
    ax.set_ylabel("概率 (%)")
    ax.set_ylim(0, top * 1.22)
    ax.legend(loc="upper right")
    ax.grid(axis="x", visible=False)
    ax.set_title("外部校验：模型未向任何目标成功率标定，此处为涌现结果与一手基准的并列对照",
                 loc="left", pad=10)
    save_chart(fig, "validation")


ALL_CHARTS = [
    chart_mrr_fan,
    chart_outcome_hist,
    chart_shadow_sweep,
    chart_kelly_curve,
    chart_audit_kelly,
    chart_scoring,
    chart_robustness,
    chart_sensitivity,
    chart_stop_reasons,
    chart_unit_waterfall,
    chart_capacity,
    chart_validation,
]


def main() -> list[str]:
    apply_chart_theme()
    made = []
    for fn in ALL_CHARTS:
        fn()
        made.append(fn.__name__.replace("chart_", ""))
    return made


if __name__ == "__main__":
    names = main()
    print(f"已生成 {len(names)} 张图表：")
    for n in names:
        print(f"  outputs/charts/{n}.svg")

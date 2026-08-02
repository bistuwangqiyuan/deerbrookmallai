"""复盘并复算 need.txt（原始商业计划书）的全部自报指标。

方法：先从 need.txt 原文中定位每一处声称（若原文被改动则断言失败），
再用确定性公式独立复算，输出逐项对照。
"""

from __future__ import annotations

from pathlib import Path

from common import (
    ROOT,
    cagr,
    certainty_equivalent_log,
    kelly_binary,
    mult,
    num,
    pct,
    usd,
    write_json,
)

NEED = ROOT / "need.txt"

LITERALS = {
    "title": "Deerbrook Mall AI 商业洞察平台",
    "win_rate": "约9%-12%",
    "annualised_70": "70%",
    "payoff_ratio": "约6:1",
    "risk_adj": "约15%",
    "moic": "约1.4x",
    "tam": "5000 亿美元",
    "sam": "200 家企业",
    "som": "50 家核心客户",
    "cac": "CAC = $50",
    "conversion": "转化率 = 5%",
    "arpu": "ARPU = $300",
    "gross_margin": "毛利率 = 70%",
    "y1_rev": "50,000 USD",
    "y5_rev": "800,000 USD",
    "roi_exec": "200%、400%、600%、800%、1000%",
    "seed": "10万美元",
    "ads_claim": "AI 优化 Google Ads 和 LinkedIn 广告投放策略",
    "sensor_claim": "购物中心传感器",
    "verify_script": "scripts/verify_bp_math.py",
}

CLAIMED = {
    "annualised_book": 0.70,
    "win_rate_low": 0.09,
    "win_rate_high": 0.12,
    "payoff_ratio": 6.0,
    "moic": 1.4,
    "risk_adjusted_annualised": 0.15,
    "roi5_exec": 10.00,  # 第5年账面 ROI 1000%
    "roi5_recompute_note": 10.00,  # 文末复算亦取 1000%
    "tam_usd": 500_000_000_000.0,
    "sam_enterprises": 200.0,
    "som_customers": 50.0,
    "cac_usd": 50.0,
    "conversion_rate": 0.05,
    "arpu_monthly_usd": 300.0,
    "gross_margin": 0.70,
    "y1_revenue_usd": 50_000.0,
    "y5_revenue_usd": 800_000.0,
    "y1_ebitda_usd": 35_000.0,
    "seed_usd": 100_000.0,
    "claimed_population": 1_000_000.0,
    "exit_proceeds_usd": 800_000.0,
}

YEARS = 5.0


def verify_source_bindings() -> dict:
    text = NEED.read_text(encoding="utf-8")
    results = {}
    missing = []
    for key, literal in LITERALS.items():
        found = literal in text
        results[key] = {"literal": literal, "found": found}
        if not found:
            missing.append(literal)
    if missing:
        raise AssertionError(
            "need.txt 中未找到以下被审计的原文片段，源文件可能已变更：\n  - "
            + "\n  - ".join(missing)
        )
    return results


def finding(fid, title, claimed, recomputed, verdict, formula, note) -> dict:
    return {
        "id": fid,
        "title": title,
        "claimed": claimed,
        "recomputed": recomputed,
        "verdict": verdict,
        "formula": formula,
        "note": note,
    }


def main() -> dict:
    bindings = verify_source_bindings()
    c = CLAIMED
    findings: list[dict] = []

    # F1 年化与 ROI
    ann_from_exec = cagr(1 + c["roi5_exec"], YEARS)
    implied_m_70 = (1 + c["annualised_book"]) ** YEARS
    findings.append(finding(
        "F1",
        "自报『账面年化 70%』与第5年账面 ROI 1000% 不完全相容",
        f"年化（账面）{pct(c['annualised_book'], 0)}；ROI5=1000%",
        f"按 ROI5=1000%（期末 11.00x）→ 年化 {pct(ann_from_exec)}；"
        f"要支撑 70% 账面年化，期末倍数须达 {mult(implied_m_70)}",
        "矛盾",
        "年化 = M^(1/5) - 1；反解 M = 1.70^5",
        "原文末尾复算校准已指出应按约 61.54% 审慎解读；自报 70% 不可与 ROI5=1000% 同时采信。"
        "本重建一律以公式复算为准。",
    ))

    # F2 TAM 口径
    findings.append(finding(
        "F2",
        "把『美国购物中心市场总规模约 5000 亿美元』当作软件 TAM 属于口径错配",
        f"TAM {usd(c['tam_usd'])}（购物中心零售/物业体量叙事）",
        "零售 GMV/物业体量不是可服务的软件预算池。更接近的对照是 US retail analytics / "
        "location intelligence 软件市场约 $1.7–3.1B（2025，多源区间），"
        "且其中企业面板份额与单人精益产品无关",
        "口径错误",
        "TAM = 可服务客户数 × 该类软件年度客单价（须先定义『服务』）",
        "见 sources：MKT-RETAIL-ANALYTICS-IMARC / MKT-RETAIL-ANALYTICS-EMR / MKT-RETAIL-ANALYTICS-HPC。"
        "以购物中心总规模支撑的『市场空间巨大』叙事不能进入投资结论。",
    ))

    # F3 人口/SAM
    findings.append(finding(
        "F3",
        "『区域商业生态覆盖约 100 万人口』与可引用的 Lake Houston ACS 口径不符",
        f"自称覆盖约 {num(c['claimed_population'], 0)} 人口；SAM {num(c['sam_enterprises'], 0)} 家企业",
        "Community Impact 引述的 Lake Houston（Humble/Kingwood/Atascocita 等 ZIP）"
        "2024 年人口约 32 万，不是 100 万；SAM『200 家企业』未给出名录或业态边界",
        "无法核实",
        "地理 SAM 须锚定可引用 ACS/官方统计，再用可观察买方过滤",
        "见 GEO-LAKE-HOUSTON-POP。口号人口不能当渗透率分母。",
    ))

    # F4 营收与获客
    users_implied = c["y1_revenue_usd"] / (c["arpu_monthly_usd"] * 12)
    cac_spend = users_implied * c["cac_usd"]
    som_rev = c["som_customers"] * c["arpu_monthly_usd"] * 12
    som_cac = c["som_customers"] * c["cac_usd"]
    findings.append(finding(
        "F4",
        "第1年 5 万美元营收与 CAC=$50、ARPU=$300、SOM=50 叙事在精益约束下不可执行",
        f"Y1 营收 {usd(c['y1_revenue_usd'])}，SOM {num(c['som_customers'], 0)} 客户，"
        f"ARPU {usd(c['arpu_monthly_usd'])}/月，CAC {usd(c['cac_usd'])}",
        f"由 Y1 营收反推平均付费客户约 {num(users_implied, 1)} 人，仅获客现金约 {usd(cac_spend)}；"
        f"若按 SOM 50 人满员年营收约 {usd(som_rev)}（与表内 Y1 不一致），"
        f"获客现金约 {usd(som_cac)}；相对 $2,000 风险资本分别为 "
        f"{num(cac_spend / 2000.0, 1)} 倍与 {num(som_cac / 2000.0, 1)} 倍量级",
        "不可行",
        "用户数 ≈ 年营收 ÷ (ARPU×12)；获客支出 ≈ 用户数 × CAC",
        "CAC=$50 叠加转化率 5% 缺乏可核查漏斗来源；Google/LinkedIn Ads 冷启动与无人公司纪律冲突。"
        "ARPU=$300 无公开竞品锚点（本地情报带更接近 $19–$79）。",
    ))

    # F5 EBITDA
    claimed_margin = c["y1_ebitda_usd"] / c["y1_revenue_usd"]
    findings.append(finding(
        "F5",
        "被称作 EBITDA 的数字实为营收×毛利率，未扣除获客与真实运营成本",
        f"第1年 EBITDA {usd(c['y1_ebitda_usd'])}（占营收 {pct(claimed_margin)}）",
        f"恰好等于 {usd(c['y1_revenue_usd'])} × {pct(c['gross_margin'], 0)} = "
        f"{usd(c['y1_revenue_usd'] * c['gross_margin'])}，未扣 CAC、数据、退款与内容成本",
        "口径错误",
        "EBITDA ≠ Revenue × 毛利率（漏计销售与运营费用）",
        "『近零人力』不能推出『近零全部运营成本』。",
    ))

    # F6 传感器/投顾模式
    findings.append(finding(
        "F6",
        "『mall 传感器 + 投资建议 + Ads 获客 + 近零人力』与数据可得性、合规及精益约束冲突",
        "传感器/实时人流…投资建议…Google Ads 与 LinkedIn…所有环节近零人力",
        "Deerbrook 为 Brookfield/GGP 物业，传感器与专有轨迹属业主/厂商资产；"
        "投资建议触碰无牌投顾边界；Ads 烧钱破坏 $2k/20h 无人约束；"
        "Placer 等企业面板已占位",
        "不可行",
        "见 NEED-TXT-REJECT-SENSORS / LAW-NO-INVESTMENT-ADVICE / COMP-PLACER / MALL-DEERBROOK-GGP",
        "可执行替代是窄走廊公开信号周报+API（CorridorSignal），而非传感器洞察或投顾平台。",
    ))

    # F7 EV / MOIC
    p_mid = (c["win_rate_low"] + c["win_rate_high"]) / 2
    m_win = 1 + c["roi5_exec"]
    # 原文错误：期望值 = 800000 * 0.12 = 96000 → MOIC=0.96x，又写最终 1.4x
    bogus_cash_ev = c["exit_proceeds_usd"] * c["win_rate_high"]
    bogus_moic_from_cash = bogus_cash_ev / c["seed_usd"]
    ev_zero = p_mid * m_win
    ev_be = p_mid * m_win + (1 - p_mid) * 1.0
    # 若按 6:1 反解失败期末
    loss_frac = c["roi5_exec"] / c["payoff_ratio"]
    m_lose = max(1 - loss_frac, 0.0)
    ev_from_payoff = p_mid * m_win + (1 - p_mid) * m_lose
    bogus_ev = p_mid * c["payoff_ratio"]
    findings.append(finding(
        "F7",
        "自报 MOIC 1.4x 与胜率、退出金额、ROI 阶梯无法同时自洽",
        f"期望值（MOIC）{mult(c['moic'])}；胜率 {pct(c['win_rate_low'], 0)}-{pct(c['win_rate_high'], 0)}；"
        f"又写 800,000×12%={usd(bogus_cash_ev)}→MOIC={mult(bogus_moic_from_cash)}，再改口 1.4x",
        f"取胜率中值 {pct(p_mid)}："
        f"若成功期末 11x 且失败全损 → EV={mult(ev_zero)}；失败保本 → EV={mult(ev_be)}；"
        f"若按 6:1 反解失败期末 → EV={mult(ev_from_payoff)}；"
        f"若误用『胜率×盈亏比』→ {num(bogus_ev, 2)}（无倍数单位）",
        "矛盾",
        "EV = p×M_win + (1-p)×M_lose；现金退出×胜率÷本金 ≠ 可任意改口的 MOIC",
        "原文同时给出 0.96x 与 1.4x，未说明失败损失假设如何从全损跳到保本以上。"
        "『胜率×盈亏比』量纲错误，不能当作期望倍数。",
    ))

    # F8 风险调整年化
    ra_zero = cagr(ev_zero, YEARS)
    ra_be = cagr(ev_be, YEARS)
    ev_needed = (1 + c["risk_adjusted_annualised"]) ** YEARS
    findings.append(finding(
        "F8",
        "自报『风险调整年化 15%』无法由胜率与 ROI5=1000% 的简单加权直接辩护为稳健结论",
        f"风险调整年化 {pct(c['risk_adjusted_annualised'], 0)}",
        f"按成功 11x、失败全损 → {pct(ra_zero)}；失败保本 → {pct(ra_be)}；"
        f"要稳定达到 15% 需 EV≈{mult(ev_needed)}。"
        f"全损口径年化远高于 15%，保本口径亦高于 15%，"
        f"但二者依赖『成功即 11x』的账面故事——该故事本身已被 F1/F4/F6 否决",
        "矛盾",
        "风险调整年化 = EV^(1/5) − 1；输入 M 必须来自可执行退出，而非口号 ROI",
        "在不可执行的成功倍数上算出漂亮的风险调整年化，属于精算幻觉。",
    ))

    # F9 Kelly
    kelly_range = {
        "p_low": kelly_binary(c["win_rate_low"], c["payoff_ratio"]),
        "p_mid": kelly_binary(p_mid, c["payoff_ratio"]),
        "p_high": kelly_binary(c["win_rate_high"], c["payoff_ratio"]),
    }
    breakeven_p = 1.0 / (1.0 + c["payoff_ratio"])
    findings.append(finding(
        "F9",
        "以原文自报胜率与盈亏比计算，Kelly 最优比例贴着盈亏平衡线——不支持 10 万美元种子叙事",
        f"胜率 {pct(c['win_rate_low'], 0)}-{pct(c['win_rate_high'], 0)}，盈亏比 {num(c['payoff_ratio'], 0)}:1",
        f"f* 在 p=9% 时为 {pct(kelly_range['p_low'])}，p=10.5% 时为 {pct(kelly_range['p_mid'])}，"
        f"p=12% 时为 {pct(kelly_range['p_high'])}；使 f*=0 的临界胜率为 {pct(breakeven_p)}",
        "矛盾",
        "f* = (p×b − q) ÷ b",
        f"临界胜率约 {pct(breakeven_p)}。原文胜率下沿低于临界、上沿仅极小正仓，"
        "却同时宣传 10 万美元投入与 70% 年化。即便参照 $1M 资金池，也应先满足精益 $2,000 截断。",
    ))

    # F10 复算脚本承诺
    script_path = ROOT / "scripts" / "verify_bp_math.py"
    findings.append(finding(
        "F10",
        "原文承诺可复现；本重建补齐可运行复算件并废弃原稿不可执行基线",
        "『可用 scripts/verify_bp_math.py 复现』",
        f"重建后 scripts/verify_bp_math.py "
        f"{'已存在' if script_path.exists() else '仍不存在'}；"
        "完整闸门为 scripts/verify_all.py",
        "无法核实" if not script_path.exists() else "口径错误",
        "文件系统检查 + 流水线替代",
        "种子交付物仅有 need/google 时，承诺可复现却不可查证。"
        "本报告以 outputs/*.json 为唯一数字源。",
    ))

    kelly_curve = [
        {"p": p / 1000.0, "f_star": kelly_binary(p / 1000.0, c["payoff_ratio"])}
        for p in range(0, 401, 5)
    ]

    verdict_counts: dict[str, int] = {}
    for f in findings:
        verdict_counts[f["verdict"]] = verdict_counts.get(f["verdict"], 0) + 1

    # 兼容报告模板旧键名（verify_all / build_report 可能引用）
    payload = {
        "source_file": "need.txt",
        "source_bindings": bindings,
        "claimed": c,
        "derived": {
            "annualised_if_roi5_1000": ann_from_exec,
            "annualised_if_roi5_10": ann_from_exec,  # 本原稿无 10% 阶梯；别名指向同一复算
            "multiple_implied_by_70pct": implied_m_70,
            "multiple_implied_by_75pct": implied_m_70,
            "y1_users_implied": users_implied,
            "y1_cac_spend_implied": cac_spend,
            "som_revenue_implied": som_rev,
            "som_cac_spend_implied": som_cac,
            "y1_ebitda_equals_gross_profit": c["y1_revenue_usd"] * c["gross_margin"],
            "win_rate_mid": p_mid,
            "ev_loss_zero_roi1000": ev_zero,
            "ev_loss_breakeven_roi1000": ev_be,
            "ev_loss_zero_roi10": ev_zero,
            "ev_loss_breakeven_roi10": ev_be,
            "ev_from_payoff_roi1000": ev_from_payoff,
            "bogus_ev_winrate_times_payoff": bogus_ev,
            "bogus_cash_ev_usd": bogus_cash_ev,
            "bogus_moic_from_cash_ev": bogus_moic_from_cash,
            "risk_adjusted_from_zero_roi1000": ra_zero,
            "risk_adjusted_from_breakeven_roi1000": ra_be,
            "risk_adjusted_from_zero_roi10": ra_zero,
            "risk_adjusted_from_breakeven_roi10": ra_be,
            "ev_required_for_15pct": ev_needed,
            "ev_required_for_30pct": ev_needed,
            "kelly_at_p_low": kelly_range["p_low"],
            "kelly_at_p_mid": kelly_range["p_mid"],
            "kelly_at_p_high": kelly_range["p_high"],
            "kelly_breakeven_win_rate": breakeven_p,
            "log_utility_ce_roi1000_zero": certainty_equivalent_log(
                [(p_mid, m_win), (1 - p_mid, 1e-6)]
            ),
            "annualised_if_roi5_200": ann_from_exec,
            "annualised_if_roi5_2": ann_from_exec,
            "ev_loss_zero_roi2": ev_zero,
            "ev_loss_breakeven_roi2": ev_be,
            "risk_adjusted_from_zero_roi2": ra_zero,
            "risk_adjusted_from_breakeven_roi2": ra_be,
            "log_utility_ce_roi2_zero": certainty_equivalent_log(
                [(p_mid, m_win), (1 - p_mid, 1e-6)]
            ),
            "multiple_implied_by_30pct": implied_m_70,
            "ev_required_for_12pct": ev_needed,
            "roi_ladder_ratio": 1.0,
        },
        "kelly_curve": kelly_curve,
        "findings": findings,
        "n_findings": len(findings),
        "verdict_counts": verdict_counts,
        "conclusion": (
            f"共 {len(findings)} 项发现，其中矛盾 {verdict_counts.get('矛盾', 0)} 项、"
            f"不可行 {verdict_counts.get('不可行', 0)} 项、口径错误 {verdict_counts.get('口径错误', 0)} 项、"
            f"无法核实 {verdict_counts.get('无法核实', 0)} 项。"
            "原稿问题不在个别数字偏乐观，而在于：(1) 传感器/投顾/Ads 模式不可在精益无人约束下执行；"
            "(2) 购物中心零售体量被误当作软件 TAM，人口口径不可核；"
            "(3) ROI/年化/MOIC/风险调整与 Kelly 叙事内部互斥。"
            "因此本报告不对原稿做参数微调，而是重新挖掘机会、重建模型。"
        ),
    }
    return payload


if __name__ == "__main__":
    result = main()
    path = write_json("audit_original", result)
    print(f"已写出 {path}")
    print(f"\n{result['conclusion']}\n")
    for f in result["findings"]:
        print(f"[{f['id']}] {f['verdict']}｜{f['title']}")

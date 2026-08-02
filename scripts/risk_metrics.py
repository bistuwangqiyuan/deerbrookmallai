"""风险与收益指标：胜率、盈亏比、期望值、风险调整年化、Kelly 最优比例。

口径声明（全部写死，不随结论调整）：
  经济投入 stake_i = 现金投入 + 工时 × 影子时薪
      为什么必须计入工时：本项目现金投入仅 $2,000，而 5 年 20 小时/周约合 5,200 小时。
      若只用现金做分母，任何成功都会得出几百倍的 MOIC，指标会失去意义。
      真正被投入的稀缺资源是时间，因此时间必须进入分母。
  经济利润 pi_i = 总回报_i − stake_i
  胜（win）  = pi_i > 0，即扣除时间机会成本后仍有净收益
  胜率       = P(pi > 0)
  盈亏比 b   = E[pi | pi>0] ÷ E[−pi | pi<0]
  MOIC_i     = 总回报_i ÷ stake_i
  风险调整年化（两种口径并列，不取其一）：
      口径 A（概率加权）：E[MOIC]^(1/年数) − 1
      口径 B（对数效用确定性等价）：以 Kelly 框架下的最优增长率表达，
              g* = max_f E[ln(1 + f·r)]，避免全损时对数发散
  Kelly：
      现金 Kelly —— 以 $2,000 为注，赔率极高，结论必然是"全押"，
                    这个结论本身信息量很低，报告中如实指出。
      资本 Kelly —— 以完整经济投入（含时间）为注，求应占总风险承受能力的比例 f*，
                    并反解"要让本方案符合 Kelly 纪律，你的总 bankroll 至少需要多大"。
      时间 Kelly —— 把 5 年可用工时视为 bankroll，单次尝试消耗的工时视为注，
                    评估"应该把多少时间预算押在单一想法上"，并给出序贯尝试次数。
"""

from __future__ import annotations

import numpy as np

from common import OUTPUT_DIR, cagr, load_yaml, write_json

YEARS = 5.0


def kelly_growth_rate(returns: np.ndarray, f: float) -> float:
    """给定注比 f，蒙特卡洛样本下的对数增长率 E[ln(1 + f·r)]。"""
    x = 1.0 + f * returns
    if np.any(x <= 1e-12):
        return -np.inf
    return float(np.mean(np.log(x)))


def optimal_kelly_fraction(returns: np.ndarray) -> tuple[float, float]:
    """在 [0, f_max] 上数值最大化 E[ln(1+f·r)]。

    f_max 由最差情形约束：f < 1/|min(r)|，保证不会出现负资产。
    """
    worst = returns.min()
    f_max = 0.999 if worst >= 0 else min(0.999, 0.999 / abs(worst))
    if f_max <= 1e-6:
        return 0.0, 0.0

    grid = np.linspace(1e-6, f_max, 2000)
    vals = np.array([kelly_growth_rate(returns, f) for f in grid])
    if np.all(~np.isfinite(vals)):
        return 0.0, 0.0
    best = int(np.nanargmax(vals))
    # 局部细化
    lo = grid[max(best - 1, 0)]
    hi = grid[min(best + 1, len(grid) - 1)]
    fine = np.linspace(lo, hi, 500)
    fvals = np.array([kelly_growth_rate(returns, f) for f in fine])
    bi = int(np.nanargmax(fvals))
    f_star = float(fine[bi])
    g_star = float(fvals[bi])
    if f_star <= 1e-5 or g_star <= 0:
        return 0.0, max(g_star, 0.0)
    return f_star, g_star


def _histogram(x: np.ndarray, bins: int = 60) -> dict:
    """输出直方图数据（对数刻度友好），供图表直接使用。"""
    clipped = np.clip(x, 0, np.percentile(x, 99.5))
    counts, edges = np.histogram(clipped, bins=bins)
    return {
        "counts": [int(c) for c in counts],
        "edges": [float(e) for e in edges],
        "clip_note": "为可视化在 99.5 分位处截尾，统计指标未截尾",
    }


def main() -> dict:
    cfg = load_yaml("assumptions.yaml")
    raw = np.load(OUTPUT_DIR / "mc_raw.npz", allow_pickle=True)

    total_return = raw["total_return"]
    hours = raw["hours_total"]
    final_mrr = raw["final_mrr"]
    months_active = raw["months_active"]

    shadow_rate = float(cfg["opportunity_cost"]["shadow_hourly_usd"])
    shadow_rate_low = float(cfg["opportunity_cost"]["shadow_hourly_low"])
    shadow_rate_high = float(cfg["opportunity_cost"]["shadow_hourly_high"])
    cash_stake = float(cfg["capital"]["risk_capital_usd"])

    def metrics_at_rate(rate: float) -> dict:
        stake = cash_stake + hours * rate
        pi = total_return - stake
        moic = total_return / stake
        r = pi / stake                    # 单位投入的净收益率

        win = pi > 0
        p_win = float(win.mean())
        avg_win = float(pi[win].mean()) if win.any() else 0.0
        avg_loss = float((-pi[~win]).mean()) if (~win).any() else 0.0
        # 无亏损样本时盈亏比在数学上为无穷。写成 Infinity 会产出非法 JSON，
        # 因此统一以 None 表示「该口径下无定义」，由渲染层显示 n/a。
        payoff = float(avg_win / avg_loss) if avg_loss > 0 else None

        # MOIC 的两种口径必须分开报，因为 E[X/Y] ≠ E[X]/E[Y]，二者在本样本上相差约三倍。
        #
        # aggregate_moic = Σ回报 ÷ Σ投入，即基金口径的 MOIC（总价值 ÷ 总投入）。
        #   这是决策上正确的那个：它回答"投入这些小时与现金，总共换回多少"。
        # mean_per_run_moic = E[单次回报 ÷ 单次投入]，即先算比率再取均值。
        #   这个口径被大量"早早放弃"的样本主导——它们投入很少、回报为零，
        #   把比率均值压低，却并不代表总体经济性。报告中保留它只为说明口径差异，
        #   不用它下结论。混用二者是同类分析中一个常见且隐蔽的错误。
        aggregate_moic = float(total_return.sum() / stake.sum())
        mean_per_run_moic = float(moic.mean())
        median_moic = float(np.median(moic))
        ra_annual_prob = cagr(aggregate_moic, YEARS)

        f_star, g_star = optimal_kelly_fraction(r)
        # Kelly 二元近似：用胜率与盈亏比套用经典公式，与数值解对照
        f_binary = (p_win * payoff - (1 - p_win)) / payoff if payoff else 1.0
        stake_mean = float(stake.mean())
        # f* = 0 时"所需 bankroll"在数学上是无穷。JSON 没有 Infinity 字面量
        # （Python 会写出非标准的 `Infinity`，任何严格解析器都会拒绝），
        # 因此这里写 null，并在报告里以文字说明其含义为"不应下注"。
        bankroll_required = stake_mean / f_star if f_star > 0 else None

        return {
            "shadow_hourly_usd": rate,
            "mean_stake_usd": stake_mean,
            "median_stake_usd": float(np.median(stake)),
            "win_rate": p_win,
            "avg_win_usd": avg_win,
            "avg_loss_usd": avg_loss,
            "payoff_ratio": payoff,
            "aggregate_moic": aggregate_moic,
            "mean_per_run_moic": mean_per_run_moic,
            "median_moic": median_moic,
            "moic_p05": float(np.percentile(moic, 5)),
            "moic_p95": float(np.percentile(moic, 95)),
            "risk_adjusted_annualised_probweighted": ra_annual_prob,
            "kelly_fraction_numeric": f_star,
            "kelly_growth_rate_log": g_star,
            "kelly_annualised_growth": (np.exp(g_star) - 1.0) if g_star > 0 else 0.0,
            "kelly_fraction_binary_formula": float(f_binary),
            "fractional_kelly_half": f_star / 2,
            "fractional_kelly_quarter": f_star / 4,
            "bankroll_required_for_kelly_usd": bankroll_required,
            "expected_return_usd": float(total_return.mean()),
            "median_return_usd": float(np.median(total_return)),
            "p_total_loss": float((total_return <= 0).mean()),
        }

    base = metrics_at_rate(shadow_rate)
    low = metrics_at_rate(shadow_rate_low)
    high = metrics_at_rate(shadow_rate_high)

    # ---------------- 影子时薪的临界值
    #
    # 影子时薪是本报告唯一一个纯主观的关键输入，而结论对它极其敏感。
    # 与其争论"$40/小时对不对"，更有用的是反解出临界值：
    # 期望经济利润为零处的时薪，即 rate* = (E[总回报] − 现金投入) ÷ E[工时]。
    # 读者只需判断自己的时薪在临界值的哪一侧，就能得到属于自己的结论。
    mean_hours = float(hours.mean())
    breakeven_rate = (float(total_return.mean()) - cash_stake) / mean_hours
    sweep_rates = [0.0, 5.0, 10.0, 15.0, 20.0, 25.0, 30.0, 40.0, 50.0, 60.0, 80.0, 100.0]
    shadow_sweep = [
        {
            "shadow_hourly_usd": r,
            "win_rate": m["win_rate"],
            "aggregate_moic": m["aggregate_moic"],
            "mean_per_run_moic": m["mean_per_run_moic"],
            "payoff_ratio": m["payoff_ratio"],
            "kelly_fraction": m["kelly_fraction_numeric"],
            "risk_adjusted_annualised": m["risk_adjusted_annualised_probweighted"],
        }
        for r in sweep_rates
        for m in (metrics_at_rate(r),)
    ]

    stake_base = cash_stake + hours * shadow_rate
    r_base = (total_return - stake_base) / stake_base

    # ---------------- 结果分档
    #
    # MOIC 分布极度右偏（中位数接近 0、上尾超过 1 倍），直接画直方图会得到
    # 一根贴在零点的尖峰，读者看不出任何信息。改为按经济意义分档给出概率质量：
    # 这样"血本无归 / 亏损 / 打平 / 小胜 / 大胜"各自的概率一目了然。
    moic_realised = total_return / stake_base
    band_edges = [-float("inf"), 0.0, 0.1, 0.5, 1.0, 2.0, 5.0, float("inf")]
    band_labels = [
        "负回报（<0x）",
        "近乎全损（0–0.1x）",
        "重大亏损（0.1–0.5x）",
        "小幅亏损（0.5–1x）",
        "小胜（1–2x）",
        "可观（2–5x）",
        "大胜（>5x）",
    ]
    moic_bands = [
        {
            "label": lab,
            "low": (None if lo == -float("inf") else lo),
            "high": (None if hi == float("inf") else hi),
            "probability": float(((moic_realised >= lo) & (moic_realised < hi)).mean()),
        }
        for lo, hi, lab in zip(band_edges[:-1], band_edges[1:], band_labels)
    ]
    # 分档必须穷尽：若概率之和不为 1，说明分档定义有漏洞，宁可让脚本失败也不要
    # 让一份对外报告里出现「各情形概率加起来不到 100%」这种可被一眼看穿的错误。
    band_mass = sum(b["probability"] for b in moic_bands)
    assert abs(band_mass - 1.0) < 1e-9, f"MOIC 分档概率之和为 {band_mass}，未穷尽"

    # ---------------- 只看现金的口径（说明为何信息量低）
    cash_moic = total_return / cash_stake
    zero_rate = metrics_at_rate(0.0)
    cash_only = {
        "cash_stake_usd": cash_stake,
        "win_rate_cash_basis": float((total_return > cash_stake).mean()),
        "aggregate_moic_cash_basis": zero_rate["aggregate_moic"],
        "mean_per_run_moic_cash_basis": float(cash_moic.mean()),
        "median_moic_cash_basis": float(np.median(cash_moic)),
        "risk_adjusted_annualised_cash_basis": zero_rate[
            "risk_adjusted_annualised_probweighted"
        ],
        "note": (
            "以 $2,000 现金为唯一分母、把 5,200 小时的时间投入记为零成本时，"
            f"风险调整年化会显示为 {zero_rate['risk_adjusted_annualised_probweighted']:.1%}。"
            "这个数字不是错误，而是一个特定口径的必然结果——"
            "它正是「把创始人的时间当作免费资源」时会得到的答案。"
            "本报告并列呈现它，是为了说明原稿那类两位数至三位数的年化收益率并非凭空捏造，"
            "而是源于一个未被声明的口径选择。指出口径比指出数字更重要。"
        ),
    }

    # ---------------- 每小时期望价值（对本约束而言最关键的决策指标）
    #
    # 口径必须与影子时薪的临界值一致，否则报告里会出现两个仅差 $1 却含义不同的
    # 「时薪」，读者无从分辨。因此这里的期望时薪定义为**扣除现金投入后**的
    # 净回报除以期望工时——它与 breakeven_shadow_hourly_usd 是同一个量：
    # 令期望经济利润为零解出的影子时薪，恰好等于该净时薪。
    ev_per_hour_gross = float(total_return.sum() / hours.sum())
    ev_per_hour = float(total_return.mean() - cash_stake) / mean_hours
    median_hours = float(np.median(hours))
    per_hour = {
        "expected_usd_per_hour": ev_per_hour,
        "expected_usd_per_hour_gross_of_cash": ev_per_hour_gross,
        "definition": (
            "期望时薪 =（期望总回报 − 期望现金投入）÷ 期望工时，即扣除现金成本后"
            "每投入一小时所换回的期望美元。它与影子时薪临界值在定义上是同一个数。"
        ),
        "shadow_hourly_usd": shadow_rate,
        "ratio_to_shadow_wage": ev_per_hour / shadow_rate,
        "median_hours_invested": median_hours,
        "mean_hours_invested": mean_hours,
        "breakeven_shadow_hourly_usd": breakeven_rate,
        "breakeven_note": (
            f"期望经济利润为零处的影子时薪为 ${breakeven_rate:,.2f}/小时。"
            "读者若自认时薪低于此值，本方案在纯经济口径上为正期望；高于此值则为负期望。"
            "这是本报告最重要的一条个人化判据——它把一个无法客观确定的输入"
            "转交给唯一有资格判断它的人。"
        ),
        "verdict": (
            "期望时薪高于影子时薪，纯经济上值得投入"
            if ev_per_hour > shadow_rate
            else "期望时薪低于影子时薪，纯经济上不划算，须依靠非经济回报（能力累积、期权价值）才成立"
        ),
    }

    # ---------------- Kelly 的两种下注口径
    #
    # 这里存在一个必须说清而不能掩盖的张力：在影子时薪 $10-$25 区间内，
    # 基金口径的 MOIC 大于 1（总体正期望），但数值 Kelly 给出 f* = 0。
    # 原因不是计算错误，而是两个指标喂的是不同的随机变量：
    #
    #   口径一（事后已投入）：每次的注 = 该次实际投入的现金与工时。
    #     早早放弃的样本注很小、回报为零，在"比率均值"口径下各自记为 −100%，
    #     把 E[r] 压到负值，于是 Kelly 说不要下注。
    #     但这恰恰惩罚了「看势不对就止损」——而止损明明是风险管理，不是缺陷。
    #
    #   口径二（事前已承诺）：每次的注 = 走到判定点所必须承诺的投入，
    #     即 $2,000 现金 + 判定点前的工时 × 影子时薪。这个数额在下注时就已确定，
    #     符合 Kelly 对「注是已知且事前选定」的要求。判定点之后继续投入，
    #     是掌握新信息后的另一次独立决策，不属于这一注。
    #
    # 口径二在概念上更贴合 Kelly 的前提，因此作为主口径；口径一并列呈现为下界。
    tb = cfg["time_budget"]
    hours_to_decision_pt = (
        float(tb["decision_point_months"]) * (52.0 / 12.0) * float(cfg["operating"]["hours_per_week"])
    )

    def kelly_on_committed(rate: float) -> dict:
        committed = cash_stake + hours_to_decision_pt * rate
        r_c = (total_return - committed) / committed
        f_star, g_star = optimal_kelly_fraction(r_c)
        win_c = r_c > 0
        avg_w = float(r_c[win_c].mean()) if win_c.any() else 0.0
        avg_l = float((-r_c[~win_c]).mean()) if (~win_c).any() else 0.0
        return {
            "shadow_hourly_usd": rate,
            "committed_stake_usd": committed,
            "hours_committed": hours_to_decision_pt,
            "win_rate": float(win_c.mean()),
            "payoff_ratio": float(avg_w / avg_l) if avg_l > 0 else None,
            "expected_net_return_ratio": float(r_c.mean()),
            "kelly_fraction": f_star,
            "fractional_kelly_half": f_star / 2,
            "fractional_kelly_quarter": f_star / 4,
            "kelly_growth_rate_log": g_star,
            "bankroll_required_for_kelly_usd": (
                committed / f_star if f_star > 0 else None
            ),
        }

    committed_base = kelly_on_committed(shadow_rate)
    committed_sweep = [kelly_on_committed(r) for r in sweep_rates]

    # Kelly 增长率曲线 g(f)，画在事前承诺口径上——
    # 事后已投入口径下 f*=0，曲线单调下降，图上无信息可读。
    committed_stake_scalar = committed_base["committed_stake_usd"]
    r_committed = (total_return - committed_stake_scalar) / committed_stake_scalar
    f_hi = min(0.999, max(committed_base["kelly_fraction"] * 3.0, 0.02) + 0.02)
    f_grid = np.linspace(0.0, f_hi, 120)
    kelly_curve = [
        {
            "f": float(f),
            "g": (
                None
                if not np.isfinite(g := kelly_growth_rate(r_committed, f))
                else float(g)
            ),
        }
        for f in f_grid
    ]

    # ---------------- 时间 Kelly 与序贯尝试
    total_hours_budget = float(tb["horizon_years"]) * 52.0 * float(cfg["operating"]["hours_per_week"])
    hours_per_attempt = float(np.median(months_active)) * (52.0 / 12.0) * float(cfg["operating"]["hours_per_week"])
    # 用"到达判定点"的工时估计单次尝试成本：以放弃规则触发的中位月份为准
    decision_months = float(tb["decision_point_months"])
    hours_to_decision = decision_months * (52.0 / 12.0) * float(cfg["operating"]["hours_per_week"])
    max_attempts = total_hours_budget / hours_to_decision
    p_single = base["win_rate"]
    k = int(np.floor(max_attempts))
    p_at_least_one = 1.0 - (1.0 - p_single) ** k if k > 0 else 0.0

    # 反解：判定点设在第几个月，才能让"单次尝试占时间预算的比例"恰好等于 Kelly 比例？
    #
    # 这是本报告最具操作价值的一处推导。Kelly 不只告诉你"要不要下注"，
    # 它还能反解出"注该多大"——在时间维度上，注的大小就是判定点的早晚。
    # 若单次尝试占时间预算的比例超过 Kelly 比例，正确的应对不是加倍投入，
    # 而是把判定点提前，让同样的 5 年容纳更多次独立尝试。
    hours_per_month_ops = (52.0 / 12.0) * float(cfg["operating"]["hours_per_week"])
    f_committed = committed_base["kelly_fraction"]
    kelly_decision_months = (
        f_committed * total_hours_budget / hours_per_month_ops if f_committed > 0 else None
    )
    half_kelly_decision_months = (
        kelly_decision_months / 2 if kelly_decision_months is not None else None
    )

    time_kelly = {
        "total_hours_budget": total_hours_budget,
        "hours_per_attempt_median_observed": hours_per_attempt,
        "decision_point_months": decision_months,
        "hours_to_decision_point": hours_to_decision,
        "max_sequential_attempts": max_attempts,
        "attempts_used": k,
        "p_success_single_attempt": p_single,
        "p_at_least_one_success": p_at_least_one,
        "sequential_caveat": (
            f"{k} 次是上界而非计划值：一旦某次成功，剩余时间预算会被这次成功占用，"
            "不再用于新的尝试；且连续失败会消耗掉本模型未计入的心理与声誉资本。"
            "此外各次尝试并不真正独立——同一个人在相邻赛道上的分发能力高度相关，"
            "因此实际的「至少成功一次」概率应低于独立假设下的计算值。"
        ),
        "share_of_time_budget_per_attempt": hours_to_decision / total_hours_budget,
        "kelly_fraction_of_time": f_committed,
        "half_kelly_fraction_of_time": committed_base["fractional_kelly_half"],
        "kelly_implied_decision_months": kelly_decision_months,
        "half_kelly_implied_decision_months": half_kelly_decision_months,
        "overbet_multiple": (
            (hours_to_decision / total_hours_budget) / f_committed
            if f_committed > 0
            else None
        ),
        "interpretation": (
            "把 5 年工时预算视为 bankroll、走到判定点所需的工时视为注："
            f"单次尝试占时间预算的 {hours_to_decision / total_hours_budget:.1%}，"
            f"而事前承诺口径的 Kelly 最优比例为 {f_committed:.1%}"
            f"（半 Kelly {committed_base['fractional_kelly_half']:.1%}）。"
            + (
                "单次尝试的时间占比低于半 Kelly，因此「设一个明确的判定点、小注试一次、"
                "不达标就换下一个」在时间维度上是符合 Kelly 纪律的下注规模。"
                if f_committed > 0
                and hours_to_decision / total_hours_budget
                <= committed_base["fractional_kelly_half"]
                else (
                    f"两者之比为 {(hours_to_decision / total_hours_budget) / f_committed:.1f} 倍，"
                    "即当前的判定点设置属于过度下注。"
                    "关键在于：正确的应对不是加倍投入去「赌回来」，而是把判定点提前——"
                    f"Kelly 比例对应的判定点约在第 {kelly_decision_months:.1f} 个月"
                    f"（半 Kelly 约第 {half_kelly_decision_months:.1f} 个月）。"
                    "这为本报告采用 90 天可检验里程碑提供了量化依据——但须如实说明："
                    f"90 天仍略高于 Kelly 反解出的 {kelly_decision_months:.1f} 个月，"
                    "因此 90 天是「可操作的近似」而非「Kelly 最优」；"
                    "它的正当性在于比 9 个月的判定点更接近纪律要求，"
                    "而不在于恰好等于纪律要求。"
                    if f_committed > 0
                    else "Kelly 比例为零，意味着在该影子时薪下不应下注；"
                    "若仍要尝试，唯一符合纪律的做法是把判定点压到最短并大幅降低每周投入。"
                )
            )
        ),
    }

    # ---------------- Kelly 假设的诚实声明
    caveats = [
        "Kelly 公式的前提是赌局可重复、可分割、赔率已知且各次独立。单次创业同时违反前三项："
        "它不可分割（不能只做 40% 的产品）、样本量为一、且赔率分布本身是估计出来的。",
        "因此本报告把 Kelly 当作仓位纪律工具，而非最优解定理。凡涉及下注比例的结论，"
        "同时给出 1/2 与 1/4 分数 Kelly，作为对参数估计误差的缓冲。",
        "分数 Kelly 的依据：当赔率分布存在估计误差时，全额 Kelly 的实际增长率会低于名义值，"
        "而 1/2 Kelly 可保留约 3/4 的增长率、把波动降低一半，是工程上更稳健的选择。",
        "胜率与盈亏比来自本模型的输出，而模型输入（尤其分发效率）不确定性很大。"
        "这些指标应读作'在所声明假设下的量级'，而不是可交易的精确概率。",
    ]

    payload = {
        "definitions": {
            "stake": "现金投入 + 工时 × 影子时薪",
            "win": "总回报 > 经济投入（即扣除时间机会成本后仍有净收益）",
            "payoff_ratio": "E[盈利 | 盈] ÷ E[亏损 | 亏]",
            "aggregate_moic": "Σ总回报 ÷ Σ经济投入（基金口径，用于所有结论）",
            "mean_per_run_moic": "E[单次回报 ÷ 单次投入]（比率均值，仅用于说明口径差异）",
            "risk_adjusted_annualised": "aggregate_moic^(1/5) − 1",
            "years": YEARS,
        },
        "primary": base,
        "shadow_rate_sensitivity": {"low": low, "base": base, "high": high},
        "shadow_rate_sweep": shadow_sweep,
        "cash_only_basis": cash_only,
        "per_hour": per_hour,
        "kelly_committed_stake": {
            "basis": (
                "注 = $2,000 现金 + 判定点前工时 × 影子时薪，事前已知且固定，"
                "符合 Kelly 对「注为事前选定」的前提。判定点后的继续投入视为另一次决策。"
            ),
            "base": committed_base,
            "sweep": committed_sweep,
        },
        "time_kelly": time_kelly,
        "kelly_curve": kelly_curve,
        "kelly_curve_basis": "事前承诺口径（注 = 现金 + 判定点前工时 × 影子时薪）",
        "moic_bands": moic_bands,
        "moic_histogram": _histogram(moic_realised),
        "return_percentiles": {
            f"p{p}": float(np.percentile(total_return, p))
            for p in (1, 5, 10, 25, 50, 75, 90, 95, 99)
        },
        "kelly_caveats": caveats,
        "headline": {
            "win_rate": base["win_rate"],
            "payoff_ratio": base["payoff_ratio"],
            "aggregate_moic": base["aggregate_moic"],
            "mean_per_run_moic": base["mean_per_run_moic"],
            "risk_adjusted_annualised": base["risk_adjusted_annualised_probweighted"],
            "kelly_fraction": committed_base["kelly_fraction"],
            "half_kelly": committed_base["fractional_kelly_half"],
            "kelly_fraction_realised_basis": base["kelly_fraction_numeric"],
            "expected_usd_per_hour": ev_per_hour,
            "breakeven_shadow_hourly_usd": breakeven_rate,
        },
    }

    # ---------------- $1M bankroll 对照情景（政策参数，不改变精益现金上限）
    bankroll_1m = float(cfg["capital"]["bankroll_1m_usd"])
    f_star_1m = float(committed_base["kelly_fraction"])
    raw_stake_1m = bankroll_1m * f_star_1m
    half_stake_1m = bankroll_1m * float(committed_base["fractional_kelly_half"])
    lean_cap = cash_stake
    recommended_cash_under_lean = min(raw_stake_1m, lean_cap) if f_star_1m > 0 else 0.0
    payload["bankroll_1m_scenario"] = {
        "bankroll_usd": bankroll_1m,
        "kelly_fraction": f_star_1m,
        "half_kelly_fraction": float(committed_base["fractional_kelly_half"]),
        "quarter_kelly_fraction": float(committed_base["fractional_kelly_quarter"]),
        "kelly_stake_usd": raw_stake_1m,
        "half_kelly_stake_usd": half_stake_1m,
        "lean_risk_capital_cap_usd": lean_cap,
        "recommended_cash_under_lean_discipline_usd": recommended_cash_under_lean,
        "note": (
            "本情景回答：『若总资金池真为 US$1,000,000，按事前承诺口径的 Kelly 比例，"
            "理论上应投入多少现金』。它不改变精益主约束："
            f"实际可动用风险资本上限仍为 ${lean_cap:,.0f}。"
            "当 f*×$1M 超过该上限时，精益纪律下的建议投入取上限，并如实说明"
            "『Kelly 金额被精益硬约束截断』。"
            "若 f*=0，则对照情景的建议投入为 0——不应仅因账户里有 $1M 就放大注码。"
        ),
    }
    payload["headline"]["kelly_fraction_1m_bankroll"] = f_star_1m
    payload["headline"]["kelly_stake_1m_usd"] = raw_stake_1m
    payload["headline"]["recommended_cash_1m_under_lean_usd"] = recommended_cash_under_lean
    return payload


if __name__ == "__main__":
    result = main()
    path = write_json("risk_metrics", result)
    print(f"已写出 {path}")
    b = result["primary"]
    print(f"\n口径：stake = 现金 ${b['mean_stake_usd']:,.0f}（含工时机会成本）")
    print(f"  胜率            {b['win_rate']:.1%}")
    print(f"  盈亏比          {b['payoff_ratio']:.2f} : 1")
    print(f"  MOIC（基金口径）{b['aggregate_moic']:.2f}x"
          f"（比率均值 {b['mean_per_run_moic']:.2f}x，中位 {b['median_moic']:.2f}x）")
    print(f"  风险调整年化    {b['risk_adjusted_annualised_probweighted']:.2%}")
    kc = result["kelly_committed_stake"]["base"]
    print(f"  Kelly f*（事前承诺口径） {kc['kelly_fraction']:.1%}"
          f"（半 Kelly {kc['fractional_kelly_half']:.1%}，注 ${kc['committed_stake_usd']:,.0f}）")
    print(f"  Kelly f*（事后已投入口径）{b['kelly_fraction_numeric']:.1%}")
    print(f"  期望时薪        ${result['per_hour']['expected_usd_per_hour']:,.2f}/小时"
          f"（影子时薪 ${b['shadow_hourly_usd']:,.0f}）")
    print(f"\n{result['per_hour']['verdict']}")
    print(f"\n序贯尝试：{result['time_kelly']['attempts_used']} 次机会，"
          f"至少成功一次的概率 {result['time_kelly']['p_at_least_one_success']:.1%}")

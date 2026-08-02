"""单人微型 SaaS 的月度蒙特卡洛模型。

建模立场（重要）：
  本模型不"标定"到某个预设成功率。做法是自下而上：漏斗各环节的参数从公开发布的
  分位数分布中抽样（见 config/assumptions.yaml 的 source 字段），让结果分布自然涌现，
  再与公开的独立开发者基准率做外部校验。如果涌现结果与公开基准率差异很大，
  报告中如实披露并解释，而不是回头调参数去凑。

核心机制：
  1. 每周 20 小时是硬约束。工时先满足维护，剩余才能投入分发（内容/集成/迭代）。
     客户越多，维护耗时越多，可投入增长的工时越少——增长因此自我限制，
     MRR 上限是涌现的，不是假设的。
  2. 放弃（abandonment）是最主要的失败形式，而非破产。模型显式包含
     "连续 N 个月低于阈值则停止"的行为规则，以及外生的生活事件中断风险。
  3. 现金约束：总风险资本有限，固定成本栈按月扣减，现金为负即终止。
"""

from __future__ import annotations

import numpy as np

from common import SEED, load_yaml, platform_fee, write_json

MONTHS_PER_YEAR = 12
WEEKS_PER_MONTH = 52.0 / 12.0     # 4.333


# ------------------------------------------------------------------ 分布工具

def fit_lognormal_to_quantiles(
    quantiles: dict[str, float]
) -> tuple[float, float, dict]:
    """用最小二乘把对数正态拟合到给定分位数（键为 'p25'/'p50'/'p75'/'p90'）。

    返回 (mu, sigma, 拟合诊断)。使用对数正态是因为转化率与流量类指标
    在公开数据中普遍呈右偏、且被明确描述为"双峰/10 倍差异"。
    """
    from scipy.optimize import least_squares
    from scipy.stats import norm

    ps = np.array([float(k[1:]) / 100.0 for k in quantiles])
    xs = np.array(list(quantiles.values()), dtype=float)
    zs = norm.ppf(ps)

    def resid(theta: np.ndarray) -> np.ndarray:
        mu, sigma = theta
        pred = np.exp(mu + sigma * zs)
        return (pred - xs) / xs      # 相对残差，避免大数主导

    x0 = np.array([np.log(np.median(xs)), 0.8])
    sol = least_squares(resid, x0, bounds=([-20, 1e-3], [5, 5]))
    mu, sigma = float(sol.x[0]), float(sol.x[1])
    fitted = {k: float(np.exp(mu + sigma * z)) for k, z in zip(quantiles, zs)}
    diag = {
        "target": {k: float(v) for k, v in quantiles.items()},
        "fitted": fitted,
        "max_rel_error": float(np.max(np.abs(resid(sol.x)))),
    }
    return mu, sigma, diag


def draw_lognormal(rng, mu: float, sigma: float, n: int, cap: float | None = None):
    x = rng.lognormal(mu, sigma, size=n)
    if cap is not None:
        x = np.minimum(x, cap)
    return x


def draw_triangular(rng, spec: dict, n: int):
    return rng.triangular(spec["low"], spec["mode"], spec["high"], size=n)


# ------------------------------------------------------------------ 主模型

def simulate(cfg: dict, n_runs: int, months: int, rng) -> dict:
    ops = cfg["operating"]
    funnel = cfg["funnel"]
    costs = cfg["costs"]
    cap = cfg["capital"]
    beh = cfg["behaviour"]
    exitc = cfg["exit"]

    # ---------------- 每次模拟抽一组参数（异质性来自公开分位数分布）
    conv_mu, conv_sigma, conv_diag = fit_lognormal_to_quantiles(
        funnel["trial_to_paid"]["quantiles"]
    )
    conv = draw_lognormal(rng, conv_mu, conv_sigma, n_runs,
                          cap=funnel["trial_to_paid"]["cap"])

    churn_mu, churn_sigma, churn_diag = fit_lognormal_to_quantiles(
        funnel["monthly_churn"]["quantiles"]
    )
    churn = draw_lognormal(rng, churn_mu, churn_sigma, n_runs,
                           cap=funnel["monthly_churn"]["cap"])

    visitor_to_trial = draw_triangular(rng, funnel["visitor_to_trial"], n_runs)

    # 分发效率：本模型最大的不确定源，故以宽三角分布表达，并在 BP 中列为首个待测量项
    mkt_base = draw_triangular(rng, funnel["marketplace_monthly_visitors"], n_runs)
    seo_per_unit = draw_triangular(rng, funnel["seo_visitors_per_content_unit"], n_runs)
    units_per_hour = float(funnel["content_units_per_hour"])
    ramp_months = int(funnel["seo_ramp_months"])
    content_decay = float(funnel["content_monthly_decay"])
    niche_capacity = float(funnel["content_niche_capacity"])
    content_share = float(funnel["content_share_of_growth_hours"])

    price = float(cfg["pricing"]["monthly_price_usd"])
    annual_share = float(cfg["pricing"]["annual_plan_share"])
    annual_discount = float(cfg["pricing"]["annual_discount"])
    # 年付带折扣但降低流失：以有效月单价与流失折减体现
    eff_price = price * (1 - annual_share * annual_discount)
    churn = churn * (1 - annual_share * float(cfg["pricing"]["annual_churn_reduction"]))

    hours_per_month = float(ops["hours_per_week"]) * WEEKS_PER_MONTH
    build_hours = float(ops["mvp_build_hours"])
    maint_base = float(ops["maintenance_hours_base"])
    maint_per_cust = float(ops["maintenance_hours_per_customer"])
    maint_cap_share = float(ops["maintenance_cap_share"])
    overload_mult = float(ops["overload_churn_multiplier"])

    mor_pct = float(costs["mor_percent"])
    mor_fixed = float(costs["mor_fixed_usd"])
    # 平台费按档随客户数跳变，故从固定成本中剥离，单独按档计算
    infra_fixed = float(costs["fixed_breakdown"]["cloudflare_workers_paid"]) + float(
        costs["fixed_breakdown"]["domain_com_at_cost"]
    )
    tiers = cfg["platform_tiers"]["tiers"]
    llm_per_cust = float(costs["llm_usd_per_customer_month"]) + float(
        costs["email_usd_per_customer_month"]
    )
    # 认证闸门：无认证档位的连接数上限，以及取得认证的前置条件
    uncert_cap = max(
        float(t["max_connections"]) for t in tiers if not t["requires_certification"]
    )
    cert_min_cust = float(cfg["platform_tiers"]["certification_min_customers"])
    cert_lag = int(cfg["platform_tiers"]["certification_lag_months"])

    capital0 = float(cap["risk_capital_usd"])

    # 耐心是异质的：宽限期与放弃阈值按路径抽取，而非全样本共用一个值。
    # 取固定值会让所有未达标路径在同一个月集体死亡，把「中位存活月数」变成
    # 宽限期参数的算术结果，而不是模型涌现出来的结论。
    abandon_threshold = draw_triangular(rng, beh["abandon_mrr_threshold"], n_runs)
    abandon_months = int(beh["abandon_consecutive_months"])
    grace_months = np.round(draw_triangular(rng, beh["abandon_grace_months"], n_runs))
    life_hazard = float(beh["monthly_interruption_hazard"])

    # ---------------- 状态
    customers = np.zeros(n_runs)
    content = np.zeros(n_runs)
    cash = np.full(n_runs, capital0)
    hours_spent = np.zeros(n_runs)
    build_remaining = np.full(n_runs, build_hours)
    active = np.ones(n_runs, dtype=bool)
    below_streak = np.zeros(n_runs, dtype=int)
    cert_countdown = np.full(n_runs, -1, dtype=int)   # -1 = 尚未启动认证流程
    certified = np.zeros(n_runs, dtype=bool)
    stop_month = np.full(n_runs, months, dtype=int)
    stop_reason = np.full(n_runs, "reached_horizon", dtype=object)

    mrr_path = np.zeros((months, n_runs))
    cash_path = np.zeros((months, n_runs))
    net_cf = np.zeros((months, n_runs))
    active_path = np.zeros((months, n_runs), dtype=bool)
    peak_mrr = np.zeros(n_runs)
    content_ready = np.zeros((months + ramp_months + 2, n_runs))  # 内容上线后延迟起效

    for t in range(months):
        a = active
        if not a.any():
            break

        # ---- 工时分配：先维护，再建设/分发
        #
        # 维护需求可以超过预算，但超出的部分不会凭空被完成——它转化为服务质量下降。
        # 这是单人公司真实的自我限制机制：客户越多，每个客户得到的照顾越少，流失越快。
        # 若不建模这一反馈，模拟会允许客户数远远超过单位经济模型反解出的产能上限，
        # 从而在右尾造出不可能存在的结果。
        maint_required = maint_base + maint_per_cust * customers
        maint_budget = hours_per_month * maint_cap_share
        maint = np.minimum(maint_required, maint_budget)
        overload = np.maximum(maint_required / maint_budget - 1.0, 0.0)
        free_hours = np.maximum(hours_per_month - maint, 0.0)

        # 先把 MVP 建完，之后剩余工时投入分发
        to_build = np.minimum(build_remaining, free_hours)
        build_remaining = build_remaining - to_build
        growth_hours = free_hours - to_build
        live = build_remaining <= 1e-9          # 已上线可收费

        hours_spent = hours_spent + np.where(a, hours_per_month, 0.0)

        # ---- 内容/集成存量（带上线延迟与持续衰减）
        # 衰减不是保守起见的装饰：Pew 与 Ahrefs 的一手证据显示，即便不出现 AI 摘要的
        # 信息型关键词，首位点击率两年内也接近腰斩。已发布内容的带流能力会逐月贬值，
        # 不建模衰减会让内容渠道呈现出不存在的复利效应。
        # 增长工时并非全部可投入内容：产品本身需要持续改进才能维持留存
        new_units = np.where(a & live, growth_hours * content_share * units_per_hour, 0.0)
        content_ready[t + ramp_months] += new_units
        content = content * (1.0 - content_decay) + content_ready[t]

        # ---- 流量与转化
        #
        # 细分市场的选题是有限的。一个足够窄、窄到平台不愿吞并的细分，
        # 商业上真正有价值的选题只有几十到一百多个；写完之后再写只能覆盖
        # 越来越边缘的长尾词。用双曲饱和函数表达这一点：
        #   有效内容 = 容量 × 存量 ÷ (容量 + 存量)
        # 存量等于容量时有效内容为容量的一半，存量趋于无穷时趋近容量。
        # 不建模选题耗尽会让模型误认为「多写就能线性多来流量」，
        # 从而在 60 个月的视野上凭空造出一个不存在的增长通道。
        effective_content = niche_capacity * content / (niche_capacity + content)
        visitors = np.where(live, mkt_base, 0.0) + seo_per_unit * effective_content
        trials = visitors * visitor_to_trial
        new_cust = trials * conv

        # ---- 认证闸门：未取得 App Certification 前，连接数上限即客户数上限
        #
        # 认证的前置条件是「先有 10 个真实活跃 beta 客户」，因此上架资格必然滞后于
        # 首批客户，而不是获客渠道。这道闸门会在第 50 个客户处造出一段真实的平台期。
        start_cert = a & ~certified & (cert_countdown < 0) & (customers >= cert_min_cust)
        cert_countdown = np.where(start_cert, cert_lag, cert_countdown)
        ticking = cert_countdown > 0
        cert_countdown = np.where(ticking, cert_countdown - 1, cert_countdown)
        certified = certified | (cert_countdown == 0)

        headroom = np.where(certified, np.inf, np.maximum(uncert_cap - customers, 0.0))
        new_cust = np.minimum(new_cust, headroom)

        # ---- 流失：叠加产能超载导致的服务质量下降
        eff_churn = np.minimum(churn * (1.0 + overload_mult * overload), 1.0)
        customers = np.where(a, customers * (1.0 - eff_churn) + new_cust, customers)
        # 已停止的路径必须记为 0，不能沿用最后一个月的客户数。
        # 否则 MRR 分位数扇形图会显示成「增长后进入平台期」，而真实情形是「已经结束」——
        # 由于中位路径在第 10 个月左右停止，这一处差别会让整张图的含义完全相反。
        mrr = np.where(a, customers * eff_price, 0.0)
        peak_mrr = np.maximum(peak_mrr, mrr)

        # ---- 收支
        gross = mrr
        # MoR 固定费按"每笔交易"计：月付每月扣一次，年付一年只扣一次
        tx_count = customers * ((1 - annual_share) + annual_share / MONTHS_PER_YEAR)
        billing_fee = gross * mor_pct + tx_count * mor_fixed
        opex = infra_fixed + platform_fee(customers, tiers) + llm_per_cust * customers
        cf = np.where(a, gross - billing_fee - opex, 0.0)
        cash = cash + cf

        mrr_path[t] = mrr
        cash_path[t] = cash
        net_cf[t] = cf
        active_path[t] = a

        # ---- 终止条件
        ruined = a & (cash < 0)
        stop_reason[ruined] = "cash_ruin"
        stop_month[ruined] = t + 1

        below = a & live & (mrr < abandon_threshold)
        below_streak = np.where(below, below_streak + 1, 0)
        abandoned = (
            a
            & (t + 1 > grace_months)
            & (below_streak >= abandon_months)
            & ~ruined
        )
        stop_reason[abandoned] = "abandoned"
        stop_month[abandoned] = t + 1

        interrupted = a & (rng.random(n_runs) < life_hazard) & ~ruined & ~abandoned
        stop_reason[interrupted] = "interrupted"
        stop_month[interrupted] = t + 1

        active = a & ~ruined & ~abandoned & ~interrupted

    # ---------------- 终值（出售）
    #
    # 口径依据：Acquire.com 基于 136+ 笔实际成交明确指出，盈利的小型 SaaS 按「利润倍数」
    # 而非「收入倍数」定价（净利 <$100k 的平均倍数 3.7x）。Empire Flippers 30 万美元以下
    # 成交的平均倍数为 22.42 倍月净利，折合约 1.87 倍年净利。两个一手来源相差约两倍，
    # 因此倍数用宽三角分布表达，而不是取任一点值。
    # 广泛流传的「3-5 倍 ARR」缺乏成交数据支持，本模型不采用。
    final_mrr = np.array([
        mrr_path[min(stop_month[i], months) - 1, i] for i in range(n_runs)
    ])
    # 出售基数：终止前 12 个月的实际净现金流（年化利润），不足 12 个月则按已有月份年化
    trailing_profit = np.zeros(n_runs)
    for i in range(n_runs):
        end = min(int(stop_month[i]), months)
        start = max(end - MONTHS_PER_YEAR, 0)
        window = net_cf[start:end, i]
        if window.size:
            trailing_profit[i] = window.mean() * MONTHS_PER_YEAR

    arr = final_mrr * MONTHS_PER_YEAR
    # 可出售的双重门槛：既要有足够的收入规模让买方愿意看，也必须真的在赚钱
    saleable = (
        (arr >= float(exitc["min_arr_for_sale"]))
        & (trailing_profit >= float(exitc["min_annual_profit_for_sale"]))
    )
    # 能否卖掉本身是概率事件：Empire Flippers 2025 年 30 万美元以下上架 288 笔、成交 129 笔
    sale_happens = saleable & (rng.random(n_runs) < float(exitc["prob_sale_if_saleable"]))
    multiple = draw_triangular(rng, exitc["profit_multiple"], n_runs)
    # Empire Flippers 明确预警小型 SaaS 估值倍数正在压缩（全平台同比 -10.1%），
    # 且把 vibe coding 降低构建门槛列为结构性原因。故倍数随持有年限逐年折减。
    holding_years = np.minimum(stop_month, months) / MONTHS_PER_YEAR
    multiple = multiple * (1.0 - float(exitc["multiple_annual_compression"])) ** holding_years
    terminal = np.where(sale_happens, trailing_profit * multiple, 0.0)

    cum_cf = np.array([net_cf[: stop_month[i], i].sum() for i in range(n_runs)])
    total_return = cum_cf + terminal

    months_active = stop_month.astype(float)
    hours_total = np.array([
        min(stop_month[i], months) * hours_per_month for i in range(n_runs)
    ])

    # ---------------- 里程碑概率
    def p_reach(level: float, by_month: int | None = None) -> float:
        window = mrr_path[:by_month] if by_month else mrr_path
        return float((window.max(axis=0) >= level).mean())

    milestones = {
        "p_mrr_1k_by_18m": p_reach(1000, 18),
        "p_mrr_1k_ever": p_reach(1000),
        "p_mrr_5k_ever": p_reach(5000),
        "p_mrr_10k_ever": p_reach(10000),
        "p_mrr_50k_ever": p_reach(50000),
        # $1M ARR = $83,333 MRR，用于与 ChartMogul 的里程碑基准对照
        "p_arr_1m_by_60m": p_reach(1_000_000 / MONTHS_PER_YEAR),
        "p_final_under_500": float((final_mrr < 500).mean()),
        "p_first_dollar": float((mrr_path.max(axis=0) > 0).mean()),
        "p_stopped_before_horizon": float((stop_month < months).mean()),
        "median_final_mrr": float(np.median(final_mrr)),
    }

    outcomes = {
        "stop_reason_shares": {
            r: float((stop_reason == r).mean())
            for r in ("reached_horizon", "abandoned", "cash_ruin", "interrupted")
        },
        "median_months_active": float(np.median(months_active)),
        "p_saleable": float(saleable.mean()),
        "p_sale": float(sale_happens.mean()),
        "p_profitable_at_stop": float((trailing_profit > 0).mean()),
        "median_trailing_profit_given_saleable_usd": (
            float(np.median(trailing_profit[saleable])) if saleable.any() else 0.0
        ),
        "median_sale_price_given_sale_usd": (
            float(np.median(terminal[sale_happens])) if sale_happens.any() else 0.0
        ),
        "mean_effective_multiple_given_sale": (
            float(multiple[sale_happens].mean()) if sale_happens.any() else 0.0
        ),
    }

    return {
        "arrays": {
            "mrr_path": mrr_path,
            "active_path": active_path,
            "final_mrr": final_mrr,
            "cum_cf": cum_cf,
            "terminal": terminal,
            "trailing_profit": trailing_profit,
            "total_return": total_return,
            "hours_total": hours_total,
            "months_active": months_active,
            "stop_reason": stop_reason,
            "peak_mrr": peak_mrr,
            "conv": conv,
            "churn": churn,
            "mkt_base": mkt_base,
            "seo_per_unit": seo_per_unit,
            "visitor_to_trial": visitor_to_trial,
            "multiple": multiple,
        },
        "milestones": milestones,
        "outcomes": outcomes,
        "fit_diagnostics": {"trial_to_paid": conv_diag, "monthly_churn": churn_diag},
        "effective_price": eff_price,
    }


def sensitivity(arrays: dict, target: np.ndarray) -> list[dict]:
    """以 Spearman 秩相关衡量各输入参数对最终结果的影响，用于龙卷风图。"""
    from scipy.stats import spearmanr

    drivers = ["conv", "churn", "mkt_base", "seo_per_unit", "visitor_to_trial", "multiple"]
    out = []
    for d in drivers:
        rho, _ = spearmanr(arrays[d], target)
        out.append({"driver": d, "spearman_rho": float(rho)})
    out.sort(key=lambda r: abs(r["spearman_rho"]), reverse=True)
    return out


def main() -> dict:
    cfg = load_yaml("assumptions.yaml")
    n_runs = int(cfg["simulation"]["runs"])
    months = int(cfg["simulation"]["months"])
    rng = np.random.default_rng(SEED)

    res = simulate(cfg, n_runs, months, rng)
    arr = res["arrays"]

    mrr_path = arr["mrr_path"]
    active_path = arr["active_path"]
    pcts = [5, 10, 25, 50, 75, 90, 95, 99]
    mrr_quantiles = {
        f"p{p}": [float(np.percentile(mrr_path[t], p)) for t in range(months)]
        for p in pcts
    }

    # 无条件分位数与「仍在运营者」的条件分位数必须并列呈现，因为二者回答不同的问题。
    #
    # 无条件分位数把已停止的路径记为 0，回答的是「一次尝试在第 t 个月的收入分布」——
    # 这是决策相关的口径，中位路径在第 10 个月左右归零正是最重要的结论。
    # 条件分位数只统计仍在运营者，回答的是「假如撑到了第 t 个月，收入大概多少」。
    # 只报后者会得到一条漂亮的上升曲线，那是幸存者偏差的教科书式演示；
    # 只报前者则看不出坚持下来的路径长什么样。故两者都报。
    survival_share = [float(active_path[t].mean()) for t in range(months)]
    mrr_median_given_active = []
    mrr_p75_given_active = []
    for t in range(months):
        live = active_path[t]
        if live.any():
            mrr_median_given_active.append(float(np.median(mrr_path[t][live])))
            mrr_p75_given_active.append(float(np.percentile(mrr_path[t][live], 75)))
        else:
            mrr_median_given_active.append(0.0)
            mrr_p75_given_active.append(0.0)

    sens = sensitivity(arr, arr["total_return"])

    # ---------------- 外部校验
    #
    # 立场：本模型不向任何目标成功率标定。此处把模型涌现的结果与外部一手基准并列，
    # 差异如实披露并解释成因，不回头调参去凑。
    # 被剔除的来源：初稿曾采用「70% 微型 SaaS 月收入低于 1,000 美元」「18% 达到
    # 1,000-5,000 美元 MRR」等广为流传的数字，交叉验证后确认其源自一家网页设计公司的
    # 程序化统计页，无方法与样本框架，且虚构引用了并不存在的 Stripe Atlas 报告。已全部剔除。
    external = cfg["external_validation"]
    m = res["milestones"]

    def build(items: list[dict]) -> list[dict]:
        rows = []
        for item in items:
            model_value = m.get(item["model_key"])
            if model_value is None:
                raise KeyError(
                    f"外部校验引用了模型未输出的指标 {item['model_key']}"
                )
            rows.append({
                "metric": item["metric"],
                "published_value": item["published_value"],
                "published_source_id": item["source_id"],
                "unit": item.get("unit", "probability"),
                "comparability": item["comparability"],
                "model_key": item["model_key"],
                "model_value": model_value,
                "model_minus_published": (
                    None if item["published_value"] is None
                    else model_value - item["published_value"]
                ),
            })
        return rows

    validation = {
        "checks": build(external["benchmarks"]),
        "value_checks": build(external["value_benchmarks"]),
        "interpretation_rules": external["interpretation_rules"],
    }

    payload = {
        "simulation": {"runs": n_runs, "months": months, "seed": SEED},
        "effective_monthly_price_usd": res["effective_price"],
        "fit_diagnostics": res["fit_diagnostics"],
        "milestones": res["milestones"],
        "outcomes": res["outcomes"],
        "mrr_quantiles_by_month": mrr_quantiles,
        "survival_by_month": {
            "share_still_active": survival_share,
            "mrr_median_given_active": mrr_median_given_active,
            "mrr_p75_given_active": mrr_p75_given_active,
            "note": (
                "无条件分位数把已停止的路径记为 0（决策口径）；条件分位数只统计仍在运营者"
                "（幸存者口径）。两者并列以免任一口径被误读为全貌。"
            ),
        },
        "final_mrr_summary": {
            f"p{p}": float(np.percentile(arr["final_mrr"], p)) for p in pcts
        },
        "total_return_summary": {
            f"p{p}": float(np.percentile(arr["total_return"], p)) for p in pcts
        },
        "trailing_profit_summary": {
            f"p{p}": float(np.percentile(arr["trailing_profit"], p)) for p in pcts
        },
        "exit_assumptions": {
            "basis": "年化净现金流（终止前 12 个月均值 × 12）× 利润倍数",
            "profit_multiple": cfg["exit"]["profit_multiple"],
            "multiple_annual_compression": cfg["exit"]["multiple_annual_compression"],
            "min_arr_for_sale": cfg["exit"]["min_arr_for_sale"],
            "min_annual_profit_for_sale": cfg["exit"]["min_annual_profit_for_sale"],
            "prob_sale_if_saleable": cfg["exit"]["prob_sale_if_saleable"],
        },
        "hours_summary": {
            "median_hours": float(np.median(arr["hours_total"])),
            "p90_hours": float(np.percentile(arr["hours_total"], 90)),
        },
        "sensitivity_spearman": sens,
        "external_validation": validation,
    }

    # 供 risk_metrics.py 使用的原始数组
    np.savez_compressed(
        _npz_path(),
        final_mrr=arr["final_mrr"],
        cum_cf=arr["cum_cf"],
        terminal=arr["terminal"],
        trailing_profit=arr["trailing_profit"],
        total_return=arr["total_return"],
        hours_total=arr["hours_total"],
        months_active=arr["months_active"],
        peak_mrr=arr["peak_mrr"],
    )
    return payload


def _npz_path():
    from common import OUTPUT_DIR
    return OUTPUT_DIR / "mc_raw.npz"


if __name__ == "__main__":
    result = main()
    path = write_json("monte_carlo", result)
    print(f"已写出 {path}")
    m = result["milestones"]
    print("\n里程碑概率：")
    print(f"  18 个月内达 $1k MRR : {m['p_mrr_1k_by_18m']:.1%}")
    print(f"  任意时点达 $1k MRR  : {m['p_mrr_1k_ever']:.1%}")
    print(f"  任意时点达 $5k MRR  : {m['p_mrr_5k_ever']:.1%}")
    print(f"  任意时点达 $10k MRR : {m['p_mrr_10k_ever']:.1%}")
    print(f"  最终 MRR < $500     : {m['p_final_under_500']:.1%}")
    print("\n终止原因分布：")
    for k, v in result["outcomes"]["stop_reason_shares"].items():
        print(f"  {k:18s} {v:.1%}")
    print("\n影响因子（Spearman）：")
    for s in result["sensitivity_spearman"]:
        print(f"  {s['driver']:20s} {s['spearman_rho']:+.3f}")

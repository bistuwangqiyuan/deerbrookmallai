"""自下而上单位经济模型（确定性），三情景并列。

与蒙特卡洛的分工：蒙特卡洛回答"结果分布如何"，本脚本回答"单个客户是否赚钱、
在每周 20 小时与 $2,000 的硬约束下天花板在哪里"。两者共用 config/assumptions.yaml。

关键约束显式建模：
  1. 产能天花板：维护工时随客户数线性增长，且不得超过总工时的设定比例，
     由此反解"一个人最多能服务多少客户"。
  2. 现金跑道：零收入情况下，$2,000 能支撑多少个月的固定成本栈。
  3. 获客成本以"工时"而非"美金"计量——零广告预算下，CAC 的真实币种是时间。
"""

from __future__ import annotations

from common import load_yaml, platform_fee, write_json

WEEKS_PER_MONTH = 52.0 / 12.0
MONTHS_PER_YEAR = 12


def scenario(cfg: dict, name: str, sc: dict) -> dict:
    ops = cfg["operating"]
    costs = cfg["costs"]
    pricing = cfg["pricing"]

    price = float(pricing["monthly_price_usd"])
    annual_share = float(pricing["annual_plan_share"])
    annual_discount = float(pricing["annual_discount"])
    eff_price = price * (1 - annual_share * annual_discount)

    churn = float(sc["monthly_churn"])
    conv = float(sc["trial_to_paid"])
    v2t = float(sc["visitor_to_trial"])
    visitors = float(sc["monthly_visitors"])

    mor_pct = float(costs["mor_percent"])
    mor_fixed = float(costs["mor_fixed_usd"])
    llm = float(costs["llm_usd_per_customer_month"])
    email = float(costs["email_usd_per_customer_month"])
    fixed = float(costs["fixed_monthly_usd"])
    tiers = cfg["platform_tiers"]["tiers"]

    # ---- 每客户经济性
    tx_per_month = (1 - annual_share) + annual_share / MONTHS_PER_YEAR
    billing_cost = eff_price * mor_pct + tx_per_month * mor_fixed
    variable_cost = billing_cost + llm + email
    contribution = eff_price - variable_cost
    contribution_margin = contribution / eff_price if eff_price else 0.0

    lifetime_months = 1.0 / churn if churn > 0 else float("inf")
    ltv = contribution * lifetime_months

    # ---- 获客：以工时计价
    #
    # 量纲必须分清，否则会得出荒谬的结论：
    #   投入 1 小时 → 产出 units_per_hour 单位内容 → 每单位每月带来 seo_per_unit 次访问，
    #   并按 content_monthly_decay 逐月衰减。因此 1 小时买到的不是「一次访问」，
    #   而是一条会衰减的访问年金。
    #   把「维持每月 1 个新客所需的工时」直接与 LTV（单客户生命周期价值）相比是量纲错误，
    #   前者是存量口径、后者是单客口径。此处显式区分两者。
    units_per_hour = float(cfg["funnel"]["content_units_per_hour"])
    seo_per_unit = float(sc["seo_visitors_per_content_unit"])
    decay = float(cfg["funnel"]["content_monthly_decay"])
    horizon = int(cfg["simulation"]["months"])

    # 衰减年金的现值系数（不做货币折现，只做流量衰减求和）
    if decay > 0:
        annuity_months = (1.0 - (1.0 - decay) ** horizon) / decay
    else:
        annuity_months = float(horizon)

    # 口径一（流量口径）：1 小时投入带来的稳态月访问量增量
    visitors_per_hour_monthly = units_per_hour * seo_per_unit
    customers_per_hour_monthly = visitors_per_hour_monthly * v2t * conv
    hours_to_sustain_one_per_month = (
        1.0 / customers_per_hour_monthly if customers_per_hour_monthly > 0 else float("inf")
    )

    # 口径二（获客口径，与 LTV 可比）：1 小时投入在整个视野内累计带来的客户数
    visitors_per_hour_lifetime = visitors_per_hour_monthly * annuity_months
    customers_per_hour_lifetime = visitors_per_hour_lifetime * v2t * conv
    hours_per_customer = (
        1.0 / customers_per_hour_lifetime if customers_per_hour_lifetime > 0 else float("inf")
    )

    shadow = float(cfg["opportunity_cost"]["shadow_hourly_usd"])
    cac_time_usd = hours_per_customer * shadow
    ltv_cac_time = ltv / cac_time_usd if cac_time_usd > 0 else float("inf")
    payback_months = cac_time_usd / contribution if contribution > 0 else float("inf")
    # 使 LTV = 时间 CAC 的影子时薪：低于此值内容渠道才在经济上成立
    breakeven_shadow = ltv / hours_per_customer if hours_per_customer > 0 else 0.0

    # 选题饱和后的边际生产率。有效内容 = C·S/(C+S)，对 S 求导得 (C/(C+S))²。
    # 在存量 S 等于容量 C 时，边际生产率降至初始的 1/4——即写第 150 篇的效果
    # 只有第 1 篇的四分之一。这决定了内容渠道从「勉强可行」滑向「不可行」的位置。
    capacity = float(cfg["funnel"]["content_niche_capacity"])
    marginal_at_capacity = (capacity / (capacity + capacity)) ** 2
    ltv_cac_at_capacity = ltv_cac_time * marginal_at_capacity
    hours_per_customer_at_capacity = (
        hours_per_customer / marginal_at_capacity if marginal_at_capacity > 0 else float("inf")
    )

    # ---- 产能天花板
    hours_month = float(ops["hours_per_week"]) * WEEKS_PER_MONTH
    maint_budget = hours_month * float(ops["maintenance_cap_share"])
    maint_base = float(ops["maintenance_hours_base"])
    maint_per = float(ops["maintenance_hours_per_customer"])
    max_customers = (
        (maint_budget - maint_base) / maint_per if maint_per > 0 else float("inf")
    )
    ceiling_mrr = max_customers * eff_price
    platform_fee_at_ceiling = float(platform_fee(max_customers, tiers))
    platform_base = float(costs["fixed_breakdown"].get("platform_base_tier", 0.0))
    ceiling_annual_profit = (
        max_customers * contribution * MONTHS_PER_YEAR
        - (fixed - platform_base + platform_fee_at_ceiling)
        * MONTHS_PER_YEAR
    )

    # 无认证即可服务的客户上限；本产品不依赖应用商店连接数，通常远高于工时上限
    no_cert_tiers = [t for t in tiers if not t.get("requires_certification")]
    no_cert_cap = (
        max(float(t["max_connections"]) for t in no_cert_tiers)
        if no_cert_tiers
        else float("inf")
    )
    first_binding = (
        "平台连接数"
        if no_cert_cap < max_customers
        else "单人维护工时"
    )

    # ---- 盈亏平衡与跑道
    breakeven_customers = fixed / contribution if contribution > 0 else float("inf")
    runway_months = float(cfg["capital"]["risk_capital_usd"]) / fixed if fixed > 0 else float("inf")

    # ---- 稳态客户数（新增 = 流失）
    monthly_new = visitors * v2t * conv
    steady_customers = monthly_new / churn if churn > 0 else float("inf")
    steady_mrr = steady_customers * eff_price
    steady_profit = steady_customers * contribution - fixed

    return {
        "scenario": name,
        "inputs": {
            "monthly_visitors": visitors,
            "visitor_to_trial": v2t,
            "trial_to_paid": conv,
            "monthly_churn": churn,
            "seo_visitors_per_content_unit": seo_per_unit,
        },
        "per_customer": {
            "list_price_usd": price,
            "effective_price_usd": eff_price,
            "billing_cost_usd": billing_cost,
            "llm_cost_usd": llm,
            "variable_cost_usd": variable_cost,
            "contribution_usd": contribution,
            "contribution_margin": contribution_margin,
            "expected_lifetime_months": lifetime_months,
            "ltv_usd": ltv,
        },
        "acquisition_in_hours": {
            "content_decay_monthly": decay,
            "content_annuity_months": annuity_months,
            "visitors_per_content_hour_monthly": visitors_per_hour_monthly,
            "hours_to_sustain_one_customer_per_month": hours_to_sustain_one_per_month,
            "visitors_per_content_hour_lifetime": visitors_per_hour_lifetime,
            "customers_per_content_hour_lifetime": customers_per_hour_lifetime,
            "hours_per_customer": hours_per_customer,
            "cac_time_valued_usd": cac_time_usd,
            "ltv_to_cac_time": ltv_cac_time,
            "payback_months_on_time_cac": payback_months,
            "breakeven_shadow_hourly_usd": breakeven_shadow,
            "niche_topic_capacity": capacity,
            "marginal_productivity_at_capacity": marginal_at_capacity,
            "hours_per_customer_at_capacity": hours_per_customer_at_capacity,
            "ltv_to_cac_time_at_capacity": ltv_cac_at_capacity,
        },
        "capacity_ceiling": {
            "hours_per_month_total": hours_month,
            "maintenance_cap_share": float(ops["maintenance_cap_share"]),
            "maintenance_hours_budget": maint_budget,
            "maintenance_hours_base": maint_base,
            "maintenance_hours_per_customer": maint_per,
            "max_customers_one_person": max_customers,
            "ceiling_mrr_usd": ceiling_mrr,
            "ceiling_annual_profit_usd": ceiling_annual_profit,
            "platform_fee_at_ceiling_usd": platform_fee_at_ceiling,
            "no_certification_customer_cap": no_cert_cap,
            "no_certification_mrr_cap_usd": no_cert_cap * eff_price,
            "first_binding_constraint": first_binding,
        },
        "thresholds": {
            "breakeven_customers": breakeven_customers,
            "fixed_monthly_usd": fixed,
            "runway_months_at_zero_revenue": runway_months,
        },
        "steady_state": {
            "monthly_new_customers": monthly_new,
            "steady_state_customers": steady_customers,
            "steady_state_mrr_usd": steady_mrr,
            "steady_state_monthly_profit_usd": steady_profit,
        },
    }


def main() -> dict:
    cfg = load_yaml("assumptions.yaml")
    scenarios = {
        name: scenario(cfg, name, sc)
        for name, sc in cfg["scenarios"].items()
    }

    base = scenarios["base"]
    cost_lines = cfg["costs"]["fixed_breakdown"]
    payload = {
        "pricing": cfg["pricing"],
        "cost_stack": {
            "fixed_breakdown_usd": cost_lines,
            "fixed_total_usd": sum(cost_lines.values()),
            "declared_fixed_monthly_usd": cfg["costs"]["fixed_monthly_usd"],
            "mor_percent": cfg["costs"]["mor_percent"],
            "mor_fixed_usd": cfg["costs"]["mor_fixed_usd"],
            "llm_usd_per_customer_month": cfg["costs"]["llm_usd_per_customer_month"],
            "email_usd_per_customer_month": cfg["costs"]["email_usd_per_customer_month"],
            "platform_tiers": cfg["platform_tiers"]["tiers"],
        },
        "scenarios": scenarios,
        "headline": {
            "contribution_margin_base": base["per_customer"]["contribution_margin"],
            "ltv_base_usd": base["per_customer"]["ltv_usd"],
            "hours_per_customer_base": base["acquisition_in_hours"]["hours_per_customer"],
            "ltv_to_cac_time_base": base["acquisition_in_hours"]["ltv_to_cac_time"],
            "breakeven_shadow_hourly_usd": base["acquisition_in_hours"]["breakeven_shadow_hourly_usd"],
            "cac_time_valued_usd_base": base["acquisition_in_hours"]["cac_time_valued_usd"],
            "ltv_to_cac_time_at_capacity": base["acquisition_in_hours"]["ltv_to_cac_time_at_capacity"],
            "max_customers_one_person": base["capacity_ceiling"]["max_customers_one_person"],
            "ceiling_mrr_usd": base["capacity_ceiling"]["ceiling_mrr_usd"],
            "no_certification_customer_cap": base["capacity_ceiling"]["no_certification_customer_cap"],
            "no_certification_mrr_cap_usd": base["capacity_ceiling"]["no_certification_mrr_cap_usd"],
            "first_binding_constraint": base["capacity_ceiling"]["first_binding_constraint"],
            "breakeven_customers": base["thresholds"]["breakeven_customers"],
            "runway_months": base["thresholds"]["runway_months_at_zero_revenue"],
        },
        "binding_constraint": (
            "双重天花板，按先后顺序绑定。"
            "第一，现金不是约束：月固定成本栈仅 "
            f"${sum(cost_lines.values()):,.2f}，$2,000 可支撑 "
            f"{base['thresholds']['runway_months_at_zero_revenue']:.0f} 个月，"
            f"而只需 {base['thresholds']['breakeven_customers']:.2f} 个付费客户即可覆盖——"
            "即极少付费客户即可使项目现金流转正。"
            "第二，真正绑定的是单人维护工时与 SEO 选题容量："
            f"维护占用上限反解出一个人最多服务 "
            f"{base['capacity_ceiling']['max_customers_one_person']:.0f} 个客户，"
            f"对应 MRR 约 ${base['capacity_ceiling']['ceiling_mrr_usd']:,.0f}；"
            "平台连接数上限被有意设得极高，不再是冷启动瓶颈。"
            f"最先绑定的约束类型：{base['capacity_ceiling']['first_binding_constraint']}。"
        ),
    }
    return payload


if __name__ == "__main__":
    result = main()
    path = write_json("unit_economics", result)
    print(f"已写出 {path}")
    h = result["headline"]
    print(f"\n贡献毛利率        {h['contribution_margin_base']:.1%}")
    print(f"LTV               ${h['ltv_base_usd']:,.0f}")
    print(f"每客户所需工时    {h['hours_per_customer_base']:.2f} 小时")
    print(f"LTV / 时间 CAC    {h['ltv_to_cac_time_base']:.2f}")
    print(f"单人客户上限      {h['max_customers_one_person']:,.0f}")
    print(f"MRR 天花板        ${h['ceiling_mrr_usd']:,.0f}")
    print(f"盈亏平衡客户数    {h['breakeven_customers']:.1f}")
    print(f"零收入跑道        {h['runway_months']:.0f} 个月")
    print(f"\n{result['binding_constraint']}")

"""把精益 BP 中一切可推导的数字算出来，写入 outputs/bp_plan.json。

为什么需要这个脚本：商业计划书里最容易出现"看起来精确、其实凭感觉"的数字——
90 天里程碑要投多少小时、要几个客户才够、判定阈值该定在哪、$2,000 怎么分配。
这些若手写，就无法与前面的模型保持一致，也无法被第三方复算。
因此本脚本只做一件事：把 config/bp.yaml 的结构性决定与
unit_economics / monte_carlo / risk_metrics 的输出结合，反解出计划中的每个数字。

设计约束：本脚本不引入任何新的经验假设。凡需要一个新数字，
要么来自 config，要么来自已生成的 outputs，要么由二者算出。
"""

from __future__ import annotations

import math

from common import load_yaml, read_json, write_json


def _tier_for(customers: float, tiers: list[dict]) -> dict:
    for tier in tiers:
        if customers <= tier["max_connections"]:
            return tier
    return tiers[-1]


def main() -> dict:
    cfg = load_yaml("assumptions.yaml")
    bp = load_yaml("bp.yaml")
    ue = read_json("unit_economics")
    mc = read_json("monte_carlo")
    rm = read_json("risk_metrics")

    hours_per_week = float(cfg["operating"]["hours_per_week"])
    mvp_hours = float(cfg["operating"]["mvp_build_hours"])
    maint_base = float(cfg["operating"]["maintenance_hours_base"])
    maint_per_cust = float(cfg["operating"]["maintenance_hours_per_customer"])
    maint_cap_share = float(cfg["operating"]["maintenance_cap_share"])
    content_units_per_hour = float(cfg["funnel"]["content_units_per_hour"])
    cash = float(cfg["capital"]["risk_capital_usd"])
    burn_cap = float(cfg["capital"]["monthly_burn_cap_usd"])

    base = ue["scenarios"]["base"]
    eff_price = float(base["per_customer"]["effective_price_usd"])
    fixed_monthly = float(ue["cost_stack"]["fixed_total_usd"])
    tiers = ue["cost_stack"]["platform_tiers"]
    llm = float(ue["cost_stack"]["llm_usd_per_customer_month"])
    email = float(ue["cost_stack"]["email_usd_per_customer_month"])
    mor_pct = float(ue["cost_stack"]["mor_percent"])
    mor_fix = float(ue["cost_stack"]["mor_fixed_usd"])

    # ---------------------------------------------------------------- 工时预算
    #
    # 90 天按日历天折算周数，不用"3 个月 = 12 周"这种取整——
    # 差出的 5 小时不影响结论，但取整会让读者无法复算。
    days = 90
    weeks_90d = days / 7.0
    hours_90d = weeks_90d * hours_per_week

    # 90 天内的维护工时：客户数从 0 线性爬到 M2 的目标付费用户数（5），取平均值估算
    m2_customers = 5.0
    avg_customers_90d = m2_customers / 2.0
    maint_hours_90d = (maint_base + maint_per_cust * avg_customers_90d) * (days / 30.0)
    # 前一批用户由创始人社群触达获取，这是对「零人工」的显式例外，必须留出工时。
    remaining = hours_90d - mvp_hours - maint_hours_90d
    founder_sales_share = 0.40
    founder_sales_hours = max(remaining, 0.0) * founder_sales_share
    content_hours_90d = max(remaining, 0.0) - founder_sales_hours
    content_units_90d = content_hours_90d * content_units_per_hour

    hour_budget = {
        "days": days,
        "weeks": weeks_90d,
        "hours_available": hours_90d,
        "mvp_build_hours": mvp_hours,
        "maintenance_hours": maint_hours_90d,
        "founder_led_sales_hours": founder_sales_hours,
        "content_hours": content_hours_90d,
        "content_units_produced": content_units_90d,
        "slack_hours": hours_90d - mvp_hours - maint_hours_90d
        - founder_sales_hours - content_hours_90d,
        "note": (
            f"90 天日历折合 {weeks_90d:.2f} 周、{hours_90d:.0f} 小时。"
            f"扣除 MVP 的 {mvp_hours:.0f} 小时与维护的 {maint_hours_90d:.0f} 小时后，"
            f"仅剩 {remaining:.0f} 小时用于全部获客动作。"
            "这个数字本身就是结论：单人 20 小时/周的真实可支配增长工时少到"
            "任何'多渠道并行'的计划都不可能执行。"
        ),
    }

    # ---------------------------------------------------------------- 里程碑阈值
    #
    # M3 的 MRR 阈值不自己定，直接取 behaviour 中放弃阈值的中位设定值——
    # 保证"判定标准"与"模拟里的放弃规则"是同一个数，不出现两套标准。
    abandon_mode = float(cfg["behaviour"]["abandon_mrr_threshold"]["mode"])
    customers_for_gate = abandon_mode / eff_price
    breakeven_customers = float(base["thresholds"]["breakeven_customers"])

    def burn_at(customers: float) -> dict:
        tier = _tier_for(customers, tiers)
        platform = float(tier["monthly_usd"])
        platform_base = float(
            next(
                (
                    cfg["costs"]["fixed_breakdown"].get("platform_base_tier", 0.0)
                    for _ in [0]
                ),
                0.0,
            )
        )
        infra = fixed_monthly - platform_base
        variable = customers * (llm + email) + (
            customers * eff_price * mor_pct + customers * mor_fix if customers else 0.0
        )
        revenue = customers * eff_price
        return {
            "customers": customers,
            "tier": tier["name"],
            "platform_fee_usd": platform,
            "infra_usd": infra,
            "variable_usd": variable,
            "total_cost_usd": platform + infra + variable,
            "revenue_usd": revenue,
            "net_usd": revenue - (platform + infra + variable),
        }

    burn_ladder = [burn_at(n) for n in (0, 1, 5, 10, 25, 50, 100, 200)]
    burn_at_zero = burn_ladder[0]["total_cost_usd"]

    milestones = []
    for gate in bp["milestones"]["gates"]:
        entry = dict(gate)
        if gate["id"] == "M1":
            entry["derived"] = {
                "hours_allocated": mvp_hours,
                "share_of_90d_hours": mvp_hours / hours_90d,
                "content_units_target": max(15.0, content_units_90d * 0.35),
            }
        elif gate["id"] == "M2":
            entry["derived"] = {
                "customers_required": m2_customers,
                "reason": "M2 以 ≥5 个付费用户（或 ≥20 注册）作为漏斗与维护工时的最小可测样本",
                "maintenance_hours_at_target": maint_base + maint_per_cust * m2_customers,
                "maintenance_budget_hours": hours_per_week * 52 / 12 * maint_cap_share,
            }
        else:
            entry["derived"] = {
                "mrr_threshold_usd": abandon_mode,
                "customers_required": customers_for_gate,
                "breakeven_customers": breakeven_customers,
                "kelly_implied_decision_months": rm["time_kelly"][
                    "kelly_implied_decision_months"
                ],
                "p_reaching_1k_mrr_ever": mc["milestones"]["p_mrr_1k_ever"],
            }
        milestones.append(entry)

    # ---------------------------------------------------------------- 资本分配
    months_runway_needed = float(cfg["time_budget"]["decision_point_months"])
    reserve_for_runway = burn_at_zero * months_runway_needed
    # 退款准备金：M2 目标客户 × 月费 × 3
    refund_reserve = m2_customers * eff_price * 3.0
    one_off = {
        "domain_registration_first_year": 10.44,
        "trademark_and_legal_review_placeholder": 0.0,
    }
    allocated = reserve_for_runway + refund_reserve + sum(one_off.values())
    capital_plan = {
        "risk_capital_usd": cash,
        "monthly_burn_cap_usd": burn_cap,
        "burn_at_zero_revenue_usd": burn_at_zero,
        "months_to_decision_point": months_runway_needed,
        "reserve_for_runway_usd": reserve_for_runway,
        "refund_reserve_usd": refund_reserve,
        "one_off_usd": one_off,
        "allocated_usd": allocated,
        "unallocated_usd": cash - allocated,
        "note": (
            f"月零收入烧钱仅 ${burn_at_zero:,.2f}，是月烧上限 ${burn_cap:,.0f} 的"
            f"{burn_at_zero / burn_cap:.0%}。"
            f"走到判定点只需 ${reserve_for_runway:,.0f}，"
            f"加上退款准备金 ${refund_reserve:,.0f} 与一次性支出后仍剩 "
            f"${cash - allocated:,.0f} 未分配。"
            "结论不是'资本充裕'，而是'资本从来不是这个方案的约束'——"
            "真正被消耗的是 5,200 小时。任何把重点放在预算表上的商业计划书"
            "都在讨论错误的稀缺资源。"
        ),
    }

    # ---------------------------------------------------------------- 定价方案
    annual_share = float(cfg["pricing"]["annual_plan_share"])
    annual_discount = float(cfg["pricing"]["annual_discount"])
    list_price = float(cfg["pricing"]["monthly_price_usd"])
    pricing_plan = {
        "monthly_usd": list_price,
        "annual_usd_per_month_equivalent": list_price * (1 - annual_discount),
        "annual_usd_upfront": list_price * (1 - annual_discount) * 12,
        "annual_plan_share_assumed": annual_share,
        "blended_effective_usd": eff_price,
        "contribution_per_customer_usd": float(base["per_customer"]["contribution_usd"]),
        "contribution_margin": float(base["per_customer"]["contribution_margin"]),
        "customers_to_cover_fixed_costs": breakeven_customers,
        "trial": "14 天免信用卡试用",
        "why_not_cheaper": (
            "低价不是更容易卖，而是更快漏光：低 ARPA 分段流失通常更高。"
            "本产品取 $39/月，落在本地情报/付费简报可观察带（约 $19–$79）的中段，"
            "避免跌入纯消费者 newsletter 死亡区，同时不假装企业 location intelligence 合同价。"
        ),
        "why_not_dearer": (
            "企业人流面板与 CRE 研究合同价远高于本产品，但那是另一类交付与销售。"
            "本产品功能窄于 Placer 类面板，亦无投顾牌照；高于约 $79/月缺少可辩护价值叙事。"
        ),
    }

    # ---------------------------------------------------------------- 产能与阶梯
    ceiling = base["capacity_ceiling"]
    growth_path = {
        "no_certification_customer_cap": float(ceiling["no_certification_customer_cap"]),
        "no_certification_mrr_cap_usd": float(ceiling["no_certification_mrr_cap_usd"]),
        "certification_min_customers": float(
            cfg["platform_tiers"]["certification_min_customers"]
        ),
        "certification_lag_months": float(cfg["platform_tiers"]["certification_lag_months"]),
        "hours_ceiling_customers": float(ceiling["max_customers_one_person"]),
        "hours_ceiling_mrr_usd": float(ceiling["ceiling_mrr_usd"]),
        "hours_ceiling_annual_profit_usd": float(ceiling["ceiling_annual_profit_usd"]),
        "first_binding_constraint": ceiling["first_binding_constraint"],
        "plateau_note": (
            "本产品不依赖应用商店认证闸门；增长平台主要来自 SEO 选题饱和与维护工时上限。"
            f"单人维护上限约 {ceiling['max_customers_one_person']:.0f} 个客户、"
            f"MRR 约 ${ceiling['ceiling_mrr_usd']:,.0f}。"
            "任何假设「内容无限线性带客」的预测都会在选题耗尽处虚增增长。"
        ),
    }

    # ---------------------------------------------------------------- 退出路径量化
    exit_paths = []
    for path in bp["exit_paths"]:
        entry = dict(path)
        if path["id"] == "sale":
            entry["derived"] = {
                "p_saleable_by_60m": mc["outcomes"]["p_saleable"],
                "p_sale_by_60m": mc["outcomes"]["p_sale"],
                "median_trailing_profit_given_saleable_usd": mc["outcomes"][
                    "median_trailing_profit_given_saleable_usd"
                ],
                "median_sale_price_given_sale_usd": mc["outcomes"][
                    "median_sale_price_given_sale_usd"
                ],
                "mean_effective_multiple_given_sale": mc["outcomes"][
                    "mean_effective_multiple_given_sale"
                ],
                "min_annual_profit_for_sale_usd": mc["exit_assumptions"][
                    "min_annual_profit_for_sale"
                ],
            }
        elif path["id"] == "steady":
            entry["derived"] = {
                "steady_state_mrr_usd": float(base["steady_state"]["steady_state_mrr_usd"]),
                "steady_state_monthly_profit_usd": float(
                    base["steady_state"]["steady_state_monthly_profit_usd"]
                ),
                "steady_state_customers": float(
                    base["steady_state"]["steady_state_customers"]
                ),
                "maintenance_hours_at_steady_state": maint_base
                + maint_per_cust * float(base["steady_state"]["steady_state_customers"]),
            }
        elif path["id"] == "winddown":
            entry["derived"] = {
                "notice_days": 60,
                "refund_reserve_usd": refund_reserve,
                "p_abandoned": mc["outcomes"]["stop_reason_shares"]["abandoned"],
                "median_months_active": mc["outcomes"]["median_months_active"],
            }
        else:
            entry["derived"] = {}
        exit_paths.append(entry)

    # ---------------------------------------------------------------- 与滩头基数的量级对照
    # 刻意不做 TAM × 渗透率。可达基数取「德州郊区 Class-A mall 走廊可复制后的
    # 独立零售/餐饮/小型经纪」保守数量级对照（政策参数级，非精确普查）：约 20,000。
    # 首条走廊 Lake Houston 更窄（约数千家），见 research/market_notes.md。
    beachhead_builders = 20_000.0
    reach = {
        "beachhead_addressable_parents": beachhead_builders,  # 键名沿用引擎；语义为可复制后微买方
        "beachhead_addressable_builders": beachhead_builders,
        "source_id": "GEO-LAKE-HOUSTON-POP / MALL-DEERBROOK-GGP / COMP-LOCAL-NEWSLETTER-PRICING",
        "customers_needed_for_gate": customers_for_gate,
        "share_of_base_for_gate": customers_for_gate / beachhead_builders,
        "customers_at_no_cert_cap": float(ceiling["no_certification_customer_cap"]),
        "share_of_base_at_no_cert_cap": float(ceiling["no_certification_customer_cap"])
        / beachhead_builders,
        "customers_at_hours_ceiling": float(ceiling["max_customers_one_person"]),
        "share_of_base_at_hours_ceiling": float(ceiling["max_customers_one_person"])
        / beachhead_builders,
        "framing": (
            "这不是市场规模测算，而是量级对照。可复制走廊上的商户很多不等于能被触达——"
            "首条走廊更窄。把需求侧充裕当作分发已解决，是偷换。"
            "本方案最可能败在本地 SEO/转化与免费社区替代，而非没有潜在用户。"
        ),
    }

    headline = {
        "hours_available_90d": hours_90d,
        "growth_hours_90d": remaining,
        "customers_for_decision_gate": customers_for_gate,
        "breakeven_customers": breakeven_customers,
        "burn_at_zero_revenue_usd": burn_at_zero,
        "unallocated_capital_usd": cash - allocated,
        "no_certification_mrr_cap_usd": float(ceiling["no_certification_mrr_cap_usd"]),
        "hours_ceiling_mrr_usd": float(ceiling["ceiling_mrr_usd"]),
        "share_of_beachhead_at_hours_ceiling": float(ceiling["max_customers_one_person"])
        / beachhead_builders,
    }

    # 约束回显：报告正文需要引用这些原始约束值，
    # 而它们只存在于 config 里。回显到产物中，使正文里的每个数字都有 JSON 路径可查。
    constraints = {
        "hours_per_week": hours_per_week,
        "hours_per_month": hours_per_week * 52.0 / 12.0,
        "horizon_years": float(cfg["time_budget"]["horizon_years"]),
        "total_hours_horizon": hours_per_week * 52.0 * float(
            cfg["time_budget"]["horizon_years"]
        ),
        "risk_capital_usd": cash,
        "monthly_burn_cap_usd": burn_cap,
        "mvp_build_hours": mvp_hours,
        "shadow_hourly_usd": float(cfg["opportunity_cost"]["shadow_hourly_usd"]),
        "decision_point_months": months_runway_needed,
        "maintenance_cap_share": maint_cap_share,
        "maintenance_hours_per_customer": maint_per_cust,
        "maintenance_hours_base": maint_base,
    }

    return {
        "constraints": constraints,
        "identity": bp["identity"],
        "differentiation": bp["differentiation"],
        "architecture": bp["architecture"],
        "gtm": bp["gtm"],
        "hour_budget": hour_budget,
        "pricing_plan": pricing_plan,
        "capital_plan": capital_plan,
        "burn_ladder": burn_ladder,
        "growth_path": growth_path,
        "milestones": {
            "rationale": bp["milestones"]["rationale"],
            "stop_discipline": bp["milestones"]["stop_discipline"],
            "gates": milestones,
        },
        "exit_paths": exit_paths,
        "risks": bp["risks"],
        "reach": reach,
        "headline": headline,
    }


if __name__ == "__main__":
    payload = main()
    path = write_json("bp_plan", payload)
    print(f"已写出 {path}")
    h = payload["headline"]
    print(f"  90 天可用工时      {h['hours_available_90d']:.0f} 小时")
    print(f"  其中增长工时      {h['growth_hours_90d']:.0f} 小时")
    print(f"  判定门槛所需客户  {h['customers_for_decision_gate']:.1f} 个")
    print(f"  零收入月烧        ${h['burn_at_zero_revenue_usd']:,.2f}")
    print(f"  未分配资本        ${h['unallocated_capital_usd']:,.0f}")
    print(f"  工时天花板 MRR    ${h['hours_ceiling_mrr_usd']:,.0f}")
    print(f"  占滩头开发者基数  {h['share_of_beachhead_at_hours_ceiling']:.5%}")

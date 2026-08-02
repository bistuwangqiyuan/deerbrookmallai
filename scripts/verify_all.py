"""独立复算与一致性校验。

本脚本刻意不 import 任何建模脚本的函数，而是用第二套独立实现（直接读
config/*.yaml 与 outputs/mc_raw.npz）重新算一遍关键指标，再与 outputs/*.json 对比。
目的是让"报告里的数字"经得起第三方检验：

  校验 1  产物完整性：所需的 JSON、图表、HTML、PDF 是否齐备且非空壳。
  校验 2  溯源一致性：各产物的基准日与随机种子必须一致，否则是拼接自不同次运行。
  校验 3  渲染回放：render_manifest.json 中每一条都按路径重新取值、重新格式化，
          并断言该字符串确实出现在 report/index.html 中。
  校验 4  未登记数字扫描：HTML 正文（剔除 SVG）中所有"显著数字"
          （带 $ / % / x 或四位以上）必须都在注册表里，否则视为手写数字。
  校验 5  逐字引用核对：verbatim_manifest.json 每条都必须与 data/sources.jsonl
          中对应字段完全一致，且确实出现在 HTML 中。
  校验 6  独立复算：原稿审计、单位经济、蒙特卡洛、风险指标、商业计划、评分。
  校验 7  跨产物口径一致：同一个量在不同产物中必须相等（如有效单价、影子时薪）。
  校验 8  证据完整性：每条证据含 URL、抓取日期、可信度；HTML 中引用的 id 均存在。
  校验 9  PDF 版面：页数、A4 尺寸、文本不越界、无空白页、图表为矢量、中文无缺字。

任何一项失败即以非零退出码结束。
"""

from __future__ import annotations

import html as _html
import json
import math
import re
import sys
from pathlib import Path

import numpy as np
import yaml

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "outputs"
REPORT_HTML = ROOT / "report" / "index.html"
WEEKS_PER_MONTH = 52.0 / 12.0

FAILURES: list[str] = []
WARNINGS: list[str] = []
PASSES: list[str] = []


def ok(msg: str) -> None:
    PASSES.append(msg)


def fail(msg: str) -> None:
    FAILURES.append(msg)


def warn(msg: str) -> None:
    WARNINGS.append(msg)


def approx(a, b, tol: float = 1e-6, rel: float = 1e-6) -> bool:
    if a is None or b is None:
        return a is b
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    if math.isinf(a) or math.isinf(b):
        return a == b
    return abs(a - b) <= max(tol, rel * max(abs(a), abs(b)))


def eq(label: str, a, b, tol: float = 1e-6, rel: float = 1e-9) -> None:
    """断言两个口径相等，不等则记为失败并打印双方数值。"""
    if not approx(a, b, tol=tol, rel=rel):
        fail(f"{label}：独立复算 {a!r}，产物 {b!r}")


def load_yaml_file(rel: str) -> dict:
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))


# ------------------------------------------------------------------ 校验 1

REQUIRED_JSON = [
    "audit_original", "scoring", "unit_economics", "monte_carlo",
    "risk_metrics", "bp_plan", "render_manifest", "verbatim_manifest",
]
REQUIRED_CHARTS = [
    "mrr_fan", "outcome_hist", "kelly_curve", "audit_kelly", "scoring",
    "robustness", "sensitivity", "stop_reasons", "unit_waterfall",
    "capacity", "validation", "shadow_sweep",
]


def check_artifacts() -> dict:
    data: dict = {}
    for name in REQUIRED_JSON:
        p = OUT / f"{name}.json"
        if not p.exists():
            fail(f"缺少产物 outputs/{name}.json")
            continue
        try:
            data[name] = json.loads(p.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            # Infinity / NaN 会让浏览器与严格解析器直接拒绝，必须当作失败
            fail(f"outputs/{name}.json 不是合法 JSON：{exc}")
    for c in REQUIRED_CHARTS:
        p = OUT / "charts" / f"{c}.svg"
        if not p.exists():
            fail(f"缺少图表 outputs/charts/{c}.svg")
        elif p.stat().st_size < 800:
            fail(f"图表 {c}.svg 体积异常（{p.stat().st_size} 字节），可能渲染失败")
    if not (OUT / "mc_raw.npz").exists():
        fail("缺少 outputs/mc_raw.npz，无法独立复算风险指标")
    if not REPORT_HTML.exists():
        fail("缺少 report/index.html")
    if not FAILURES:
        ok(f"产物完整：{len(REQUIRED_JSON)} 个 JSON、{len(REQUIRED_CHARTS)} 张图表、HTML 与原始模拟数组就绪")
    return data


# ------------------------------------------------------------------ 校验 2

def check_provenance(data: dict) -> None:
    metas = {
        name: art["_meta"]
        for name, art in data.items()
        if isinstance(art, dict) and "_meta" in art
    }
    if not metas:
        fail("产物缺少 _meta 溯源字段")
        return
    as_of = {m["as_of"] for m in metas.values()}
    seeds = {m.get("seed") for m in metas.values()}
    if len(as_of) != 1:
        fail(f"各产物基准日不一致：{sorted(as_of)}")
    if len(seeds) != 1:
        fail(f"各产物随机种子不一致：{sorted(str(s) for s in seeds)}")
    for name, m in metas.items():
        if m.get("artifact") != name:
            fail(f"产物 {name}.json 的 _meta.artifact 为 {m.get('artifact')}，名实不符")
        if not str(m.get("generated_by", "")).startswith("scripts/"):
            fail(f"产物 {name}.json 未记录生成脚本")
    if not any("基准日" in f or "种子" in f for f in FAILURES):
        ok(f"溯源一致：{len(metas)} 个产物同基准日 {as_of.pop()}、同随机种子，且各自标明生成脚本")


# ------------------------------------------------------------------ 校验 3 & 4

def _usd(x: float, d: int) -> str:
    neg = x < 0
    s = f"${abs(x):,.{d}f}"
    return f"-{s}" if neg else s


# 中文排版整理与 common.py 中的实现刻意分开写：若任何一侧被改动，回放校验会立刻发现。
_CJK_CLOSE_PUNCT = "，。、；：！？）】》」』”’…—"
_CJK_OPEN_PUNCT = "（【《「『“‘"
_CJK_ANY = re.compile("[\u3400-\u9fff，。、；：！？）】》」』”’…—（【《「『“‘]")


def _tidy(text: str) -> str:
    def repl(m: re.Match[str]) -> str:
        left = text[m.start() - 1] if m.start() > 0 else ""
        right = text[m.end()] if m.end() < len(text) else ""
        if left and left in _CJK_CLOSE_PUNCT:
            return ""
        if left and right and _CJK_ANY.match(left) and _CJK_ANY.match(right):
            return ""
        if right and right in _CJK_OPEN_PUNCT:
            return ""
        return " "

    return re.sub(r"[ \t\r\n]+", repl, text).strip()


FORMATTERS = {
    "raw": lambda x: str(x),
    "int": lambda x: f"{int(round(x)):,d}",
    "num": lambda x: f"{x:,.1f}",
    "num0": lambda x: f"{x:,.0f}",
    "num1": lambda x: f"{x:,.1f}",
    "num2": lambda x: f"{x:,.2f}",
    "usd": lambda x: _usd(x, 0),
    "usd2": lambda x: _usd(x, 2),
    "pct": lambda x: f"{x * 100:.1f}%",
    "pct0": lambda x: f"{x * 100:.0f}%",
    "pct2": lambda x: f"{x * 100:.2f}%",
    "mult": lambda x: f"{x:.2f}x",
    "mult1": lambda x: f"{x:.1f}x",
    "ratio": lambda x: f"{x:.2f} : 1",
    "esc": lambda x: _tidy(_html.escape(str(x), quote=False)),
}


def _resolve(data: dict, path: str):
    parts = path.split(".")
    node = data.get(parts[0])
    if node is None:
        raise KeyError(f"未加载产物 {parts[0]}")
    for p in parts[1:]:
        node = node[int(p)] if isinstance(node, list) else node[p]
    return node


def check_manifest_replay(data: dict) -> set[str]:
    manifest = data.get("render_manifest")
    if not manifest:
        fail("无法读取 render_manifest.json，跳过渲染回放")
        return set()
    html = REPORT_HTML.read_text(encoding="utf-8") if REPORT_HTML.exists() else ""
    rendered_set: set[str] = set()
    mismatch = 0
    missing_in_html = 0

    for e in manifest["entries"]:
        path, fmt, expected = e["path"], e["fmt"], e["rendered"]
        rendered_set.add(expected)
        try:
            raw = _resolve(data, path)
        except (KeyError, IndexError, TypeError) as exc:
            fail(f"渲染回放：路径 {path} 无法解析（{exc}）")
            mismatch += 1
            continue

        if fmt == "esc":
            recomputed = FORMATTERS["esc"](raw)
        elif isinstance(raw, bool):
            recomputed = "是" if raw else "否"
        elif raw is None:
            recomputed = "n/a"
        elif isinstance(raw, str):
            recomputed = _tidy(raw)
        elif isinstance(raw, float) and math.isinf(raw):
            recomputed = "∞"
        else:
            recomputed = FORMATTERS[fmt](raw)

        if recomputed != expected:
            fail(f"渲染回放不一致：{path} 清单为「{expected}」，独立复算为「{recomputed}」")
            mismatch += 1
        if expected not in html:
            fail(f"渲染回放：清单值「{expected}」（{path}）未出现在 HTML 中")
            missing_in_html += 1

    if mismatch == 0 and missing_in_html == 0:
        ok(f"渲染回放通过：{len(manifest['entries'])} 处数值全部可由 JSON 独立复算并在 HTML 中命中")
    return rendered_set


SIGNIFICANT = re.compile(
    r"\$-?[\d,]+(?:\.\d+)?|-?[\d,]+(?:\.\d+)?%|-?[\d,]+\.\d+x|(?<![\d.,])\d{4,}(?![\d,]*\s*(?:年|月|日))"
)

# 允许出现在正文中的非注册数字，逐类说明理由：
#   年份与法条编号——它们是标识符而非计算结果；
#   约束条件本身（$2,000 / $100 / 20h / 60 个月 / 50,000 次）——是输入而非输出，
#     且在封面与摘要中已声明来源；
#   价格档位（$0.50 等）——出自成本栈证据，随原文逐字引用出现。
WHITELIST_TOKENS = {
    "2009", "2010", "2021", "2024", "2025", "2026", "1996", "1977", "1995",
    "1679", "1692", "2003", "1988", "5000", "1000", "2011", "2023", "2000",
    "$2,000", "$100", "20", "60", "50,000", "20,000", "5,200",
    "$0.50", "$1,000", "$5,000", "$10,000", "$500",
}


def check_unregistered_numbers(rendered: set[str], data: dict) -> None:
    if not REPORT_HTML.exists():
        return
    html = REPORT_HTML.read_text(encoding="utf-8")
    body = re.sub(r"<svg.*?</svg>", " ", html, flags=re.S)      # 图表内数字来自 SVG，另行校验
    body = re.sub(r"<style.*?</style>", " ", body, flags=re.S)
    body = re.sub(r"<script.*?</script>", " ", body, flags=re.S)
    # 逐字引用的一手证据由校验 5 与 sources.jsonl 比对，不受注册表约束
    body = re.sub(r'<span class="verbatim">.*?</span>', " ", body, flags=re.S)
    body = re.sub(r"<[^>]+>", " ", body)

    unregistered = []
    for tok in SIGNIFICANT.findall(body):
        t = tok.strip()
        if t in rendered or t in WHITELIST_TOKENS:
            continue
        # 允许"以注册值为前缀/后缀"的组合写法
        if any(t in r or r in t for r in rendered):
            continue
        unregistered.append(t)

    uniq = sorted(set(unregistered))
    if uniq:
        fail(
            f"发现 {len(uniq)} 个未登记的显著数字（疑似手写）："
            + "、".join(uniq[:25])
            + ("…" if len(uniq) > 25 else "")
        )
    else:
        ok("未登记数字扫描通过：正文中不存在手写的显著数值")


# ------------------------------------------------------------------ 校验 5

def check_verbatim(data: dict, sources: dict) -> None:
    vm = data.get("verbatim_manifest")
    if not vm:
        fail("缺少 verbatim_manifest.json，无法核对逐字引用")
        return
    html = REPORT_HTML.read_text(encoding="utf-8") if REPORT_HTML.exists() else ""
    bad = 0
    for e in vm["entries"]:
        sid, field, text = e["source_id"], e["field"], e["text"]
        rec = sources.get(sid)
        if rec is None:
            fail(f"逐字引用指向不存在的证据 {sid}")
            bad += 1
            continue
        value = rec.get(field)
        if not isinstance(value, str):
            fail(f"逐字引用 {sid}.{field} 在证据库中不存在或不是字符串")
            bad += 1
            continue
        if text not in value:
            fail(f"逐字引用与证据库不一致：{sid}.{field} 报告为「{text[:40]}…」")
            bad += 1
            continue
        if _html.escape(text, quote=False) not in html:
            fail(f"逐字引用「{text[:40]}…」未出现在 HTML 中")
            bad += 1
    if bad == 0:
        ok(f"逐字引用核对通过：{len(vm['entries'])} 处引用与 sources.jsonl 完全一致")


# ------------------------------------------------------------------ 校验 6

def recompute_audit(data: dict) -> None:
    """用第二套独立实现重算原稿审计的关键结论（deerbrook mall need.txt 口径）。"""
    a = data.get("audit_original")
    if not a:
        return
    c, d = a["claimed"], a["derived"]

    # Kelly：直接用定义 f* = p - q/b
    p_mid = (c["win_rate_low"] + c["win_rate_high"]) / 2
    b = c["payoff_ratio"]
    f_indep = p_mid - (1 - p_mid) / b
    eq("原稿 Kelly", f_indep, d["kelly_at_p_mid"])
    f_low = c["win_rate_low"] - (1 - c["win_rate_low"]) / b
    f_high = c["win_rate_high"] - (1 - c["win_rate_high"]) / b
    eq("原稿 Kelly(p_low)", f_low, d["kelly_at_p_low"])
    eq("原稿 Kelly(p_high)", f_high, d["kelly_at_p_high"])
    # 本原稿胜率 9%-12%、盈亏比 6:1 → 临界约 14.29%，区间整体低于临界，Kelly 应全为负
    if not (f_low < 0 and f_high < 0):
        fail("独立复算：原稿 Kelly 应在自报胜率区间内全为负仓（低于临界胜率）")

    # 临界胜率：p 使 f*=0 -> p = 1/(1+b)
    be = 1.0 / (1.0 + b)
    eq("原稿临界胜率", be, d["kelly_breakeven_win_rate"])
    if not (c["win_rate_high"] < be):
        fail("独立复算：原稿胜率上沿应低于临界胜率，实际并非如此")

    # 由 Y1 营收与 ARPU 反解用户数，再核对获客支出
    users = c["y1_revenue_usd"] / (c["arpu_monthly_usd"] * 12)
    eq("原稿隐含用户数", users, d["y1_users_implied"])
    cac_spend = users * c["cac_usd"]
    eq("原稿隐含获客支出", cac_spend, d["y1_cac_spend_implied"])

    ann_exec = (1 + c["roi5_exec"]) ** 0.2 - 1
    eq("原稿年化（ROI5=1000%）", ann_exec, d["annualised_if_roi5_1000"])

    ev_zero = p_mid * (1 + c["roi5_exec"])
    eq("原稿 EV（ROI1000 全损）", ev_zero, d["ev_loss_zero_roi1000"])
    # 原文同时给出 0.96x 与 1.4x；全损 EV 用成功 11x 会很高，关键是自报口径互斥
    bogus = (c["exit_proceeds_usd"] * c["win_rate_high"]) / c["seed_usd"]
    eq("原稿错误现金 EV→MOIC", bogus, d["bogus_moic_from_cash_ev"])
    if abs(bogus - c["moic"]) < 1e-9:
        fail("独立复算：800k×12%/100k 不应等于自报 MOIC 1.4x")

    n_verdicts = sum(a["verdict_counts"].values())
    eq("原稿发现条数", n_verdicts, a["n_findings"])

    ok("独立复算通过：原稿审计的 Kelly、临界胜率、隐含获客、年化、EV 与发现计数均可重现")


def recompute_unit_economics(data: dict) -> None:
    ue = data.get("unit_economics")
    if not ue:
        return
    cfg = load_yaml_file("config/assumptions.yaml")
    pr, co, op = cfg["pricing"], cfg["costs"], cfg["operating"]
    base = ue["scenarios"]["base"]

    eff = pr["monthly_price_usd"] * (1 - pr["annual_plan_share"] * pr["annual_discount"])
    eq("有效单价", eff, base["per_customer"]["effective_price_usd"])

    tx = (1 - pr["annual_plan_share"]) + pr["annual_plan_share"] / 12
    billing = eff * co["mor_percent"] + tx * co["mor_fixed_usd"]
    eq("计费成本", billing, base["per_customer"]["billing_cost_usd"])
    contrib = (eff - billing - co["llm_usd_per_customer_month"]
               - co["email_usd_per_customer_month"])
    eq("贡献毛利", contrib, base["per_customer"]["contribution_usd"])

    churn = cfg["scenarios"]["base"]["monthly_churn"]
    eq("LTV", contrib / churn, base["per_customer"]["ltv_usd"])
    eq("盈亏平衡客户数", co["fixed_monthly_usd"] / contrib, base["thresholds"]["breakeven_customers"])
    eq("现金跑道月数", cfg["capital"]["risk_capital_usd"] / co["fixed_monthly_usd"],
       ue["headline"]["runway_months"])

    declared = co["fixed_monthly_usd"]
    summed = sum(co["fixed_breakdown"].values())
    eq("成本栈明细合计", summed, declared, tol=0.01)

    # 产能天花板：可用维护工时 ÷ 每客户维护工时
    hours_month = op["hours_per_week"] * WEEKS_PER_MONTH
    maint_cap = hours_month * op["maintenance_cap_share"]
    max_cust = (maint_cap - op["maintenance_hours_base"]) / op["maintenance_hours_per_customer"]
    eq("单人产能天花板", max_cust, ue["headline"]["max_customers_one_person"], tol=1e-6)
    eq("天花板 MRR", max_cust * eff, ue["headline"]["ceiling_mrr_usd"], tol=1e-6)

    # 平台连接上限：未认证档位中可用连接数的最大值
    tiers = [t for t in ue["cost_stack"]["platform_tiers"] if not t["requires_certification"]]
    cap = max(t["max_connections"] for t in tiers)
    eq("免认证连接上限", cap, ue["headline"]["no_certification_customer_cap"])
    eq("免认证 MRR 上限", cap * eff, ue["headline"]["no_certification_mrr_cap_usd"], tol=1e-6)

    # OutageOps：平台连接上限被有意抬高，首要绑定约束应为单人维护工时
    if ue["headline"]["no_certification_customer_cap"] < ue["headline"]["max_customers_one_person"]:
        fail("口径矛盾：预期工时先绑定，但连接上限反而低于工时上限")
    if ue["headline"]["first_binding_constraint"] != "单人维护工时":
        fail(
            "口径矛盾：first_binding_constraint 应为「单人维护工时」，"
            f"实为「{ue['headline']['first_binding_constraint']}」"
        )

    ok("独立复算通过：有效单价、贡献毛利、LTV、盈亏平衡点、跑道、成本栈、"
       "工时天花板与平台连接上限均可重现，且首要约束的判定自洽")

def recompute_monte_carlo(data: dict) -> None:
    mc = data.get("monte_carlo")
    npz = OUT / "mc_raw.npz"
    if not mc or not npz.exists():
        return
    cfg = load_yaml_file("config/assumptions.yaml")
    raw = np.load(npz, allow_pickle=True)
    peak, final = raw["peak_mrr"], raw["final_mrr"]
    months, hours = raw["months_active"], raw["hours_total"]
    tr, tp = raw["total_return"], raw["trailing_profit"]

    n = int(cfg["simulation"]["runs"])
    if peak.size != n:
        fail(f"模拟规模不符：声明 {n} 条路径，实际数组长度 {peak.size}")

    m = mc["milestones"]
    eq("达 $1k MRR 概率", float((peak >= 1000).mean()), m["p_mrr_1k_ever"])
    eq("达 $5k MRR 概率", float((peak >= 5000).mean()), m["p_mrr_5k_ever"])
    eq("达 $10k MRR 概率", float((peak >= 10000).mean()), m["p_mrr_10k_ever"])
    eq("最终 MRR < $500 概率", float((final < 500).mean()), m["p_final_under_500"])
    eq("最终 MRR 中位数", float(np.median(final)), m["median_final_mrr"])
    eq("停止早于期末的概率", float((months < cfg["simulation"]["months"]).mean()),
       m["p_stopped_before_horizon"])

    o = mc["outcomes"]
    eq("活跃月数中位数", float(np.median(months)), o["median_months_active"])
    eq("停止时仍在盈利的概率", float((tp > 0).mean()), o["p_profitable_at_stop"])
    share_sum = sum(o["stop_reason_shares"].values())
    eq("停止原因份额之和", share_sum, 1.0, tol=1e-9)

    eq("工时中位数", float(np.median(hours)), mc["hours_summary"]["median_hours"])
    eq("工时 P90", float(np.percentile(hours, 90)), mc["hours_summary"]["p90_hours"])

    for key, arr in (("total_return_summary", tr), ("trailing_profit_summary", tp),
                     ("final_mrr_summary", final)):
        for q, val in mc[key].items():
            p = int(q[1:])
            eq(f"{key}.{q}", float(np.percentile(arr, p)), val, rel=1e-9)

    # 工时不可能超过 5 年预算
    budget = cfg["time_budget"]["horizon_years"] * 52.0 * cfg["operating"]["hours_per_week"]
    if hours.max() > budget + 1e-6:
        fail(f"工时超出 5 年预算：最大 {hours.max():.0f} 小时 > {budget:.0f} 小时")

    # 存活曲线必须单调不增
    surv = mc["survival_by_month"]["share_still_active"]
    if any(surv[i + 1] > surv[i] + 1e-12 for i in range(len(surv) - 1)):
        fail("存活曲线出现回升，模型或统计有误")

    # 无条件分位数不得高于同月的条件分位数（已停止的路径记为 0）
    uncond = mc["mrr_quantiles_by_month"]["p50"]
    cond = mc["survival_by_month"]["mrr_median_given_active"]
    if any(u > c + 1e-6 for u, c in zip(uncond, cond)):
        fail("无条件 MRR 中位数高于条件中位数，两种口径的定义被弄反了")

    ok(f"独立复算通过：{n:,} 条路径的里程碑概率、停止原因、工时与三组分位数摘要"
       "均可由 mc_raw.npz 重现，且存活曲线与两种口径的单调关系自洽")


def recompute_risk(data: dict) -> None:
    rm = data.get("risk_metrics")
    npz = OUT / "mc_raw.npz"
    if not rm or not npz.exists():
        fail("缺少 risk_metrics.json 或 mc_raw.npz，跳过风险指标复算")
        return
    cfg = load_yaml_file("config/assumptions.yaml")
    raw = np.load(npz, allow_pickle=True)

    tr = raw["total_return"]
    hrs = raw["hours_total"]
    cash = float(cfg["capital"]["risk_capital_usd"])
    rate = float(cfg["opportunity_cost"]["shadow_hourly_usd"])
    stake = cash + hrs * rate
    pi = tr - stake
    p = rm["primary"]

    eq("胜率", float((pi > 0).mean()), p["win_rate"])
    avg_w = float(pi[pi > 0].mean()) if (pi > 0).any() else 0.0
    avg_l = float((-pi[pi <= 0]).mean()) if (pi <= 0).any() else 0.0
    eq("平均盈利", avg_w, p["avg_win_usd"])
    eq("平均亏损", avg_l, p["avg_loss_usd"])
    eq("盈亏比", avg_w / avg_l if avg_l > 0 else None, p["payoff_ratio"])

    agg = float(tr.sum() / stake.sum())
    eq("MOIC（基金口径）", agg, p["aggregate_moic"])
    eq("MOIC（比率均值）", float((tr / stake).mean()), p["mean_per_run_moic"])
    eq("风险调整年化", agg ** 0.2 - 1 if agg > 0 else -1.0,
       p["risk_adjusted_annualised_probweighted"])

    # 两种 MOIC 口径必须真的不同，否则报告中"口径差异"的论述失去依据
    if approx(p["aggregate_moic"], p["mean_per_run_moic"], rel=1e-3):
        fail("两种 MOIC 口径数值几乎相同，报告中关于口径差异的论述需重新检查")

    # 影子时薪临界值：令期望经济利润为零
    be = (float(tr.mean()) - cash) / float(hrs.mean())
    eq("盈亏平衡影子时薪", be, rm["per_hour"]["breakeven_shadow_hourly_usd"])
    eq("期望时薪与临界时薪同一口径", be, rm["per_hour"]["expected_usd_per_hour"])

    # 现金口径：把时间记为零成本
    eq("现金口径 MOIC", float(tr.sum() / (cash * tr.size)),
       rm["cash_only_basis"]["aggregate_moic_cash_basis"])

    # MOIC 分档必须穷尽
    bands = rm["moic_bands"]
    eq("MOIC 分档概率之和", sum(b["probability"] for b in bands), 1.0, tol=1e-9)
    moic = tr / stake
    for b in bands:
        lo = -np.inf if b["low"] is None else b["low"]
        hi = np.inf if b["high"] is None else b["high"]
        eq(f"MOIC 分档 {b['label']}", float(((moic >= lo) & (moic < hi)).mean()), b["probability"])

    # 事前承诺口径的 Kelly
    kc = rm["kelly_committed_stake"]["base"]
    hours_to_dp = float(cfg["time_budget"]["decision_point_months"]) * WEEKS_PER_MONTH * float(
        cfg["operating"]["hours_per_week"])
    committed = cash + hours_to_dp * rate
    eq("承诺工时", hours_to_dp, kc["hours_committed"])
    eq("承诺注额", committed, kc["committed_stake_usd"])
    r_c = (tr - committed) / committed
    eq("承诺口径胜率", float((r_c > 0).mean()), kc["win_rate"])
    eq("承诺口径期望净收益率", float(r_c.mean()), kc["expected_net_return_ratio"])

    f_star = kc["kelly_fraction"]
    if f_star > 0:
        def g(f: float) -> float:
            x = 1 + f * r_c
            return float(np.mean(np.log(x))) if np.all(x > 0) else -np.inf
        g0, gm, gp = g(f_star), g(max(f_star - 0.01, 1e-6)), g(min(f_star + 0.01, 0.999))
        if not (g0 >= gm - 1e-9 and g0 >= gp - 1e-9):
            fail(f"Kelly f* 未通过极值检验：g(f*)={g0}, g(f*−)={gm}, g(f*+)={gp}")
        eq("Kelly 增长率", g0, kc["kelly_growth_rate_log"], tol=1e-9)
        eq("Kelly 所需 bankroll", committed / f_star, kc["bankroll_required_for_kelly_usd"])

    # 时间维度的 Kelly 反解
    tk = rm["time_kelly"]
    budget = float(cfg["time_budget"]["horizon_years"]) * 52.0 * float(cfg["operating"]["hours_per_week"])
    eq("时间预算", budget, tk["total_hours_budget"])
    eq("单次尝试时间占比", hours_to_dp / budget, tk["share_of_time_budget_per_attempt"])
    hours_month = WEEKS_PER_MONTH * float(cfg["operating"]["hours_per_week"])
    if f_star > 0:
        eq("Kelly 反解判定月", f_star * budget / hours_month, tk["kelly_implied_decision_months"])
        eq("过度下注倍数", (hours_to_dp / budget) / f_star, tk["overbet_multiple"])
    k = int(np.floor(budget / hours_to_dp))
    eq("序贯尝试次数", k, tk["attempts_used"])
    eq("至少成功一次的概率", 1.0 - (1.0 - p["win_rate"]) ** k, tk["p_at_least_one_success"])

    ok("独立复算通过：胜率、盈亏比、两种 MOIC、风险调整年化、影子时薪临界值、"
       "MOIC 分档、承诺口径 Kelly 的极值性与时间 Kelly 反解均可重现")


def recompute_bp_plan(data: dict) -> None:
    bp = data.get("bp_plan")
    ue = data.get("unit_economics")
    if not bp or not ue:
        return
    cfg = load_yaml_file("config/assumptions.yaml")
    op = cfg["operating"]

    hb = bp["hour_budget"]
    weeks = hb["days"] / 7.0
    eq("90 天折合周数", weeks, hb["weeks"])
    eq("90 天可用工时", weeks * op["hours_per_week"], hb["hours_available"])
    parts = (hb["mvp_build_hours"] + hb["maintenance_hours"]
             + hb["founder_led_sales_hours"] + hb["content_hours"] + hb["slack_hours"])
    eq("90 天工时分配合计", parts, hb["hours_available"], tol=1e-6)
    eq("增长可用工时", hb["hours_available"] - hb["mvp_build_hours"] - hb["maintenance_hours"],
       bp["headline"]["growth_hours_90d"], tol=1e-6)

    cp = bp["capital_plan"]
    allocated = cp["reserve_for_runway_usd"] + cp["refund_reserve_usd"] + sum(cp["one_off_usd"].values())
    eq("资本已分配额", allocated, cp["allocated_usd"], tol=1e-6)
    eq("资本合计", cp["allocated_usd"] + cp["unallocated_usd"], cp["risk_capital_usd"], tol=1e-6)
    if cp["unallocated_usd"] < 0:
        fail("资本分配超出总风险资本")
    if cp["burn_at_zero_revenue_usd"] > cp["monthly_burn_cap_usd"]:
        fail("零收入月烧钱超过声明的月烧上限")

    eff = ue["scenarios"]["base"]["per_customer"]["effective_price_usd"]
    gp = bp["growth_path"]
    eq("免认证 MRR 上限（BP）", gp["no_certification_customer_cap"] * eff,
       gp["no_certification_mrr_cap_usd"], tol=1e-6)
    eq("工时天花板 MRR（BP）", gp["hours_ceiling_customers"] * eff,
       gp["hours_ceiling_mrr_usd"], tol=1e-6)

    rc = bp["reach"]
    eq("判定点客户数占可达基数比例", rc["customers_needed_for_gate"] / rc["beachhead_addressable_parents"],
       rc["share_of_base_for_gate"])
    eq("天花板客户数占可达基数比例", rc["customers_at_hours_ceiling"] / rc["beachhead_addressable_parents"],
       rc["share_of_base_at_hours_ceiling"])
    if rc["share_of_base_at_hours_ceiling"] > 0.01:
        fail("可达基数量级对照失真：天花板客户数竟超过基数的 1%")

    ok("独立复算通过：90 天工时预算加总闭合、资本分配不超上限、"
       "两级增长天花板与可达基数占比均可重现")


def recompute_scoring(data: dict) -> None:
    sc = data.get("scoring")
    if not sc:
        return
    cands = load_yaml_file("config/candidates.yaml")["candidates"]
    rub = load_yaml_file("config/rubric.yaml")
    weights = {c["id"]: c["weight"] for c in rub["criteria"]}
    wsum = sum(weights.values())
    eq("权重之和", wsum, rub["meta"]["weight_total"])

    by_id = {c["id"]: c for c in cands}
    for entry in sc["ranking"]:
        cand = by_id[entry["id"]]
        total = sum(weights[k] * cand["scores"][k]["score"] for k in weights) / wsum
        eq(f"候选 {entry['id']} 加权总分", total, entry["total"])

    ranked = sorted(sc["ranking"], key=lambda e: -e["total"])
    if ranked[0]["id"] != sc["winner"]["id"]:
        fail("第一名与排序结果不一致")
    if len(ranked) > 1:
        eq("第一名领先幅度", ranked[0]["total"] - ranked[1]["total"],
           sc["winner"]["margin_over_runner_up"], tol=1e-9)

    eq("候选总数", len(cands), sc["n_candidates"])
    eq("淘汰数与幸存数之和", sc["n_eliminated"] + sc["n_survivors"], sc["n_candidates"])

    # 被淘汰者必须确有闸门判定为 fail，且理由与法条依据齐备
    for e in sc["eliminated"]:
        if not e["failed_gates"]:
            fail(f"候选 {e['id']} 被列为淘汰但没有任何未通过的闸门")
        for g in e["failed_gates"]:
            if not g.get("reason"):
                fail(f"候选 {e['id']} 的闸门 {g.get('gate')} 未写明淘汰理由")

    # 稳健性：权重扰动下第一名的胜率必须落在 [0,1]，且留一法结论与之一致
    wp = sc["robustness"]["weight_perturbation"]
    if not 0.0 <= wp["winner_p_rank1"] <= 1.0:
        fail("权重扰动下的第一名概率不在 [0,1] 区间")
    if wp["winner_p_rank1"] < 1.0 and sc["robustness"]["leave_one_out_winner_stable"]:
        warn("权重扰动下第一名并非始终第一，但留一法显示稳定，两项稳健性结论需并读")

    ok(f"独立复算通过：{len(sc['ranking'])} 个候选的加权总分、领先幅度、"
       "淘汰计数与稳健性区间均可重现")


# ------------------------------------------------------------------ 校验 7

def check_cross_artifact(data: dict) -> None:
    """同一个量在不同产物中必须相等——这是拼装式报告最容易出错的地方。"""
    ue, mc, rm, bp = (data.get(k) for k in ("unit_economics", "monte_carlo", "risk_metrics", "bp_plan"))
    if not all((ue, mc, rm, bp)):
        return
    cfg = load_yaml_file("config/assumptions.yaml")
    eff = ue["scenarios"]["base"]["per_customer"]["effective_price_usd"]

    eq("有效单价（单位经济 vs 蒙特卡洛）", eff, mc["effective_monthly_price_usd"])
    eq("有效单价（单位经济 vs 商业计划）", eff, bp["pricing_plan"]["blended_effective_usd"])
    eq("影子时薪（配置 vs 风险指标）", cfg["opportunity_cost"]["shadow_hourly_usd"],
       rm["primary"]["shadow_hourly_usd"])
    eq("影子时薪（配置 vs 商业计划）", cfg["opportunity_cost"]["shadow_hourly_usd"],
       bp["constraints"]["shadow_hourly_usd"])
    eq("每周工时（配置 vs 商业计划）", cfg["operating"]["hours_per_week"],
       bp["constraints"]["hours_per_week"])
    eq("风险资本（配置 vs 商业计划）", cfg["capital"]["risk_capital_usd"],
       bp["capital_plan"]["risk_capital_usd"])
    eq("盈亏平衡客户数（单位经济 vs 商业计划）", ue["headline"]["breakeven_customers"],
       bp["headline"]["breakeven_customers"])
    eq("工时天花板 MRR（单位经济 vs 商业计划）", ue["headline"]["ceiling_mrr_usd"],
       bp["headline"]["hours_ceiling_mrr_usd"])
    eq("胜率（风险指标 vs 时间 Kelly）", rm["primary"]["win_rate"],
       rm["time_kelly"]["p_success_single_attempt"])
    eq("Kelly f*（承诺口径 vs 摘要）", rm["kelly_committed_stake"]["base"]["kelly_fraction"],
       rm["headline"]["kelly_fraction"])

    # 蒙特卡洛的模拟规模必须与配置一致
    eq("模拟路径数", cfg["simulation"]["runs"], mc["simulation"]["runs"])
    eq("模拟月数", cfg["simulation"]["months"], mc["simulation"]["months"])

    ok("跨产物口径一致：有效单价、影子时薪、工时与资本约束、天花板与 Kelly 在各产物间完全对齐")


# ------------------------------------------------------------------ 校验 8

# 可信度写法为"等级 + 理由"（如「A 一手立法原文」、「C+ 单篇博文、方法未公开」），
# 等级取 A-F 并允许 +/-。这里只校验等级部分合规，理由部分不作机械约束。
CREDIBILITY_GRADE = re.compile(r"^[A-F][+-]?(\s|$)")


def load_sources() -> dict:
    src_path = ROOT / "data" / "sources.jsonl"
    if not src_path.exists():
        fail("缺少 data/sources.jsonl")
        return {}
    sources: dict = {}
    for i, line in enumerate(src_path.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError as exc:
            fail(f"sources.jsonl 第 {i} 行不是合法 JSON：{exc}")
            continue
        sources[rec.get("id", f"第{i}行")] = rec
    return sources


def check_evidence(sources: dict) -> None:
    n_bad = 0
    for sid, rec in sources.items():
        for field in ("id", "claim", "url", "retrieved", "credibility"):
            if not rec.get(field):
                fail(f"证据 {sid} 缺少必填字段 {field}")
                n_bad += 1
        url = str(rec.get("url", ""))
        if url and not url.startswith(("http://", "https://")):
            fail(f"证据 {sid} 的 url 不是可访问链接：{url}")
            n_bad += 1
        if rec.get("retrieved") and not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(rec["retrieved"])):
            fail(f"证据 {sid} 的抓取日期格式不合规：{rec['retrieved']}")
            n_bad += 1
        cred = str(rec.get("credibility", ""))
        if cred and not CREDIBILITY_GRADE.match(cred):
            fail(f"证据 {sid} 的可信度未以 A-F 等级开头：{cred}")
            n_bad += 1

    cand_path = ROOT / "config" / "candidates.yaml"
    if cand_path.exists():
        cands = yaml.safe_load(cand_path.read_text(encoding="utf-8"))["candidates"]
        dangling = []
        for c in cands:
            for s in c.get("scores", {}).values():
                for eid in s.get("evidence", []) or []:
                    if eid not in sources:
                        dangling.append(f"{c['id']} -> {eid}")
            for gname, g in c.get("gates", {}).items():
                for eid in g.get("evidence", []) or []:
                    if eid not in sources:
                        dangling.append(f"{c['id']}.{gname} -> {eid}")
        if dangling:
            fail("候选池引用了不存在的证据 id：" + "；".join(dangling[:10]))
            n_bad += len(dangling)

    # HTML 中以 <code>ID</code> 形式出现的证据引注必须都能在证据库中找到
    if REPORT_HTML.exists():
        html = REPORT_HTML.read_text(encoding="utf-8")
        cited = set(re.findall(r"<code>([A-Z][A-Z0-9]+(?:-[A-Z0-9]+)+)</code>", html))
        missing = sorted(c for c in cited if c not in sources)
        if missing:
            fail(f"报告引注了不存在的证据 id：{'、'.join(missing[:10])}")
            n_bad += len(missing)
        elif cited:
            ok(f"引注核对通过：报告中出现的 {len(cited)} 个证据 id 全部存在于证据库")

    if n_bad == 0:
        ok(f"证据完整性通过：{len(sources)} 条证据均含出处链接、抓取日期与可信度分级")


# ------------------------------------------------------------------ 校验 9

def check_pdf() -> None:
    pdfs = list((ROOT / "report").glob("*.pdf"))
    if not pdfs:
        warn("未找到 PDF，若尚未执行导出步骤属正常")
        return
    pdf = max(pdfs, key=lambda p: p.stat().st_mtime)
    size_kb = pdf.stat().st_size / 1024
    blob = pdf.read_bytes()
    pages = blob.count(b"/Type /Page") - blob.count(b"/Type /Pages")
    if pages <= 0:
        pages = blob.count(b"/Type/Page") - blob.count(b"/Type/Pages")
    if size_kb < 50:
        fail(f"PDF 体积异常偏小（{size_kb:.0f} KB），可能渲染不完整")
    if pages < 8:
        fail(f"PDF 仅 {pages} 页，内容显然不完整")

    try:
        import fitz
    except ImportError:
        warn("未安装 PyMuPDF，跳过 PDF 版面检查（页数与体积检查已完成）")
        ok(f"PDF 校验通过：{pdf.name}，{pages} 页，{size_kb:.0f} KB")
        return

    doc = fitz.open(pdf)
    margin_r, margin_b = 17 * 2.8346, 16 * 2.8346
    tol = 6.0
    overflow = blank = 0
    for page in doc:
        if abs(page.rect.width - 595.276) > 2 or abs(page.rect.height - 841.89) > 2:
            fail(f"PDF 第 {page.number + 1} 页不是 A4 尺寸")
        text = page.get_text("text").strip()
        if len(text) < 40 and len(page.get_drawings()) < 8:
            blank += 1
        for block in page.get_text("blocks"):
            x1, y1 = block[2], block[3]
            if not str(block[4]).strip():
                continue
            if x1 > page.rect.width - margin_r + tol or y1 > page.rect.height - margin_b + tol:
                overflow += 1
    full = "\n".join(pg.get_text("text") for pg in doc)
    n_cjk = len(re.findall(r"[\u4e00-\u9fff]", full))
    n_images = sum(len(pg.get_images(full=True)) for pg in doc)

    if overflow:
        fail(f"PDF 有 {overflow} 处文本越出可打印区域")
    if blank:
        fail(f"PDF 有 {blank} 页近乎空白，分页规则需调整")
    if n_cjk < 5000:
        fail(f"PDF 仅抽取到 {n_cjk} 个中文字符，疑似字体缺失")
    if "\ufffd" in full:
        fail("PDF 文本中出现替换符，存在缺字")
    if n_images:
        fail(f"PDF 含 {n_images} 个位图对象，图表应为矢量")
    if not any("PDF" in f for f in FAILURES):
        ok(f"PDF 校验通过：{pdf.name}，{pages} 页 A4、{size_kb:.0f} KB、"
           f"{n_cjk:,} 个中文字符可抽取、全矢量图表、无越界与空白页")


# ------------------------------------------------------------------ 主流程

def main() -> int:
    data = check_artifacts()
    check_provenance(data)
    sources = load_sources()
    rendered = check_manifest_replay(data)
    check_unregistered_numbers(rendered, data)
    check_verbatim(data, sources)
    recompute_audit(data)
    recompute_unit_economics(data)
    recompute_monte_carlo(data)
    recompute_risk(data)
    recompute_bp_plan(data)
    recompute_scoring(data)
    check_cross_artifact(data)
    check_evidence(sources)
    check_pdf()

    print("=" * 78)
    print("独立复算与一致性校验")
    print("=" * 78)
    for p in PASSES:
        print(f"  [通过] {p}")
    for w in WARNINGS:
        print(f"  [提示] {w}")
    for f in FAILURES:
        print(f"  [失败] {f}")
    print("-" * 78)
    if FAILURES:
        print(f"结论：{len(FAILURES)} 项校验失败，报告尚不可对外发布。")
        return 1
    print(f"结论：全部 {len(PASSES)} 项校验通过"
          + (f"，{len(WARNINGS)} 项提示。" if WARNINGS else "。"))
    return 0


if __name__ == "__main__":
    sys.exit(main())

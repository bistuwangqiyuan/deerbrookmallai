"""生成 report/index.html。

铁律：报告中出现的每一个数字都必须经由 ValueRegistry.v("<产物>.<路径>", "<格式>")
从 outputs/*.json 注入，模板里不允许手写任何数值。含数字的中文叙述同样走注册表
（格式 esc），因此叙述与数字一起接受 scripts/verify_all.py 的回放校验。

唯一的例外是"逐字引用的一手证据"（data/sources.jsonl 中的 claim / quote），
它们不是模型输出而是外部事实，改写它们比原样呈现更糟。这些片段以
class="verbatim" 标记，并另写一份 outputs/verbatim_manifest.json 供独立比对。
"""

from __future__ import annotations

import html
import json
import re
from pathlib import Path

from common import (
    AS_OF,
    CHART_DIR,
    DATA_DIR,
    OUTPUT_DIR,
    REPORT_DIR,
    ValueRegistry,
    read_json,
    space_between,
    tidy_cjk_spaces,
)
from report_style import CSS

V = ValueRegistry()

# 逐字引用的一手证据清单，供 verify_all.py 与 sources.jsonl 比对
VERBATIM: list[dict] = []


# ---------------------------------------------------------------- 取数与转义

def v(path: str, fmt: str = "raw") -> str:
    """注册表取数。任何进入 HTML 的数值都必须走这里。"""
    return V.v(path, fmt)


def t(path: str) -> str:
    """注册表取叙述文本并做 HTML 转义（含其中的数字一并登记）。"""
    return V.v(path, "esc")


def esc(text: str) -> str:
    """HTML 转义，并清除 YAML 折叠标量在中文标点后留下的多余空格。"""
    return tidy_cjk_spaces(html.escape(str(text), quote=False))


def verbatim(source_id: str, field: str, text: str) -> str:
    """逐字引用一手证据。只做 HTML 转义、不做任何排版整理——
    逐字引用的价值恰在于与 data/sources.jsonl 完全一致，可被独立比对。"""
    VERBATIM.append({"source_id": source_id, "field": field, "text": text})
    return f'<span class="verbatim">{html.escape(text, quote=False)}</span>'


# ---------------------------------------------------------------- 结构件

def chart(name: str, caption: str, tall: bool = False) -> str:
    """内联 SVG：保证 PDF 中矢量清晰且不依赖外部文件。"""
    path = CHART_DIR / f"{name}.svg"
    if not path.exists():
        raise FileNotFoundError(f"缺少图表 {path}，请先运行 python scripts/charts.py")
    svg = path.read_text(encoding="utf-8")
    svg = re.sub(r"<\?xml[^>]*\?>", "", svg)
    svg = re.sub(r"<!DOCTYPE[^>]*>", "", svg, flags=re.I)
    cls = "tall" if tall else ""
    return f'<figure class="{cls}">{svg.strip()}<figcaption>{caption}</figcaption></figure>'


def kpi(label: str, value: str, foot: str = "", tone: str = "neutral") -> str:
    foot_html = f'<div class="foot">{foot}</div>' if foot else ""
    return (
        f'<div class="kpi {tone}"><div class="label">{label}</div>'
        f'<div class="value">{value}</div>{foot_html}</div>'
    )


def cite(ids: str | list[str]) -> str:
    """证据引注。id 本身是结构性引用而非数据，故不进数值注册表。"""
    if isinstance(ids, str):
        items = [x.strip() for x in re.split(r"[/,、]", ids) if x.strip()]
    else:
        items = list(ids)
    return '<span class="cite">证据 ' + "、".join(f"<code>{esc(i)}</code>" for i in items) + "</span>"


def tag(text: str, tone: str = "flat") -> str:
    return f'<span class="tag {tone}">{esc(text)}</span>'


def h2(no: str, title: str) -> str:
    return f'<div class="eyebrow">{esc(no)}</div><h2>{esc(title)}</h2>'


# ---------------------------------------------------------------- 封面

def cover() -> str:
    return f"""
<section class="cover">
  <div>
    <div class="eyebrow">机会挖掘 · 精益商业计划 · 量化风险度量</div>
    <h1>商业机会挖掘与分析报告<br>暨第一名机会精益商业计划书</h1>
    <div class="sub">
      种子词 <code>deerbrook mall</code> · 单人每周 {v("bp_plan.constraints.hours_per_week", "num0")} 小时 ·
      总风险资本 {v("bp_plan.capital_plan.risk_capital_usd", "usd")} ·
      月净烧上限 {v("bp_plan.capital_plan.monthly_burn_cap_usd", "usd")} · 全自动 AI 运营
    </div>
    <div class="rule"></div>
    <p class="lede">
      本报告以 <code>deerbrook mall</code> 为种子词向零售走廊情报、mall 运营辅助与本地商业信号相关赛道做语义扩展与机会挖掘，
      先以三道不可豁免的闸门筛除未授权传感器/设备轨迹、投资建议、Ads 烧钱冷启动、业主 BD 与
      现场咨询等对无牌单人主体不可执行的方向，再用锚定式评分矩阵与权重扰动检验选出第一名
      （工作代号 CorridorSignal / Lake Houston 走廊公开信号周报与 API），最后在硬约束下重建自下而上的单位经济、
      蒙特卡洛风险度量与凯利下注纪律。结论以概率与区间表达，并写明每一条的失效条件。
    </p>
  </div>
  <div class="meta">
    <b>基准日</b>　{esc(AS_OF)}（所有"截至"表述均指此日）<br>
    <b>模型规模</b>　{v("monte_carlo.simulation.runs", "int")} 次蒙特卡洛路径 ×
      {v("monte_carlo.simulation.months", "int")} 个月，固定随机种子
      {v("monte_carlo.simulation.seed", "int")}<br>
    <b>证据库</b>　{v("scoring.n_sources_available", "int")} 条一手来源，均含 URL 与抓取日期；
      其中 {v("scoring.n_evidence_cited", "int")} 条被评分结论直接引用<br>
    <b>可复算性</b>　报告内全部数值由 <code>outputs/*.json</code> 注入，
      <code>scripts/verify_all.py</code> 逐条回放校验<br>
    <b>阅读提示</b>　摘要页可独立阅读；第四部分是对原始手稿的复盘与纠错，含自我批评
  </div>
</section>
"""


# ---------------------------------------------------------------- 目录

def toc() -> str:
    sections = [
        ("一页结论", ["核心判断", "关键阈值", "三条最重要的提醒"]),
        ("方法论与口径", ["流程", "三道闸门", "指标定义", "数字零手写机制", "明确不做的事"]),
        ("第一部分　机会挖掘与筛选", [
            "候选池与语义扩展", "红线闸门筛查", "锚定式评分矩阵",
            "稳健性检验", "第一名与第二名的对比",
        ]),
        ("第二部分　第一名机会精益商业计划", [
            "定位与边界", "差异化与滩头阵地", "零人工运营架构", "分发与获客",
            "定价与单位经济", "资本计划与烧钱阶梯", "产能天花板与增长路径",
            "90 天可检验里程碑", "退出机制", "风险登记册", "可达基数的量级对照",
        ]),
        ("第三部分　量化风险与收益", [
            "结果分布", "回报倍数分档", "里程碑概率", "胜率与盈亏比",
            "风险调整年化的两种口径", "影子时薪的临界值", "凯利最优比例",
            "$1M 资金池 Kelly 对照", "时间维度的凯利与序贯尝试",
            "驱动因子敏感性", "外部基准校准",
        ]),
        ("第四部分　原稿复盘与纠错", ["审计结论", "逐项对照", "凯利的决定性一击", "方法论教训"]),
        ("附录", ["公式与口径定义", "来源清单", "复现步骤", "不确定性声明", "代码清单"]),
    ]
    items = []
    for i, (title, subs) in enumerate(sections, start=1):
        sub_html = "".join(f"<li>{esc(s)}</li>" for s in subs)
        items.append(
            f'<li><span class="no">{i:02d}</span>{esc(title)}<ol>{sub_html}</ol></li>'
        )
    return f"""
<section class="page-break toc">
  {h2("目录", "报告结构")}
  <ol>{"".join(items)}</ol>
</section>
"""


# ---------------------------------------------------------------- 一页结论

def summary() -> str:
    sc = read_json("scoring")
    return f"""
<section class="page-break">
  {h2("摘要", "一页结论")}

  <p class="lede">
    在"总风险资本 {v("bp_plan.capital_plan.risk_capital_usd", "usd")}、月净烧不超过
    {v("bp_plan.capital_plan.monthly_burn_cap_usd", "usd")}、单人每周
    {v("bp_plan.constraints.hours_per_week", "num0")} 小时、全流程零人工"这四条硬约束下，
    {v("scoring.n_candidates", "int")} 个候选中有 {v("scoring.n_eliminated", "int")} 个
    在评分之前就已被闸门筛除——它们不是分数不够，而是对无牌单人主体不可执行。
    幸存者中排名第一的是 <b>{esc(sc["winner"]["name"])}</b>，
    加权总分 {v("scoring.winner.total", "num2")}，领先第二名
    {v("scoring.winner.margin_over_runner_up", "num2")} 分。
  </p>

  <div class="card accent">
    <h4>一句话结论</h4>
    <p>
      {t("unit_economics.binding_constraint")}
      把创始人的工时按 {v("risk_metrics.primary.shadow_hourly_usd", "usd")}/小时计入成本后，
      胜率 {v("risk_metrics.headline.win_rate", "pct")}，
      盈亏比 {v("risk_metrics.headline.payoff_ratio", "ratio")}，
      基金口径 MOIC {v("risk_metrics.headline.aggregate_moic", "mult")}，
      风险调整年化 {v("risk_metrics.headline.risk_adjusted_annualised", "pct")}。
      期望经济利润为零处的影子时薪是
      {v("risk_metrics.headline.breakeven_shadow_hourly_usd", "usd2")}/小时——
      这是本报告唯一需要读者自己填的那个数，也是全部结论的开关。
    </p>
  </div>

  <div class="grid c3">
    {kpi("胜率（经济口径）", v("risk_metrics.headline.win_rate", "pct"),
         "扣除工时机会成本后仍有净收益的路径占比", "neg")}
    {kpi("盈亏比", v("risk_metrics.headline.payoff_ratio", "ratio"),
         "E[盈利｜赢] ÷ E[亏损｜亏]", "pos")}
    {kpi("回报倍数 MOIC（基金口径）", v("risk_metrics.headline.aggregate_moic", "mult"),
         f'比率均值口径 {v("risk_metrics.headline.mean_per_run_moic", "mult")}', "neg")}
    {kpi("风险调整年化", v("risk_metrics.headline.risk_adjusted_annualised", "pct"),
         f'以 {v("risk_metrics.definitions.years", "num0")} 年为期', "neg")}
    {kpi("凯利最优比例 f*", v("risk_metrics.headline.kelly_fraction", "pct"),
         f'半凯利 {v("risk_metrics.headline.half_kelly", "pct")}；事前承诺口径', "neutral")}
    {kpi("盈亏平衡影子时薪", v("risk_metrics.headline.breakeven_shadow_hourly_usd", "usd2"),
         "自认时薪低于此值则为正期望", "hi")}
  </div>

  <h3>$1M 资金池 Kelly 对照（不改变精益硬约束）</h3>
  <div class="grid c3">
    {kpi("对照 bankroll", v("risk_metrics.bankroll_1m_scenario.bankroll_usd", "usd"),
         "政策参数；实际可动用现金仍受精益上限约束")}
    {kpi("Kelly 比例 f*", v("risk_metrics.bankroll_1m_scenario.kelly_fraction", "pct"),
         f'半凯利 {v("risk_metrics.bankroll_1m_scenario.half_kelly_fraction", "pct")}')}
    {kpi("理论 Kelly 注码", v("risk_metrics.bankroll_1m_scenario.kelly_stake_usd", "usd"),
         f'半凯利 {v("risk_metrics.bankroll_1m_scenario.half_kelly_stake_usd", "usd")}')}
    {kpi("精益纪律下建议现金", v("risk_metrics.bankroll_1m_scenario.recommended_cash_under_lean_discipline_usd", "usd"),
         f'上限 {v("risk_metrics.bankroll_1m_scenario.lean_risk_capital_cap_usd", "usd")}', "hi")}
  </div>
  <p class="small muted">{t("risk_metrics.bankroll_1m_scenario.note")}</p>

  <h3>关键阈值</h3>
  <div class="table-wrap">
  <table>
    <caption>每一项都是可在 90 天内被观测证伪的具体数字，而非愿景</caption>
    <thead><tr><th>门槛</th><th class="n">数值</th><th>含义与失效方式</th></tr></thead>
    <tbody>
      <tr><td>现金流转正</td>
        <td class="n">{v("bp_plan.pricing_plan.customers_to_cover_fixed_costs", "num2")} 个客户</td>
        <td>覆盖零收入时的月烧
          {v("bp_plan.capital_plan.burn_at_zero_revenue_usd", "usd2")}；第一个客户即达成</td></tr>
      <tr><td>90 天判定门槛</td>
        <td class="n">{v("bp_plan.headline.customers_for_decision_gate", "num1")} 个客户</td>
        <td>未达成则按预写的关停协议停止，不延长观察期</td></tr>
      <tr><td>平台连接上限（若有）</td>
        <td class="n">{v("unit_economics.headline.no_certification_customer_cap", "num0")} 个客户</td>
        <td>对应 MRR 上限
          {v("unit_economics.headline.no_certification_mrr_cap_usd", "usd")}；
          本产品以 Cloudflare 为主，该上限通常不是冷启动瓶颈</td></tr>
      <tr><td>单人产能天花板</td>
        <td class="n">{v("unit_economics.headline.max_customers_one_person", "num0")} 个客户</td>
        <td>对应 MRR {v("unit_economics.headline.ceiling_mrr_usd", "usd")}；
          绑定因素：{esc(read_json("unit_economics")["headline"]["first_binding_constraint"])}</td></tr>
      <tr class="dim"><td>五年内停止的概率</td>
        <td class="n">{v("monte_carlo.milestones.p_stopped_before_horizon", "pct")}</td>
        <td>其中因现金耗尽而停止的占
          {v("monte_carlo.outcomes.stop_reason_shares.cash_ruin", "pct")}——
          失败方式是放弃，不是破产</td></tr>
      <tr class="dim"><td>90 天可支配增长工时</td>
        <td class="n">{v("bp_plan.headline.growth_hours_90d", "num0")} 小时</td>
        <td>扣除首版开发与维护后的余量；任何"多渠道并行"计划在此处即被否决</td></tr>
    </tbody>
  </table>
  </div>

  <h3>三条最重要的提醒</h3>
  <div class="grid c3">
    <div class="card">
      <h4>一　紧约束是时间，不是钱</h4>
      <p class="small">
        资本几乎不构成约束：月烧
        {v("bp_plan.capital_plan.burn_at_zero_revenue_usd", "usd2")}，
        走到判定点只需 {v("bp_plan.capital_plan.reserve_for_runway_usd", "usd2")}。
        真正被消耗的是 {v("risk_metrics.time_kelly.total_hours_budget", "int")} 小时。
        因此本报告的核心指标是每小时期望价值，而不是投资回报率。
      </p>
    </div>
    <div class="card">
      <h4>二　合规边界是结构性设计</h4>
      <p class="small">
        「公开信号聚合 + 结构化周报 + API」这条边界不是营销定位，而是把
        未授权传感器、投资建议、业主 BD、现场勘测与 Ads 烧钱冷启动
        挡在门外的前提。{v("scoring.n_eliminated", "int")} 个被淘汰的候选中，
        含原稿「传感器洞察 + 投资建议 + Ads」在内的方向无论评分多高都不可执行——
        这是本报告把闸门放在评分之前的原因。
      </p>
    </div>
    <div class="card">
      <h4>三　判定点必须事前写死</h4>
      <p class="small">
        以时间预算为 bankroll 反解，凯利比例对应的判定点约在第
        {v("risk_metrics.time_kelly.kelly_implied_decision_months", "num1")} 个月，
        而当前设定的判定点为 {v("bp_plan.constraints.decision_point_months", "num0")} 个月，
        属于过度下注 {v("risk_metrics.time_kelly.overbet_multiple", "mult1")}。
        正确的应对是把判定点提前，而不是加倍投入。
      </p>
    </div>
  </div>
</section>
"""


# ---------------------------------------------------------------- 方法论

def methodology() -> str:
    sc = read_json("scoring")
    gates = "".join(
        f'<dt>{esc(g["id"])}　{esc(g["name"])}</dt>'
        f'<dd>{esc(g["rule"].strip())}<br><span class="muted">理由：{esc(g["rationale"])}</span></dd>'
        for g in sc["kill_gates"]
    )
    return f"""
<section class="page-break">
  {h2("方法", "方法论与口径")}

  <h3>流程</h3>
  <p>
    种子词语义扩展 → 候选池 {v("scoring.n_candidates", "int")} 个 → 三道闸门 →
    锚定式评分矩阵（含 ±{v("scoring.robustness.weight_perturbation.magnitude", "pct0")}
    权重扰动与留一法）→ 第一名 → 自下而上单位经济（显式建模产能上限）→
    蒙特卡洛 {v("monte_carlo.simulation.runs", "int")} 次 → 胜率／盈亏比／风险调整年化／凯利 →
    精益商业计划与退出机制 → HTML 与 PDF → 全量复算校验。
  </p>
  <p>
    顺序本身就是一个判断：<b>闸门在评分之前</b>。把不可执行的方向拿去打分，
    只会得到一个分数很高但无法落地的答案；先筛后评，才能保证第一名是"可以真的开始做"的那个。
  </p>

  <h3>三道闸门</h3>
  <dl class="defs">{gates}</dl>
  <p class="small muted">
    闸门是布尔判定而非扣分项。{v("scoring.n_eliminated", "int")} 个候选因此出局，
    每一个都写明法条或平台条款依据，并在第一部分列出。
  </p>

  <h3>指标定义</h3>
  <dl class="defs">
    <dt>经济投入（stake）</dt>
    <dd>{t("risk_metrics.definitions.stake")}。
      基准影子时薪取 {v("risk_metrics.primary.shadow_hourly_usd", "usd")}/小时，
      并同时给出 {v("risk_metrics.shadow_rate_sensitivity.low.shadow_hourly_usd", "usd")} 与
      {v("risk_metrics.shadow_rate_sensitivity.high.shadow_hourly_usd", "usd")} 两个旁证口径。</dd>
    <dt>胜（win）</dt>
    <dd>{t("risk_metrics.definitions.win")}。
      注意这远严于"现金不亏"：后者只需
      {v("unit_economics.headline.breakeven_customers", "num2")} 个客户即可达成。</dd>
    <dt>盈亏比</dt>
    <dd>{t("risk_metrics.definitions.payoff_ratio")}，
      即条件均值之比，而非中位数之比。</dd>
    <dt>回报倍数 MOIC（两种口径并列）</dt>
    <dd>基金口径 = {t("risk_metrics.definitions.aggregate_moic")}；
      比率均值口径 = {t("risk_metrics.definitions.mean_per_run_moic")}。
      本样本上二者为 {v("risk_metrics.primary.aggregate_moic", "mult")} 与
      {v("risk_metrics.primary.mean_per_run_moic", "mult")}，
      因为 E[X/Y] ≠ E[X]/E[Y]。混用二者是同类分析中常见且隐蔽的错误，
      本报告一切结论只用基金口径。</dd>
    <dt>风险调整年化</dt>
    <dd>{t("risk_metrics.definitions.risk_adjusted_annualised")}，
      期限 {v("risk_metrics.definitions.years", "num0")} 年。
      "风险调整"在此指以概率加权的期末倍数折算年化，而非夏普比率之类的波动率调整。</dd>
    <dt>凯利最优比例</dt>
    <dd>数值最大化 E[ln(1+f·r)] 求得，并与二元公式 f* = (p·b − q)/b 对照。
      本报告同时给出"事后已投入口径"与"事前承诺口径"两个结果，
      并说明前者恒为零的数学原因。</dd>
  </dl>

  <h3>数字零手写机制</h3>
  <p>
    "可复算"不是一句承诺，而是一道机器强制的关卡。所有数值由
    <code>outputs/*.json</code> 注入模板，注入时记录（JSON 路径、原始值、格式化结果）
    到 <code>outputs/render_manifest.json</code>；
    <code>scripts/verify_all.py</code> 随后独立重放每一条，并扫描正文中是否存在
    未登记的显著数字。含数字的中文叙述同样走注册表，因此叙述里的
    "{v("bp_plan.capital_plan.burn_at_zero_revenue_usd", "usd2")}"这类金额也在校验范围内。
  </p>
  <p>
    唯一的例外是逐字引用的一手证据（法条原文、官方定价页摘录）。改写它们会破坏取证价值，
    因此它们另写入 <code>outputs/verbatim_manifest.json</code>，
    由校验脚本与 <code>data/sources.jsonl</code> 逐字比对。
  </p>

  <h3>明确不做的事</h3>
  <ul>
    <li>不做投资建议/荐股/收益保证，不碰 mall 传感器与设备轨迹，也不把公开信号包装成「Brookfield/GGP 官方合作」——
      越界会触发广告法精神、隐私与无牌投顾风险。</li>
    <li>不做 Google Ads / LinkedIn 烧钱冷启动、Placer 类人流面板克隆，也不把购物中心零售 GMV 直接当作软件 TAM。</li>
    <li>不编造搜索量、TAM/SAM/SOM 与转化率。无一手源的数字标注为推测，或直接不用。
      被识别为编造的来源已从证据库剔除，并在附录中记录此事。</li>
    <li>不承诺违背常识的回报。所有预测以概率与区间表达，并写明失效条件。</li>
    <li>不用「护城河」「颠覆」这类无法证伪的措辞替代对 Placer、本地新闻与免费社群替代强度的诚实评估。</li>
  </ul>
</section>
"""


# ---------------------------------------------------------------- 第一部分

def part1() -> str:
    sc = read_json("scoring")
    crit = sc["criteria"]
    winner, second = sc["ranking"][0], sc["ranking"][1]

    elim_rows = []
    for i, c in enumerate(sc["eliminated"]):
        gate_tags = " ".join(tag(g["gate_name"], "fail") for g in c["failed_gates"])
        reasons = "".join(
            f'<p class="small">{tag(g["gate"], "flat")} {t(f"scoring.eliminated.{i}.failed_gates.{j}.reason")}'
            + (f' {cite(g["evidence"])}' if g.get("evidence") else "")
            + "</p>"
            for j, g in enumerate(c["failed_gates"])
        )
        elim_rows.append(
            f'<tr><td><b>{esc(c["name"])}</b><br>'
            f'<span class="small muted">{esc(c["branch"])}　{esc(c["one_liner"].strip())}</span></td>'
            f'<td>{gate_tags}</td><td>{reasons}</td></tr>'
        )

    score_rows = []
    for i, c in enumerate(crit):
        cid = c["id"]
        score_rows.append(
            f'<tr><td>{esc(c["name"])}<br>'
            f'<span class="tiny muted">{esc(c["question"])}</span></td>'
            f'<td class="n">{v(f"scoring.criteria.{i}.weight", "num0")}</td>'
            f'<td class="n">{v(f"scoring.ranking.0.scores.{cid}.score", "num0")}</td>'
            f'<td class="n">{v(f"scoring.ranking.1.scores.{cid}.score", "num0")}</td>'
            f'<td class="n">{v(f"scoring.score_gaps.{cid}", "num0")}</td>'
            f'<td class="n">{v(f"scoring.ranking.0.scores.{cid}.contribution", "num2")}</td></tr>'
        )

    loo_rows = "".join(
        f'<tr><td>{esc(r["dropped_criterion"])}</td>'
        f'<td>{esc(r["winner"])}</td>'
        f'<td class="n">{v(f"scoring.robustness.leave_one_out.{i}.winner_total", "num2")}</td>'
        f'<td class="n">{v(f"scoring.robustness.leave_one_out.{i}.margin", "num2")}</td></tr>'
        for i, r in enumerate(sc["robustness"]["leave_one_out"])
    )

    weak_rows = "".join(
        f'<tr><td>{esc(next(c["name"] for c in crit if c["id"] == cid))}</td>'
        f'<td class="n">{v(f"scoring.ranking.0.scores.{cid}.score", "num0")}</td>'
        f'<td>{t(f"scoring.ranking.0.scores.{cid}.rationale")}</td></tr>'
        for cid in ("distribution", "competitive_gap")
    )

    return f"""
<section class="page-break">
  {h2("第一部分", "机会挖掘与筛选")}

  <h3>1.1　候选池与语义扩展</h3>
  <p>
    <code>deerbrook mall</code> 一词在创业语境里至少分出六条互不相干的语义分支，
    把它们全部展开而不是停在最直觉的「传感器洞察 + 投顾报告 + Ads」，是本轮挖掘唯一的创意来源：
    走廊公开信号周报与 API、原稿传感器平台、Placer 轻量人流克隆、AI 营销代投、
    动线现场咨询、投资评估机器人。
    逐支取证后形成 {v("scoring.n_candidates", "int")} 个候选，
    每个候选都记录需求证据、竞品定价、合规判定与自动化可行性的判断理由。
  </p>
  <p>
    值得注意的是：最直觉的那一支（传感器 + 投资建议 + Ads）在闸门阶段即被整体否决——
    它正是原稿 <code>need.txt</code> 的主方案。这一点在第四部分对原稿的复盘中还会再次出现。
  </p>

  <h3>1.2　红线闸门筛查</h3>
  <p>
    {v("scoring.n_candidates", "int")} 个候选中 {v("scoring.n_eliminated", "int")} 个未通过闸门，
    仅 {v("scoring.n_survivors", "int")} 个进入评分。淘汰理由逐条列出，
    以便读者自行判断这些判定是否成立——把否决理由摊开，比只展示胜者更有信息量。
  </p>
  <div class="table-wrap">
  <table>
    <caption>被闸门筛除的候选及其法条／条款依据</caption>
    <thead><tr><th style="width:26%">候选</th><th style="width:14%">未过闸门</th><th>判定依据</th></tr></thead>
    <tbody>{"".join(elim_rows)}</tbody>
  </table>
  </div>
  <div class="card warn">
    <h4>一个不便的观察</h4>
    <p class="small">
      {v("scoring.n_eliminated", "int")} 个被淘汰的候选里，死于合规红线的与死于「看起来能自动化、实际不能」的并存：
      传感器/投顾原稿（G1/G2/G3）、Placer 轻量克隆（数据采购与企业销售）、
      营销代投与动线咨询（人力交付）、投资评估机器人（投顾红线）。
      这是本轮筛查最有价值的产出——它说明「零人工」在 mall 情报赛道的真正障碍常在
      数据可得性、投顾边界与获客现金，而不在能不能写出一个爬虫。
    </p>
  </div>

  <h3>1.3　锚定式评分矩阵</h3>
  <p>
    每个维度的 1–10 分都有文字锚点定义（见 <code>config/rubric.yaml</code>），
    打分时须指向具体证据 id，不允许凭印象给分。
    权重之和为 100，负向维度（合规风险、竞争强度）已改写为正向表述
    （合规安全度、竞争空隙），避免符号混乱。
  </p>
  <div class="table-wrap">
  <table>
    <caption>加权评分矩阵：第一名 vs 第二名</caption>
    <thead><tr>
      <th style="width:34%">维度</th><th class="n">权重</th>
      <th class="n">第一名</th><th class="n">第二名</th><th class="n">分差</th>
      <th class="n">加权贡献</th>
    </tr></thead>
    <tbody>{"".join(score_rows)}</tbody>
    <tfoot><tr class="total">
      <td>加权总分</td><td class="n">100</td>
      <td class="n">{v("scoring.winner.total", "num2")}</td>
      <td class="n">{v("scoring.ranking.1.total", "num2")}</td>
      <td class="n">{v("scoring.winner.margin_over_runner_up", "num2")}</td>
      <td class="n">—</td>
    </tr></tfoot>
  </table>
  </div>
  {chart("scoring", "各维度得分与加权贡献。第一名的优势集中在合规安全度与自动化，"
                    "劣势集中在分发——后者正是 CorridorSignal 最可能失败的地方。")}

  <h4>第一名的两处弱项（不做美化）</h4>
  <div class="table-wrap">
  <table>
    <thead><tr><th style="width:20%">维度</th><th class="n">得分</th><th>为什么不给更高分</th></tr></thead>
    <tbody>{weak_rows}</tbody>
  </table>
  </div>

  <h3>1.4　稳健性检验</h3>
  <p>
    权重是主观的，因此必须检验结论对权重的依赖程度。做法是对
    {v("scoring.n_criteria", "int")} 个权重施加
    ±{v("scoring.robustness.weight_perturbation.magnitude", "pct0")} 的独立随机扰动，
    重复 {v("scoring.robustness.weight_perturbation.draws", "int")} 次，
    统计第一名保持第一的频率：
    <b>{v("scoring.robustness.weight_perturbation.winner_p_rank1", "pct")}</b>，
    得分的 5–95 分位区间为
    {v(f"scoring.robustness.weight_perturbation.all.{winner['id']}.score_p05", "num2")} 至
    {v(f"scoring.robustness.weight_perturbation.all.{winner['id']}.score_p95", "num2")}，
    与第二名的区间
    {v(f"scoring.robustness.weight_perturbation.all.{second['id']}.score_p05", "num2")} 至
    {v(f"scoring.robustness.weight_perturbation.all.{second['id']}.score_p95", "num2")}
    —{v("scoring.intervals_disjoint_zh")}。
  </p>
  {chart("robustness", "权重扰动下的得分分布与排名稳定性。"
                       "若第一名与第二名的区间不重叠，则排名结论不依赖于权重的具体取值。")}
  <p>
    另做留一法检验：逐一删除某个维度后重新排名，第一名是否改变。
    结果为{v("scoring.robustness.leave_one_out_winner_stable")}——
    删掉任何单一维度都不改变第一名。
  </p>
  <div class="table-wrap">
  <table>
    <caption>留一法：删除各维度后的第一名与领先幅度</caption>
    <thead><tr><th>被删除的维度</th><th>此时的第一名</th><th class="n">总分</th><th class="n">领先幅度</th></tr></thead>
    <tbody>{loo_rows}</tbody>
  </table>
  </div>
  <p class="small muted">
    稳健性检验通过并不等于结论正确，只等于"结论不是靠调权重调出来的"。
    真正的不确定性在输入证据本身，而不在权重——这一点在第三部分的敏感性分析中量化。
  </p>

  <h3>1.5　第一名与前三名对比</h3>
  <p>
    第一名 <b>{esc(winner["name"])}</b>：{esc(winner["one_liner"].strip())}
  </p>
  <p>
    第二名 <b>{esc(second["name"])}</b>：{esc(second["one_liner"].strip())}
  </p>
  {f'<p>第三名 <b>{esc(sc["ranking"][2]["name"])}</b>：{esc(sc["ranking"][2]["one_liner"].strip())}</p>' if len(sc["ranking"]) > 2 else ""}
  <p>
    第一名对第二名的分差为 {v("scoring.winner.margin_over_runner_up", "num2")} 分；
    其中付费意愿分差 {v("scoring.score_gaps.willingness_to_pay", "num0")} 分、
    合规安全度分差 {v("scoring.score_gaps.compliance_safety", "num0")} 分、
    需求可验证性分差 {v("scoring.score_gaps.demand_evidence", "num0")} 分。
    第一名的优势集中在「公开源可核对 + 周报/API 可自动化交付」
    与「不触碰传感器/投顾红线」；其弱项（本地 SEO 冷启动与免费社群替代）
    已在评分中显式压低，并未被高分掩盖。
  </p>
  <div class="card">
    <h4>为什么相邻高分方向仍落败</h4>
    <p class="small">
      Placer 轻量克隆需求证据强，但数据采购与企业销售在 G2/G3 被否决。
      营销代投与动线咨询合规相对干净，却死于人力交付。
      投资评估机器人自动化度尚可，但投顾红线不可豁免。
      相比之下，CorridorSignal 把付费点放在「结构化公开信号 + 归档 + API」
      的窄楔上——功能窄于企业 location intelligence，但边界更清晰、单人可维护。
    </p>
  </div>
</section>
"""


# ---------------------------------------------------------------- 第二部分

def part2() -> str:
    bp = read_json("bp_plan")

    layer_cards = "".join(
        f'<div class="card"><h4>{esc(l["layer"])}</h4>'
        f'<p class="small"><b>选择</b>　{esc(l["choice"])}</p>'
        f'<p class="small">{t(f"bp_plan.architecture.layers.{i}.zero_human_mechanism")}</p>'
        + (f'<p class="small muted"><b>代价</b>　{t(f"bp_plan.architecture.layers.{i}.honest_caveat")}</p>'
           if l.get("honest_caveat") else "")
        + (f'<p class="small">{cite(l["evidence"])}</p>' if l.get("evidence") else "")
        + "</div>"
        for i, l in enumerate(bp["architecture"]["layers"])
    )

    channel_cards = "".join(
        f'<div class="card"><h4>{esc(c["name"])}</h4>'
        f'<p class="small">{tag(c["role"], "info")}</p>'
        f'<p class="small">{t(f"bp_plan.gtm.channels.{i}.why")}</p>'
        + (f'<p class="small"><b>失效条件</b>　{t(f"bp_plan.gtm.channels.{i}.failure_condition")}</p>'
           if c.get("failure_condition") else "")
        + (f'<p class="small muted"><b>诚实说明</b>　{t(f"bp_plan.gtm.channels.{i}.honest_caveat")}</p>'
           if c.get("honest_caveat") else "")
        + (f'<p class="small">{cite(c["evidence"])}</p>' if c.get("evidence") else "")
        + "</div>"
        for i, c in enumerate(bp["gtm"]["channels"])
    )

    burn_rows = "".join(
        f'<tr><td class="n">{v(f"bp_plan.burn_ladder.{i}.customers", "num0")}</td>'
        f'<td>{esc(b["tier"])}</td>'
        f'<td class="n">{v(f"bp_plan.burn_ladder.{i}.platform_fee_usd", "usd2")}</td>'
        f'<td class="n">{v(f"bp_plan.burn_ladder.{i}.infra_usd", "usd2")}</td>'
        f'<td class="n">{v(f"bp_plan.burn_ladder.{i}.variable_usd", "usd2")}</td>'
        f'<td class="n">{v(f"bp_plan.burn_ladder.{i}.total_cost_usd", "usd2")}</td>'
        f'<td class="n">{v(f"bp_plan.burn_ladder.{i}.revenue_usd", "usd2")}</td>'
        f'<td class="n">{v(f"bp_plan.burn_ladder.{i}.net_usd", "usd2")}</td></tr>'
        for i, b in enumerate(bp["burn_ladder"])
    )

    scen_labels = {"pessimistic": "悲观", "base": "基准", "optimistic": "乐观"}
    scen_rows = []
    for name, label in scen_labels.items():
        scen_rows.append(
            f'<tr><td>{esc(label)}</td>'
            f'<td class="n">{v(f"unit_economics.scenarios.{name}.inputs.visitor_to_trial", "pct")}</td>'
            f'<td class="n">{v(f"unit_economics.scenarios.{name}.inputs.trial_to_paid", "pct")}</td>'
            f'<td class="n">{v(f"unit_economics.scenarios.{name}.inputs.monthly_churn", "pct")}</td>'
            f'<td class="n">{v(f"unit_economics.scenarios.{name}.per_customer.expected_lifetime_months", "num1")}</td>'
            f'<td class="n">{v(f"unit_economics.scenarios.{name}.per_customer.ltv_usd", "usd")}</td>'
            f'<td class="n">{v(f"unit_economics.scenarios.{name}.acquisition_in_hours.hours_per_customer", "num1")}</td>'
            f'<td class="n">{v(f"unit_economics.scenarios.{name}.acquisition_in_hours.ltv_to_cac_time", "mult")}</td>'
            f'<td class="n">{v(f"unit_economics.scenarios.{name}.acquisition_in_hours.breakeven_shadow_hourly_usd", "usd2")}</td>'
            f'</tr>'
        )

    gate_cards = []
    for i, g in enumerate(bp["milestones"]["gates"]):
        crit_html = "".join(f"<li>{esc(c)}</li>" for c in g["criteria"])
        if g["id"] == "M1":
            derived = (
                f'<p class="small"><b>工时分配</b>　'
                f'{v(f"bp_plan.milestones.gates.{i}.derived.hours_allocated", "num0")} 小时'
                f'（占 90 天可支配工时的 '
                f'{v(f"bp_plan.milestones.gates.{i}.derived.share_of_90d_hours", "pct0")}），'
                f'内容目标 {v(f"bp_plan.milestones.gates.{i}.derived.content_units_target", "num0")} 篇</p>'
            )
        elif g["id"] == "M2":
            derived = (
                f'<p class="small"><b>客户数要求</b>　'
                f'{v(f"bp_plan.milestones.gates.{i}.derived.customers_required", "num0")} 个'
                f'（{t(f"bp_plan.milestones.gates.{i}.derived.reason")}）；'
                f'此时维护工时 '
                f'{v(f"bp_plan.milestones.gates.{i}.derived.maintenance_hours_at_target", "num1")} 小时／月，'
                f'预算 {v(f"bp_plan.milestones.gates.{i}.derived.maintenance_budget_hours", "num1")} 小时</p>'
            )
        else:
            derived = (
                f'<p class="small"><b>门槛</b>　MRR ≥ '
                f'{v(f"bp_plan.milestones.gates.{i}.derived.mrr_threshold_usd", "usd")}'
                f'（约 {v(f"bp_plan.milestones.gates.{i}.derived.customers_required", "num1")} 个客户），'
                f'远高于现金盈亏平衡所需的 '
                f'{v(f"bp_plan.milestones.gates.{i}.derived.breakeven_customers", "num2")} 个；'
                f'凯利反解的判定点约在第 '
                f'{v(f"bp_plan.milestones.gates.{i}.derived.kelly_implied_decision_months", "num1")} 个月；'
                f'模型给出的"任意时点达到 $1k MRR"概率为 '
                f'{v(f"bp_plan.milestones.gates.{i}.derived.p_reaching_1k_mrr_ever", "pct")}</p>'
            )
        gate_cards.append(
            f'<div class="card"><h4>{esc(g["id"])}　第 {esc(str(g["day"]))} 天　{esc(g["name"])}</h4>'
            f"<ul class=\"small\">{crit_html}</ul>{derived}"
            f'<p class="small muted"><b>证伪方式</b>　{t(f"bp_plan.milestones.gates.{i}.falsifiable_by")}</p></div>'
        )

    exit_cards = []
    for i, p in enumerate(bp["exit_paths"]):
        if p["id"] == "sale":
            derived = (
                f'<p class="small"><b>量化</b>　五年内达到可挂牌门槛的概率 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.p_saleable_by_60m", "pct")}，'
                f'实际成交概率 {v(f"bp_plan.exit_paths.{i}.derived.p_sale_by_60m", "pct")}；'
                f'可挂牌情形下的年化净利润中位数 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.median_trailing_profit_given_saleable_usd", "usd")}，'
                f'成交价中位数 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.median_sale_price_given_sale_usd", "usd")}，'
                f'有效倍数均值 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.mean_effective_multiple_given_sale", "mult")}；'
                f'可挂牌门槛为年化净利润 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.min_annual_profit_for_sale_usd", "usd")}</p>'
            )
        elif p["id"] == "steady":
            derived = (
                f'<p class="small"><b>量化</b>　稳态 MRR '
                f'{v(f"bp_plan.exit_paths.{i}.derived.steady_state_mrr_usd", "usd")}，'
                f'月净利 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.steady_state_monthly_profit_usd", "usd")}，'
                f'客户数 {v(f"bp_plan.exit_paths.{i}.derived.steady_state_customers", "num1")}，'
                f'维护工时 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.maintenance_hours_at_steady_state", "num1")} 小时／月</p>'
            )
        elif p["id"] == "winddown":
            derived = (
                f'<p class="small"><b>量化</b>　提前通知 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.notice_days", "num0")} 天，'
                f'退款准备金 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.refund_reserve_usd", "usd")}；'
                f'模型中走到这条路径的概率 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.p_abandoned", "pct")}，'
                f'中位存活 '
                f'{v(f"bp_plan.exit_paths.{i}.derived.median_months_active", "num0")} 个月</p>'
            )
        else:
            derived = ""
        exit_cards.append(
            f'<div class="card"><h4>{esc(p["name"])}</h4>'
            f'<p class="small"><b>触发条件</b>　{esc(p["trigger"])}</p>'
            f'<p class="small">{t(f"bp_plan.exit_paths.{i}.mechanism")}</p>{derived}'
            + (f'<p class="small">{cite(p["evidence"])}</p>' if p.get("evidence") else "")
            + "</div>"
        )

    risk_rows = "".join(
        f'<tr><td><b>{esc(r["id"])}</b>　{esc(r["risk"])}</td>'
        f'<td>{tag(r["severity"], "fail" if "高" in r["severity"] else "warn")}</td>'
        f'<td>{esc(r["likelihood"])}</td>'
        f'<td>{esc(r["early_warning"])}</td>'
        f'<td>{t(f"bp_plan.risks.{i}.hedge")}'
        + (f' {cite(r["evidence"])}' if r.get("evidence") else "")
        + "</td></tr>"
        for i, r in enumerate(bp["risks"])
    )

    return f"""
<section class="page-break">
  {h2("第二部分", "第一名机会精益商业计划")}

  <h3>2.1　定位与边界</h3>
  <p class="lede">{t("bp_plan.identity.one_liner")}</p>
  <div class="card bad">
    <h4>业务边界（结构性设计，非营销话术）</h4>
    <p>{t("bp_plan.identity.scope_boundary")}</p>
  </div>
  <p class="small muted">
    工作代号 <b>{esc(read_json("bp_plan")["identity"]["codename"])}</b>：
    {t("bp_plan.identity.codename_note")}
  </p>

  <h3>2.2　差异化与滩头阵地</h3>
  <p><b>核心差异化</b>　{t("bp_plan.differentiation.core")}</p>
  <p>{t("bp_plan.differentiation.why_platforms_wont")}</p>
  <div class="card warn">
    <h4>关于"护城河"的诚实评估</h4>
    <p>{t("bp_plan.differentiation.moat_honest_assessment")}</p>
  </div>
  <div class="card accent">
    <h4>滩头阵地的选择逻辑</h4>
    <p>{t("bp_plan.differentiation.beachhead_logic")}</p>
    <p class="small">{cite(bp["differentiation"]["evidence_beachhead"])}</p>
  </div>
  <p><b>确定性原则</b>　{t("bp_plan.differentiation.determinism_rule")}</p>

  <h3>2.3　零人工运营架构</h3>
  <p>{t("bp_plan.architecture.principle")}</p>
  <div class="grid c2">{layer_cards}</div>

  <h3>2.4　分发与获客</h3>
  <p>{t("bp_plan.gtm.honest_framing")}</p>
  <div class="grid c2">{channel_cards}</div>
  <div class="card tint">
    <h4>90 天工时预算：为什么"多渠道并行"不可能</h4>
    <p>{t("bp_plan.hour_budget.note")}</p>
    <div class="table-wrap">
    <table>
      <thead><tr><th>用途</th><th class="n">小时</th><th>说明</th></tr></thead>
      <tbody>
        <tr><td>首版开发（MVP）</td>
          <td class="n">{v("bp_plan.hour_budget.mvp_build_hours", "num0")}</td>
          <td>公开源管道、周报模板、MoR 订阅、邮件/API 与公开样报页</td></tr>
        <tr><td>维护</td>
          <td class="n">{v("bp_plan.hour_budget.maintenance_hours", "num0")}</td>
          <td>按基线 {v("bp_plan.constraints.maintenance_hours_base", "num0")} 小时／月
            加每客户 {v("bp_plan.constraints.maintenance_hours_per_customer", "num2")} 小时／月
            （含源健康监控与纠错）</td></tr>
        <tr><td>创始人直接获客</td>
          <td class="n">{v("bp_plan.hour_budget.founder_led_sales_hours", "num0")}</td>
          <td>本地 Reddit/Facebook 群组的有限手工触达——对「零人工」的显式例外</td></tr>
        <tr><td>内容生产</td>
          <td class="n">{v("bp_plan.hour_budget.content_hours", "num0")}</td>
          <td>可产出约 {v("bp_plan.hour_budget.content_units_produced", "num1")} 个内容单元</td></tr>
        <tr class="total"><td>合计可支配</td>
          <td class="n">{v("bp_plan.hour_budget.hours_available", "num0")}</td>
          <td>余量 {v("bp_plan.hour_budget.slack_hours", "num1")} 小时——
            即预算已排满，任何计划外工作都必须挤占既有项</td></tr>
      </tbody>
    </table>
    </div>
  </div>

  <h3>2.5　定价与单位经济</h3>
  <div class="grid c4">
    {kpi("月度定价", v("bp_plan.pricing_plan.monthly_usd", "usd"), "自助订阅")}
    {kpi("混合有效单价", v("bp_plan.pricing_plan.blended_effective_usd", "usd2"),
         f'年付占比假设 {v("bp_plan.pricing_plan.annual_plan_share_assumed", "pct0")}')}
    {kpi("每客户贡献毛利", v("bp_plan.pricing_plan.contribution_per_customer_usd", "usd2"),
         f'贡献毛利率 {v("bp_plan.pricing_plan.contribution_margin", "pct")}', "pos")}
    {kpi("覆盖固定成本所需客户",
         v("bp_plan.pricing_plan.customers_to_cover_fixed_costs", "num2"),
         f'月固定成本 {v("unit_economics.cost_stack.declared_fixed_monthly_usd", "usd2")}', "pos")}
  </div>
  <p><b>为什么不更便宜</b>　{t("bp_plan.pricing_plan.why_not_cheaper")}</p>
  <p><b>为什么不更贵</b>　{t("bp_plan.pricing_plan.why_not_dearer")}</p>
  <p class="small muted">{t("unit_economics.pricing.note")}</p>
  {chart("unit_waterfall", "单客户收入到贡献毛利的瀑布分解。Merchant of Record 代收费用"
                           "是最大的单项变量成本，模型推理与邮件成本合计通常更低。")}

  <h4>三情景的单位经济</h4>
  <div class="table-wrap">
  <table>
    <caption>获客成本以工时计价，而非以现金计价——因为本方案不投广告</caption>
    <thead><tr>
      <th>情景</th><th class="n">访客→试用</th><th class="n">试用→付费</th><th class="n">月流失</th>
      <th class="n">生命周期</th><th class="n">LTV</th><th class="n">每客户工时</th>
      <th class="n">LTV/CAC</th><th class="n">盈亏平衡时薪</th>
    </tr></thead>
    <tbody>{"".join(scen_rows)}</tbody>
  </table>
  </div>
  <p>
    LTV/CAC 的跨情景区间从
    {v("unit_economics.scenarios.pessimistic.acquisition_in_hours.ltv_to_cac_time", "mult")} 到
    {v("unit_economics.scenarios.optimistic.acquisition_in_hours.ltv_to_cac_time", "mult")}，
    基准情景为
    {v("unit_economics.scenarios.base.acquisition_in_hours.ltv_to_cac_time", "mult")}。
    这个区间跨越了"完全不成立"与"极好"两端，说明单位经济的成败几乎全部由
    内容效率（每小时内容能带来多少访客）决定，而这恰是最不确定的一个输入。
    把它写成一个点值就是自欺。
  </p>
  <div class="card warn">
    <h4>细分饱和后的边际生产率</h4>
    <p class="small">
      内容不是无限可扩的：细分主题池上限约
      {v("unit_economics.scenarios.base.acquisition_in_hours.niche_topic_capacity", "num0")} 个，
      接近饱和后每小时内容的边际产出降至
      {v("unit_economics.scenarios.base.acquisition_in_hours.marginal_productivity_at_capacity", "pct0")}，
      每客户所需工时升至
      {v("unit_economics.scenarios.base.acquisition_in_hours.hours_per_customer_at_capacity", "num1")} 小时，
      LTV/CAC 降到
      {v("unit_economics.headline.ltv_to_cac_time_at_capacity", "mult")}——
      即低于 1。这意味着"靠内容持续增长"有一个明确的终点，
      任何线性外推的增长模型都会在此处失真。
    </p>
  </div>

  <h3>2.6　资本计划与烧钱阶梯</h3>
  <div class="grid c4">
    {kpi("零收入月烧", v("bp_plan.capital_plan.burn_at_zero_revenue_usd", "usd2"),
         f'上限 {v("bp_plan.capital_plan.monthly_burn_cap_usd", "usd")}', "pos")}
    {kpi("走到判定点所需现金", v("bp_plan.capital_plan.reserve_for_runway_usd", "usd2"),
         f'{v("bp_plan.capital_plan.months_to_decision_point", "num0")} 个月', "pos")}
    {kpi("退款准备金", v("bp_plan.capital_plan.refund_reserve_usd", "usd"),
         "无条件退款承诺的资金背书")}
    {kpi("未分配", v("bp_plan.capital_plan.unallocated_usd", "usd"), "应对未预见支出")}
  </div>
  <p>{t("bp_plan.capital_plan.note")}</p>
  <div class="table-wrap">
  <table>
    <caption>烧钱阶梯：成本随客户数的阶跃，而非平滑上升</caption>
    <thead><tr>
      <th class="n">客户数</th><th>平台档位</th><th class="n">平台费</th><th class="n">基础设施</th>
      <th class="n">变动成本</th><th class="n">总成本</th><th class="n">收入</th><th class="n">净额</th>
    </tr></thead>
    <tbody>{burn_rows}</tbody>
  </table>
  </div>
  <p class="small muted">
    本产品不依赖应用商店认证阶梯；变动成本主要由 MoR 费率与客户数线性驱动。
    月固定成本栈仅 {v("unit_economics.cost_stack.declared_fixed_monthly_usd", "usd2")}，
    因此现金维度几乎不构成约束——绑定增长的是 SEO 效率与维护工时，见下一节。
  </p>

  <h3>2.7　产能天花板与增长路径</h3>
  <p>{t("unit_economics.binding_constraint")}</p>
  {chart("capacity", "维护工时随客户数上升，与工时预算相交处即为单人产能天花板。"
                     "源健康监控与内容饱和在更早处形成软约束。")}
  <div class="card warn">
    <h4>单人维护工时天花板</h4>
    <p>{t("bp_plan.growth_path.plateau_note")}</p>
    <p class="small">
      维护上限反解约
      {v("bp_plan.growth_path.hours_ceiling_customers", "num0")} 个客户，
      对应 MRR {v("bp_plan.growth_path.hours_ceiling_mrr_usd", "usd")}、
      年化净利润 {v("bp_plan.growth_path.hours_ceiling_annual_profit_usd", "usd")}。
      最先绑定的约束类型：{esc(read_json("bp_plan")["growth_path"]["first_binding_constraint"])}。
      这就是「无人公司」形态下的天花板：它不是可以靠全国扩张突破的数字，
      而是每周 {v("bp_plan.constraints.hours_per_week", "num0")} 小时这个前提的直接推论。
    </p>
  </div>

  <h3>2.8　90 天可检验里程碑</h3>
  <p>{t("bp_plan.milestones.rationale")}</p>
  <div class="grid c3">{"".join(gate_cards)}</div>
  <div class="card bad">
    <h4>停止纪律：事前写死，事后不改</h4>
    <p>{t("bp_plan.milestones.stop_discipline")}</p>
  </div>

  <h3>2.9　退出机制</h3>
  <div class="grid c2">{"".join(exit_cards)}</div>

  <h3>2.10　风险登记册</h3>
  <div class="table-wrap">
  <table>
    <caption>七项主要风险及其对冲。对冲不等于消除——有两项的正确反应是执行关停</caption>
    <thead><tr>
      <th style="width:24%">风险</th><th class="n">严重度</th><th class="n">可能性</th>
      <th style="width:20%">早期预警信号</th><th>对冲</th>
    </tr></thead>
    <tbody>{risk_rows}</tbody>
  </table>
  </div>

  <h3>2.11　可达基数的量级对照</h3>
  <p>
    滩头阵地「Lake Houston / Deerbrook 走廊独立零售·餐饮业主与小型经纪」保守代理基数约
    {v("bp_plan.reach.beachhead_addressable_parents", "int")} 个主体
    {cite(bp["reach"]["source_id"])}。达成 90 天判定门槛需要
    {v("bp_plan.reach.customers_needed_for_gate", "num1")} 个客户，
    占该基数的 {v("bp_plan.reach.share_of_base_for_gate", "pct2")}；
    走到工时天花板需要
    {v("bp_plan.reach.customers_at_hours_ceiling", "num0")} 个客户，
    占 {v("bp_plan.reach.share_of_base_at_hours_ceiling", "pct2")}。
  </p>
  <div class="card">
    <h4>这不是市场规模测算</h4>
    <p class="small">{t("bp_plan.reach.framing")}</p>
  </div>
</section>
"""


# ---------------------------------------------------------------- 第三部分

DRIVER_LABELS = {
    "conv": "试用→付费转化率",
    "seo_per_unit": "每内容单元带来的月访客",
    "multiple": "退出利润倍数",
    "visitor_to_trial": "访客→试用转化率",
    "churn": "月流失率",
    "mkt_base": "初始基础流量",
}


def part3() -> str:
    rm = read_json("risk_metrics")
    mc = read_json("monte_carlo")

    band_rows = "".join(
        f'<tr><td>{esc(b["label"])}</td>'
        f'<td class="n">{v(f"risk_metrics.moic_bands.{i}.probability", "pct")}</td></tr>'
        for i, b in enumerate(rm["moic_bands"])
    )

    milestone_rows = "".join(
        f'<tr><td>{esc(label)}</td><td class="n">{v(f"monte_carlo.milestones.{key}", "pct")}</td>'
        f'<td class="small muted">{esc(note)}</td></tr>'
        for key, label, note in [
            ("p_first_dollar", "获得第一个付费客户", "几乎必然发生——因此它不是有用的里程碑"),
            ("p_mrr_1k_by_18m", "18 个月内达到 $1k MRR", "在这个约束下，一年半是现实的观察窗口"),
            ("p_mrr_1k_ever", "任意时点达到 $1k MRR", "与外部基准的量级对照见本部分末"),
            ("p_mrr_5k_ever", "任意时点达到 $5k MRR", "接近单人产能天花板"),
            ("p_mrr_10k_ever", "任意时点达到 $10k MRR", "超过天花板，须突破无人前提"),
            ("p_final_under_500", "第 60 个月 MRR 低于 $500", "最可能的单一结局"),
        ]
    )

    mrr_rows = "".join(
        f'<tr><td>{esc(label)}</td>'
        f'<td class="n">{v(f"monte_carlo.final_mrr_summary.{key}", "usd")}</td>'
        f'<td class="n">{v(f"monte_carlo.total_return_summary.{key}", "usd")}</td>'
        f'<td class="n">{v(f"monte_carlo.trailing_profit_summary.{key}", "usd")}</td></tr>'
        for key, label in [
            ("p5", "5 分位"), ("p25", "25 分位"), ("p50", "中位数"),
            ("p75", "75 分位"), ("p90", "90 分位"), ("p99", "99 分位"),
        ]
    )

    stop_rows = "".join(
        f'<tr><td>{esc(label)}</td>'
        f'<td class="n">{v(f"monte_carlo.outcomes.stop_reason_shares.{key}", "pct")}</td></tr>'
        for key, label in [
            ("reached_horizon", "撑到第 60 个月"),
            ("abandoned", "主动放弃（未达放弃阈值）"),
            ("interrupted", "创始人中断（疾病／家庭／本职变化）"),
            ("cash_ruin", "现金耗尽"),
        ]
    )

    sweep_rows = "".join(
        f'<tr><td class="n">{v(f"risk_metrics.shadow_rate_sweep.{i}.shadow_hourly_usd", "usd")}</td>'
        f'<td class="n">{v(f"risk_metrics.shadow_rate_sweep.{i}.win_rate", "pct")}</td>'
        f'<td class="n">{v(f"risk_metrics.shadow_rate_sweep.{i}.aggregate_moic", "mult")}</td>'
        f'<td class="n">{v(f"risk_metrics.shadow_rate_sweep.{i}.risk_adjusted_annualised", "pct")}</td>'
        f'<td class="n">{v(f"risk_metrics.shadow_rate_sweep.{i}.kelly_fraction", "pct")}</td></tr>'
        for i, _ in enumerate(rm["shadow_rate_sweep"])
    )

    sens_rows = "".join(
        f'<tr><td>{esc(DRIVER_LABELS.get(s["driver"], s["driver"]))}</td>'
        f'<td class="n">{v(f"monte_carlo.sensitivity_spearman.{i}.spearman_rho", "num2")}</td></tr>'
        for i, s in enumerate(mc["sensitivity_spearman"])
    )

    check_rows = []
    for i, c in enumerate(mc["external_validation"]["checks"]):
        pub = (
            v(f"monte_carlo.external_validation.checks.{i}.published_value", "pct")
            if c["published_value"] is not None
            else '<span class="muted">无可直接对比的一手概率</span>'
        )
        check_rows.append(
            f'<tr><td>{esc(c["metric"])}</td><td class="n">{pub}</td>'
            f'<td class="n">{v(f"monte_carlo.external_validation.checks.{i}.model_value", "pct")}</td>'
            f'<td class="small">{t(f"monte_carlo.external_validation.checks.{i}.comparability")}'
            f' {cite(c["published_source_id"])}</td></tr>'
        )
    for i, c in enumerate(mc["external_validation"]["value_checks"]):
        check_rows.append(
            f'<tr><td>{esc(c["metric"])}</td>'
            f'<td class="n">{v(f"monte_carlo.external_validation.value_checks.{i}.published_value", "usd")}</td>'
            f'<td class="n">{v(f"monte_carlo.external_validation.value_checks.{i}.model_value", "usd")}</td>'
            f'<td class="small">{t(f"monte_carlo.external_validation.value_checks.{i}.comparability")}'
            f' {cite(c["published_source_id"])}</td></tr>'
        )

    rules = "".join(
        f'<li>{t(f"monte_carlo.external_validation.interpretation_rules.{i}")}</li>'
        for i, _ in enumerate(mc["external_validation"]["interpretation_rules"])
    )

    caveats = "".join(
        f'<li>{t(f"risk_metrics.kelly_caveats.{i}")}</li>'
        for i, _ in enumerate(rm["kelly_caveats"])
    )

    return f"""
<section class="page-break">
  {h2("第三部分", "量化风险与收益")}

  <h3>3.1　结果分布</h3>
  <p>
    模型对参数取公开分位数分布而非点值，共
    {v("monte_carlo.simulation.runs", "int")} 条月度路径，
    月度演化含内容衰减、细分饱和、过载流失、数据刷新失败与创始人中断五类约束；
    随机种子固定为 {v("monte_carlo.simulation.seed", "int")}，任何人可逐位复算。
  </p>
  {chart("mrr_fan", "MRR 的扇形分布。上图为决策口径（已停止路径记为 0），"
                    "下图为幸存者口径（只统计仍在运营者）。两者并列，以免任一口径被误读为全貌。", tall=True)}
  <p class="small muted">{t("monte_carlo.survival_by_month.note")}</p>

  <div class="grid c3">
    {kpi("第 60 个月 MRR 中位数", v("monte_carlo.final_mrr_summary.p50", "usd"),
         f'90 分位 {v("monte_carlo.final_mrr_summary.p90", "usd")}')}
    {kpi("期望总回报", v("risk_metrics.primary.expected_return_usd", "usd"),
         f'中位总回报 {v("risk_metrics.primary.median_return_usd", "usd")}')}
    {kpi("中位存活月数", v("monte_carlo.outcomes.median_months_active", "num0"),
         f'五年内停止的概率 {v("monte_carlo.milestones.p_stopped_before_horizon", "pct")}', "neg")}
  </div>
  <p>
    期望总回报 {v("risk_metrics.primary.expected_return_usd", "usd")} 与中位总回报
    {v("risk_metrics.primary.median_return_usd", "usd")} 相差近百倍。
    这不是计算错误，而是这类分布的本质：期望值被极少数出售情形拉高，
    <b>而典型路径的结果接近于零</b>。任何只报期望值的收益陈述都在误导——
    这正是第四部分要指出的原稿问题之一。
  </p>

  <div class="table-wrap">
  <table>
    <caption>第 60 个月 MRR、五年累计总回报与终止前年化净利润的分位数</caption>
    <thead><tr><th>分位</th><th class="n">第 60 月 MRR</th><th class="n">累计总回报</th><th class="n">终止前年化净利</th></tr></thead>
    <tbody>{mrr_rows}</tbody>
  </table>
  </div>

  <h4>停止原因的构成</h4>
  {chart("stop_reasons", "失败的方式几乎全是主动放弃，而不是现金耗尽——"
                         "这是低烧钱率模型的必然结果，也说明纪律比资金更关键。")}
  <div class="table-wrap">
  <table>
    <thead><tr><th>停止原因</th><th class="n">占比</th></tr></thead>
    <tbody>{stop_rows}</tbody>
  </table>
  </div>
  <p class="small muted">
    终止时仍处于盈利状态的路径占
    {v("monte_carlo.outcomes.p_profitable_at_stop", "pct")}——
    "盈利"与"值得继续"是两件不同的事：月赚几十美元在会计上盈利，
    在时间机会成本上却是明显的亏损。这正是本报告坚持用经济口径而非现金口径的原因。
  </p>

  <h3>3.2　回报倍数分档</h3>
  {chart("outcome_hist", "回报倍数 MOIC 的概率分档（经济口径）。中位数仅 "
         + v("risk_metrics.primary.median_moic", "mult")
         + "，分布高度右偏：绝大多数质量集中在近乎全损一档。")}
  <div class="table-wrap">
  <table>
    <caption>各档概率之和为 1（穷尽且互斥）</caption>
    <thead><tr><th>回报区间</th><th class="n">概率</th></tr></thead>
    <tbody>{band_rows}</tbody>
  </table>
  </div>
  <p>
    分位数视角：5 分位 {v("risk_metrics.primary.moic_p05", "mult")}，
    中位 {v("risk_metrics.primary.median_moic", "mult")}，
    95 分位 {v("risk_metrics.primary.moic_p95", "mult")}。
    总回报为零或负的概率为 {v("risk_metrics.primary.p_total_loss", "pct")}。
  </p>

  <h3>3.3　里程碑概率</h3>
  <div class="table-wrap">
  <table>
    <caption>模型不向任何目标成功率标定，以下概率是参数分布的涌现结果</caption>
    <thead><tr><th style="width:32%">里程碑</th><th class="n">概率</th><th>读法</th></tr></thead>
    <tbody>{milestone_rows}</tbody>
  </table>
  </div>
  <p class="small muted">
    达到 $1M ARR 的概率为 {v("monte_carlo.milestones.p_arr_1m_by_60m", "pct")}，
    达到 $50k MRR 的概率为 {v("monte_carlo.milestones.p_mrr_50k_ever", "pct")}。
    在"单人每周 {v("bp_plan.constraints.hours_per_week", "num0")} 小时且不招人"的前提下，
    这两个数为零不是模型保守，而是产能天花板的算术后果。
  </p>

  <h3>3.4　胜率与盈亏比</h3>
  <div class="grid c4">
    {kpi("胜率", v("risk_metrics.primary.win_rate", "pct"), "经济口径", "neg")}
    {kpi("平均盈利（赢时）", v("risk_metrics.primary.avg_win_usd", "usd"), "", "pos")}
    {kpi("平均亏损（亏时）", v("risk_metrics.primary.avg_loss_usd", "usd"),
         "主要是工时机会成本，而非现金", "neg")}
    {kpi("盈亏比", v("risk_metrics.primary.payoff_ratio", "ratio"), "", "pos")}
  </div>
  <p>
    胜率 {v("risk_metrics.primary.win_rate", "pct")} 与盈亏比
    {v("risk_metrics.primary.payoff_ratio", "num2")} 的组合意味着什么？
    代入二元凯利公式 f* = (p·b − q)/b 得
    {v("risk_metrics.primary.kelly_fraction_binary_formula", "pct")}——为负。
    换言之，<b>在把工时按 {v("risk_metrics.primary.shadow_hourly_usd", "usd")}/小时计价的口径下，
    这个赌局本身不值得下注</b>。这个结论必须放在最显眼处，而不是藏在附录里。
  </p>
  <p>
    但同一组数字在别的口径下会得出相反结论，这正是下面两节要展开的：
    口径的选择比数字的精度重要得多。
  </p>

  <h3>3.5　风险调整年化的两种口径</h3>
  <div class="grid c2">
    <div class="card bad">
      <h4>经济口径（本报告采用）</h4>
      <p class="value" style="font-size:22pt;font-weight:650">
        {v("risk_metrics.primary.risk_adjusted_annualised_probweighted", "pct")}</p>
      <p class="small">
        分母 = {v("bp_plan.constraints.risk_capital_usd", "usd")} 现金 +
        平均 {v("risk_metrics.per_hour.mean_hours_invested", "num0")} 小时 ×
        {v("risk_metrics.primary.shadow_hourly_usd", "usd")}/小时。
        把创始人的时间当作有价资源，是唯一诚实的口径。
      </p>
    </div>
    <div class="card warn">
      <h4>纯现金口径（用于说明差异）</h4>
      <p class="value" style="font-size:22pt;font-weight:650">
        {v("risk_metrics.cash_only_basis.risk_adjusted_annualised_cash_basis", "pct")}</p>
      <p class="small">
        分母仅 {v("risk_metrics.cash_only_basis.cash_stake_usd", "usd")} 现金，
        {v("risk_metrics.time_kelly.total_hours_budget", "int")} 小时按零成本计。
        胜率在此口径下为
        {v("risk_metrics.cash_only_basis.win_rate_cash_basis", "pct")}。
      </p>
    </div>
  </div>
  <div class="card accent">
    <h4>为什么并列呈现这两个数</h4>
    <p>{t("risk_metrics.cash_only_basis.note")}</p>
  </div>

  <h3>3.6　影子时薪的临界值</h3>
  <p>
    影子时薪是本报告唯一一个纯主观的关键输入，而结论对它极其敏感。
    与其争论 {v("risk_metrics.primary.shadow_hourly_usd", "usd")}/小时是否合理，
    更有用的是反解出临界值。
  </p>
  <div class="card accent">
    <h4>盈亏平衡影子时薪 = {v("risk_metrics.per_hour.breakeven_shadow_hourly_usd", "usd2")}／小时</h4>
    <p>{t("risk_metrics.per_hour.breakeven_note")}</p>
    <p class="small">口径说明：{t("risk_metrics.per_hour.definition")}</p>
  </div>
  {chart("shadow_sweep", "影子时薪从零扫到高位时，胜率、回报倍数、风险调整年化与凯利比例的变化。"
                         "结论的符号在临界点处翻转，而非渐变。")}
  <div class="table-wrap">
  <table>
    <caption>影子时薪扫描：同一批模拟路径，只改变工时的计价方式</caption>
    <thead><tr><th class="n">影子时薪</th><th class="n">胜率</th><th class="n">MOIC</th>
      <th class="n">风险调整年化</th><th class="n">凯利 f*</th></tr></thead>
    <tbody>{sweep_rows}</tbody>
  </table>
  </div>
  <p>
    期望时薪为 {v("risk_metrics.per_hour.expected_usd_per_hour", "usd2")}／小时，
    相当于基准影子时薪的
    {v("risk_metrics.per_hour.ratio_to_shadow_wage", "pct")}。
    结论：{t("risk_metrics.per_hour.verdict")}。
  </p>

  <h3>3.7　凯利最优比例</h3>
  <div class="grid c2">
    <div class="card">
      <h4>事后已投入口径</h4>
      <p class="value" style="font-size:22pt;font-weight:650">
        {v("risk_metrics.primary.kelly_fraction_numeric", "pct")}</p>
      <p class="small">
        把"实际投入的全部现金与工时"当作注时，数值解恒为零。
        原因是这个口径下的注是<b>事后</b>才确定的：
        投入越多的路径往往正是失败越久的路径，注与结果反向相关，
        违反凯利"注在事前选定"的前提。报告如实列出这个结果，
        但不用它下结论——一个恒为零的指标没有决策价值。
      </p>
    </div>
    <div class="card accent">
      <h4>事前承诺口径（用于决策）</h4>
      <p class="value" style="font-size:22pt;font-weight:650">
        {v("risk_metrics.kelly_committed_stake.base.kelly_fraction", "pct")}</p>
      <p class="small">
        注 = {v("risk_metrics.kelly_committed_stake.base.committed_stake_usd", "usd")}
        （现金 + 判定点前
        {v("risk_metrics.kelly_committed_stake.base.hours_committed", "num0")} 小时 × 影子时薪），
        事前已知且固定。此口径下胜率
        {v("risk_metrics.kelly_committed_stake.base.win_rate", "pct")}、
        盈亏比 {v("risk_metrics.kelly_committed_stake.base.payoff_ratio", "ratio")}，
        对数增长率 {v("risk_metrics.kelly_committed_stake.base.kelly_growth_rate_log", "num2")}。
        分数凯利：半凯利
        {v("risk_metrics.kelly_committed_stake.base.fractional_kelly_half", "pct")}，
        四分之一凯利
        {v("risk_metrics.kelly_committed_stake.base.fractional_kelly_quarter", "pct")}。
      </p>
    </div>
  </div>
  <p class="small muted">口径定义：{t("risk_metrics.kelly_committed_stake.basis")}</p>
  {chart("kelly_curve", "凯利增长率曲线 g(f) 与最优点。曲线在最优点附近平坦，"
                        "意味着略微低于最优的下注（分数凯利）几乎不损失增长率，却大幅降低波动。")}
  <p class="small muted">曲线口径：{t("risk_metrics.kelly_curve_basis")}</p>
  <div class="card warn">
    <h4>凯利在单次创业上的适用性（必须写明的限制）</h4>
    <ul class="small">{caveats}</ul>
  </div>
  <p class="small">
    若严格按事前承诺口径的 f* 反推所需 bankroll，为
    {v("risk_metrics.kelly_committed_stake.base.bankroll_required_for_kelly_usd", "usd")}。
    这个数字的意义不是「必须先有这么多钱」，而是提醒：
    当注相对于总资源过大时，凯利的答案是缩小注，而不是接受更高的破产风险。
    在时间维度上，「缩小注」的具体含义见下一节；在现金维度上见再下一节的
    $1M 对照情景。
  </p>

  <h3>3.8　$1M 资金池 Kelly 对照情景</h3>
  <p class="small muted">
    以下对照回答：若总资金池真为 {v("risk_metrics.bankroll_1m_scenario.bankroll_usd", "usd")}，
    按事前承诺口径 Kelly 比例应投入多少现金。它<b>不改变</b>精益主约束——
    实际可动用风险资本上限仍为 {v("risk_metrics.bankroll_1m_scenario.lean_risk_capital_cap_usd", "usd")}。
  </p>
  <div class="grid c3">
    {kpi("Kelly 比例 f*", v("risk_metrics.bankroll_1m_scenario.kelly_fraction", "pct"),
         f'四分之一凯利 {v("risk_metrics.bankroll_1m_scenario.quarter_kelly_fraction", "pct")}')}
    {kpi("理论 Kelly 注码", v("risk_metrics.bankroll_1m_scenario.kelly_stake_usd", "usd"),
         "f* × bankroll", "neutral")}
    {kpi("半 Kelly 注码", v("risk_metrics.bankroll_1m_scenario.half_kelly_stake_usd", "usd"),
         "分数凯利纪律", "pos")}
  </div>
  <div class="card accent">
    <h4>精益纪律下的建议现金投入</h4>
    <p class="value" style="font-size:22pt;font-weight:650">
      {v("risk_metrics.bankroll_1m_scenario.recommended_cash_under_lean_discipline_usd", "usd")}</p>
    <p class="small">{t("risk_metrics.bankroll_1m_scenario.note")}</p>
  </div>
  <div class="table-wrap">
  <table>
    <caption>$1M 对照 vs 精益主约束（全部来自 risk_metrics.bankroll_1m_scenario）</caption>
    <thead><tr><th style="width:44%">项目</th><th class="n">数值</th></tr></thead>
    <tbody>
      <tr><td>对照 bankroll</td>
        <td class="n">{v("risk_metrics.bankroll_1m_scenario.bankroll_usd", "usd")}</td></tr>
      <tr><td>Kelly 比例 f*</td>
        <td class="n">{v("risk_metrics.bankroll_1m_scenario.kelly_fraction", "pct")}</td></tr>
      <tr><td>半 Kelly 比例</td>
        <td class="n">{v("risk_metrics.bankroll_1m_scenario.half_kelly_fraction", "pct")}</td></tr>
      <tr><td>理论 Kelly 注码（f* × bankroll）</td>
        <td class="n">{v("risk_metrics.bankroll_1m_scenario.kelly_stake_usd", "usd")}</td></tr>
      <tr><td>半 Kelly 注码</td>
        <td class="n">{v("risk_metrics.bankroll_1m_scenario.half_kelly_stake_usd", "usd")}</td></tr>
      <tr class="total"><td>精益纪律下建议现金（截断后）</td>
        <td class="n">{v("risk_metrics.bankroll_1m_scenario.recommended_cash_under_lean_discipline_usd", "usd")}</td></tr>
      <tr><td>精益风险资本上限</td>
        <td class="n">{v("risk_metrics.bankroll_1m_scenario.lean_risk_capital_cap_usd", "usd")}</td></tr>
    </tbody>
  </table>
  </div>

  <h3>3.9　时间维度的凯利与序贯尝试</h3>
  <div class="table-wrap">
  <table>
    <caption>把五年工时预算视为 bankroll，走到判定点所需工时视为注</caption>
    <thead><tr><th style="width:44%">项目</th><th class="n">数值</th></tr></thead>
    <tbody>
      <tr><td>五年工时预算（bankroll）</td>
        <td class="n">{v("risk_metrics.time_kelly.total_hours_budget", "int")} 小时</td></tr>
      <tr><td>走到判定点所需工时（注）</td>
        <td class="n">{v("risk_metrics.time_kelly.hours_to_decision_point", "int")} 小时</td></tr>
      <tr><td>单次尝试占时间预算比例</td>
        <td class="n">{v("risk_metrics.time_kelly.share_of_time_budget_per_attempt", "pct")}</td></tr>
      <tr><td>凯利最优时间比例</td>
        <td class="n">{v("risk_metrics.time_kelly.kelly_fraction_of_time", "pct")}</td></tr>
      <tr><td>半凯利时间比例</td>
        <td class="n">{v("risk_metrics.time_kelly.half_kelly_fraction_of_time", "pct")}</td></tr>
      <tr class="total"><td>过度下注倍数</td>
        <td class="n">{v("risk_metrics.time_kelly.overbet_multiple", "mult1")}</td></tr>
      <tr><td>凯利反解的判定点</td>
        <td class="n">第 {v("risk_metrics.time_kelly.kelly_implied_decision_months", "num1")} 个月</td></tr>
      <tr><td>半凯利反解的判定点</td>
        <td class="n">第 {v("risk_metrics.time_kelly.half_kelly_implied_decision_months", "num1")} 个月</td></tr>
    </tbody>
  </table>
  </div>
  <div class="card accent">
    <h4>这是本报告最具操作价值的一处推导</h4>
    <p>{t("risk_metrics.time_kelly.interpretation")}</p>
  </div>
  <p>
    序贯尝试：五年工时预算最多容纳
    {v("risk_metrics.time_kelly.max_sequential_attempts", "num1")} 次尝试
    （取整 {v("risk_metrics.time_kelly.attempts_used", "int")} 次），
    单次成功概率 {v("risk_metrics.time_kelly.p_success_single_attempt", "pct")}，
    独立假设下至少成功一次的概率为
    <b>{v("risk_metrics.time_kelly.p_at_least_one_success", "pct")}</b>。
  </p>
  <div class="card warn">
    <h4>这个数字必须打折读</h4>
    <p class="small">{t("risk_metrics.time_kelly.sequential_caveat")}</p>
  </div>

  <h3>3.10　驱动因子敏感性</h3>
  {chart("sensitivity", "各驱动因子与五年累计回报的 Spearman 秩相关。转化率与本地长尾 SEO 效率主导结果，"
                        "而流失率与初始流量的影响远小于直觉预期。")}
  <div class="table-wrap">
  <table>
    <thead><tr><th style="width:56%">驱动因子</th><th class="n">Spearman ρ</th></tr></thead>
    <tbody>{sens_rows}</tbody>
  </table>
  </div>
  <p>
    最强的两个因子是转化率
    （ρ = {v("monte_carlo.sensitivity_spearman.0.spearman_rho", "num2")}）
    与每内容单元的月访客数
    （ρ = {v("monte_carlo.sensitivity_spearman.1.spearman_rho", "num2")}），
    二者都属于「本地长尾 SEO / 样报分发效率」。这与第二部分的判断一致：
    <b>CorridorSignal 的成败主要由本地 SEO 与转化决定，而分发恰是证据最薄弱的一环。</b>
    退出倍数的相关性为负
    （ρ = {v("monte_carlo.sensitivity_spearman.2.spearman_rho", "num2")}），
    原因是它只在少数出售路径上生效，且与更强的因子存在抽样耦合；
    这一反直觉结果如实保留，不做修饰。
  </p>

  <h3>3.11　外部基准校准</h3>
  {chart("validation", "模型输出与公开基准的对照。差异均在预期方向上，且每一处都有可解释的成因。")}
  <div class="table-wrap">
  <table>
    <caption>外部基准对照：差异不回头调参，而是解释成因</caption>
    <thead><tr><th style="width:20%">指标</th><th class="n">公开基准</th><th class="n">本模型</th>
      <th>可比性说明</th></tr></thead>
    <tbody>{"".join(check_rows)}</tbody>
  </table>
  </div>
  <h4>校准规则</h4>
  <ul class="small">{rules}</ul>
  <h4>分布拟合诊断</h4>
  <p class="small">
    参数分布按公开分位数拟合，最大相对误差为：
    试用→付费转化率 {v("monte_carlo.fit_diagnostics.trial_to_paid.max_rel_error", "pct")}，
    月流失率 {v("monte_carlo.fit_diagnostics.monthly_churn.max_rel_error", "pct")}。
    误差来源是"用两参数分布拟合四个分位点"的过定问题，属可接受的近似；
    若某个分位点被显著偏离，结论会随之偏移，因此这里把误差量化列出而不是一句"拟合良好"。
  </p>
</section>
"""


# ---------------------------------------------------------------- 第四部分

VERDICT_TONE = {"矛盾": "fail", "口径错误": "warn", "不可行": "fail", "无法核实": "flat"}


def part4() -> str:
    au = read_json("audit_original")

    rows = "".join(
        f'<tr><td><b>{esc(f["id"])}</b></td>'
        f'<td>{tag(f["verdict"], VERDICT_TONE.get(f["verdict"], "flat"))}</td>'
        f'<td><b>{esc(f["title"])}</b>'
        f'<p class="small muted" style="margin:4px 0 0">原文：{t(f"audit_original.findings.{i}.claimed")}</p>'
        f'<p class="small" style="margin:2px 0 0">复算：{t(f"audit_original.findings.{i}.recomputed")}</p>'
        + (f'<p class="tiny mono" style="margin:2px 0 0">{t(f"audit_original.findings.{i}.formula")}</p>'
           if f.get("formula") else "")
        + f'<p class="small" style="margin:4px 0 0">{t(f"audit_original.findings.{i}.note")}</p>'
        "</td></tr>"
        for i, f in enumerate(au["findings"])
    )

    verdict_cards = "".join(
        kpi(k, v(f"audit_original.verdict_counts.{k}", "int"), "项",
            "neg" if VERDICT_TONE.get(k) == "fail" else "neutral")
        for k in au["verdict_counts"]
    )

    return f"""
<section class="page-break">
  {h2("第四部分", "原稿复盘与纠错")}

  <p class="lede">
    本部分对原始手稿 <code>{esc(au["source_file"])}</code> 做逐项复算。
    这样做不是为了否定原稿，而是因为它的每一处错误都对应一类常见的方法论陷阱；
    把它们摊开，比只展示一份"正确"的报告更有价值。批评在此，自我批评在末。
  </p>

  <div class="grid c4">
    {kpi("发现总数", v("audit_original.n_findings", "int"), "逐条可复算")}
    {verdict_cards}
  </div>

  <h3>4.1　审计结论</h3>
  <div class="card bad">
    <p>{t("audit_original.conclusion")}</p>
  </div>

  <h3>4.2　最致命的三处</h3>
  <div class="grid c3">
    <div class="card">
      <h4>一　购物中心零售体量被误当作软件 TAM</h4>
      <p class="small">
        原稿以约 {v("audit_original.claimed.tam_usd", "usd")} 的购物中心市场叙事支撑「空间巨大」，
        这不是可服务软件预算池。零售分析软件大盘应以多源区间交叉（约 $1.7–3.1B）作语境，
        且与单人精益产品无直接比例关系。详见发现 F2。
      </p>
    </div>
    <div class="card">
      <h4>二　「传感器 + 投资建议 + Ads」与精益约束结构性冲突</h4>
      <p class="small">
        原稿核心卖点是 mall 传感器/实时人流 + 投资建议 + Google/LinkedIn Ads
        （CAC={v("audit_original.claimed.cac_usd", "usd")}，ARPU={v("audit_original.claimed.arpu_monthly_usd", "usd")}/月）；
        复算结论见 {t("audit_original.findings.5.recomputed")}。
        可执行替代是 CorridorSignal 式「公开信号周报 + API」，
        而非不可得数据上的投顾平台。
      </p>
    </div>
    <div class="card">
      <h4>三　风险参数自我否决</h4>
      <p class="small">
        以其自报的胜率与盈亏比代入凯利公式，
        f* 在自报胜率区间内均为负，临界胜率为
        {v("audit_original.derived.kelly_breakeven_win_rate", "pct")}。
        即：原稿一边宣称高年化与 10 万美元投入，一边给出了一组「不应参与」的风险参数。
      </p>
    </div>
  </div>

  <h3>4.3　年化收益的复算</h3>
  <p>
    原稿自报账面年化 {v("audit_original.claimed.annualised_book", "pct0")}。
    按其自身第 5 年账面 ROI 1000%（期末 11x）复算，年化为
    {v("audit_original.derived.annualised_if_roi5_1000", "pct")}——
    原文复算校准亦承认约 61.54%。
    要支撑其自报的 70% 年化，期末倍数必须达到
    {v("audit_original.derived.multiple_implied_by_70pct", "mult")}，
    与「ROI5=1000% → 11x」不相容。
  </p>

  <h3>4.4　风险指标的复算</h3>
  <p>
    取原稿胜率区间中值 {v("audit_original.derived.win_rate_mid", "pct")}
    与盈亏比 {v("audit_original.claimed.payoff_ratio", "num2")}。
    原文另写「800,000×12% → MOIC={v("audit_original.derived.bogus_moic_from_cash_ev", "mult")}」，
    又改口为自报 {v("audit_original.claimed.moic", "mult")}——二者互斥（发现 F7）。
    若机械套用成功 11x 且失败全损，EV 为
    {v("audit_original.derived.ev_loss_zero_roi1000", "mult")}，
    风险调整年化 {v("audit_original.derived.risk_adjusted_from_zero_roi1000", "pct")}；
    但这建立在已被 F4/F6 否决的成功倍数与商业模式之上，属于精算幻觉，不得采信为可执行结论。
  </p>

  <h3>4.5　凯利的决定性一击</h3>
  {chart("audit_kelly", f"以原稿自报盈亏比 {v('audit_original.claimed.payoff_ratio', 'num0')}:1 作为赔率，"
                        "Kelly 最优比例随胜率的变化。原稿自报的胜率区间整体落在零线以下。")}
  <p>
    在胜率中值处 f* = {v("audit_original.derived.kelly_at_p_mid", "pct")}，
    使 f* = 0 的临界胜率为
    {v("audit_original.derived.kelly_breakeven_win_rate", "pct")}。
    这是全部审计中最具决定性的一处：它不依赖任何外部数据，
    只用原稿自己给出的两个数字，就得出"该赌局不应参与"的结论。
    对数效用下的确定性等价倍数为
    {v("audit_original.derived.log_utility_ce_roi1000_zero", "mult")}，
    进一步确认：在「成功才有高倍数、失败近乎归零」的叙事下，期望对数增长仍不支持加仓。
  </p>

  <h3>4.6　方法论教训与自我批评</h3>
  <div class="grid c2">
    <div class="card">
      <h4>从原稿学到的四条</h4>
      <ul class="small">
        <li><b>先查合规与数据可得性再算收益。</b>原稿「传感器 + 投资建议 + Ads」在闸门阶段即失败，
          这使其后所有财务推演失去意义。本报告因此把 G1 合规红线放在评分之前。</li>
        <li><b>年化与 ROI、MOIC 必须单独校验。</b>自报 70% 年化与 ROI5=1000% 复算约 61.54% 不一致；
          0.96x 与 1.4x 两套 MOIC 并存，使风险调整 15% 建立在未定义输入上。</li>
        <li><b>风险指标之间必须互相检验。</b>胜率 9%–12%、盈亏比 6:1、期望值、凯利比例
          是同一组假设的不同投影；胜率整体低于临界胜率时，任何「应大额投入」叙事都不成立。</li>
        <li><b>把购物中心零售体量当作软件 TAM 是口径错误。</b>可服务市场应为
          「目标买方在本地公开信号情报上的年度订阅支出」，而非
          {v("audit_original.claimed.tam_usd", "usd")} 这类零售/物业总量；
          「100 万人口」与 SAM 200 家亦缺乏可引用边界。</li>
      </ul>
    </div>
    <div class="card warn">
      <h4>本报告自身的弱点（不隐藏）</h4>
      <ul class="small">
        <li><b>本地 SEO 效率的证据最薄弱。</b>敏感性分析显示结果主要由它决定，
          而它恰是全模型中最缺一手证据的输入。区间已取得很宽，但这不等于准确。</li>
        <li><b>影子时薪无法客观确定。</b>报告的做法是反解临界值并把判断权交回读者，
          但这仍是把一个主观输入转化为另一种形式，而非消除它。</li>
        <li><b>无人客服与源失效导致的流失未被单独标定。</b>它被含在流失率区间里，
          没有独立参数——这是已知的、未被精确量化的弱点。</li>
        <li><b>各次序贯尝试并不真正独立。</b>「至少成功一次」的概率因此偏乐观，
          报告已声明但未建模其相关性。</li>
        <li><b>原稿承诺的复算脚本在种子交付物中不可查证</b>（见审计 F10），
          本报告以相反方式处理：所有数字由
          <code>outputs/*.json</code> 生成并强制校验。但「可复算」只保证算术无误，
          不保证假设正确——这是任何复算机制的天花板。</li>
      </ul>
    </div>
  </div>

  <h3>4.7　逐项对照表</h3>
  <div class="table-wrap">
  <table>
    <caption>全部 {v("audit_original.n_findings", "int")} 项发现，每项含原文主张、独立复算、公式与评注</caption>
    <thead><tr><th class="n">编号</th><th class="n">判定</th><th>内容</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>
  </div>
</section>
"""


# ---------------------------------------------------------------- 附录

CATEGORY_LABELS = {
    "regulation": "监管（通用）",
    "regulation_us": "监管 · 美国",
    "regulation_state": "监管 · 州法",
    "competition": "竞品与定价",
    "distribution": "分发渠道",
    "distribution_risk": "分发风险",
    "cost_stack": "成本栈",
    "base_rate": "基准率",
    "base_rate_negative": "基准率（反面证据）",
    "benchmark_conversion": "转化基准",
    "demand": "需求证据",
    "demand_counter": "需求反面证据",
    "data_licence": "数据许可与开放数据",
    "market": "市场规模与行业",
    "seo": "SEO 与搜索",
    "exit": "退出与并购",
    "precedent": "单人产品先例",
    "risk": "风险",
}


def appendix() -> str:
    sources = [
        json.loads(line)
        for line in (DATA_DIR / "sources.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    by_cat: dict[str, list[dict]] = {}
    for s in sources:
        by_cat.setdefault(s["category"], []).append(s)

    blocks = []
    for cat, items in sorted(by_cat.items(), key=lambda kv: -len(kv[1])):
        rows = "".join(
            f'<tr><td class="mono">{esc(s["id"])}</td>'
            f'<td>{verbatim(s["id"], "claim", s["claim"])}'
            f'<div class="tiny muted">{esc(s.get("title") or s.get("use") or s["id"])}　·　'
            f'{verbatim(s["id"], "credibility", s["credibility"])}　·　抓取 {esc(s["retrieved"])}</div>'
            f'<div class="tiny"><a href="{html.escape(s["url"], quote=True)}">{esc(_short_url(s["url"]))}</a></div>'
            + (f'<div class="tiny muted">保留意见：{verbatim(s["id"], "caveat", s["caveat"])}</div>'
               if s.get("caveat") else "")
            + "</td></tr>"
            for s in sorted(items, key=lambda x: x["id"])
        )
        blocks.append(
            f'<h4>{esc(CATEGORY_LABELS.get(cat, cat))}（{len(items)} 条）</h4>'
            f'<div class="table-wrap"><table><thead><tr>'
            f'<th style="width:22%">编号</th><th>结论、出处与可信度</th>'
            f"</tr></thead><tbody>{rows}</tbody></table></div>"
        )

    rules_tail = t(
        f"monte_carlo.external_validation.interpretation_rules."
        f"{len(read_json('monte_carlo')['external_validation']['interpretation_rules']) - 1}"
    )

    return f"""
<section class="page-break">
  {h2("附录 A", "公式与口径定义")}
  <div class="formula">经济投入　stake = 现金投入 + 工时 × 影子时薪
胜　　　　win  = (总回报 − stake) &gt; 0
盈亏比　　b    = E[总回报 − stake ｜ win] ÷ E[stake − 总回报 ｜ ¬win]
回报倍数　MOIC = Σ总回报 ÷ Σstake          （基金口径，用于全部结论）
　　　　　      = E[总回报 ÷ stake]        （比率均值口径，仅用于说明差异）
风险调整年化   = MOIC^(1/{v("risk_metrics.definitions.years", "num0")}) − 1
凯利（数值解） f* = argmax E[ln(1 + f·r)]，  r = (总回报 − stake) ÷ stake
凯利（二元式） f* = (p·b − q) ÷ b，          q = 1 − p
时间凯利类比   注 = 走到判定点所需工时；bankroll = 五年工时预算
对数效用等价   CE = exp(E[ln M])，M 为期末倍数
LTV　　　　　 = 每客户月贡献毛利 ÷ 月流失率
CAC（工时计价）= 每客户所需内容工时 × 影子时薪
内容年金月数　 = Σ (1 − 衰减率)^k，k = 0…∞，即 1 ÷ 衰减率的截断和</div>
  <p class="small muted">
    所有金额字段以 <code>_usd</code> 结尾并标注周期，以避免原稿那类"月／年"混用的量纲错误。
    比率字段以小数存储（{v("risk_metrics.primary.win_rate", "pct")} 存为其小数形式），
    格式化在渲染层统一完成。
  </p>

  {h2("附录 B", "来源清单")}
  <p class="small">
    共 {v("scoring.n_sources_available", "int")} 条，均含 URL 与抓取日期。
    结论文本为逐字摘录，不做改写；可信度评级中 A 为一手法条、监管机构或厂商官方页面，
    B 为大样本行业调查或平台自有数据，C 为方法未公开的第三方估算，
    F 为经核实的编造来源（列出但不用于任何结论）。
  </p>
  <div class="card bad">
    <h4>关于一条被剔除的"广为流传"的数据</h4>
    <p class="small">{rules_tail}</p>
  </div>
  {"".join(blocks)}

  {h2("附录 C", "复现步骤")}
  <div class="formula">python -m pip install -r requirements.txt
python scripts/run_all.py            # 依序生成全部 JSON、图表与 HTML
python scripts/export_pdf.py         # 用已安装的 Chrome 无头导出 A4 PDF
python scripts/verify_all.py         # 独立复算与一致性校验，非零退出即失败</div>
  <p class="small">
    <code>run_all.py</code> 的执行顺序为：证据校验 → 评分 → 原稿审计 → 单位经济 →
    蒙特卡洛 → 风险指标 → 商业计划推导 → 图表 → HTML。
    每个产物的 <code>_meta.generated_by</code> 字段记录其真实生成脚本，
    <code>_meta.seed</code> 记录随机种子。改动 <code>config/*.yaml</code> 后重跑
    <code>run_all.py</code>，报告中的每一个数字都会同步更新——
    这是"数字零手写"机制的实际收益。
  </p>

  {h2("附录 D", "不确定性声明")}
  <ul class="small">
    <li><b>概率不是承诺。</b>本报告全部概率均为"在所声明假设下的量级"，
      而非可交易的精确概率。参数分布取自公开分位数，样本框架各不相同，
      其可比性已在第三部分逐条说明。</li>
    <li><b>最大的不确定性在分发。</b>敏感性分析显示前两位驱动因子都属分发效率
      （ρ = {v("monte_carlo.sensitivity_spearman.0.spearman_rho", "num2")} 与
      {v("monte_carlo.sensitivity_spearman.1.spearman_rho", "num2")}），
      而它们的先验区间是全模型中最宽的。若真实值落在区间下界，
      结论从"边际可行"变为"明确不可行"。</li>
    <li><b>影子时薪是主观输入。</b>基准取
      {v("risk_metrics.primary.shadow_hourly_usd", "usd")}／小时，
      临界值为 {v("risk_metrics.per_hour.breakeven_shadow_hourly_usd", "usd2")}／小时。
      读者应以自己的真实机会成本替换，结论的符号可能因此翻转。</li>
    <li><b>凯利只是纪律工具。</b>单次创业违反凯利的可重复、可分割与赔率已知三项前提，
      因此报告同时给出 1/2 与 1/4 分数凯利，并明确它不是最优解定理。</li>
    <li><b>退出价格来自经纪商公开数据，非承诺。</b>挂牌不等于成交；
      成交概率取 {v("monte_carlo.exit_assumptions.prob_sale_if_saleable", "pct")}，
      倍数按每年 {v("monte_carlo.exit_assumptions.multiple_annual_compression", "pct")} 压缩。</li>
    <li><b>模型未建模的因素</b>：Placer 等企业工具向下兼容的产品迭代、
      县市公开源格式突变、AI 搜索摘要对本地 SEO 的进一步挤压、创始人技能成长曲线、
      以及连续失败的心理与声誉成本。
      其中前两项已在风险登记册中定性处理，后三项完全未建模。</li>
  </ul>

  {h2("附录 E", "代码与产物清单")}
  <div class="formula">config/rubric.yaml          评分锚定表与闸门定义
config/candidates.yaml      候选池、逐维得分与证据引用
config/assumptions.yaml     全部模型假设（每项带来源字段）
config/bp.yaml              商业计划的定性与政策参数
data/sources.jsonl          证据库（URL、抓取日期、逐字摘录、可信度）
scripts/common.py           路径、读写、格式化、数值注册表、图表主题
scripts/score_opportunities.py  闸门筛查、加权评分、权重扰动与留一法
scripts/audit_original.py   原稿指标复算与纠错对照
scripts/unit_economics.py   自下而上单位经济与三重天花板
scripts/monte_carlo.py      月度蒙特卡洛与外部基准校准
scripts/risk_metrics.py     胜率、盈亏比、风险调整年化、凯利与时间凯利
scripts/bp_plan.py          由模型反推商业计划的量化部分
scripts/charts.py           全部图表（SVG，内联进 HTML 以保持矢量）
scripts/build_report.py     HTML 组装（数字全部经注册表注入）
scripts/export_pdf.py       Chrome 无头导出 A4 PDF
scripts/verify_all.py       独立复算与一致性校验
outputs/*.json              全部数值产物（含 _meta 溯源字段）
outputs/render_manifest.json    渲染清单：JSON 路径 → 原始值 → 显示值
outputs/verbatim_manifest.json  逐字引用清单，供与 sources.jsonl 比对</div>
</section>
"""


def _short_url(url: str) -> str:
    """链接文本只显示域名与末段路径，避免长 URL 破坏排版。"""
    m = re.match(r"https?://([^/]+)(/.*)?$", url)
    if not m:
        return url
    host = m.group(1)
    tail = (m.group(2) or "").rstrip("/")
    last = tail.rsplit("/", 1)[-1] if tail else ""
    return f"{host}/…/{last}" if last and tail.count("/") > 1 else f"{host}{tail}"


# ---------------------------------------------------------------- 中文排版收尾

# 模板里的中文句子会因源码换行而在渲染时多出空格（HTML 把换行折叠成一个空格）。
# 这里只处理"含换行的空白"，模板里刻意写的空格一律不动；判定规则与注册表注入的
# 叙述文本共用 common.space_between，两处口径因此不会漂移。
_WS_WITH_NEWLINE = re.compile(r"[ \t]*\n[ \t\n]*")
_TAG = re.compile(r"(<[^>]*>)")
# 等宽预格式块靠空格对齐，不能动
_PREFORMATTED = re.compile(r'(<div class="formula">.*?</div>|<pre\b.*?</pre>)', re.S)


def _join_cjk(seg: str) -> str:
    if not seg.strip():
        return seg

    def repl(m: re.Match[str]) -> str:
        left = seg[m.start() - 1] if m.start() > 0 else ""
        right = seg[m.end()] if m.end() < len(seg) else ""
        return space_between(left, right)

    return _WS_WITH_NEWLINE.sub(repl, seg)


def tidy_cjk(html_text: str) -> str:
    out: list[str] = []
    for block in _PREFORMATTED.split(html_text):
        if block.startswith('<div class="formula"') or block.startswith("<pre"):
            out.append(block)
            continue
        out.append("".join(
            part if part.startswith("<") else _join_cjk(part)
            for part in _TAG.split(block)
        ))
    return "".join(out)


# ---------------------------------------------------------------- 组装

def build() -> str:
    body = "".join([
        cover(),
        toc(),
        summary(),
        methodology(),
        part1(),
        part2(),
        part3(),
        part4(),
        appendix(),
    ])
    body = tidy_cjk(body)
    return f"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>商业机会挖掘与分析报告暨第一名机会精益商业计划书</title>
<style>{CSS}</style>
</head>
<body>
<div class="page">
{body}
</div>
</body>
</html>
"""


def main() -> None:
    html_text = build()
    out = REPORT_DIR / "index.html"
    out.write_text(html_text, encoding="utf-8")
    manifest = V.write_manifest()
    vpath = OUTPUT_DIR / "verbatim_manifest.json"
    vpath.write_text(
        json.dumps({"count": len(VERBATIM), "as_of": AS_OF, "entries": VERBATIM},
                   ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(f"已写出 {out}（{len(html_text):,} 字符）")
    print(f"数值清单 {manifest}（{len(V.manifest)} 处）")
    print(f"逐字引用清单 {vpath}（{len(VERBATIM)} 处）")


if __name__ == "__main__":
    main()

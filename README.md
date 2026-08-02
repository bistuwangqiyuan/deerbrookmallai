# 商业机会挖掘与分析报告（deerbrook mall 种子词重建）

从种子词 `deerbrook mall` 出发，经合规红线闸门、锚定式评分、自下而上单位经济与 50,000 次蒙特卡洛，产出可复算的中文 HTML / PDF 报告。

**硬约束：** 单人、每周 ≤20 小时、总风险资本 ≤ US$2,000、月净烧 ≤ US$100、全 AI 无人运营。

**Kelly 对照：** 主情景按经济投入（现金 + 工时×影子时薪）；另给「若总资金池 = US$1,000,000」的最优比例与建议投入（精益纪律下仍受 $2,000 上限截断）。

## 一键复现

```bash
# 依赖：Python 3.12+；numpy / pandas / matplotlib / pyyaml / scipy / playwright
# Chrome 已安装（Playwright 使用 channel="chrome"）

pip install numpy pandas matplotlib pyyaml scipy playwright

python scripts/run_all.py
```

仅生成 HTML（跳过 PDF）：

```bash
python scripts/run_all.py --no-pdf
```

仅校验已有产物：

```bash
python scripts/verify_all.py
```

轻量复算原稿口径：

```bash
python scripts/verify_bp_math.py
```

## 流水线顺序

| 步骤 | 脚本 | 产物 |
|------|------|------|
| 原稿纠错 | `audit_original.py` | `outputs/audit_original.json` |
| 候选评分 | `score_opportunities.py` | `outputs/scoring.json` |
| 单位经济 | `unit_economics.py` | `outputs/unit_economics.json` |
| 蒙特卡洛 | `monte_carlo.py` | `outputs/monte_carlo.json` + `mc_raw.npz` |
| 风险指标 | `risk_metrics.py` | `outputs/risk_metrics.json`（含 `$1M` Kelly） |
| 精益 BP | `bp_plan.py` | `outputs/bp_plan.json` |
| 图表 | `charts.py` | `outputs/charts/*.svg` |
| HTML | `build_report.py` | `report/index.html` |
| PDF | `export_pdf.py` | `report/商业机会挖掘与分析报告.pdf` |
| 校验 | `verify_all.py` | 退出码 0 = 全部通过 |

## 目录

```
config/          candidates.yaml · assumptions.yaml · rubric.yaml · bp.yaml
data/            sources.jsonl（证据库）
scripts/         可复算模型与报告构建
outputs/         JSON / SVG / 渲染清单
report/          index.html 与 PDF
research/        专题尽调备忘（不进入数字注入链）
google.txt       Google Trends 原始种子（被审计对象）
need.txt         原始商业计划手稿（被审计对象）
```

## 数字纪律

- HTML/PDF 中的数值只能由 `outputs/*.json` 经 `ValueRegistry` 注入；禁止手写显著数字。
- `verify_all.py` 回放全部注入点、扫描未登记数字、用第二套独立实现复算关键指标，并校验 PDF。
- 假设集中在 `config/assumptions.yaml`，每项带 `source`；无一手来源标注「待测量」或「推测」。

## 第一名机会（由评分涌现）

跑完 `score_opportunities.py` 后见 `outputs/scoring.json` 的 `winner`。

在硬约束下胜出的是 **Lake Houston / Deerbrook 走廊公开信号周报与 API**（工作代号 **CorridorSignal**）：仅聚合 Census/许可/新闻/公开目录/OSM 等合法公开源，自动生成可核对来源的周报与只读 API；**明确不做**传感器/设备轨迹、投资建议、Brookfield 官方背书、Ads 烧钱冷启动与 Placer 类人流面板。

## 明确不做

- 原稿「传感器 + 投资建议 + Google/LinkedIn Ads + ARPU=$300」闭环（数据可得性、合规与精益约束三重否决）。
- 编造搜索量、TAM 或转化率；无出处点估计不进入结论链。
- 夸大胜率或承诺无人公司可自动完成业主 BD、现场勘测或证券投资建议。
- 用现金-only MOIC 粉饰成功（必须报含时间机会成本的全成本口径）。

## 诚信边界

信息工具，非投顾、非荐股、非销售预测保证。原稿 `need.txt` 中错误 TAM/ROI/MOIC 口径已废弃。

## 产品（CorridorSignal）

可上线 Web 应用在 [`web/`](./web/)：公开样报、只读 API、Waitlist / Lemon Squeezy 结账门控、Vercel Cron 公开源刷新。

```bash
cd web
npm install
npm run dev
```

详见 [`web/README.md`](./web/README.md)。

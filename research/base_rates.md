# Base rates — CorridorSignal 建模参照

**截至：** 2026-08-02  
**用法：** 为 `assumptions.yaml` 分位数与外部校验提供锚；**不**向目标成功率标定。  
**ID 风格：** 与 ChatGPTOutageAI 共用可复用基准 ID。

## 漏斗与转化

| 主题 | 量级结论 | 来源 |
|---|---|---|
| Free→Paid | 自助产品中位数约数个百分点；头尾可差一个数量级 | [CONV-FREE-TO-PAID-2026] |
| SEO / AI 摘要 | AI overview 出现时传统结果点击下降 | [SEO-PEW] [SEO-AHREFS-ABSOLUTE] |
| CAC | 成长阶段 B2B CAC ratio 偏弱；原稿 CAC=$50 + 高转化需强辩护 | [BASE-BENCHMARKIT-CAC] |

## 流失与收入分布

| 主题 | 量级结论 | 来源 |
|---|---|---|
| Logo churn vs ARPA | 低 ARPA 订阅流失显著更高 | [BASE-CHARTMOGUL-CHURN] |
| B2B 收入流失 | 私有样本中位可到两位数年化 | [BASE-LIGHTER-CHURN] |
| Indie MRR 中位 | 约百美元量级（自愿样本上偏） | [BASE-TRUSTMRR-DIST] |
| $1M ARR | 已变现软件样本约 1/4 量级达里程碑；**不可外推单人兼职本地简报** | [BASE-CHARTMOGUL-MILESTONE] |

## 死亡与放弃

| 主题 | 量级结论 | 来源 |
|---|---|---|
| 发布队列死亡率 | PH 等队列一年后域名/产品死亡比例显著 | [BASE-PH-GRAVEYARD] |
| 本项目失败形态 | 固定成本极低 → 更可能是**放弃**而非现金耗尽 | 政策 + [BASE-PH-GRAVEYARD] |

## 退出

| 主题 | 量级结论 | 来源 |
|---|---|---|
| 利润倍数 | 盈利小型 SaaS 常按年净利润 ~3–4x 量级 | [EXIT-ACQUIRE-3.7X] |
| 倍数压缩 | 小型线上生意倍数存在压缩讨论 | [EXIT-EF-MULTIPLE] |
| 挂牌≠成交 | 上市漏斗显著；可售概率 < 1 | [EXIT-EF-FUNNEL] |

## 对本产品的解读规则

1. CorridorSignal 是**窄地理、低 ARPA、内容+轻 API** 混合体 → churn 假设应偏监控/newsletter 工具，而非高粘性企业套件。
2. TrustMRR / ChartMogul 样本选择偏差 → 模型涌现若低于基准是**预期**，不回头调参。
3. 原稿「胜率 9%–12%、ARPU=$300、CAC=$50、SOM=50 客户」不自动进入基线；须被本文件与 `sources.jsonl` 重新辩护或否决。
4. 零售分析 $1.68B–$12B 大盘**不是**成功概率输入。

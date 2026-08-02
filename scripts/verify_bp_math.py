"""确定性复算 need.txt 自报指标（轻量入口）。

完整闸门请运行：python scripts/verify_all.py
本脚本只复现原文末尾声明的口径，便于第三方快速核对。
"""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def cagr(m: float, years: float = 5.0) -> float:
    return m ** (1.0 / years) - 1.0 if m > 0 else -1.0


def kelly(p: float, b: float) -> float:
    return (p * b - (1 - p)) / b


def main() -> dict:
    roi5 = 10.00  # 第5年账面 ROI 1000%
    p_lo, p_hi = 0.09, 0.12
    p_mid = 0.5 * (p_lo + p_hi)
    b = 6.0
    m = 1 + roi5

    out = {
        "book_annualised_if_roi5_1000pct": cagr(m),
        "claimed_book_annualised": 0.70,
        "ev_loss_zero": p_mid * m,
        "ev_loss_breakeven": p_mid * m + (1 - p_mid) * 1.0,
        "risk_adj_annualised_zero": cagr(p_mid * m),
        "risk_adj_annualised_be": cagr(p_mid * m + (1 - p_mid)),
        "kelly_at_p_mid": kelly(p_mid, b),
        "kelly_at_p_low": kelly(p_lo, b),
        "kelly_at_p_high": kelly(p_hi, b),
        "kelly_breakeven_win_rate": 1.0 / (1.0 + b),
        "claimed_moic": 1.4,
        "claimed_risk_adj": 0.15,
        "bogus_cash_ev_moic": (800_000 * 0.12) / 100_000,
        "bogus_ev_winrate_times_payoff": p_mid * b,
        "note": (
            "自报账面年化 70% 与按 ROI5=1000% 复算约 61.54% 不一致；"
            "自报 MOIC 1.4x 与 800k×12%/100k=0.96x 互斥；"
            "胜率 9%-12% 整体低于 6:1 盈亏比的临界胜率约 14.29%，Kelly 全为负仓；"
            "详见 outputs/audit_original.json。"
            "完整报告校验：python scripts/verify_all.py"
        ),
    }
    path = ROOT / "outputs" / "bp_math_check.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print(f"\n已写出 {path}")
    return out


if __name__ == "__main__":
    main()

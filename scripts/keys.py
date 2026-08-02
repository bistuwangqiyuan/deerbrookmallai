"""开发期辅助脚本：打印 outputs/*.json 的键结构，便于核对图表与模板的取数路径。

只读工具，不产出任何进入报告的数字。
"""

from __future__ import annotations

import sys

from common import read_json

MAX_DEPTH = 3


def walk(node, prefix: str = "", depth: int = 0) -> None:
    if depth >= MAX_DEPTH:
        return
    if isinstance(node, dict):
        for k, v in node.items():
            path = f"{prefix}.{k}" if prefix else k
            if isinstance(v, dict):
                print(f"{'  ' * depth}{path}/  ({len(v)} keys)")
                walk(v, path, depth + 1)
            elif isinstance(v, list):
                kind = type(v[0]).__name__ if v else "empty"
                print(f"{'  ' * depth}{path}[]  len={len(v)} of {kind}")
                if v and isinstance(v[0], dict):
                    print(f"{'  ' * (depth + 1)}item keys: {sorted(v[0].keys())}")
            else:
                shown = v
                if isinstance(v, str) and len(v) > 60:
                    shown = v[:60] + "…"
                print(f"{'  ' * depth}{path} = {shown!r}")


if __name__ == "__main__":
    for name in sys.argv[1:] or ["monte_carlo"]:
        print(f"===== {name}.json")
        walk(read_json(name))
        print()

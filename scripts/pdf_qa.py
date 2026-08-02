"""PDF 版面质检：分页、越界、空页、缺字、矢量图检查，并渲染页面缩略图供人工复核。

依赖 PyMuPDF（fitz）。检查项：
1. 页数与页面尺寸是否为 A4；
2. 文本块是否越出可打印区域（右/下溢出 = 表格过宽或图表过大）；
3. 是否存在近乎空白页（分页规则失控的信号）；
4. CJK 字符是否可正常抽取（缺字时 Chrome 抽取结果会丢字或变成替换符）；
5. 图表是否以矢量方式绘制（页面 drawing 数量 > 0 且无位图占位）。

用法：
    python scripts/pdf_qa.py              # 仅质检
    python scripts/pdf_qa.py --render 1 5 9   # 额外渲染指定页为 PNG
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import fitz

ROOT = Path(__file__).resolve().parent.parent
PDF = ROOT / "report" / "商业机会挖掘与分析报告.pdf"
PREVIEW = ROOT / "outputs" / "pdf_preview"

A4_PT = (595.276, 841.89)
TOL_PT = 2.0
# report_style.py 中 @page margin 为 17mm 17mm 16mm 17mm，1mm = 2.8346pt
MARGIN_RIGHT_PT = 17 * 2.8346
MARGIN_BOTTOM_PT = 16 * 2.8346
MARGIN_TOP_PT = 17 * 2.8346
OVERFLOW_TOL_PT = 6.0

CJK = re.compile(r"[\u4e00-\u9fff]")


def check(doc: fitz.Document) -> list[str]:
    problems: list[str] = []

    for i, page in enumerate(doc, start=1):
        w, h = page.rect.width, page.rect.height
        if abs(w - A4_PT[0]) > TOL_PT or abs(h - A4_PT[1]) > TOL_PT:
            problems.append(f"P{i} 页面尺寸 {w:.0f}x{h:.0f}pt 非 A4")

    blank: list[int] = []
    overflow: list[str] = []
    for i, page in enumerate(doc, start=1):
        text = page.get_text("text").strip()
        drawings = len(page.get_drawings())
        if len(text) < 40 and drawings < 8:
            blank.append(i)
        right_limit = page.rect.width - MARGIN_RIGHT_PT + OVERFLOW_TOL_PT
        bottom_limit = page.rect.height - MARGIN_BOTTOM_PT + OVERFLOW_TOL_PT
        for block in page.get_text("blocks"):
            x0, y0, x1, y1 = block[:4]
            body = str(block[4]).strip()
            if not body:
                continue
            if x1 > right_limit:
                overflow.append(f"P{i} 右溢出 {x1 - right_limit + OVERFLOW_TOL_PT:.0f}pt：{body[:28]!r}")
            if y1 > bottom_limit:
                overflow.append(f"P{i} 下溢出 {y1 - bottom_limit + OVERFLOW_TOL_PT:.0f}pt：{body[:28]!r}")

    if blank:
        problems.append(f"近乎空白页 {len(blank)} 页：{blank[:12]}")
    problems.extend(overflow[:20])
    if len(overflow) > 20:
        problems.append(f"（另有 {len(overflow) - 20} 处溢出未列出）")

    full_text = "\n".join(page.get_text("text") for page in doc)
    n_cjk = len(CJK.findall(full_text))
    if n_cjk < 5000:
        problems.append(f"抽取到的中文字符仅 {n_cjk} 个，疑似缺字或字体未嵌入")
    if "\ufffd" in full_text or "\u25a1" in full_text:
        problems.append("文本中出现替换符/空心方块，存在缺字")

    n_images = sum(len(page.get_images(full=True)) for page in doc)
    n_drawings = sum(len(page.get_drawings()) for page in doc)
    if n_drawings < 200:
        problems.append(f"矢量绘制指令仅 {n_drawings} 条，图表可能未内联")
    if n_images > 0:
        problems.append(f"发现 {n_images} 个位图对象，图表应为矢量 SVG")

    fonts = {f[3] for page in doc for f in page.get_fonts(full=True)}
    if not fonts:
        problems.append("未检测到嵌入字体")

    print(f"页数 {doc.page_count}，中文字符 {n_cjk:,}，矢量指令 {n_drawings:,}，位图 {n_images}")
    print(f"嵌入字体 {len(fonts)} 种：{', '.join(sorted(fonts)[:6])}")

    # 尾部留白：正文结束位置离下边界过远，说明有整块（表格 / 图 / 卡片）被
    # break-inside: avoid 推到了下一页。这是版面质量问题而非错误，故只提示。
    tails = tail_gaps(doc)
    loose = [(n, r) for n, r in tails if r >= 0.25]
    if loose:
        print(f"尾部留白 ≥25% 的页面 {len(loose)} 处：" + "，".join(f"P{n}({r:.0%})" for n, r in loose))
    return problems


def tail_gaps(doc: fitz.Document) -> list[tuple[int, float]]:
    """返回每页 (页码, 尾部留白占正文高度比例)，跳过封面与末页。"""
    out: list[tuple[int, float]] = []
    for i, page in enumerate(doc, start=1):
        if i == 1 or i == doc.page_count:
            continue
        page_area = page.rect.width * page.rect.height
        bottoms = [b[3] for b in page.get_text("blocks") if str(b[4]).strip()]
        # 整页底色是 print_background 画出来的一块满版矩形，会把"内容底边"顶到页脚，
        # 必须排除，否则留白检查永远通不了报。
        bottoms += [
            d["rect"].y1
            for d in page.get_drawings()
            if d["rect"].get_area() < page_area * 0.7
        ]
        if not bottoms:
            continue
        bottom_limit = page.rect.height - MARGIN_BOTTOM_PT
        text_height = bottom_limit - MARGIN_TOP_PT
        out.append((i, max(0.0, (bottom_limit - max(bottoms)) / text_height)))
    return out


def render(doc: fitz.Document, pages: list[int]) -> None:
    PREVIEW.mkdir(parents=True, exist_ok=True)
    for n in pages:
        if not 1 <= n <= doc.page_count:
            continue
        pix = doc[n - 1].get_pixmap(dpi=110)
        out = PREVIEW / f"p{n:02d}.png"
        pix.save(out)
        print(f"  渲染 {out}")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--render", nargs="*", type=int, default=None)
    args = ap.parse_args()

    if not PDF.exists():
        print(f"缺少 {PDF}", file=sys.stderr)
        return 1

    doc = fitz.open(PDF)
    problems = check(doc)
    if args.render is not None:
        render(doc, args.render or list(range(1, doc.page_count + 1)))

    if problems:
        print(f"\n发现 {len(problems)} 个版面问题：")
        for p in problems:
            print(f"  ✗ {p}")
        return 1
    print("\n版面质检通过")
    return 0


if __name__ == "__main__":
    sys.exit(main())

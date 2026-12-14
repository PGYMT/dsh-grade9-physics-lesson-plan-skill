#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把教案 md 里的 board 围栏渲染成板书 PNG（黑板风，纯 Pillow）。

用法：
  python build_board_png.py <md文件> [输出目录]
  from build_board_png import render_boards; render_boards(md, out_dir) -> [{path,width,height}]

依赖 Pillow：优先系统 Pillow；没有就把同目录 vendor/ 下的 pillow-*.whl 解压到 vendor/_libs 再用。
布局：左板｜课件屏（2 倍板宽）｜右板（1:2:1）；行首每两级空格右移 24 px；板头只画「左板／右板」。
时序：板书行首「+ 」＝课堂当场生成（块内左侧画淡黄虚线竖条）；「- 」或不写＝课前预写。
字体：优先 Windows 字体目录的 simkai.ttf（正文）与 simhei.ttf（标题）；找不到退回 DejaVu。
"""
from __future__ import annotations
import os, re, sys, glob, zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
FENCE = chr(96) * 3

BG = (31, 45, 38)
CHALK = (240, 240, 230)
RED = (255, 125, 115)
YELLOW = (255, 214, 102)


def _vendor_dirs():
    """Pillow wheel 候选目录：先本脚本旁 vendor/，再旧的 工具与方案/教程与脚本/vendor。"""
    cands = [os.path.join(HERE, "vendor")]
    legacy = os.environ.get("JIAOAN_VENDOR_DIR") or \
        "D:/dsh-workspace/DSH工作台/工具与方案/教程与脚本/vendor"
    if legacy not in cands:
        cands.append(legacy)
    return cands


def _pillow():
    try:
        from PIL import Image, ImageDraw, ImageFont
        return Image, ImageDraw, ImageFont
    except Exception:
        pass
    tag = "cp%d%d" % sys.version_info[:2]
    for vendor in _vendor_dirs():
        libs = os.path.join(vendor, "_libs")
        if os.path.isdir(libs):
            if libs not in sys.path:
                sys.path.insert(0, libs)
            try:
                from PIL import Image, ImageDraw, ImageFont
                return Image, ImageDraw, ImageFont
            except Exception:
                continue
        whls = sorted(glob.glob(os.path.join(vendor, "pillow-*.whl")))
        pick = [w for w in whls if tag in os.path.basename(w)] or \
               [w for w in whls if "py3-none-any" in os.path.basename(w)]
        if not pick:
            continue
        os.makedirs(libs, exist_ok=True)
        with zipfile.ZipFile(pick[0]) as z:
            z.extractall(libs)
        if libs not in sys.path:
            sys.path.insert(0, libs)
        from PIL import Image, ImageDraw, ImageFont
        return Image, ImageDraw, ImageFont
    raise RuntimeError(
        "Pillow 不可用：系统未装 Pillow，vendor/ 里也没有匹配当前解释器（%s）的 wheel。"
        "请运行 pip install pillow，或把 pillow-*-%s-*.whl 放进本脚本旁的 vendor/。" % (tag, tag))


KAI = ["C:/Windows/Fonts/simkai.ttf",
       "/mnt/c/Windows/Fonts/simkai.ttf",
       "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
       "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"]
HEI = ["C:/Windows/Fonts/simhei.ttf",
       "C:/Windows/Fonts/msyh.ttc",
       "/mnt/c/Windows/Fonts/simhei.ttf",
       "/mnt/c/Windows/Fonts/msyh.ttc",
       "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
       "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"]


def _font(ImageFont, paths, size):
    for p in paths:
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size)
            except Exception:
                continue
    return ImageFont.load_default()


FENCE_RE = re.compile("^[ ]*" + FENCE + "board[ ]*$")
TOKEN = re.compile("[{]红[|]([^}]*)[}]|[{]圈[|]([^}]*)[}]|[{]下[|]([^}]*)[}]|[{]框[|]([^}]*)[}]|[{]括号[|]([^}]*)[}]|(_{3,})")


GEN_RE = re.compile(r"^(\s*)([+\-])\s+(.*)$")


def split_gen(line):
    """拆行首时序标记：返回 (正文, gen)。gen=True＝课堂当场生成（行首 + ），- 或不写＝课前预写。

    缩进空格原样保留在正文前面，标记本身不进板面。
    """
    m = GEN_RE.match(line)
    if m:
        return m.group(1) + m.group(3), m.group(2) == "+"
    return line, False


def split_blocks(md):
    blocks = []
    cur = None
    for ln in md.splitlines():
        if cur is None:
            if FENCE_RE.match(ln):
                cur = []
            continue
        if ln.strip().startswith(FENCE):
            blocks.append(cur)
            cur = None
        else:
            cur.append(ln)
    if cur is not None:
        blocks.append(cur)
    return blocks


def parse_block(block):
    title = []
    panels = []
    cur = None
    for ln in block:
        s = ln.rstrip()
        if not s.strip():
            continue
        if s.startswith("## "):
            cur = {"head": s[3:].strip(), "lines": [], "gen": []}
            panels.append(cur)
        elif s.startswith("# "):
            title.append(s[2:].strip())
        else:
            if cur is None:
                cur = {"head": "", "lines": [], "gen": []}
                panels.append(cur)
            text, gen = split_gen(s)
            cur["lines"].append(text)
            cur["gen"].append(gen)
    return {"title": "   ".join(title), "panels": panels}


def segs(line):
    out = []
    pos = 0
    for m in TOKEN.finditer(line):
        if m.start() > pos:
            out.append(("t", line[pos:m.start()]))
        if m.group(1) is not None:
            out.append(("red", m.group(1)))
        elif m.group(2) is not None:
            out.append(("cir", m.group(2)))
        elif m.group(3) is not None:
            out.append(("und", m.group(3)))
        elif m.group(4) is not None:
            out.append(("box", m.group(4)))
        elif m.group(5) is not None:
            out.append(("t", m.group(5)))
        else:
            out.append(("blank", ""))
        pos = m.end()
    if pos < len(line):
        out.append(("t", line[pos:]))
    return out


def _line_width(d, line, font):
    w = 0.0
    for typ, txt in segs(line):
        if typ == "blank":
            w += 101
        else:
            w += d.textlength(txt, font=font)
    return w


def _draw_line(d, x, y, line, font):
    fs = getattr(font, "size", 25)
    for typ, txt in segs(line):
        if typ == "blank":
            d.line((x, y + fs + 4, x + 95, y + fs + 4), fill=YELLOW, width=3)
            x += 101
            continue
        w = d.textlength(txt, font=font)
        color = RED if typ == "red" else CHALK
        d.text((x, y), txt, font=font, fill=color)
        if typ == "und":
            d.line((x, y + fs + 4, x + w, y + fs + 4), fill=YELLOW, width=3)
        elif typ == "cir":
            d.ellipse((x - 7, y - 5, x + w + 7, y + fs + 7), outline=RED, width=3)
        elif typ == "box":
            d.rectangle((x - 8, y - 6, x + w + 8, y + fs + 6), outline=CHALK, width=2)
        x += w
    return x


IMG_RE = re.compile(r"^\[图[：:]\s*(.+?)\]$")
CELL_MAX = 8
TABLE_MAX = 6
TH = 40                        # 表格每行高


def is_table_row(line):
    s = line.strip()
    return len(s) > 1 and s.startswith("|") and s.endswith("|")


def table_cells(line):
    return [c.strip() for c in line.strip().strip("|").split("|")]


def col_widths(d, rows, font, pad=26):
    n = max([len(r) for r in rows] or [1])
    w = [0.0] * n
    for r in rows:
        for i, c in enumerate(r):
            w[i] = max(w[i], d.textlength(c, font=font))
    return [max(60, int(x) + pad) for x in w]


def panel_flow(lines, gens=None):
    """把每块的内容折成渲染项 (kind, 值, gen)：行／图位（3 行高）／表格（整表算一项）。"""
    gens = list(gens or [])
    if len(gens) < len(lines):
        gens += [False] * (len(lines) - len(gens))
    items = []
    i = 0
    n = len(lines)
    while i < n:
        ln = lines[i]
        m = IMG_RE.match(ln.strip())
        if m:
            items.append(("img", m.group(1).strip(), gens[i]))
            i += 1
            continue
        if is_table_row(ln):
            rows, g = [], False
            while i < n and is_table_row(lines[i]):
                g = g or gens[i]
                rows.append(table_cells(lines[i]))
                i += 1
            items.append(("tab", rows, g))
            continue
        items.append(("line", ln, gens[i]))
        i += 1
    return items


def _draw_img(d, x0, y0, x1, y1, text, font):
    _dashed_rect(d, x0, y0, x1, y1, (198, 202, 196))
    tw = d.textlength(text, font=font)
    d.text((x0 + max(12, (x1 - x0 - tw) / 2), (y0 + y1) / 2 - 12), text, font=font,
           fill=(150, 156, 150))


def _draw_table(d, x, y, rows, font, line_color=(115, 125, 115)):
    ws = col_widths(d, rows, font)
    tw = sum(ws)
    for r, cells in enumerate(rows):
        cx = x
        for i, c in enumerate(cells):
            if i < len(ws):
                d.text((cx + 12, y + r * TH + 8), c, font=font,
                       fill=(246, 235, 150) if r == 0 else CHALK)
                cx += ws[i]
        d.line((x, y + (r + 1) * TH, x + tw, y + (r + 1) * TH), fill=line_color, width=2)
    d.line((x, y, x, y + len(rows) * TH), fill=line_color, width=2)
    cx = x
    for w in ws[:-1]:
        cx += w
        d.line((cx, y, cx, y + len(rows) * TH), fill=line_color, width=2)
    d.line((x + tw, y, x + tw, y + len(rows) * TH), fill=line_color, width=2)


def _dashed_vline(d, x, y0, y1, color, dash=8, space=6, width=3):
    """课堂当场生成的行：沿块内左侧画淡黄虚线竖条。"""
    y = int(y0)
    while y < y1:
        d.line((x, y, x, min(y + dash, y1)), fill=color, width=width)
        y += dash + space


def line_indent(line):
    """行首空格 ÷ 2：两级空格算一级缩进，渲染时右移 24 px。"""
    return (len(line) - len(line.lstrip(" "))) // 2


def head_label(head):
    """板标题给老师看的名字：板1→左板、板2→右板；括号里的（主板）（副板）不画。"""
    s = re.sub(r"[（(][^）)]*[）)]", "", head).strip()
    if s in ("板1", "板 1"):
        return "左板"
    if s in ("板2", "板 2"):
        return "右板"
    return s


def _dashed_rect(d, x0, y0, x1, y1, color, dash=10, space=8, width=2):
    """虚线空框：只有一块板时，右槽留位给人看。"""
    x0, y0, x1, y1 = int(x0), int(y0), int(x1), int(y1)
    x = x0
    while x < x1:
        d.line((x, y0, min(x + dash, x1), y0), fill=color, width=width)
        d.line((x, y1, min(x + dash, x1), y1), fill=color, width=width)
        x += dash + space
    y = y0
    while y < y1:
        d.line((x0, y, x0, min(y + dash, y1)), fill=color, width=width)
        d.line((x1, y, x1, min(y + dash, y1)), fill=color, width=width)
        y += dash + space


def render_block(Image, ImageDraw, ImageFont, blk, out_path):
    title = blk["title"]
    panels = blk["panels"]
    ft = _font(ImageFont, HEI, 30)
    fh = _font(ImageFont, HEI, 26)
    fh18 = _font(ImageFont, HEI, 18)
    fb = _font(ImageFont, KAI, 25)
    body_lh = 44
    head_h = 52
    pad = 26
    gap = 24
    margin = 28
    metric = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    IND = 24                      # 每级缩进右移的像素
    SCREEN_FILL = (231, 234, 236)
    SCREEN_LINE = (176, 182, 188)
    SCREEN_TEXT = (128, 134, 140)
    DASH = (198, 202, 196)
    GEN_BAR = (214, 200, 130)     # 课堂当场生成的淡黄虚线

    for p in panels:
        p["flow"] = panel_flow(p["lines"], p.get("gen"))

    def _item_h(it):
        kind, val = it[0], it[1]
        if kind == "img":
            return 3 * body_lh
        if kind == "tab":
            return len(val) * TH + 10
        return body_lh

    def _item_w(it):
        kind, val = it[0], it[1]
        if kind == "img":
            return 260
        if kind == "tab":
            return sum(col_widths(metric, val, fb))
        return _line_width(metric, val.strip(), fb) + line_indent(val) * IND

    def _panel_w(p):
        return max([_item_w(it) for it in p["flow"]] or [0])

    pw = 340
    for p in panels:
        pw = max(pw, int(_panel_w(p) + pad * 2))
    title_w = metric.textlength(title, font=ft) if title else 0
    left_x = margin
    screen_x0 = margin + pw + gap
    right_x = screen_x0 + 2 * pw + gap
    W = int(max(right_x + pw + margin, title_w + margin * 2 + 40, 900))
    rows = (len(panels) + 1) // 2
    ph = max([head_h + sum(_item_h(it) for it in p["flow"]) + pad for p in panels] or [200])
    top = margin + (58 if title else 0)
    H = int(top + rows * ph + (rows - 1) * gap + margin)
    img = Image.new("RGB", (W, H), (255, 255, 255))
    d = ImageDraw.Draw(img)
    if title:
        d.rounded_rectangle((margin, margin, W - margin, margin + 50), radius=8, fill=BG)
        d.text((margin + 24, margin + 9), title, font=ft, fill=(255, 255, 245))
    # 中间是课件屏：2 倍板宽，浅灰，不写字
    d.rounded_rectangle((screen_x0, top, right_x - gap, top + ph), radius=10,
                        fill=SCREEN_FILL, outline=SCREEN_LINE, width=2)
    label = "课件屏（不写字）"
    lw = metric.textlength(label, font=fh)
    d.text((screen_x0 + (2 * pw - lw) / 2, top + ph / 2 - 18), label, font=fh, fill=SCREEN_TEXT)
    for i, p in enumerate(panels):
        r = i // 2
        x = right_x if i % 2 else left_x
        y = top + r * (ph + gap)
        d.rounded_rectangle((x, y, x + pw, y + ph), radius=8, fill=BG, outline=(150, 150, 140), width=2)
        d.text((x + 22, y + 14), head_label(p["head"]), font=fh18, fill=(176, 184, 176))
        d.line((x + 20, y + head_h - 4, x + pw - 20, y + head_h - 4), fill=(115, 125, 115), width=1)
        yy = y + head_h + 6
        for it in p["flow"]:
            kind, val = it[0], it[1]
            hh = _item_h(it)
            if it[2]:
                _dashed_vline(d, x + 9, yy - 6, yy + hh - 10, GEN_BAR)
            if kind == "img":
                _draw_img(d, x + 22, yy, x + pw - 22, yy + 3 * body_lh - 12, "图：" + val, fh18)
            elif kind == "tab":
                _draw_table(d, x + 22, yy, val, fb)
            else:
                _draw_line(d, x + 22 + line_indent(val) * IND, yy, val.strip(), fb)
            yy += hh
    if len(panels) == 1:
        _dashed_rect(d, right_x, top, right_x + pw, top + ph, DASH)
    img.save(out_path)
    return {"path": out_path, "width": img.size[0], "height": img.size[1]}


def render_boards(md_path, out_dir=None):
    Image, ImageDraw, ImageFont = _pillow()
    md = open(md_path, encoding="utf-8").read()
    blocks = split_blocks(md)
    if not blocks:
        return []
    if out_dir is None:
        out_dir = os.path.join(os.path.dirname(os.path.abspath(md_path)), "板书图")
    os.makedirs(out_dir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(md_path))[0]
    out = []
    for i, b in enumerate(blocks):
        blk = parse_block(b)
        if not blk["panels"]:
            continue
        name = stem + "-板书.png" if len(blocks) == 1 else stem + "-板书" + str(i + 1) + ".png"
        out.append(render_block(Image, ImageDraw, ImageFont, blk, os.path.join(out_dir, name)))
    return out


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法：python build_board_png.py <md文件> [输出目录]")
        raise SystemExit(1)
    if not os.path.isfile(sys.argv[1]):
        print("错误：找不到 md 文件：%s\n用法：python build_board_png.py <md文件> [输出目录]" % sys.argv[1])
        raise SystemExit(1)
    outdir = sys.argv[2] if len(sys.argv) > 2 else None
    for r in render_boards(sys.argv[1], outdir):
        print("OK", r["path"], r["width"], "x", r["height"])

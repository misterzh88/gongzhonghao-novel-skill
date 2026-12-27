#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
cover_overlay.py — 章节封面确定性叠字（移植自 cover_bridge.py）

修两个断点：
  1 生图模型多出 2354x1002 等大图，缩放居中裁切到精确 900x383，不拉伸变形
  2 汉字渲染不稳，标题改由本机 simhei 确定性叠字，不依赖模型画字

只叠两类文字：章节标题（居中安全区）+ 右上角小字「书名・章节号」（可选）。
字体字号可追溯，输出 sidecar JSON 供校验。

依赖：Pillow。字体 simhei.ttf，缺失回退 msyh.ttc。

用法：
  python cover_overlay.py --image raw.jpg --title "最强钩子六字" --out 01/00-章节封面.jpg
  python cover_overlay.py --image raw.jpg --title "某某" --book "书名" --chapter 1 --out ...
  python cover_overlay.py --selftest
"""
import argparse
import json
import os
import sys
import tempfile

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("缺少 Pillow，执行 python -m pip install Pillow", file=sys.stderr)
    sys.exit(3)

CHAPTER_SIZE = (900, 383)
FONT_CANDIDATES = [
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\msyhbd.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]
SAFE_MARGIN_RATIO = 0.08
BOX_H_RATIO = 0.30
TITLE_Y_RATIO = 0.50  # 2026-12-13 修正：原 0.28 压住人物面部，改垂直居中安全区
MAX_LINES = 2
MAX_FONT_RATIO = 0.34
MIN_FONT_PX = 16
PLATE_ALPHA = 110
CORNER_RATIO = 0.022
CORNER_MARGIN_RATIO = 0.03


def resolve_font():
    for p in FONT_CANDIDATES:
        if os.path.isfile(p):
            return p
    return None


def fit_text(draw, title, font_path, box_w, box_h):
    size = max(MIN_FONT_PX, int(box_h * MAX_FONT_RATIO))
    while size >= MIN_FONT_PX:
        font = ImageFont.truetype(font_path, size)
        lines, cur = [], ""
        for ch in title:
            trial = cur + ch
            w = draw.textbbox((0, 0), trial, font=font)[2]
            if w <= box_w or not cur:
                cur = trial
            else:
                lines.append(cur)
                cur = ch
        if cur:
            lines.append(cur)
        if len(lines) <= MAX_LINES:
            line_h = int(size * 1.25)
            if len(lines) * line_h <= box_h:
                return size, lines
        size -= 1
    font = ImageFont.truetype(font_path, MIN_FONT_PX)
    return MIN_FONT_PX, [title[:10]]


def crop_center(src, target):
    tw, th = target
    sw, sh = src.size
    scale = max(tw / sw, th / sh)
    nw, nh = max(tw, int(sw * scale)), max(th, int(sh * scale))
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    left, top = (nw - tw) // 2, (nh - th) // 2
    return resized.crop((left, top, left + tw, top + th)).convert("RGBA")


def overlay(image_path, title, font_path, book=None, chapter=None, title_y_ratio=TITLE_Y_RATIO, no_corner=False):
    tw, th = CHAPTER_SIZE
    with Image.open(image_path) as im:
        canvas = crop_center(im.convert("RGB"), CHAPTER_SIZE)

    draw = ImageDraw.Draw(canvas)
    margin = int(tw * SAFE_MARGIN_RATIO)
    box_w = tw - 2 * margin
    box_h = int(th * BOX_H_RATIO)
    font_size, lines = fit_text(draw, title, font_path, box_w, box_h)
    font = ImageFont.truetype(font_path, font_size)
    line_h = int(font_size * 1.25)
    total_h = line_h * len(lines)
    y0 = int(th * title_y_ratio) - total_h // 2  # 按文字块中心对齐指定比例
    y0 = max(0, min(y0, th - total_h))  # 钳制，防止文字块溢出画面

    widths = [draw.textbbox((0, 0), ln, font=font)[2] for ln in lines]
    plate_w = max(widths) + 2 * font_size
    plate_h = total_h + font_size // 2
    plate_x0 = (tw - plate_w) // 2
    plate_y0 = y0 - font_size // 4

    plate = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    pd = ImageDraw.Draw(plate)
    pd.rounded_rectangle(
        [plate_x0, plate_y0, plate_x0 + plate_w, plate_y0 + plate_h],
        radius=max(4, font_size // 4), fill=(0, 0, 0, PLATE_ALPHA),
    )
    canvas = Image.alpha_composite(canvas, plate)
    draw = ImageDraw.Draw(canvas)
    for i, ln in enumerate(lines):
        w = draw.textbbox((0, 0), ln, font=font)[2]
        draw.text(((tw - w) // 2, y0 + i * line_h), ln, font=font, fill=(255, 255, 255, 255))

    corner_text = ""
    if book and chapter is not None and not no_corner:
        # 分隔符用 U+00B7 中点：simhei 不含 U+30FB「・」，会渲染成方块
        corner_text = f"{book}·第{chapter}章"
        csize = max(12, int(tw * CORNER_RATIO))
        cfont = ImageFont.truetype(font_path, csize)
        cb = draw.textbbox((0, 0), corner_text, font=cfont)
        # 书名长时自动收窄，最多占画面宽度 38%，防止压住人物
        while (cb[2] - cb[0]) > tw * 0.38 and csize > 12:
            csize -= 1
            cfont = ImageFont.truetype(font_path, csize)
            cb = draw.textbbox((0, 0), corner_text, font=cfont)
        cw, ch = cb[2] - cb[0], cb[3] - cb[1]
        cx = tw - cw - int(tw * CORNER_MARGIN_RATIO)
        cy = int(th * CORNER_MARGIN_RATIO)
        pad = max(4, csize // 3)
        cplate = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
        cpd = ImageDraw.Draw(cplate)
        cpd.rounded_rectangle(
            [cx - pad, cy - pad, cx + cw + pad, cy + ch + pad * 2],
            radius=max(3, csize // 4), fill=(0, 0, 0, 120),
        )
        canvas = Image.alpha_composite(canvas, cplate)
        draw = ImageDraw.Draw(canvas)
        draw.text((cx, cy), corner_text, font=cfont, fill=(255, 255, 255, 255))

    meta = {
        "title": title, "size": [tw, th],
        "font": os.path.basename(font_path), "font_size": font_size,
        "lines": lines, "corner_text": corner_text,
        "title_y_ratio": title_y_ratio, "plate_alpha": PLATE_ALPHA,
        "source": os.path.abspath(image_path),
    }
    return canvas.convert("RGB"), meta


def selftest():
    fails = []
    fp = resolve_font()
    if not fp:
        print("selftest 失败：系统无可用中文字体", flush=True)
        return 1
    with tempfile.TemporaryDirectory() as td:
        raw = os.path.join(td, "raw.png")
        Image.new("RGB", (2354, 1002), (80, 120, 160)).save(raw)
        img, meta = overlay(raw, "最强钩子", fp, "书名", 3)
        if img.size != CHAPTER_SIZE:
            fails.append(f"尺寸 {img.size}，期望 {CHAPTER_SIZE}")
        if meta["title"] != "最强钩子" or "最强钩子" not in "".join(meta["lines"]):
            fails.append("标题未进元数据")
        if meta["corner_text"] != "书名·第3章":
            fails.append("右上角小字缺失或分隔符错误")
        _, nc = overlay(raw, "最强钩子", fp, "书名", 3, no_corner=True)
        if nc["corner_text"] != "":
            fails.append("--no-corner 未生效")
        long_raw = os.path.join(td, "long.png")
        Image.new("RGB", (900, 383), (60, 60, 60)).save(long_raw)
        _, lm = overlay(long_raw, "一个非常非常非常长的章节标题需要缩小字号并折行", fp)
        if len(lm["lines"]) > MAX_LINES:
            fails.append("长标题折行超过两行")
        if lm["font_size"] < MIN_FONT_PX:
            fails.append("长标题字号低于下限")
    if fails:
        print("cover_overlay selftest 失败：", flush=True)
        for f in fails:
            print("  -", f, flush=True)
        return 1
    print(f"cover_overlay selftest 通过：900x383 精确裁切、标题叠字、右上角小字、长标题折行，字体 {os.path.basename(fp)}", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser(description="章节封面确定性叠字 900x383")
    ap.add_argument("--image", help="生图原图")
    ap.add_argument("--title", help="章节标题，6-10 字最强钩子")
    ap.add_argument("--book", help="书名，用于右上角小字")
    ap.add_argument("--chapter", help="章节号，用于右上角小字")
    ap.add_argument("--out", help="输出路径，通常为 NN/00-章节封面.jpg")
    ap.add_argument("--font", help="字体路径，缺省自动探测")
    ap.add_argument("--title-y", type=float, default=TITLE_Y_RATIO,
                    help="标题垂直位置比例，0.0 顶部 1.0 底部，默认 0.5 居中")
    ap.add_argument("--no-corner", action="store_true",
                    help="不叠右上角「书名·第N章」小字，人物占右上时用")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        sys.exit(selftest())
    if not args.image or not args.title or not args.out:
        ap.error("--image / --title / --out 必填（或用 --selftest）")
    if not os.path.isfile(args.image):
        print(f"原图不存在 {args.image}", file=sys.stderr)
        sys.exit(2)
    fp = args.font or resolve_font()
    if not fp or not os.path.isfile(fp):
        print("无可用字体，传 --font 指定中文字体路径", file=sys.stderr)
        sys.exit(3)

    img, meta = overlay(args.image, args.title, fp, args.book, args.chapter, args.title_y, args.no_corner)
    out_dir = os.path.dirname(os.path.abspath(args.out))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    img.save(args.out, quality=90)
    meta["output"] = os.path.abspath(args.out)
    sidecar = os.path.splitext(args.out)[0] + ".overlay.json"
    with open(sidecar, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    print(f"章节封面 {args.out} 900x383，标题「{args.title}」已叠字，字号 {meta['font_size']}，记录 {sidecar}", flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

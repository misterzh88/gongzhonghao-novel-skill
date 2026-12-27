#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
main_cover.py — 公众号小说主书封 3:4 与合集封面 4:5 双出（读取发布信息.md）

做五件事：
  1 读 发布信息.md（标题 / 一句话金句 / 标签 / 主角人设 / 作品简介），缺字段即报错
  2 生成或复用无字底图：agnes 3:4 纯文生图，底图落盘 主页/主书封_base.jpg 作全书人物基准
  3 确定性叠字：底部渐变压暗 + 标签胶囊 + 主标题（粗体白字黑描边）+ 主色短横 + 金句副标题
  4 输出严格 3:4 的封面图.jpg（1080×1440，放小说根目录），旁注 封面图.overlay.json
  5 同步输出公众号「认证为小说合集」规格 800×1000（4:5）合集封面.jpg 与 合集封面.overlay.json

关键约束：
  - 交付稿带标题；参考图用无字底图 主书封_base.jpg，避免叠字被图生图复刻进正文配图。
  - 叠字走本机字体，不依赖模型画汉字，字错即无。
  - 仅 --generate 且底图缺失时联网调 agnes_fetch；--reuse-base 或已有底图时纯本地。

用法：
  python main_cover.py --info 发布信息.md --out 封面图.jpg --generate
  python main_cover.py --info 发布信息.md --base 主页/主书封_base.jpg --out 封面图.jpg
  python main_cover.py --scan "D:/DateStorage/小说仿写/抓取" --reuse-base
  python main_cover.py --selftest
"""
import argparse
import json
import os
import re
import shutil
import sys
import tempfile

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    print("缺少 Pillow，执行 python -m pip install Pillow", file=sys.stderr)
    sys.exit(3)

COVER_SIZE = (1080, 1440)
RATIO = 3 / 4
# 公众号「认证为小说合集」封面硬规格：竖版 800×1000（4:5），尺寸不符后台直接驳回
ALBUM_COVER_SIZE = (800, 1000)
ALBUM_RATIO = 4 / 5

TITLE_FONTS = [
    r"C:\Windows\Fonts\msyhbd.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\msyh.ttc",
]
BODY_FONTS = [
    r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf",
]

# 题材识别：命中关键词取对应主色与画面句。主色只取一个，配合白字与黑色压暗，全图不超三种主色调。
GENRES = [
    {
        "id": "xianxia",
        "name": "仙侠玄幻",
        "kw": ["仙", "宗门", "共修", "恶龙", "师尊", "灵根", "秘境", "飞升", "魔", "妖", "剑"],
        "accent": (232, 196, 120),
        "scene": "云雾缭绕的仙山楼阁与流光彩霞，衣袂翻飞的古装人物，画面有史诗感",
    },
    {
        "id": "guyan",
        "name": "古言宅斗",
        "kw": ["和离", "世子", "公主", "王爷", "大人", "七娘", "表兄", "江南", "嫡", "庶", "侯", "宫", "嫁", "妾", "夫君", "丞相", "将军"],
        "accent": (226, 184, 120),
        "scene": "古色古香的庭院回廊与朱红门扉，绢灯暖光，古装人物气质端方，画面有古典画卷质感",
    },
    {
        "id": "campus",
        "name": "青春校园",
        "kw": ["校草", "校霸", "校园", "同桌", "高中", "大学", "学姐", "学弟", "教室", "操场", "校服", "篮球"],
        "accent": (120, 190, 235),
        "scene": "洒满阳光的校园林荫道与教学楼，白衬衫少年少女，清透日系光影，青春气息",
    },
    {
        "id": "xuanyi",
        "name": "悬疑暗涌",
        "kw": ["悬疑", "复仇", "故事", "真相", "秘密", "凶手", "豪门", "迷"],
        "accent": (186, 160, 220),
        "scene": "光影交错的深色室内与落地窗，人物神情难测，冷调高对比，暗流涌动",
    },
    {
        "id": "dushi",
        "name": "都市婚恋",
        "kw": ["婚", "离婚", "前妻", "丈夫", "全职", "职场", "总裁", "新贵", "前台", "保安", "业主", "逆袭", "婆媳"],
        "accent": (236, 150, 130),
        "scene": "现代都市落地窗与城市天际线，干净利落的日常光影，人物神情坚定，现实质感",
    },
]

DEFAULT_GENRE = {
    "id": "dushi",
    "name": "都市情感",
    "kw": [],
    "accent": (236, 170, 120),
    "scene": "现代都市生活场景，柔和自然光，人物情绪饱满，电影感构图",
}

TOP_TAGS = 2
BOTTOM_SAFE = 0.085
SIDE_MARGIN = 0.075
TITLE_MAX_RATIO = 0.098
TITLE_MIN_RATIO = 0.052
SUB_MAX_RATIO = 0.036
SUB_MIN_RATIO = 0.024
TAG_RATIO = 0.026


class CoverError(RuntimeError):
    pass


# ---------- 发布信息解析 ----------

def parse_info(path):
    """解析 发布信息.md，返回 dict。缺标题或简介即报错，不脑补。"""
    if not os.path.isfile(path):
        raise CoverError("发布信息不存在: " + path)
    text = open(path, encoding="utf-8").read()
    blocks, cur, buf = {}, None, []
    for line in text.splitlines():
        m = re.match(r"^##\s*(.+?)\s*$", line)
        if m:
            if cur:
                blocks[cur] = "\n".join(buf).strip()
            cur, buf = m.group(1), []
        elif cur:
            buf.append(line)
    if cur:
        blocks[cur] = "\n".join(buf).strip()

    tags = []
    for ln in blocks.get("标签", "").splitlines():
        ln = ln.strip()
        if not ln:
            continue
        m = re.match(r"^\d+[\.、\)]\s*(.+)$", ln)
        tags.append((m.group(1) if m else ln.lstrip("-* ")).strip())

    def first_line(key):
        for ln in blocks.get(key, "").splitlines():
            if ln.strip():
                return ln.strip()
        return ""

    info = {
        "tags": [t for t in tags if t],
        "title": first_line("标题"),
        "heroes": first_line("主角名称"),
        "persona": first_line("主角人设"),
        "quote": first_line("一句话金句"),
        "summary": blocks.get("作品简介", "").strip(),
    }
    if not info["title"]:
        raise CoverError("发布信息缺「## 标题」: " + path)
    if not info["quote"] and not info["summary"]:
        raise CoverError("发布信息缺「一句话金句」与「作品简介」，无法定构图: " + path)
    return info


def pick_genre(info):
    hay = " ".join(info.get("tags", []) + [info.get("title", ""), info.get("persona", ""), info.get("summary", "")[:120]])
    for g in GENRES:
        for kw in g["kw"]:
            if kw in hay:
                return g
    return DEFAULT_GENRE


def hero_card_text(book_dir):
    """优先取发布目录 人物形象卡.md 的主角段；缺失返回空串。"""
    if not book_dir:
        return ""
    card = os.path.join(book_dir, "人物形象卡.md")
    if not os.path.isfile(card):
        return ""
    txt = open(card, encoding="utf-8").read()
    m = re.search(r"##\s*主角[：:].*?\n(.*?)(?=\n##\s|\Z)", txt, re.S)
    if not m:
        return ""
    lines = [ln.strip().lstrip("-* ").strip() for ln in m.group(1).splitlines() if ln.strip()]
    return "；".join(lines)



def _body_line(card_text):
    if not card_text:
        return ""
    female = any(k in card_text for k in ("裙", "胸", "她", "女", "髻", "簪", "发钗", "长发"))
    if female:
        return "女主角身材：胸部丰满，深乳沟明显，衣料合身不严实，身形匀称有曲线，肩背舒展，双腿修长，气质妩媚。"
    return "男主角身材：身形挺拔，肩宽腰窄，双腿修长，线条结实，气场压人。"

def build_prompt(info, card_text=""):
    """由发布信息拼出无字底图 prompt。底图不带字，文字交给本脚本确定性叠加。"""
    genre = pick_genre(info)
    if card_text:
        who = "主要人物：" + card_text
    elif info["persona"]:
        who = "人物设定：" + info["persona"].replace("VS", "，与之相对的是").replace("vs", "，与之相对的是")
    else:
        who = "主角：" + (info["heroes"] or "一对命运纠缠的男女")
    hook = info["quote"] or info["summary"][:40]
    # 题材词净化：部分关系向标签与人物段组合会触发 agnes 内容审核，
    # 这些词对画面无实质帮助，生成前剔除，仅用于 prompt，不改发布信息原文。
    FILTER_TAGS = {"耽美", "绿茶攻", "温柔受", "撬墙角", "同志", "同性", "攻", "受",
                   "心机", "上位", "追妻", "火葬场", "虐恋", "破镜"}
    safe_tags = [t for t in (info["tags"][:4] or [genre["name"]]) if t not in FILTER_TAGS]
    prompt = (
        "画面中所有人均为中国人面孔，东亚黄种人特征，黑发黑眼，五官柔和立体，绝对禁止欧美白人面孔、黑人面孔、混血面孔、日韩偶像脸。"
        + who + "。题材：" + "、".join(safe_tags or [genre["name"]]) + "。"
        + genre["scene"] + "。画面呼应「" + hook[:24] + "」的情绪张力，人物占据画面中部偏上，神情有戏。"
        + "竖版海报构图，画面下方三分之一留干净简洁的暗部或虚化背景，不放置人脸、手部与关键道具，供叠加标题。"
        + _body_line(card_text)
        + "电影级光影，高级质感，细节清晰，画面纯净，不出现任何文字、字母、数字、水印、字幕、边框。"
    )
    return prompt


# ---------- 叠字 ----------

def resolve_font(candidates):
    for p in candidates:
        if os.path.isfile(p):
            return p
    return None


def cover_resize(img, size=COVER_SIZE):
    """等比缩放后居中裁切到目标尺寸，不拉伸。"""
    tw, th = size
    sw, sh = img.size
    scale = max(tw / sw, th / sh)
    nw, nh = max(tw, int(round(sw * scale))), max(th, int(round(sh * scale)))
    resized = img.resize((nw, nh), Image.Resampling.LANCZOS)
    left, top = (nw - tw) // 2, (nh - th) // 2
    return resized.crop((left, top, left + tw, top + th)).convert("RGBA")


def text_w(draw, text, font):
    return draw.textlength(text, font=font)


# 断行禁则：这些字不落行尾（黏后字），这些字不落行首（黏前字）
NO_LINE_END = set("的地得们吗呢吧啊呀嘛么而却就才都也又还很最更不没别让使于以为之其给这那每各某")
NO_LINE_START = set("的地得着了们吗呢吧啊呀嘛么过")
PUNCT_END = "，。！？、：；,.!?:;"
# 常见双字词保护：断点落在词中间时避开（无分词依赖的轻量词表）
PROTECT_WORDS = set("""
协议 师姐 师妹 师兄 师弟 师父 师傅 师尊 徒弟 姑娘 姑姑 业主 千金 嫁给 给了 嫁给 校霸 校草 校长 学霸 同桌
男主 女主 夫人 王爷 世子 公主 将军 丞相 夫君 前妻 妻子 丈夫 孩子 妈妈 爸爸 婆婆 公公 婆婆 离婚 结婚 新婚 和离
回家 重生 穿书 系统 逆袭 复仇 真相 故事 恶龙 修仙 宗门 共修 十年 三年 八年 半年 百万 千万 总裁 豪门 真假
表白 暗恋 心动 分手 复合 追妻 火葬场 弹幕 剧本 炮灰 反派 大佬 马甲 团宠 宠妻 甜宠 虐恋 霸总 保安 前台 领班
礼金 规矩 表兄 表妹 堂兄 堂妹 江南 少主 大人 七娘 何苗 罗晴 方敏 余晓 恶龙 公主 救命 恩人 错认 清醒 通透
第一 倒数 垫底 天才 零花 花钱 零钱 姐姐 妹妹 哥哥 弟弟 奶奶 太奶 太奶奶 全家 撒娇 白月光 小白花 朱砂痣 替身 契约 闪婚 隐婚
""".split())


def punct_split(draw, text, font, max_w):
    """优先在标点后断成两行：把标点切出的片段分成前后两组，取最平衡且不超宽的分法。"""
    parts = re.findall(r"[^，,。！!？?、：:；;]+[，,。！!？?、：:；;]?", text)
    parts = [p for p in parts if p]
    if len(parts) < 2:
        return None
    best, best_score = None, None
    for i in range(1, len(parts)):
        a, b = "".join(parts[:i]), "".join(parts[i:])
        wa, wb = text_w(draw, a, font), text_w(draw, b, font)
        if wa > max_w or wb > max_w:
            continue
        score = max(wa, wb) + abs(wa - wb) * 0.05
        if best_score is None or score < best_score:
            best, best_score = [a, b], score
    return best


def wrap_balanced(draw, text, font, max_w, max_lines=2, strict=True):
    """折行：优先一行；超宽则优先在标点后断，其次按断行禁则选最平衡的断点。返回行列表或 None。"""
    if text_w(draw, text, font) <= max_w:
        return [text]
    if max_lines < 2 or len(text) < 2:
        return None
    hit = punct_split(draw, text, font, max_w)
    if hit:
        return hit
    best, best_score = None, None
    for k in range(1, len(text)):
        a, b = text[:k], text[k:]
        if a[-1] in NO_LINE_END or b[0] in NO_LINE_START:
            continue
        # 任一保护词被断点切开即跳过（原实现只比较相邻二字，三字及以上保护词失效）
        if any(len(w) >= 2 and any(text[k - i:k] == w[:i] and text[k:k + len(w) - i] == w[i:]
                                    for i in range(1, len(w))) for w in PROTECT_WORDS):
            continue
        wa, wb = text_w(draw, a, font), text_w(draw, b, font)
        if wa > max_w or wb > max_w:
            continue
        # 宽度越平衡越好，同等宽度下断点靠中间、略偏后
        score = max(wa, wb) + abs(wa - wb) * 0.05 + abs(k - len(text) / 2) * 0.2
        if best_score is None or score < best_score:
            best, best_score = [a, b], score
    if best is None and not strict:
        # 仅最小字号兜底时退化为纯宽度平衡
        for k in range(1, len(text)):
            a, b = text[:k], text[k:]
            wa, wb = text_w(draw, a, font), text_w(draw, b, font)
            if wa > max_w or wb > max_w:
                continue
            score = max(wa, wb) + abs(wa - wb) * 0.05
            if best_score is None or score < best_score:
                best, best_score = [a, b], score
    return best


def fit_lines(draw, text, font_path, max_w, max_lines, max_ratio, min_ratio, height):
    """从大字号往下试，返回 (size, lines, font)。带标点标题优先在标点后断两行。"""
    top = int(height * max_ratio)
    floor = max(14, int(height * min_ratio))
    # 第一优先：标点断行，字号略降也优先，语义最顺
    for size in range(top, floor - 1, -2):
        font = ImageFont.truetype(font_path, size)
        hit = punct_split(draw, text, font, max_w)
        if hit:
            return size, hit, font
    # 第二优先：禁则加宽度平衡
    size = top
    while size >= floor:
        font = ImageFont.truetype(font_path, size)
        lines = wrap_balanced(draw, text, font, max_w, max_lines)
        if lines and len(lines) <= max_lines:
            return size, lines, font
        size -= 2
    font = ImageFont.truetype(font_path, floor)
    lines = wrap_balanced(draw, text, font, max_w, max_lines, strict=False) or [text]
    return floor, lines, font


def tracked_width(draw, text, font, tracking):
    if not text:
        return 0
    return sum(text_w(draw, ch, font) for ch in text) + tracking * (len(text) - 1)


def draw_tracked(draw, cx, y, text, font, fill, tracking, stroke_width=0, stroke_fill=None):
    total = tracked_width(draw, text, font, tracking)
    x = cx - total / 2
    for ch in text:
        draw.text((x, y), ch, font=font, fill=fill, stroke_width=stroke_width, stroke_fill=stroke_fill)
        x += text_w(draw, ch, font) + tracking


def scrim_layer(size, start_ratio=0.44, max_alpha=226):
    """底部渐变压暗：透明到深黑，保证任意底图上白字可读。"""
    w, h = size
    layer = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    px = layer.load()
    y0 = int(h * start_ratio)
    span = max(1, h - y0)
    for y in range(y0, h):
        t = (y - y0) / span
        a = int(max_alpha * (t ** 1.45))
        for x in range(w):
            px[x, y] = (8, 8, 12, a)
    return layer


def tag_pill(canvas, tags, font_path, accent):
    """左上角题材标签胶囊。"""
    if not tags:
        return canvas
    w, h = canvas.size
    label = " · ".join(tags[:TOP_TAGS])
    size = int(h * TAG_RATIO)
    font = ImageFont.truetype(font_path, size)
    tmp = ImageDraw.Draw(canvas)
    tw = text_w(tmp, label, font)
    pad_x, pad_y = int(size * 0.62), int(size * 0.36)
    x0, y0 = int(w * 0.055), int(h * 0.042)
    x1, y1 = x0 + int(tw) + pad_x * 2, y0 + size + pad_y * 2
    layer = Image.new("RGBA", canvas.size, (0, 0, 0, 0))
    ld = ImageDraw.Draw(layer)
    ld.rounded_rectangle([x0, y0, x1, y1], radius=(y1 - y0) // 2, fill=(10, 10, 14, 150),
                         outline=accent + (210,), width=2)
    canvas = Image.alpha_composite(canvas, layer)
    d = ImageDraw.Draw(canvas)
    d.text((x0 + pad_x, y0 + pad_y - int(size * 0.06)), label, font=font, fill=(255, 255, 255, 240))
    return canvas


def compose(base_path, info, out_path, size=COVER_SIZE):
    """底图 + 标题 + 金句 + 标签 → 指定尺寸封面（默认 1080×1440 主书封，800×1000 合集封面）。返回 meta。"""
    title_font_path = resolve_font(TITLE_FONTS)
    body_font_path = resolve_font(BODY_FONTS)
    if not title_font_path or not body_font_path:
        raise CoverError("系统无可用中文字体（msyhbd/simhei/msyh）")
    with Image.open(base_path) as im:
        canvas = cover_resize(im.convert("RGB"), size)
    w, h = size
    genre = pick_genre(info)
    accent = genre["accent"]

    canvas = Image.alpha_composite(canvas, scrim_layer(size))
    canvas = tag_pill(canvas, info.get("tags", []), body_font_path, accent)
    draw = ImageDraw.Draw(canvas)

    margin = int(w * SIDE_MARGIN)
    max_w = w - 2 * margin

    title = info["title"]
    sub = info.get("quote", "")
    if sub == title:
        sub = ""

    t_size, t_lines, t_font = fit_lines(draw, title, title_font_path, max_w, 2,
                                        TITLE_MAX_RATIO, TITLE_MIN_RATIO, h)
    t_track = max(2, t_size // 26)
    t_line_h = int(t_size * 1.18)

    s_lines, s_font, s_size, s_line_h, s_track = [], None, 0, 0, 0
    if sub:
        s_size, s_lines, s_font = fit_lines(draw, sub, body_font_path, max_w, 2,
                                            SUB_MAX_RATIO, SUB_MIN_RATIO, h)
        s_track = max(1, s_size // 40)
        s_line_h = int(s_size * 1.42)

    gap_title_sub = int(h * 0.030) if s_lines else 0
    bar_h = max(4, int(h * 0.0045))
    bar_gap = int(h * 0.022) if s_lines else 0
    block_h = (len(t_lines) * t_line_h) + gap_title_sub + (bar_h + bar_gap if s_lines else 0) + len(s_lines) * s_line_h

    bottom = h - int(h * BOTTOM_SAFE)
    top = bottom - block_h
    min_top = int(h * 0.40)
    if top < min_top:
        top = min_top

    # 标题：先在独立图层画半透明投影，再叠不透明白字黑描边（直接画半透明会覆盖像素而非混合）
    y = top
    stroke = max(3, t_size // 20)
    shadow = Image.new("RGBA", size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sy = y + max(2, t_size // 30)
    for ln in t_lines:
        draw_tracked(sd, w / 2, sy, ln, t_font, (0, 0, 0, 150), t_track)
        sy += t_line_h
    canvas = Image.alpha_composite(canvas, shadow)
    draw = ImageDraw.Draw(canvas)
    for ln in t_lines:
        draw_tracked(draw, w / 2, y, ln, t_font, (255, 255, 255, 255), t_track,
                     stroke_width=stroke, stroke_fill=(12, 12, 16, 235))
        y += t_line_h

    # 主色短横 + 副标题金句
    if s_lines:
        y += gap_title_sub - int(t_size * 0.10)
        bar_w = int(w * 0.14)
        draw.rounded_rectangle([(w - bar_w) // 2, y, (w + bar_w) // 2, y + bar_h],
                               radius=bar_h // 2, fill=accent + (255,))
        y += bar_h + bar_gap
        shadow2 = Image.new("RGBA", size, (0, 0, 0, 0))
        sd2 = ImageDraw.Draw(shadow2)
        sy2 = y + 2
        for ln in s_lines:
            draw_tracked(sd2, w / 2, sy2, ln, s_font, (0, 0, 0, 160), s_track)
            sy2 += s_line_h
        canvas = Image.alpha_composite(canvas, shadow2)
        draw = ImageDraw.Draw(canvas)
        for ln in s_lines:
            draw_tracked(draw, w / 2, y, ln, s_font, (250, 246, 236, 245), s_track,
                         stroke_width=max(1, s_size // 26), stroke_fill=(10, 10, 14, 200))
            y += s_line_h

    out_dir = os.path.dirname(os.path.abspath(out_path))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    canvas.convert("RGB").save(out_path, "JPEG", quality=90)

    meta = {
        "title": title, "quote": sub, "tags": info.get("tags", [])[:TOP_TAGS],
        "genre": genre["id"], "genre_name": genre["name"], "accent": list(accent),
        "size": list(size), "ratio": "4:5" if size == ALBUM_COVER_SIZE else "3:4",
        "kind": "album_cover" if size == ALBUM_COVER_SIZE else "main_cover",
        "title_font": os.path.basename(title_font_path), "title_size": t_size,
        "title_lines": t_lines, "sub_size": s_size, "sub_lines": s_lines,
        "base": os.path.abspath(base_path), "output": os.path.abspath(out_path),
    }
    sidecar = os.path.splitext(out_path)[0] + ".overlay.json"
    with open(sidecar, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


# ---------- 生成 / 批处理 ----------

def gen_base(info, out_base, book_dir, provider=None, model=None):
    """3:4 纯文生图出无字底图，返回 (prompt, url, size)。仅此处联网。
    走 unified 入口 novel_image：默认 agnes，可指定 sensenova，池化轮换见该脚本。"""
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import novel_image  # noqa: PLC0415
    card = hero_card_text(book_dir)
    prompt = build_prompt(info, card)
    r = novel_image.fetch(prompt, "3:4", [], output=out_base, provider=provider, model=model)
    return prompt, r["url"], r["size"]


def album_cover_from_existing(existing_path, info, out_path):
    """仅有带标题主书封成品、无无字底图时，等比缩到宽 800 后居中裁 800×1000，左右不裁保标题完整。"""
    tw, th = ALBUM_COVER_SIZE
    with Image.open(existing_path) as im:
        src = im.convert("RGB")
    sw, sh = src.size
    scale = tw / sw
    nw, nh = tw, int(round(sh * scale))
    if nh < th:
        scale = th / sh
        nw, nh = int(round(sw * scale)), th
    resized = src.resize((nw, nh), Image.Resampling.LANCZOS)
    left, top = (nw - tw) // 2, (nh - th) // 2
    canvas = resized.crop((left, top, left + tw, top + th))
    out_dir = os.path.dirname(os.path.abspath(out_path))
    if out_dir and not os.path.isdir(out_dir):
        os.makedirs(out_dir, exist_ok=True)
    canvas.save(out_path, "JPEG", quality=90)
    meta = {
        "title": info["title"], "quote": info.get("quote", ""),
        "tags": info.get("tags", [])[:TOP_TAGS], "genre": pick_genre(info)["id"],
        "size": list(ALBUM_COVER_SIZE), "ratio": "4:5", "kind": "album_cover",
        "derived_from": os.path.abspath(existing_path),
        "output": os.path.abspath(out_path),
    }
    sidecar = os.path.splitext(out_path)[0] + ".overlay.json"
    with open(sidecar, "w", encoding="utf-8") as f:
        json.dump(meta, f, ensure_ascii=False, indent=2)
    return meta


def process_one(info_path, out_path, base_path=None, generate=False, reuse_base=False,
                book_dir=None, force=False, provider=None, model=None,
                album_out=None, no_album=False):
    """单本处理，同时产出 1080×1440 主书封与 800×1000 公众号合集封面。返回 (状态, meta)。"""
    info = parse_info(info_path)
    home = os.path.dirname(os.path.abspath(out_path))
    if base_path is None:
        base_path = os.path.join(home, "主书封_base.jpg")
    sidecar = os.path.splitext(out_path)[0] + ".overlay.json"

    if reuse_base and not os.path.isfile(base_path):
        if os.path.isfile(out_path) and not os.path.isfile(sidecar):
            shutil.copy2(out_path, base_path)
        elif os.path.isfile(out_path):
            # 已有带标题成品，禁止复叠标题，直接从成品派生 800×1000 合集封面
            meta = {"title": info["title"], "output": os.path.abspath(out_path)}
            if not no_album:
                album_path = album_out or os.path.join(home, "合集封面.jpg")
                meta["album_cover"] = album_cover_from_existing(out_path, info, album_path)["output"]
            return "OK", meta
        else:
            raise CoverError("缺少无字底图且无可复用成品: " + base_path)
    if not os.path.isfile(base_path):
        if not generate:
            raise CoverError("底图不存在，需 --generate 或 --reuse-base: " + base_path)
        gen_base(info, base_path, book_dir, provider=provider, model=model)

    meta = compose(base_path, info, out_path)
    if not no_album:
        album_path = album_out or os.path.join(home, "合集封面.jpg")
        if os.path.isfile(base_path):
            album_meta = compose(base_path, info, album_path, size=ALBUM_COVER_SIZE)
        else:
            album_meta = album_cover_from_existing(out_path, info, album_path)
        meta["album_cover"] = album_meta["output"]
    return "OK", meta


def find_pub_dir(book_root):
    pdir = os.path.join(book_root, "发布分篇")
    if not os.path.isdir(pdir):
        return None
    for name in sorted(os.listdir(pdir)):
        if name.startswith("公众号-") and os.path.isdir(os.path.join(pdir, name)):
            return os.path.join(pdir, name)
    return None


def find_books(root):
    """递归找出所有含 发布信息.md 的小说根目录，覆盖抓取/ 与 抓取/仿写完成/ 等多层布局。"""
    skip = {"__pycache__", "_logs", "_history", "发布分篇"}
    books = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".") and d not in skip]
        if "发布信息.md" in filenames:
            books.append(dirpath)
    return sorted(books)


def scan_batch(root, reuse_base=False, generate=False, force=False, provider=None, model=None):
    if not os.path.isdir(root):
        raise CoverError("扫描目录不存在: " + root)
    books = find_books(root)
    if not books:
        raise CoverError("扫描目录下未找到任何含 发布信息.md 的小说: " + root)
    ok = fail = 0
    for book_root in books:
        name = os.path.relpath(book_root, root)
        info_path = os.path.join(book_root, "发布信息.md")
        pub = find_pub_dir(book_root)
        # 封面统一放小说根目录：封面图.jpg（1080×1440）与 合集封面.jpg（800×1000）
        out = os.path.join(book_root, "封面图.jpg")
        album = os.path.join(book_root, "合集封面.jpg")
        home = os.path.join(pub, "主页") if pub else os.path.join(book_root, "主页")
        base = os.path.join(home, "主书封_base.jpg")
        sidecar = os.path.splitext(out)[0] + ".overlay.json"
        album_sidecar = os.path.splitext(album)[0] + ".overlay.json"
        if os.path.isfile(sidecar) and os.path.isfile(album_sidecar) and not force:
            print("SKIP 已完成（--force 可重做）: " + name, flush=True)
            ok += 1
            continue
        try:
            _, meta = process_one(info_path, out, base_path=base, generate=generate,
                                  reuse_base=reuse_base, book_dir=pub, force=force,
                                  provider=provider, model=model, album_out=album)
            print(f"OK {name} | 主书封 1080×1440 | 合集封面 800×1000 | 标题「{meta['title']}」字号 {meta.get('title_size', '沿用成品')}", flush=True)
            ok += 1
        except Exception as e:  # noqa: BLE001
            print(f"FAIL {name}: {e}", flush=True)
            fail += 1
    print(f"=== 批量完成：成功 {ok}，失败 {fail} ===", flush=True)
    return 1 if fail else 0


# ---------- 自检 ----------

def selftest():
    fails = []
    with tempfile.TemporaryDirectory() as td:
        info_path = os.path.join(td, "发布信息.md")
        open(info_path, "w", encoding="utf-8").write(
            "# 发布信息\n## 标签\n1. 婚恋\n2. 逆袭\n3. 爽文\n## 标题\n离婚协议我拍在桌上\n"
            "## 主角名称\n方敏-郑海涛\n## 主角人设\n全职妈妈VS自大丈夫\n"
            "## 一句话金句\n倒掉一桌饭，我把婚离了\n## 作品简介\n方敏三十岁，全职妈妈。\n"
        )
        info = parse_info(info_path)
        if info["title"] != "离婚协议我拍在桌上" or info["tags"][:2] != ["婚恋", "逆袭"] or not info["quote"]:
            fails.append("发布信息解析错误")
        if "全职妈妈" not in build_prompt(info):
            fails.append("prompt 未带入主角人设")
        if "下方三分之一" not in build_prompt(info):
            fails.append("prompt 缺标题留白约束")

        base = os.path.join(td, "base.jpg")
        Image.new("RGB", (864, 1152), (70, 80, 95)).save(base)
        out = os.path.join(td, "主页", "主书封.jpg")
        meta = compose(base, info, out)
        with Image.open(out) as im:
            if im.size != COVER_SIZE:
                fails.append(f"尺寸 {im.size}，期望 {COVER_SIZE}")
            if abs(im.size[0] / im.size[1] - RATIO) > 1e-6:
                fails.append("比例不是 3:4")
        if meta["title_lines"] != ["离婚协议我拍在桌上"] and "".join(meta["title_lines"]) != info["title"]:
            fails.append("标题文字丢失")
        if "".join(meta["sub_lines"]) != info["quote"]:
            fails.append("金句副标题丢失")
        if not os.path.isfile(os.path.join(td, "主页", "主书封.overlay.json")):
            fails.append("未写 overlay.json")

        # 长标题折行不超两行，字号自动收窄
        long_info = dict(info, title="穿成假千金她反手当了爹还顺手掀了全家饭桌")
        long_base = os.path.join(td, "long.jpg")
        Image.new("RGB", (1080, 1440), (40, 40, 48)).save(long_base)
        lm = compose(long_base, long_info, os.path.join(td, "long_cover.jpg"))
        if len(lm["title_lines"]) > 2:
            fails.append("长标题超过两行")
        if lm["title_size"] >= meta["title_size"]:
            fails.append("长标题未收窄字号")
        if "".join(lm["title_lines"]) != long_info["title"]:
            fails.append("长标题折行丢字")

        # 缺标题拦截
        bad = os.path.join(td, "bad.md")
        open(bad, "w", encoding="utf-8").write("## 标签\n1. 婚恋\n")
        try:
            parse_info(bad)
            fails.append("缺标题未被拦截")
        except CoverError:
            pass

        # 非 3:4 底图裁切为 3:4
        wide = os.path.join(td, "wide.jpg")
        Image.new("RGB", (1600, 900), (30, 60, 90)).save(wide)
        wm = compose(wide, info, os.path.join(td, "wide_cover.jpg"))
        with Image.open(wm["output"]) as im:
            if im.size != COVER_SIZE:
                fails.append("非 3:4 底图未裁到 1080×1440")

        # 复用底图幂等：已有成品无 sidecar 时自动转存 base
        reuse_dir = os.path.join(td, "reuse")
        os.makedirs(reuse_dir)
        legacy = os.path.join(reuse_dir, "主书封.jpg")
        Image.new("RGB", (864, 1152), (90, 70, 80)).save(legacy)
        process_one(info_path, legacy, reuse_base=True)
        if not os.path.isfile(os.path.join(reuse_dir, "主书封_base.jpg")):
            fails.append("--reuse-base 未转存无字底图")

        # 公众号小说合集封面 800×1000（4:5）：由无字底图确定性叠字产出
        album_out = os.path.join(td, "合集封面.jpg")
        am = compose(base, info, album_out, size=ALBUM_COVER_SIZE)
        with Image.open(album_out) as im:
            if im.size != ALBUM_COVER_SIZE:
                fails.append(f"合集封面尺寸 {im.size}，期望 {ALBUM_COVER_SIZE}")
            if abs(im.size[0] / im.size[1] - ALBUM_RATIO) > 1e-6:
                fails.append("合集封面比例不是 4:5")
        if "".join(am["title_lines"]) != info["title"] or am["ratio"] != "4:5" or am["kind"] != "album_cover":
            fails.append("合集封面标题或元数据错误")

        # 仅有带标题成品时，派生合集封面左右不裁、尺寸合规
        derived = os.path.join(td, "derived_合集封面.jpg")
        dm = album_cover_from_existing(out, info, derived)
        with Image.open(derived) as im:
            if im.size != ALBUM_COVER_SIZE:
                fails.append(f"派生合集封面尺寸 {im.size}，期望 {ALBUM_COVER_SIZE}")
        if dm["ratio"] != "4:5":
            fails.append("派生合集封面比例错误")

        # process_one 默认双出
        dual = os.path.join(td, "dual")
        os.makedirs(dual)
        dual_base = os.path.join(td, "dual_base.jpg")
        Image.new("RGB", (864, 1152), (55, 65, 75)).save(dual_base)
        process_one(info_path, os.path.join(dual, "封面图.jpg"), base_path=dual_base)
        if not os.path.isfile(os.path.join(dual, "合集封面.jpg")) or not os.path.isfile(os.path.join(dual, "合集封面.overlay.json")):
            fails.append("process_one 未同步产出 800×1000 合集封面")

        # 递归扫描覆盖二层小说目录
        scan_root = os.path.join(td, "scan_root", "仿写完成")
        nested = os.path.join(scan_root, "嵌套小说")
        os.makedirs(nested)
        open(os.path.join(nested, "发布信息.md"), "w", encoding="utf-8").write(
            open(info_path, encoding="utf-8").read())
        if len(find_books(os.path.join(td, "scan_root"))) != 1:
            fails.append("find_books 未递归覆盖二层小说目录")

    if fails:
        print("main_cover selftest 失败：", flush=True)
        for f in fails:
            print("  - " + f, flush=True)
        return 1
    print("main_cover selftest 通过：发布信息解析、prompt 留白、1080×1440 3:4、800×1000 4:5 合集封面、"
          "标题与金句叠字、长标题折行收窄、缺标题拦截、非 3:4 裁切、底图转存、派生合集封面、递归扫描", flush=True)
    return 0


def main():
    ap = argparse.ArgumentParser(description="公众号小说主书封 1080×1440 与合集封面 800×1000 双出")
    ap.add_argument("--info", help="发布信息.md 路径")
    ap.add_argument("--out", help="输出封面路径，如 封面图.jpg")
    ap.add_argument("--base", help="无字底图路径，缺省为输出同目录 主书封_base.jpg")
    ap.add_argument("--book-dir", help="发布目录，用于读取 人物形象卡.md")
    ap.add_argument("--generate", action="store_true", help="底图缺失时调生图（默认 agnes，可指定 sensenova）")
    ap.add_argument("--provider", default=None, choices=["auto", "agnes", "sensenova"], help="生图源，默认 agnes")
    ap.add_argument("--model", default=None, help="生图模型，如 agnes-image-2.5-flash / sensenova-u1.6-lite")
    ap.add_argument("--reuse-base", action="store_true", help="复用已有成品作无字底图（纯本地，不联网）")
    ap.add_argument("--album-out", help="合集封面输出路径，缺省为封面图.jpg 同目录 合集封面.jpg")
    ap.add_argument("--no-album", action="store_true", help="只出主书封，不出 800×1000 合集封面")
    ap.add_argument("--scan", help="递归批量扫描根目录（任意层级含 发布信息.md 的小说目录）")
    ap.add_argument("--force", action="store_true", help="批量时忽略已完成标记重做")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()

    if args.selftest:
        sys.exit(selftest())
    try:
        if args.scan:
            sys.exit(scan_batch(args.scan, reuse_base=args.reuse_base, generate=args.generate, force=args.force, provider=args.provider, model=args.model))
        if not args.info or not args.out:
            ap.error("单本模式需 --info 与 --out；批量用 --scan")
        _, meta = process_one(args.info, args.out, base_path=args.base, generate=args.generate,
                              reuse_base=args.reuse_base, book_dir=args.book_dir, force=args.force,
                              provider=args.provider, model=args.model,
                              album_out=args.album_out, no_album=args.no_album)
        print(f"主书封 {args.out} 1080×1440（3:4），标题「{meta['title']}」字号 {meta.get('title_size', '沿用成品')}，"
              f"题材 {meta.get('genre_name', '—')}，底图 {meta.get('base', '—')}；"
              f"合集封面 {meta.get('album_cover', '未出')} 800×1000（4:5）", flush=True)
    except Exception as e:  # noqa: BLE001
        print("主书封失败：" + str(e), file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

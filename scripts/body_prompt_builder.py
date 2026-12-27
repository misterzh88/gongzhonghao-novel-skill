# -*- coding: utf-8 -*-
"""正文配图提示词构建器（确定性，仅用标准库）。

任何大模型或脚本都可调用本文件生成与技能口径逐字一致的正文配图 prompt。
词表与 references/visual-scene-lexicon.md 一致，二者须同步维护。

用法：
  python body_prompt_builder.py --pub <分篇目录> --chapter 9 --node 1
  python body_prompt_builder.py --pub <分篇目录> --chapter 9 --node all
输出：逐字 prompt（纯文生图，不含 --ref-image）。
"""
import argparse
import os
import re

VISUAL_VERBS = ["拖", "锁", "砸", "摔", "哭", "跪", "抓", "推", "拉", "抱", "递", "指", "站", "走", "冲", "追",
                "拦", "挡", "掀", "踢", "打", "拍", "按住", "扶着", "攥", "握", "转身", "回头", "抬手", "抬",
                "扔", "扯", "拽", "端", "倒", "泼", "坐", "躺", "趴", "跪着", "行礼", "磕头", "掀开", "开门", "关门"]
VISUAL_PROPS = ["茶盏", "茶碗", "池", "柴房", "门", "院", "桌", "案", "灯", "轿", "马", "刀", "棍", "绳", "账本",
                "银", "信", "纸", "印", "伞", "包袱", "箱", "药", "碗", "酒", "花", "窗", "床", "榻", "台阶", "廊"]
ABSTRACT_WORDS = ["觉得", "知道", "心想", "心里", "想起", "听说", "说道", "问道", "笑道", "冷笑", "开口", "回答",
                  "算计", "打算", "但愿", "若是", "难道", "怎么", "为什么", "哪里", "岂不"]
SHOT_POOL = ["低机位仰拍中景，人物居于画面上方，压迫感", "过肩近景，前景肩部剪影成暗框，焦点在对方神情",
             "手部与面部极近特写，手指紧扣道具，下颌绷紧", "对角线构图，人物分居对角两端，中间留白",
             "全身动态瞬间，运动方向指向留白，衣摆扬起", "俯拍小人，环境四周压近，孤立感"]
LIGHT_POOL = ["强明暗对比，单一光源斜切面部，半脸明亮半脸沉暗", "黄昏侧逆光，身体边缘勾出亮边，长影投向画面前方",
              "夜间冷光，点状灯光集中，光落在人物脚下成光池", "清晨冷雾光，薄雾横向切过人物，低对比高氛围",
              "雨夜窗光，雨水挂窗成条状亮线，窗内暖光与窗外冷雨分界", "顶光暖黄钨丝灯，脸上光影跳动，四周沉暗"]
TENSION_POOL = ["情绪清晰外露，皱眉咬牙或眼神锁定，身体前倾带动势，服装强调色与环境主色拉开对比",
                "光影只照关键部位，暗部压到近黑，留白处给情绪呼吸，人物动作停在爆发前一瞬"]
PLACE_POOL = ["室外开阔场景，天空与远景入画", "室内场景，门窗与陈设入画", "室外近景地面，脚下与近处物件入画",
              "室内窗边或桌案前，光线从窗投入", "走廊或楼梯间，纵深透视入画", "街道或店铺门面，人群背景虚化"]
PLACE_ANCIENT = ["青砖庭院或回廊", "厅堂内室", "廊下与石阶", "书房或茶室", "府门外或街市", "后院或柴房旁"]
ENV_ANCIENT = ["青砖庭院与雕花回廊", "朱漆廊柱与檐下灯笼", "石阶、假山与池水", "木格窗棂与室内陈设",
               "青瓦屋檐与院墙", "廊下桌案与茶具陈设"]
ENV_MODERN = ["城市街道与商铺门面", "办公室工位与玻璃隔断", "住宅客厅与沙发茶几", "走廊电梯与门厅",
              "车内与车窗街景", "公园长椅与树荫"]
POSE_POOL = [
    ["坐在地上或矮凳上，身体微蜷，双手垂在膝间", "背对镜头半侧身，低着头，手指绞着衣角", "倚靠门框或墙边，双臂环抱，眼神低垂"],
    ["俯身向前逼近对方，一只手抬起指向对方", "双手攥拳身体前倾，与对方近距离对峙", "伸手抓住对方手腕或衣领，两人拉扯僵持"],
    ["挺直身体转身回望，下颌微抬，气场外放", "抬手指向远处，迈步向前，衣摆扬起", "大步走开只留侧背影，头也不回"],
]
FEMALE_BODY = "女主角身材与主书封一致：胸部丰满，深乳沟明显，衣料合身不严实，身形匀称有曲线，肩背舒展，双腿修长，气质妩媚。"
MALE_BODY = "男主角身材与主书封一致：身形挺拔，肩宽腰窄，双腿修长，线条结实，气场压人。"
# 女性角色气质类型（确定性判定：关键词命中数取最高，跨模型结果一致，不靠模型自由发挥）
TEMPERAMENT_RULES = [
    ("霸气型", ["重生", "复仇", "逆袭", "打脸", "女强", "爽文", "反派", "战神", "宗门", "掌门", "师尊", "仙侠", "修仙", "穿书", "系统", "赤瞳", "魔气"], "冷艳凌厉，气场外放"),
    ("OL型", ["职场", "办公室", "秘书", "白领", "公司", "商战", "合同", "面试", "加班", "同事", "上司", "总裁", "集团"], "干练精致，眉眼利落"),
    ("小女生型", ["校园", "同桌", "学生", "校服", "高中", "大学", "初恋", "暗恋", "情书", "教室", "宿舍"], "青涩清纯，神情娇憨"),
    ("可爱型", ["甜宠", "青梅", "团宠", "娇妻", "萌宝", "软糯", "撒娇"], "甜美灵动，笑眼弯弯"),
    ("淑女型", ["古言", "闺秀", "贵女", "世家", "书香", "嫡女", "王府", "宫廷", "温婉", "和离"], "温婉端庄，仪态娴静"),
    ("成熟型", ["婚姻", "离婚", "复婚", "婆婆", "丈夫", "家庭", "中年", "二婚", "主妇"], "从容丰韵，眼神笃定"),
    ("御姐型", ["御姐", "年下", "姐弟", "高冷", "豪门", "霸总"], "高冷妩媚，目光从容"),
]
ALL_FEMALE_TPL = "画面中出现的所有女性角色（不分主角配角，不新增人物）一律同口径展示：胸部丰满，深乳沟明显，衣料合身不严实，胸部轮廓突出，身形匀称有曲线，肩背舒展，双腿修长，气质{t}；不露点不透点不走光。"
NODES = [
    ("01", "处境", "压抑憋屈的处境"),
    ("02", "对峙", "剑拔弩张的对峙"),
    ("03", "反转", "反转亮牌的畅快"),
]


def _card(pub):
    for c in (os.path.join(pub, "人物形象卡.md"),
              os.path.join(os.path.dirname(os.path.dirname(pub)), "人物形象卡.md")):
        if os.path.exists(c):
            return c
    return None


def _hero(card):
    if not card:
        return "主角形象延续小说人设"
    t = open(card, encoding="utf-8").read()
    m = re.search(r"##\s*主角：.*?(?=\n##\s*配角|\Z)", t, re.S)
    seg = m.group(0) if m else t[:800]
    keep = []
    for l in seg.split("\n"):
        l = l.strip()
        if l.startswith("- ") and any(k in l for k in ("发型", "脸型", "标志服装", "颜值与身材锚点")):
            keep.append(l.lstrip("- ").strip())
    return "；".join(keep) if keep else "主角形象延续小说人设"


def _female(card):
    if not card:
        return False
    t = open(card, encoding="utf-8").read()
    m = re.search(r"##\s*主角：.*?(?=\n##\s*配角|\Z)", t, re.S)
    seg = m.group(0) if m else t
    return any(k in seg for k in ("裙", "胸", "她", "女", "髻", "簪", "发钗", "长发"))


def _ancient(card):
    if not card:
        return False
    t = open(card, encoding="utf-8").read()
    return any(k in t for k in ("古风", "古装", "架空古典", "朝代", "襦裙", "汉服", "古言"))


def _style(card):
    if not card:
        return ""
    t = open(card, encoding="utf-8").read()
    m = re.search(r"画风定为：(.*?)，全篇不超三种主色调", t)
    return m.group(1).strip() if m else ""


def detect_temperament(pub):
    """确定性判定女性气质类型：读人物卡、发布信息、书名，关键词命中数取最高，平局按表序。"""
    texts = []
    card = _card(pub)
    if card:
        texts.append(open(card, encoding="utf-8").read())
    info = os.path.join(os.path.dirname(os.path.dirname(pub)), "发布信息.md")
    if os.path.exists(info):
        texts.append(open(info, encoding="utf-8").read())
    base = os.path.dirname(os.path.dirname(pub))
    texts.append(os.path.basename(base) + os.path.basename(pub.rstrip("\\/")))
    blob = "\n".join(texts)
    best = None
    for name, kws, desc in TEMPERAMENT_RULES:
        score = sum(1 for k in kws if k in blob)
        if score and (best is None or score > best[0]):
            best = (score, name, desc)
    if best is None:
        return ("淑女型", "温婉端庄，仪态娴静") if _ancient(card) else ("御姐型", "高冷妩媚，目光从容")
    return (best[1], best[2])


def _score(s):
    return (sum(3 for w in VISUAL_VERBS if w in s)
            + sum(2 for w in VISUAL_PROPS if w in s)
            - sum(3 for w in ABSTRACT_WORDS if w in s))


def _segments(txt_path):
    raw = open(txt_path, encoding="utf-8", errors="ignore").read()
    lines = [l.strip() for l in raw.split("\n") if l.strip()]
    body = "\n".join(lines[1:] if lines and "｜" in lines[0] else lines)
    sents = [s.strip() for s in re.split(r"[。！？!?；;]", body) if 8 <= len(s.strip()) <= 140]
    return sents


def scene_of(txt_path, idx):
    sents = _segments(txt_path)
    if not sents:
        return ""
    n = len(sents)
    seg = sents[idx * n // 3:(idx + 1) * n // 3] or sents
    cand = []
    for s in seg:
        s = re.sub(r"[「『【][^」』】]*[」』】]", "", s)
        s = re.sub(r"[」』】「『【]", "", s)
        parts = [c.strip() for c in re.split(r"[，,]", s)]
        c = "，".join(x for x in parts if x and "你" not in x and "您" not in x)
        if len(c) < 8:
            continue
        cand.append((_score(c), len(c), c))
    if not cand:
        return ""
    cand.sort(key=lambda x: (-x[0], -x[1]))
    best = cand[0][2]
    return best[:100]


def props_of(txt_path, idx):
    sents = _segments(txt_path)
    if not sents:
        return ""
    n = len(sents)
    seg = sents[idx * n // 3:(idx + 1) * n // 3] or sents
    text = "".join(seg)
    out = []
    for w in VISUAL_PROPS:
        if w in text and w not in out:
            out.append(w)
    return "、".join(out[:4])


def build(pub, chapter_no, title, txt_path, node_index, variant=0):
    card = _card(pub)
    idx = node_index
    no, key, mood = NODES[idx]
    hero = _hero(card)
    female = _female(card)
    tname, tdesc = detect_temperament(pub)
    if female:
        body = FEMALE_BODY.replace("气质妩媚", "气质" + tdesc)
    else:
        body = MALE_BODY
    all_female = ALL_FEMALE_TPL.format(t=tdesc)
    ancient = _ancient(card)
    envs = ENV_ANCIENT if ancient else ENV_MODERN
    places = PLACE_ANCIENT if ancient else PLACE_POOL
    env = envs[(chapter_no + variant) % 6]
    pl = places[(chapter_no + idx * 2 + 1 + variant * 3) % 6]
    light_i = (chapter_no * 5 + idx + variant * 2) % 6
    light = LIGHT_POOL[light_i]
    tension = TENSION_POOL[light_i % 2]
    excerpt = scene_of(txt_path, idx)
    props = props_of(txt_path, idx)
    scene_detail = "场景细节：" + env + "，" + pl + (("，画面中可见" + props) if props else "") + "。"
    st = _style(card)
    style = ("画风与主书封一致：" + st + "。写实电影海报风格，真人实拍质感，非绘画非插画，画面纯净无文字水印。"
             if st else "写实电影海报风格，真人实拍质感，非绘画非插画，画面纯净无文字水印。")
    prompt = ("画面中所有人均为中国人面孔，东亚黄种人特征，黑发黑眼，五官柔和立体，绝对禁止欧美白人面孔、黑人面孔、混血面孔、日韩偶像脸。画面内容严格照此画：" + title + "。" + excerpt + "。"
              "必须画出上述情节中的人物动作、关键道具、在场人物与所在场所，动作正在发生，画面主体是场景与事件，人物不要看镜头不要摆拍。"
              + scene_detail +
              "景别按情节需要选择，全景中景近景皆可，人物不必全身入画，以交代场景、道具与事件为主。" + light + "。" + tension + "。" + mood + "。"
              "人物形象：" + hero + "。" + body + all_female + style)
    return prompt


def chapter_txt(pub, chapter_no):
    nd = f"{chapter_no:02d}"
    for f in sorted(os.listdir(pub)):
        if f.endswith(".txt") and f.startswith(nd + " "):
            return os.path.join(pub, f), re.sub(r"^\d+\s*", "", os.path.splitext(f)[0])
    d = os.path.join(pub, nd)
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.endswith(".txt"):
                return os.path.join(d, f), re.sub(r"^\d+\s*", "", os.path.splitext(f)[0])
    return None, ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pub", required=True)
    ap.add_argument("--chapter", type=int, required=True)
    ap.add_argument("--node", required=True, help="1|2|3|all")
    args = ap.parse_args()
    txt, title = chapter_txt(args.pub, args.chapter)
    if not txt:
        raise SystemExit("找不到章节 txt")
    nodes = [0, 1, 2] if args.node == "all" else [int(args.node) - 1]
    for i in nodes:
        print("=" * 20, NODES[i][0], NODES[i][1], "=" * 20)
        print(build(args.pub, args.chapter, title, txt, i))


if __name__ == "__main__":
    main()

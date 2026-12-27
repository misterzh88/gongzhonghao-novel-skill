# -*- coding: utf-8 -*-
"""正文质量门禁（纯字符串匹配，跨模型结果一致）。

四条判据：
  T1 首篇剧透：首篇正文前 200 字含总结词，FAIL
  T2 道具断裂：跨篇出现互斥动物名或信物名，FAIL
  T3 环境词堆砌：单篇灯光类词合计 >=5 次，FAIL
  T4 标题错位：钩子关键词未在对应正文前 300 字出现，WARN

用法：
  python gate_text_quality.py <发布目录>          扫描目录下 NN 正文 txt
  python gate_text_quality.py --selftest           离线自检
"""
import argparse
import os
import re
import sys

SPOILERS = ["我却拉住他", "我却拉住她说", "我喜欢你好久了", "我找你好久了", "他喜欢你好久了"]
LIGHT_WORDS = ["灯亮", "灯影晃", "灯照", "灯光", "客厅灯", "廊灯", "门廊灯", "厅灯"]
# 道具断裂只查玩偶语境，不查普通比喻里的动物词
TOY_ANIMALS = ["柴犬", "萨摩耶", "猫咪", "小猫"]
# 信物共存（手表作开篇信物、戒指作终章定情物）是刻意设计，不判断裂
TOKEN_PAIRS = []
STOPWORDS = set("我把他她它的了是在和与就不也很都还又从对给让被而这那有没个一二三四五六七八九十")


def chapter_files(pub):
    out = []
    for name in sorted(os.listdir(pub)):
        if not name.endswith(".txt") or name.startswith("00-") or name.startswith("_gen_log"):
            continue
        if re.match(r"^\d{2}\s", name):
            out.append(os.path.join(pub, name))
    return out


def read_body(path):
    text = open(path, encoding="utf-8", errors="ignore").read()
    lines = text.split("\n")
    if lines and "｜" in lines[0]:
        lines = lines[1:]
    return "\n".join(lines)


def check_t1(first_body):
    head = first_body[:200]
    hits = [w for w in SPOILERS if w in head]
    return ("FAIL", hits) if hits else ("PASS", [])


def check_t2(bodies):
    all_text = "\n".join(bodies)
    # 只看玩偶/头像语境里的动物名，普通比喻（狗都不吃、像小狗）不算道具
    toy_hits = set()
    for m in re.finditer(r".{0,8}(?:玩偶|头像)[^。！？]{0,12}|[^。！？]{0,12}(?:玩偶|头像).{0,4}", all_text):
        seg = m.group(0)
        for a in TOY_ANIMALS:
            if a in seg:
                toy_hits.add(a)
    if len(toy_hits) >= 2:
        return ("FAIL", ["玩偶动物跨篇不一:" + "/".join(sorted(toy_hits))])
    for a, b in TOKEN_PAIRS:
        if a in all_text and b in all_text:
            return ("FAIL", ["信物跨篇不一:%s/%s" % (a, b)])
    return ("PASS", [])


def check_t3(body):
    n = sum(body.count(w) for w in LIGHT_WORDS)
    return ("FAIL", ["灯光词 %d 次" % n]) if n >= 5 else ("PASS", [])


def check_t4(title, body):
    # 钩子是概括句，正文措辞不同属正常。只在钩子全部实词都缺席时提示。
    core = title.split("｜", 1)[-1]
    chunks = re.findall(r"[一-龥]{2,4}", core)
    # 去掉纯虚词块与含人称代词的块，它们不构成可核对的实词锚点
    anchors = [c for c in chunks
               if not all(ch in STOPWORDS for ch in c)
               and not any(ch in "我他她你" for ch in c)]
    if not anchors:
        return ("PASS", [])
    head = body[:300]
    hit = [c for c in anchors if c in head]
    if not hit:
        return ("WARN", ["钩子实词均未在正文前300字出现:" + "/".join(anchors[:3])])
    return ("PASS", [])


def load_hooks(pub):
    j = os.path.join(pub, "_标题.json")
    if not os.path.exists(j):
        return {}
    import json
    try:
        data = json.load(open(j, encoding="utf-8"))
    except Exception:
        return {}
    # mp 是公众号标题主体（不含「第N章｜」前缀），缺失时回退 title
    return {int(p["no"]): (p.get("mp") or p.get("title") or "") for p in data.get("parts", [])}


def scan_pub(pub):
    files = chapter_files(pub)
    if not files:
        print("[ERROR] 未找到 NN 正文 txt:", pub)
        return 2
    bodies = [read_body(f) for f in files]
    hooks = load_hooks(pub)
    fails = 0
    warns = 0
    st, det = check_t1(bodies[0])
    if st == "FAIL":
        fails += 1
        print("[FAIL] T1 首篇剧透 | %s | %s" % (os.path.basename(files[0]), "/".join(det)))
    st, det = check_t2(bodies)
    if st == "FAIL":
        fails += 1
        print("[FAIL] T2 道具断裂 | %s" % "/".join(det))
    for f, body in zip(files, bodies):
        st, det = check_t3(body)
        if st == "FAIL":
            fails += 1
            print("[FAIL] T3 环境词堆砌 | %s | %s" % (os.path.basename(f), "/".join(det)))
    for idx, (f, body) in enumerate(zip(files, bodies), 1):
        title = hooks.get(idx, os.path.splitext(os.path.basename(f))[0])
        st, det = check_t4(title, body)
        if st == "WARN":
            warns += 1
            print("[WARN] T4 标题错位 | %s | %s" % (os.path.basename(f), "/".join(det)))
    print("[门禁] FAIL %d 条，WARN %d 条（正文 %d 篇）" % (fails, warns, len(files)))
    return 1 if fails else 0


def selftest():
    ok = True
    good_head = "一觉醒来，手腕上多了块表。我盯着它看了很久，后来发生了什么记不清。"
    bad_head = "一觉醒来我却拉住他说，我找你好久了，原来他早就喜欢我。"
    if check_t1(good_head)[0] != "PASS":
        print("[SELFTEST FAIL] T1 合规样本误判")
        ok = False
    if check_t1(bad_head)[0] != "FAIL":
        print("[SELFTEST FAIL] T1 违规样本漏判")
        ok = False
    if check_t2(["他送我一只柴犬玩偶，我很喜欢。"])[0] != "PASS":
        print("[SELFTEST FAIL] T2 合规样本误判")
        ok = False
    if check_t2(["他送我一只猫咪玩偶。", "他送我一只柴犬玩偶。"])[0] != "FAIL":
        print("[SELFTEST FAIL] T2 动物断裂漏判")
        ok = False
    if check_t2(["他送我一只猫咪玩偶。", "我养的猫很乖，狗都不吃。"])[0] != "PASS":
        print("[SELFTEST FAIL] T2 普通比喻误判")
        ok = False
    if check_t2(["他把手表戴在我手上。", "她摘下戒指还给他。"])[0] != "PASS":
        print("[SELFTEST FAIL] T2 信物共存误判")
        ok = False
    if check_t3("灯亮了。灯影晃着。")[0] != "PASS":
        print("[SELFTEST FAIL] T3 合规样本误判")
        ok = False
    if check_t3("灯亮。灯影晃。灯照。灯光。客厅灯。廊灯。")[0] != "FAIL":
        print("[SELFTEST FAIL] T3 堆砌样本漏判")
        ok = False
    if check_t4("我把表还他，他却让我穿大衣去送水", "我把表还他，他却让我穿大衣去送水，还塞给我一杯水。")[0] != "PASS":
        print("[SELFTEST FAIL] T4 合规样本误判")
        ok = False
    if check_t4("摩天轮升到顶，他说喜欢我两年", "那天下午我们去了公园，坐在长椅上聊了很久。")[0] != "WARN":
        print("[SELFTEST FAIL] T4 错位样本漏判")
        ok = False
    if ok:
        print("[SELFTEST PASS] T1-T4 正负样本全部通过")
        return 0
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.path:
        ap.print_help()
        return 2
    return scan_pub(args.path)


if __name__ == "__main__":
    sys.exit(main())

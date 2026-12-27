# -*- coding: utf-8 -*-
"""章节标题质量门禁（纯字符串判断，跨模型结果一致）。

对象：每章「第N章｜场景标题」这串文章标题（公众号后台标题栏实际填入值）。
唯一 FAIL 是整串去空白后超过 64 字（平台字段上限）；其余均为 WARN，只提示不阻断。

判据：
  L1 字段上限  mp_full 整串去空白逐字计，>64 FAIL
  L2 前 8 字锚点  场景标题前 8 字须含人物/冲突/数字/疑问之一，纯铺垫开头 WARN
  L3 组内同质  同书双段式占比 >=60% 或前 6 字重复 >=3 条且占比 >=60% WARN
  L4 禁用词  震惊/重磅/炸裂/吓得/天塌了/99% 的人/没想到/连续感叹号或省略号 WARN
  L5 去重  相邻两章场景标题编辑相似度 >=0.7 WARN
  L6 场景长度  15-22 通过，之外 WARN（26 以上仍 WARN，不阻断）

用法：
  python gate_title_quality.py <发布目录>            扫描并输出 WARN
  python gate_title_quality.py <发布目录> --report   只读诊断，汇总清单，不写任何文件
  python gate_title_quality.py --selftest            离线自检
"""
import argparse
import json
import os
import re
import sys

TITLE_MAX = 64          # 平台字段上限，唯一 FAIL
SCENE_MIN = 15
SCENE_REC = 22
SCENE_WARN = 26

BANNED = ["震惊", "重磅", "炸裂", "吓得", "天塌了", "99% 的人", "没想到", "99%的人"]
PUNCT_RUN = re.compile(r"[!！]{2,}|[?？]{2,}|[。．…]{2,}|…{2,}")

# L2 前 8 字锚点词表：人物 / 冲突 / 数字 / 疑问
ANCHOR_WORDS = ["谁", "为什么", "怎么", "竟", "却", "被", "让", "只", "就", "才",
                "原来", "到底", "结果", "不该", "不能", "偏要", "非要", "反手", "直接",
                "劝", "拉黑", "骂", "打", "拆", "发现", "查出", "查出", "拦住", "砸", "扔",
                "跪下", "磕头", "撕", "退", "逼", "揭", "翻", "认错", "求", "赶"]
# 具体物件：带数量词或可指认的实物，前 8 字出现也算锚点
OBJECT = re.compile(r"[一二三四五六七八九十百千万几两半]+[碗个条块张封句顿枚颗件只把张份]+|"
                    r"戒指|项链|手表|手机|合同|协议|离婚协议|和离书|报告|鉴定|照片|转账|借条|户口本|房产证|"
                    r"四季豆|咖啡|梅花|箭|刀|血|眼泪|膝盖|方向盘")
# 纯铺垫开头：前 8 字是动作铺垫、无冲突结果
VAGUE_START = re.compile(r"^(他让我|我算了算|我走进|那一天|那天|后来|于是|接着|然后|他说|她说)")

TWO_PART = re.compile(r"^[^，,]+[，,][^，,]+$")


def count_chars(s):
    """去空白后逐字计字符，中英文数字标点各算 1"""
    return len(re.sub(r"\s+", "", s or ""))


def scene_of(title):
    """从「第N章｜场景标题」剥出场景标题主体"""
    t = re.sub(r"\s+", "", title or "")
    m = re.match(r"^第\d+章[｜|](.*)$", t)
    return m.group(1) if m else t


def full_title(no, scene):
    return "第%d章｜%s" % (no, scene)


def edit_ratio(a, b):
    """归一化编辑距离，1 表示完全相同"""
    if not a and not b:
        return 1.0
    la, lb = len(a), len(b)
    dp = list(range(lb + 1))
    for i in range(1, la + 1):
        prev = dp[0]
        dp[0] = i
        for j in range(1, lb + 1):
            cur = dp[j]
            dp[j] = min(dp[j] + 1, dp[j - 1] + 1,
                        prev + (0 if a[i - 1] == b[j - 1] else 1))
            prev = cur
    dist = dp[lb]
    return 1.0 - dist / max(la, lb)


def check_l1(no, scene):
    full = full_title(no, scene)
    n = count_chars(full)
    return ("FAIL", ["整串 %d 字超 %d" % (n, TITLE_MAX)]) if n > TITLE_MAX else ("PASS", [])


def check_l2(scene):
    sc = re.sub(r"\s+", "", scene or "")
    head8 = sc[:8]
    if VAGUE_START.match(head8):
        return ("WARN", ["前 8 字为铺垫开头：" + head8])
    if re.search(r"\d", head8) or any(w in head8 for w in ANCHOR_WORDS) or OBJECT.search(head8):
        return ("PASS", [])
    if re.search(r"[？?！!]", scene or ""):
        return ("PASS", [])
    return ("WARN", ["前 8 字未见人物/冲突/数字/疑问锚点：" + head8])


def check_l3(scenes):
    n = len(scenes)
    if n == 0:
        return ("PASS", [])
    two = sum(1 for s in scenes if TWO_PART.match(re.sub(r"\s+", "", s)))
    detail = []
    if n >= 4 and two * 100.0 / n >= 60:
        detail.append("双段式占比 %d/%d=%.0f%%" % (two, n, two * 100.0 / n))
    from collections import Counter
    heads = Counter(re.sub(r"\s+", "", s)[:6] for s in scenes)
    for h, c in heads.items():
        if c >= 3 and c * 100.0 / n >= 60:
            detail.append("前 6 字重复 %d 条：%s" % (c, h))
    return ("WARN", detail) if detail else ("PASS", [])


def check_l4(scene):
    hit = [w for w in BANNED if w in (scene or "")]
    if PUNCT_RUN.search(scene or ""):
        hit.append("连续标点")
    return ("WARN", ["禁用词或标点：" + "/".join(hit)]) if hit else ("PASS", [])


def check_l5(prev, cur):
    if not prev:
        return ("PASS", [])
    r = edit_ratio(re.sub(r"\s+", "", prev), re.sub(r"\s+", "", cur))
    return ("WARN", ["与上一章相似度 %.2f" % r]) if r >= 0.7 else ("PASS", [])


def check_l6(scene):
    n = count_chars(scene)
    if n < SCENE_MIN:
        return ("WARN", ["场景标题 %d 字，低于推荐区 %d 至 %d" % (n, SCENE_MIN, SCENE_REC)])
    if n > SCENE_REC:
        return ("WARN", ["场景标题 %d 字，超推荐区，仅提示不阻断（%d 字为提示线）" % (n, SCENE_WARN)])
    return ("PASS", [])


def load_parts(pub):
    """读章节标题：优先 _标题.json 的 parts，其次根目录 NN 标题.txt 去编号"""
    out = []
    j = os.path.join(pub, "_标题.json")
    if os.path.exists(j):
        try:
            data = json.load(open(j, encoding="utf-8"))
            for p in data.get("parts", []):
                out.append((int(p.get("no", 0)), (p.get("mp") or p.get("title") or "").strip()))
            out.sort(key=lambda x: x[0])
            return out
        except Exception:
            pass
    for name in sorted(os.listdir(pub)):
        if name.endswith(".txt") and re.match(r"^\d{2}\s", name):
            no = int(name[:2])
            title = re.sub(r"^\d+\s+", "", os.path.splitext(name)[0]).strip()
            out.append((no, scene_of(title)))
    return out


def scan_pub(pub, report=False):
    parts = load_parts(pub)
    if not parts:
        print("[ERROR] 未找到章节标题：%s" % pub)
        return 2
    scenes = [s for _, s in parts]
    fails, warns = 0, 0
    for no, scene in parts:
        st, det = check_l1(no, scene)
        if st == "FAIL":
            fails += 1
            print("[FAIL] L1 字段上限 | %02d | %s" % (no, "/".join(det)))
        for code, fn in (("L2 前8字锚点", lambda: check_l2(scene)),
                         ("L4 禁用词", lambda: check_l4(scene)),
                         ("L6 场景长度", lambda: check_l6(scene))):
            st, det = fn()
            if st == "WARN":
                warns += 1
                print("[WARN] %s | %02d | %s" % (code, no, "/".join(det)))
    st, det = check_l3(scenes)
    if st == "WARN":
        warns += len(det)
        print("[WARN] L3 组内同质 | " + "；".join(det))
    for i in range(1, len(scenes)):
        st, det = check_l5(scenes[i - 1], scenes[i])
        if st == "WARN":
            warns += 1
            print("[WARN] L5 去重 | %02d | %s" % (parts[i][0], "/".join(det)))
    print("[门禁] FAIL %d 条，WARN %d 条（章节 %d 篇）" % (fails, warns, len(parts)))
    if report:
        print("[报告] 只读诊断，未写入任何文件")
    return 1 if fails else 0


def selftest():
    ok = True
    cases_ok = [
        (check_l1(1, "我把一桌饭倒进垃圾桶，跟他提了离婚"), "PASS"),
        (check_l2("婆婆劝我忍，我直接拉黑"), "PASS"),
        (check_l2("婆婆劝我忍，我一句句拆穿"), "PASS"),
        (check_l2("一碗没熟的四季豆，把他送进医院"), "PASS"),
        (check_l3(["把一桌饭倒进垃圾桶跟他说离婚", "一碗没熟的四季豆把他送进医院",
                   "他敲开门淡淡说一句这是我老婆", "他红着眼问我当三究竟行不行"]), "PASS"),
        (check_l4("他把赢来的金戒指，轻轻搁进了我手心"), "PASS"),
        (check_l5("婆婆劝我忍，我直接拉黑", "一碗没熟的四季豆，把他送进医院"), "PASS"),
        (check_l6("他把赢来的金戒指，轻轻搁进了我手心"), "PASS"),
    ]
    cases_bad = [
        (check_l1(1, "这是一个很长的场景标题" * 6), "FAIL"),
        (check_l2("我走进那间屋子"), "WARN"),
        (check_l2("我算了算自己的家底"), "WARN"),
        (check_l3(["婆婆劝我忍，我直接拉黑"] * 3 + ["一碗没熟的四季豆，把他送进医院"] * 1), "WARN"),
        (check_l4("震惊！他竟这样对我"), "WARN"),
        (check_l5("婆婆劝我忍我直接拉黑", "婆婆劝我忍我直接拉黑"), "WARN"),
        (check_l6("短"), "WARN"),
        (check_l2("他说了一句话然后离开"), "WARN"),
    ]
    for (st, det), exp in cases_ok + cases_bad:
        if not isinstance(st, str):
            st = st[0]
        if st != exp:
            print("[SELFTEST FAIL] 期望 %s 实际 %s | %s" % (exp, st, det))
            ok = False
    if ok:
        print("[SELFTEST PASS] L1-L6 正负样本全部通过")
        return 0
    return 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("path", nargs="?")
    ap.add_argument("--selftest", action="store_true")
    ap.add_argument("--report", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.path:
        ap.print_help()
        return 2
    return scan_pub(args.path, args.report)


if __name__ == "__main__":
    sys.exit(main())

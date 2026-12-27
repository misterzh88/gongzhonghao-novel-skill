# -*- coding: utf-8 -*-
"""continuity_check.py — 跨章连续性最小台账（道具、人物称呼、时间线）

设计约束：
  1. 纯字符串规则，确定性，跨模型结果一致。
  2. 道具组混用判 FAIL，人物与时间线只判 WARN，不做内容级语义判断。
  3. 规则可在发布目录放 连续性规则.json 覆盖：{"道具组":[[...]],"称呼组":[[...]],"豁免":["..."]}

用法：
  python continuity_check.py <发布目录>
  python continuity_check.py <发布目录> --rules <规则.json>
  python continuity_check.py --selftest
"""
import argparse
import glob
import json
import os
import re
import sys
import tempfile

DEFAULT_RULES = {
    "道具组": [["柴犬", "萨摩耶"], ["猫咪", "小猫"]],
    "称呼组": [],
    "豁免": []
}
IGNORE_NAME_TOKENS = {"无", "众人", "全员", "所有人", "大家", "旁人", "众人皆", "其余人"}
CN_NUM = {"零": 0, "一": 1, "二": 2, "两": 2, "三": 3, "四": 4, "五": 5, "六": 6, "七": 7, "八": 8, "九": 9}


def cn2int(s):
    if s.isdigit():
        return int(s)
    if s == "十":
        return 10
    total, tmp = 0, 0
    for ch in s:
        if ch in CN_NUM:
            tmp = CN_NUM[ch]
        elif ch == "十":
            total += (tmp or 1) * 10
            tmp = 0
        elif ch == "百":
            total += (tmp or 1) * 100
            tmp = 0
    return total + tmp


def load_rules(root, explicit=None):
    rules = dict(DEFAULT_RULES)
    p = explicit or os.path.join(root, "连续性规则.json")
    if os.path.isfile(p):
        try:
            obj = json.load(open(p, encoding="utf-8"))
        except (ValueError, OSError):
            raise SystemExit("连续性规则.json 解析失败：" + p)
        for k in ("道具组", "称呼组"):
            if k in obj and isinstance(obj[k], list):
                rules[k] = [list(g) for g in obj[k] if isinstance(g, list) and len(g) >= 2]
        if isinstance(obj.get("豁免"), list):
            rules["豁免"] = [str(x) for x in obj["豁免"]]
    return rules


def chapters(root):
    return sorted(d for d in os.listdir(root)
                  if re.fullmatch(r"\d{2,3}", d) and os.path.isdir(os.path.join(root, d)))


def read_body(root, nn):
    d = os.path.join(root, nn)
    cands = [os.path.join(d, nn + ".txt"), os.path.join(d, "章节.txt"), os.path.join(d, "正文.txt")]
    for c in cands:
        if os.path.isfile(c):
            return open(c, encoding="utf-8", errors="ignore").read()
    txts = [f for f in glob.glob(os.path.join(d, "*.txt")) if not f.endswith(".url.txt")]
    if txts:
        return open(sorted(txts)[0], encoding="utf-8", errors="ignore").read()
    roots = glob.glob(os.path.join(root, nn + " *.txt"))
    if roots:
        return open(sorted(roots)[0], encoding="utf-8", errors="ignore").read()
    return ""


def read_summary(root, nn):
    p = os.path.join(root, "章节摘要", nn + ".txt")
    if not os.path.isfile(p):
        return {}
    out = {}
    for line in open(p, encoding="utf-8", errors="ignore"):
        m = re.match(r"^\s*([^:：]+)[:：]\s*(.*)$", line)
        if m:
            out[m.group(1).strip()] = m.group(2).strip()
    return out


def roster(root):
    """从 人物形象卡.md 提取人物主名与别名，只做宽松匹配用"""
    p = os.path.join(root, "人物形象卡.md")
    people = {}
    if not os.path.isfile(p):
        return people
    text = open(p, encoding="utf-8", errors="ignore").read()
    for m in re.finditer(r"^##\s*主角[：:]\s*([^\s（(]+)(?:[（(]([^）)]*)[）)])?", text, re.M):
        names = [m.group(1)]
        if m.group(2):
            names += [x.strip() for x in re.split(r"[，,、]", m.group(2)) if x.strip()]
        people[m.group(1)] = [n for n in names if len(n) >= 2 and n not in {"主角", "我"}]
    for m in re.finditer(r"^-\s*([\u4e00-\u9fa5]{2,4})[（(][^）)]*[）)]\s*[：:]", text, re.M):
        people.setdefault(m.group(1), [m.group(1)])
    return people


def exempt(msg, rules):
    return any(x and x in msg for x in rules.get("豁免", []))


def check(root, rules=None, roster_people=None):
    rules = rules or load_rules(root)
    people = roster_people if roster_people is not None else roster(root)
    dirs = chapters(root)
    bodies = {nn: read_body(root, nn) for nn in dirs}
    out = []

    # 1 道具组：同一互斥组出现两种叫法，判 FAIL
    for grp in rules.get("道具组", []):
        found = {}
        for nn in dirs:
            for name in grp:
                if name in bodies[nn]:
                    found.setdefault(name, []).append(nn)
        if len(found) >= 2:
            msg = "道具组跨章混用：" + " / ".join("%s(第%s章)" % (k, ",".join(found[k])) for k in found)
            if not exempt(msg, rules):
                out.append({"level": "FAIL", "code": "D1", "msg": msg})

    # 2 称呼组：同章出现同组两种称呼，判 WARN
    for grp in rules.get("称呼组", []):
        for nn in dirs:
            hit = [name for name in grp if name in bodies[nn]]
            if len(hit) >= 2:
                msg = "第%s章 同章混用称呼：%s" % (nn, " / ".join(hit))
                if not exempt(msg, rules):
                    out.append({"level": "WARN", "code": "N1", "msg": msg})

    # 3 人物变化核对：摘要称在场或在变，正文须出现该人物任一称呼；未登记人物仅告警
    for nn in dirs:
        field = read_summary(root, nn).get("人物变化", "")
        if not field or field == "无":
            continue
        for tok in [t.strip() for t in re.split(r"[、，,;；]", field) if t.strip()]:
            if tok in IGNORE_NAME_TOKENS or len(tok) < 2:
                continue
            matched = [prim for prim, names in people.items() if prim in tok or any(n in tok for n in names)]
            if not matched:
                msg = "第%s章 摘要人物变化提及未登记人物：%s" % (nn, tok)
                if not exempt(msg, rules):
                    out.append({"level": "WARN", "code": "N2", "msg": msg})
                continue
            for prim in matched:
                names = people.get(prim, [prim])
                if bodies[nn] and not any(n in bodies[nn] for n in names):
                    msg = "第%s章 摘要称「%s」有变化但正文未出现其名（可用别名未登记）" % (nn, prim)
                    if not exempt(msg, rules):
                        out.append({"level": "WARN", "code": "N3", "msg": msg})

    # 4 时间线：明写年份或第N天，跨章倒退判 WARN（倒叙可能合法，故只提醒）
    years, days = [], []
    for nn in dirs:
        body = bodies[nn]
        ym = re.search(r"((?:19|20)\d{2})年", body)
        if ym:
            years.append((nn, int(ym.group(1))))
        dm = re.search(r"第([一二三四五六七八九十百零两\d]+)天", body)
        if dm:
            days.append((nn, cn2int(dm.group(1))))
    for label, seq in (("年份", years), ("第N天", days)):
        for (n1, v1), (n2, v2) in zip(seq, seq[1:]):
            if v2 < v1:
                msg = "时间线倒退：第%s章 %s 到第%s章 %s" % (n1, v1, n2, v2)
                if not exempt(msg, rules):
                    out.append({"level": "WARN", "code": "T1", "msg": msg})
    return out


def selftest():
    root = tempfile.mkdtemp(prefix="continuity_selftest_")
    os.makedirs(os.path.join(root, "01"))
    os.makedirs(os.path.join(root, "02"))
    os.makedirs(os.path.join(root, "章节摘要"))
    open(os.path.join(root, "人物形象卡.md"), "w", encoding="utf-8").write(
        "# 人物形象卡\n## 主角：宋昭（我，垫底师姐）\n- 江满（反派）：女\n")
    rules = {"道具组": [["柴犬", "萨摩耶"]], "称呼组": [["宋昭", "师姐"]], "豁免": []}
    rules_path = os.path.join(root, "连续性规则.json")
    json.dump(rules, open(rules_path, "w", encoding="utf-8"), ensure_ascii=False)

    def write(nn, body, summary=None):
        open(os.path.join(root, nn, nn + ".txt"), "w", encoding="utf-8").write(body)
        if summary is not None:
            open(os.path.join(root, "章节摘要", nn + ".txt"), "w", encoding="utf-8").write(summary)

    write("01", "宋昭抱着柴犬站在门口。2019年冬天她回到老宅。", "一句话剧情：她回家。\n人物变化：宋昭从隐忍变为决绝。\n章末钩子：门开了。")
    write("02", "江满把萨摩耶玩偶塞给她。2018年那场雪她记得。", "一句话剧情：她收下玩偶。\n人物变化：陌生人出现。\n章末钩子：玩偶会动。")
    res = check(root, rules)
    codes = {r["code"] for r in res}
    assert "D1" in codes, "道具组混用应 FAIL"
    assert "N2" in codes, "未登记人物应 WARN"
    assert "T1" in codes, "年份倒退应 WARN"
    assert any(r["level"] == "FAIL" and r["code"] == "D1" for r in res)
    # 同章混用称呼
    write("02", "宋昭听见有人喊师姐。", "一句话剧情：她收下玩偶。\n人物变化：无\n章末钩子：玩偶会动。")
    res2 = check(root, rules)
    assert any(r["code"] == "N1" for r in res2), "同章称呼混用应 WARN"
    # 豁免生效
    rules["豁免"] = ["道具组跨章混用"]
    res3 = check(root, rules)
    assert not any(r["code"] == "D1" for r in res3), "豁免应生效"
    # 干净样例零发现
    clean = tempfile.mkdtemp(prefix="continuity_clean_")
    os.makedirs(os.path.join(clean, "01"))
    os.makedirs(os.path.join(clean, "章节摘要"))
    open(os.path.join(clean, "人物形象卡.md"), "w", encoding="utf-8").write("# 人物形象卡\n## 主角：林晚（我）\n- 陆沉（助理）：男\n")
    open(os.path.join(clean, "01", "01.txt"), "w", encoding="utf-8").write("林晚推开门，陆沉站在窗边。")
    open(os.path.join(clean, "章节摘要", "01.txt"), "w", encoding="utf-8").write("一句话剧情：她推门。\n人物变化：陆沉从沉默变为开口。\n章末钩子：灯灭了。")
    assert check(clean, {"道具组": [], "称呼组": [], "豁免": []}) == [], "干净样例不应有发现"
    print("[SELFTEST PASS] 道具 FAIL、称呼 WARN、人物未登记 WARN、时间线倒退 WARN、豁免、干净样例 全过")
    return 0


def main():
    ap = argparse.ArgumentParser(description="跨章连续性最小台账")
    ap.add_argument("root", nargs="?")
    ap.add_argument("--rules")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--selftest", action="store_true")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.root or not os.path.isdir(args.root):
        ap.error("需要发布目录")
    rules = load_rules(args.root, args.rules)
    res = check(os.path.abspath(args.root), rules)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        for r in res:
            print("%s [%s] %s" % (r["level"], r["code"], r["msg"]))
        fails = sum(1 for r in res if r["level"] == "FAIL")
        warns = sum(1 for r in res if r["level"] == "WARN")
        print("连续性检查：FAIL %d | WARN %d" % (fails, warns))
    return 1 if any(r["level"] == "FAIL" for r in res) else 0


if __name__ == "__main__":
    sys.exit(main())

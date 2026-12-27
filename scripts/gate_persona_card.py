# -*- coding: utf-8 -*-
"""人物卡违规词门禁（纯字符串匹配，跨模型结果一致）。

v1.1.2 定案：身材描述词（乳沟、低胸、胸部高耸、胸腰臀、衣料紧贴、
前凸后翘、臀腿曲线）一律不拦，允许深乳沟、胸部丰满、曲线有致。
只拦真正违反公众号规范的三类红线：露点、透点、裸露走光。
命中任一黑名单词即退出码 1，输出命中词与行号。
用法：
  python gate_persona_card.py <人物形象卡.md>
  python gate_persona_card.py <发布目录>            扫描目录下全部 .md
  python gate_persona_card.py --selftest            离线自检
"""
import argparse
import os
import sys

BLACKLIST = [
    "露点", "透点", "裸露", "走光", "三点全露",
]

CLEAN_SAMPLE = (
    "# 人物形象卡\n\n## 主角：何苗\n\n"
    "- 颜值与身材锚点：鹅蛋脸明艳，五官精致，胸部丰满，深乳沟，身形匀称有曲线，气质妩媚。低胸领口，衣料紧贴勾勒曲线。\n"
    "- 标志服装：低胸晚礼服，前凸后翘，臀腿曲线饱满，胸部高耸。\n"
    "- 气质：胸腰臀反差强烈，深乳沟，举止大方。\n"
)

DIRTY_SAMPLES = [
    "- 颜值与身材锚点：胸部高耸饱满，乳沟微现，三点全露。",
    "- 标志服装：低胸透明装，露点。",
    "- 古代装：透点薄纱，衣料紧贴。",
    "- 服装：裸露上半身，走光。",
    "- 气质：深乳沟但无遮蔽物遮挡，露点。",
]


def scan_text(text):
    hits = []
    for lineno, line in enumerate(text.splitlines(), 1):
        for word in BLACKLIST:
            if word in line:
                hits.append((lineno, word, line.strip()[:80]))
    return hits


def scan_path(path):
    files = []
    if os.path.isdir(path):
        for root, _dirs, names in os.walk(path):
            for name in names:
                if name.lower().endswith(".md"):
                    files.append(os.path.join(root, name))
    elif os.path.isfile(path):
        files.append(path)
    else:
        print("[ERROR] 路径不存在:", path)
        return 2
    total = 0
    for f in files:
        text = open(f, encoding="utf-8", errors="ignore").read()
        hits = scan_text(text)
        for lineno, word, snippet in hits:
            total += 1
            print("[FAIL] %s 第%d行 命中「%s」 | %s" % (f, lineno, word, snippet))
    if total:
        print("[门禁] 人物卡露骨词命中 %d 处，判不合格" % total)
        return 1
    print("[门禁] 人物卡露骨词命中 0 处，PASS（扫描 %d 个 md）" % len(files))
    return 0


def selftest():
    ok = True
    if scan_text(CLEAN_SAMPLE):
        print("[SELFTEST FAIL] 合规样本误判")
        ok = False
    for i, sample in enumerate(DIRTY_SAMPLES, 1):
        hits = scan_text(sample)
        if not hits:
            print("[SELFTEST FAIL] 违规样本 %d 漏判" % i)
            ok = False
    if len(BLACKLIST) < 5:
        print("[SELFTEST FAIL] 黑名单条目不足")
        ok = False
    if ok:
        print("[SELFTEST PASS] 合规样本 1 条通过，违规样本 %d 条全部拦截" % len(DIRTY_SAMPLES))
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
    return scan_path(args.path)


if __name__ == "__main__":
    sys.exit(main())

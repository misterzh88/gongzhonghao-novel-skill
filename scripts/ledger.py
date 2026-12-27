# -*- coding: utf-8 -*-
"""ledger.py — 章级发布台账（publish_ledger.json）与状态落盘（状态.json）

状态五级单调：planned < generated < draft < published < reviewed
用法：
  python ledger.py status <发布目录>
  python ledger.py set <发布目录> --chapter NN [--state draft] [--url U] [--published-at T]
                                  [--scheduled-date D] [--album-added] [--note 文本]
  python ledger.py check <发布目录>
  python ledger.py fingerprint <发布目录> --chapter NN
  python ledger.py sync-state <发布目录> [--last "执行命令"]
  python ledger.py --selftest
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time

STATES = ["planned", "generated", "draft", "published", "reviewed"]


def now():
    return time.strftime("%Y-%m-%d %H:%M:%S")


def today():
    return time.strftime("%Y-%m-%d")


def load(root):
    p = os.path.join(root, "publish_ledger.json")
    if not os.path.isfile(p):
        return {"book": "", "chapters": {}}
    try:
        obj = json.load(open(p, encoding="utf-8"))
    except (ValueError, OSError):
        raise SystemExit("publish_ledger.json 解析失败，先修复 JSON")
    if not isinstance(obj, dict):
        raise SystemExit("publish_ledger.json 顶层须为对象")
    obj.setdefault("chapters", {})
    return obj


def save(root, obj):
    obj["_updated"] = now()
    obj.setdefault("book", "")
    with open(os.path.join(root, "publish_ledger.json"), "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)
        fh.write("\n")


def chapter_dirs(root):
    return sorted(d for d in os.listdir(root)
                  if re.fullmatch(r"\d{2,3}", d) and os.path.isdir(os.path.join(root, d)))


def chapter_title(root, nn):
    for name in sorted(os.listdir(root)):
        if name.endswith(".txt") and re.match(r"^%s\s" % re.escape(nn), name):
            return re.sub(r"^\d+\s*", "", name[:-4]).strip()
    return ""


def state_of(ledger, nn):
    c = ledger.get("chapters", {}).get(nn) or {}
    return c.get("state", "planned")


def is_published(ledger, nn):
    return state_of(ledger, nn) in ("published", "reviewed")


def ensure_chapter(ledger, nn):
    ledger.setdefault("chapters", {})
    if nn not in ledger["chapters"]:
        ledger["chapters"][nn] = {
            "state": "planned", "title": "", "html_sha256": "", "html_version": 0,
            "article_url": "", "published_at": "", "scheduled_date": "",
            "album_added": False, "review_filled": False, "tags": [], "note": ""
        }
    return ledger["chapters"][nn]


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


# ---------- 子命令 ----------

def cmd_status(root, brief=False):
    led = load(root)
    dirs = chapter_dirs(root)
    chapters = sorted(set(dirs) | set(led.get("chapters", {}).keys()))
    if not chapters:
        print("未发现章节")
        return 0
    print("章 | 状态 | 摘要 | 指纹 | 发布日期 | 链接")
    print("--- | --- | --- | --- | --- | ---")
    for nn in chapters:
        c = led.get("chapters", {}).get(nn) or {}
        st = state_of(led, nn)
        sm = "有" if os.path.isfile(os.path.join(root, "章节摘要", nn + ".txt")) else "无"
        fp = ("v%d" % c.get("html_version", 0)) if c.get("html_sha256") else "无"
        print("%s | %s | %s | %s | %s | %s" % (
            nn, st, sm, fp, c.get("published_at", "") or "-", c.get("article_url", "") or "-"))
    pub = sum(1 for n in chapters if is_published(led, n))
    print("合计 %d 章 | 已发布 %d | 待发布 %d" % (len(chapters), pub, len(chapters) - pub))
    return 0


def cmd_set(root, args):
    led = load(root)
    nn = args.chapter
    if not re.fullmatch(r"\d{2,3}", nn):
        print("章节号须为两位数字，如 03")
        return 1
    c = ensure_chapter(led, nn)
    if args.title:
        c["title"] = args.title
    elif not c.get("title"):
        c["title"] = chapter_title(root, nn)
    if args.scheduled_date:
        c["scheduled_date"] = args.scheduled_date
    if args.state:
        if args.state not in STATES:
            print("状态只能是 " + " / ".join(STATES))
            return 1
        old = c.get("state", "planned")
        if STATES.index(args.state) < STATES.index(old) and not args.force:
            print("状态不可回退：%s → %s（确需回退加 --force）" % (old, args.state))
            return 1
        c["state"] = args.state
        if args.state == "published":
            c["published_at"] = args.published_at or c.get("published_at") or now()
        if args.state == "reviewed":
            c["review_filled"] = True
    if args.published_at:
        c["published_at"] = args.published_at
    if args.url:
        c["article_url"] = args.url
    if args.album_added:
        c["album_added"] = True
    if args.tags is not None:
        tags = []
        for raw in re.split(r"[,，;；\s]+", args.tags):
            t = raw.strip().lstrip("#").strip()
            if t and t not in tags:
                tags.append(t)
        if len(tags) > 5:
            print("标签 %d 个，超平台上限 5 个，未写入（推荐 1 至 3 个）" % len(tags))
            return 1
        if len(tags) > 3:
            print("WARN 标签 %d 个，官方建议 1 至 3 个" % len(tags))
        c["tags"] = tags
    if args.note is not None:
        c["note"] = args.note
    if not led.get("book"):
        try:
            s = json.load(open(os.path.join(root, "series.json"), encoding="utf-8"))
            led["book"] = s.get("book", "")
        except (ValueError, OSError):
            pass
    save(root, led)
    print("已登记 %s：%s" % (nn, c.get("state")))
    return 0


def cmd_check(root):
    led = load(root)
    fails, warns = [], []
    dirs = chapter_dirs(root)
    keys = sorted(led.get("chapters", {}).keys())
    for nn in keys:
        c = led["chapters"][nn] or {}
        st = c.get("state", "planned")
        if st not in STATES:
            fails.append("%s 状态非法：%s" % (nn, st))
            continue
        if st in ("published", "reviewed"):
            if not c.get("article_url"):
                fails.append("%s 已发布但缺 article_url" % nn)
            if not c.get("published_at"):
                fails.append("%s 已发布但缺 published_at" % nn)
        if st == "reviewed" and not c.get("review_filled"):
            fails.append("%s 已复盘但 review_filled 未置真" % nn)
        html = os.path.join(root, nn, nn + ".html")
        cur = sha256_file(html) if os.path.isfile(html) else ""
        if st in ("generated", "draft", "published", "reviewed"):
            if not os.path.isfile(html):
                fails.append("%s 状态 %s 但缺 HTML" % (nn, st))
            elif not c.get("html_sha256"):
                warns.append("%s 缺指纹，先跑 fingerprint" % nn)
            elif cur != c.get("html_sha256"):
                warns.append("%s HTML 已修改，指纹不一致，需重新推送" % nn)
        if not c.get("title") and not chapter_title(root, nn):
            warns.append("%s 缺章节标题" % nn)
        tags = c.get("tags") or []
        if isinstance(tags, list):
            if len(tags) > 5:
                fails.append("%s 记录标签 %d 个，超平台上限 5 个" % (nn, len(tags)))
            elif len(tags) > 3:
                warns.append("%s 记录标签 %d 个，官方建议 1 至 3 个" % (nn, len(tags)))
            if len(set(tags)) != len(tags):
                warns.append("%s 标签有重复" % nn)
    # 跳章提示：后面的章已发布，前面的章仍 planned
    pub = [nn for nn in dirs if is_published(led, nn)]
    for nn in pub:
        for prev in dirs:
            if prev < nn and state_of(led, prev) == "planned":
                warns.append("%s 已发布但 %s 仍为 planned（跳章发布，确认是否有意）" % (nn, prev))
    unregistered = [d for d in dirs if d not in keys]
    for d in unregistered:
        warns.append("%s 章节目录未登记进台账" % d)
    for x in fails:
        print("FAIL " + x)
    for x in warns:
        print("WARN " + x)
    print("台账校验：FAIL %d | WARN %d | 章 %d" % (len(fails), len(warns), len(keys)))
    return 1 if fails else 0


def cmd_fingerprint(root, nn):
    led = load(root)
    if not re.fullmatch(r"\d{2,3}", nn or ""):
        print("需 --chapter NN")
        return 1
    html = os.path.join(root, nn, nn + ".html")
    if not os.path.isfile(html):
        print("未找到 HTML：" + html)
        return 1
    c = ensure_chapter(led, nn)
    h = sha256_file(html)
    if c.get("html_sha256") == h:
        print("%s 指纹未变 v%s %s" % (nn, c.get("html_version", 0), h[:12]))
        return 0
    c["html_sha256"] = h
    c["html_version"] = int(c.get("html_version", 0)) + 1
    if c.get("state", "planned") == "planned":
        c["state"] = "generated"
    if not c.get("title"):
        c["title"] = chapter_title(root, nn)
    save(root, led)
    print("%s 指纹已更新 v%d %s" % (nn, c["html_version"], h[:12]))
    return 0


def cmd_sync_state(root, last=""):
    led = load(root)
    dirs = chapter_dirs(root)
    chapters = sorted(set(dirs) | set(led.get("chapters", {}).keys()))
    published = [n for n in chapters if is_published(led, n)]
    pending = [n for n in chapters if not is_published(led, n)]
    cur = pending[0] if pending else (chapters[-1] if chapters else "")
    st = state_of(led, cur) if cur else "planned"
    phase_map = {
        "planned": "Step 1 至 Step 6 制作中",
        "generated": "Step 7 图文混排完成，待推送",
        "draft": "已进草稿，待发布与加入合集",
        "published": "已发布，待写章节摘要与回填数据",
        "reviewed": "已复盘，待规划下一章"
    }
    old = {}
    p = os.path.join(root, "状态.json")
    if os.path.isfile(p):
        try:
            old = json.load(open(p, encoding="utf-8"))
        except (ValueError, OSError):
            old = {}
    state = {
        "技能": "公众号小说",
        "更新日期": now(),
        "当前阶段": phase_map.get(st, st),
        "当前章节": cur,
        "已完成章节": published,
        "生图通道": old.get("生图通道") or "未记录",
        "阻塞项": old.get("阻塞项") or "无",
        "最近一次命令": last or old.get("最近一次命令") or "ledger.py sync-state",
        "台账摘要": {"总章数": len(chapters), "已发布": len(published), "待发布": len(pending)}
    }
    with open(p, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=2)
        fh.write("\n")
    print("已写入 状态.json：当前章节 %s | %s" % (cur or "-", state["当前阶段"]))
    return 0


def selftest():
    root = tempfile.mkdtemp(prefix="ledger_selftest_")
    os.makedirs(os.path.join(root, "01"))
    os.makedirs(os.path.join(root, "02"))
    open(os.path.join(root, "01", "01.html"), "w", encoding="utf-8").write("<html>a</html>")
    open(os.path.join(root, "02", "02.html"), "w", encoding="utf-8").write("<html>b</html>")
    assert cmd_fingerprint(root, "01") == 0
    led = load(root)
    assert state_of(led, "01") == "generated", "首次指纹应把 planned 推为 generated"
    # 状态单调校验
    save(root, led)
    ns = argparse.Namespace(chapter="01", title=None, state="published", url="https://x", published_at=None,
                            scheduled_date=None, album_added=True, note=None, force=False, tags=None)
    assert cmd_set(root, ns) == 0
    led = load(root)
    assert state_of(led, "01") == "published" and led["chapters"]["01"]["published_at"], "发布自动写时间"
    ns2 = argparse.Namespace(chapter="01", title=None, state="draft", url=None, published_at=None,
                             scheduled_date=None, album_added=False, note=None, force=False, tags=None)
    assert cmd_set(root, ns2) == 1, "状态回退应拒绝"
    ns3 = argparse.Namespace(chapter="01", title=None, state="generated", url=None, published_at=None,
                             scheduled_date=None, album_added=False, note=None, force=True, tags=None)
    assert cmd_set(root, ns3) == 0, "force 允许回退"
    # 标签：正常 3 个可写，超 5 个拒绝
    ns4 = argparse.Namespace(chapter="01", title=None, state=None, url=None, published_at=None,
                             scheduled_date=None, album_added=False, note=None, force=False,
                             tags="#书名,#仙侠,#复仇")
    assert cmd_set(root, ns4) == 0
    led = load(root)
    assert led["chapters"]["01"]["tags"] == ["书名", "仙侠", "复仇"], "标签应去 # 去重"
    ns5 = argparse.Namespace(chapter="01", title=None, state=None, url=None, published_at=None,
                             scheduled_date=None, album_added=False, note=None, force=False,
                             tags="a,b,c,d,e,f")
    assert cmd_set(root, ns5) == 1, "超 5 个标签应拒绝"
    # 改 HTML 后 check 报 WARN 指纹不一致
    open(os.path.join(root, "01", "01.html"), "w", encoding="utf-8").write("<html>changed</html>")
    assert cmd_check(root) == 0
    assert cmd_sync_state(root, "test") == 0
    st = json.load(open(os.path.join(root, "状态.json"), encoding="utf-8"))
    assert st["技能"] == "公众号小说" and "当前章节" in st
    print("[SELFTEST PASS] 指纹、状态单调、回退拒绝、force、check、sync-state 全部通过")
    return 0


def main():
    ap = argparse.ArgumentParser(description="章级发布台账与状态落盘")
    sub = ap.add_subparsers(dest="cmd")
    ap.add_argument("--selftest", action="store_true")
    p_st = sub.add_parser("status"); p_st.add_argument("root")
    p_set = sub.add_parser("set"); p_set.add_argument("root")
    p_set.add_argument("--chapter", required=True); p_set.add_argument("--state")
    p_set.add_argument("--title"); p_set.add_argument("--url"); p_set.add_argument("--published-at", dest="published_at")
    p_set.add_argument("--scheduled-date", dest="scheduled_date")
    p_set.add_argument("--album-added", action="store_true", dest="album_added")
    p_set.add_argument("--tags", help="后台实际使用的话题标签，逗号或空格分隔，最多 5 个，推荐 3 个")
    p_set.add_argument("--note"); p_set.add_argument("--force", action="store_true")
    p_chk = sub.add_parser("check"); p_chk.add_argument("root")
    p_fp = sub.add_parser("fingerprint"); p_fp.add_argument("root"); p_fp.add_argument("--chapter", required=True)
    p_sy = sub.add_parser("sync-state"); p_sy.add_argument("root"); p_sy.add_argument("--last", default="")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if args.cmd == "status":
        return cmd_status(args.root)
    if args.cmd == "set":
        return cmd_set(args.root, args)
    if args.cmd == "check":
        return cmd_check(args.root)
    if args.cmd == "fingerprint":
        return cmd_fingerprint(args.root, args.chapter)
    if args.cmd == "sync-state":
        return cmd_sync_state(args.root, args.last)
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())

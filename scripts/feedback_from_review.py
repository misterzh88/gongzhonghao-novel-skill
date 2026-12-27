# -*- coding: utf-8 -*-
"""把公众号小说复盘的后台指标回填到发布目录，只取数不判断。

设计约束：
  1. 不判断好坏、不设阈值、不阻断交付。
  2. 缺失写 null，不补 0。评论数为 0 照实写 0，接口未返回写 null。
  3. 按 mid 匹配，mid 取自 articles.json 的 key，详情取自 source 的 mid 参数。
  4. 纯标准库，固定词表与匹配规则，跨模型结果一致。

用法：
  python feedback_from_review.py --review-dir <复盘目录> --pub-dir <发布目录>
  python feedback_from_review.py --review-dir R --out <指定路径>
  python feedback_from_review.py --selftest
"""
import argparse
import json
import os
import re
import sys
import urllib.parse

FIELDS = [
    ("read_count", "阅读"),
    ("digg_count", "点赞"),
    ("like_count", "喜欢"),
    ("comment_count", "评论"),
    ("share_count", "分享"),
    ("collect_count", "收藏"),
    ("finish_read_rate", "完读率"),
]


def load(path):
    if not path or not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (ValueError, OSError):
        return None


def mid_of(key):
    s = str(key).replace("|", "_", 1)
    return s.partition("_")[0]


def mid_of_source(url):
    if not url or "mid=" not in str(url):
        return None
    try:
        qs = urllib.parse.parse_qs(urllib.parse.urlparse(url).query)
        return qs.get("mid", [None])[0]
    except Exception:
        return None


def build(review_dir):
    arts = load(os.path.join(review_dir, "articles.json")) or {}
    det = load(os.path.join(review_dir, "details.json")) or {}
    det_rows = det.get("results") if isinstance(det, dict) else det
    det_rows = det_rows or []

    by_mid = {}
    for row in det_rows:
        if not isinstance(row, dict):
            continue
        mid = mid_of_source(row.get("source"))
        if mid:
            by_mid[mid] = row

    chapters = []
    matched = 0
    for key, art in arts.items():
        if not isinstance(art, dict):
            continue
        mid = mid_of(key)
        d = by_mid.get(mid) or {}
        rec = {
            "mid": mid,
            "title": art.get("title") or "",
            "date": art.get("date") or "",
        }
        for field, label in FIELDS:
            rec[label] = d.get(field)
        rec["has_detail"] = bool(d)
        if d:
            matched += 1
        chapters.append(rec)

    chapters.sort(key=lambda r: r.get("date") or "")
    reads = [r["阅读"] for r in chapters if r["阅读"] is not None]
    finishes = [r["完读率"] for r in chapters if r["完读率"] is not None]
    summary = {
        "章节数": len(chapters),
        "匹配详情数": matched,
        "阅读合计": sum(reads) if reads else None,
        "阅读中位数": _median(reads),
        "阅读最高": max(reads) if reads else None,
        "完读率中位数": _median(finishes),
    }
    return {
        "source": "公众号后台单篇详情，经公众号小说复盘技能归一",
        "judgement": "仅取数，不判断好坏，不设阈值",
        "summary": summary,
        "chapters": chapters,
    }


def _median(values):
    xs = sorted(v for v in values if v is not None)
    if not xs:
        return None
    n = len(xs)
    if n % 2:
        return xs[n // 2]
    return (xs[n // 2 - 1] + xs[n // 2]) / 2.0


def selftest():
    import tempfile
    root = tempfile.mkdtemp(prefix="feedback_selftest_")
    arts = {
        "100_1": {"title": "第一章", "date": "2026-01-01 09:00"},
        "101_1": {"title": "第二章", "date": "2026-01-02 09:00"},
        "102_1": {"title": "第三章", "date": "2026-01-03 09:00"},
    }
    det = {"results": [
        {"source": "https://mp.weixin.qq.com/s?mid=100&idx=1", "read_count": 10,
         "digg_count": 1, "comment_count": 0, "finish_read_rate": 0.5},
        {"source": "https://mp.weixin.qq.com/s?mid=101&idx=1", "read_count": 20,
         "digg_count": None, "comment_count": 2, "finish_read_rate": 0.25},
    ]}
    json.dump(arts, open(os.path.join(root, "articles.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    json.dump(det, open(os.path.join(root, "details.json"), "w", encoding="utf-8"),
              ensure_ascii=False)
    r = build(root)
    assert r["summary"]["章节数"] == 3, "章节数错误"
    assert r["summary"]["匹配详情数"] == 2, "匹配数错误"
    assert r["summary"]["阅读合计"] == 30, "阅读合计错误"
    assert r["summary"]["阅读中位数"] == 15, "中位数错误"
    assert r["summary"]["阅读最高"] == 20, "最高错误"
    ch = {c["mid"]: c for c in r["chapters"]}
    assert ch["100"]["评论"] == 0, "评论 0 应照实写 0"
    assert ch["101"]["喜欢"] is None, "缺失应写 null"
    assert ch["102"]["阅读"] is None, "未匹配章节阅读应为 null"
    assert ch["102"]["has_detail"] is False, "未匹配章节不应有详情"
    print("[SELFTEST PASS] 取数、缺失、零值、匹配、汇总全部通过")
    return 0


def main():
    ap = argparse.ArgumentParser(description="复盘指标回填到发布目录，只取数不判断")
    ap.add_argument("--review-dir", help="复盘目录，含 articles.json 与 details.json")
    ap.add_argument("--pub-dir", help="发布目录，输出其中的 复盘回填.json")
    ap.add_argument("--out", help="直接指定输出路径，优先于 --pub-dir")
    ap.add_argument("--selftest", action="store_true", help="离线自检")
    args = ap.parse_args()
    if args.selftest:
        return selftest()
    if not args.review_dir:
        ap.error("需要 --review-dir")
    out = args.out or (os.path.join(args.pub_dir, "复盘回填.json") if args.pub_dir else None)
    if not out:
        ap.error("需要 --pub-dir 或 --out")
    result = build(args.review_dir)
    parent = os.path.dirname(os.path.abspath(out))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=1)
    s = result["summary"]
    print("已写入 %s" % out)
    print("章节 %d · 匹配 %d · 阅读合计 %s · 中位 %s" % (
        s["章节数"], s["匹配详情数"], s["阅读合计"], s["阅读中位数"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())

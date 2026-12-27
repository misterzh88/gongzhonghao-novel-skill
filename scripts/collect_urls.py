"""collect_urls.py — 零令牌模式：把 agnes 取图时旁注的公网直链汇总成 image-urls.json。

背景：agnes 出图落盘时会写同名 `<图片>.url.txt`，里面是 COS 公网 https 直链。
不经过任何本地重采样的图片，可直接用该直链作为公众号粘贴外链，省去图床上传（Step 6）。

适用：正文配图（agnes 原生 3:4）。经过裁切/叠字的封面类不可复用无字底图直链；
2026-12-14 实测公众号编辑器接受 base64 内联，本机工作台封面字段支持本地绝对路径与
base64，直接填 <小说目录>/合集封面.jpg 即可预览与上传，不需要图床令牌。

用法:
  python collect_urls.py <发布目录>            # 合并写入 image-urls.json
  python collect_urls.py <发布目录> --dry      # 只报告，不写文件
"""

import argparse
import json
import os
import re
import sys

SKIP_DIR = {"__pycache__"}


def scan(root):
    """返回 {键: 直链}，键为 NN/文件名。"""
    found = {}
    for sub in sorted(os.listdir(root)):
        sub_path = os.path.join(root, sub)
        if not os.path.isdir(sub_path) or sub in SKIP_DIR:
            continue
        if not (re.fullmatch(r"\d+", sub) or sub in ("主页", "封面")):
            continue
        for name in sorted(os.listdir(sub_path)):
            if not name.endswith(".url.txt"):
                continue
            img_name = name[: -len(".url.txt")]
            img_path = os.path.join(sub_path, img_name)
            if not os.path.isfile(img_path):
                continue
            try:
                with open(os.path.join(sub_path, name), encoding="utf-8") as f:
                    url = f.read().strip()
            except OSError:
                continue
            if url.startswith("http"):
                found[f"{sub}/{img_name}"] = url
    return found


def main():
    ap = argparse.ArgumentParser(description="agnes 直链汇总为 image-urls.json（零令牌模式）")
    ap.add_argument("root", help="发布目录")
    ap.add_argument("--dry", action="store_true", help="只报告不写文件")
    args = ap.parse_args()

    root = os.path.abspath(args.root)
    if not os.path.isdir(root):
        print("目录不存在：" + root, file=sys.stderr)
        return 2

    found = scan(root)
    target = os.path.join(root, "image-urls.json")
    table = {}
    if os.path.exists(target):
        try:
            with open(target, encoding="utf-8") as f:
                table = json.load(f)
        except (OSError, json.JSONDecodeError):
            table = {}

    before = len(table)
    table.update(found)

    # 统计缺直链的图片
    missing = []
    for sub in sorted(os.listdir(root)):
        sub_path = os.path.join(root, sub)
        if not os.path.isdir(sub_path) or not re.fullmatch(r"\d+", sub):
            continue
        for name in sorted(os.listdir(sub_path)):
            if not re.search(r"\.(jpe?g|png)$", name, re.I):
                continue
            if f"{sub}/{name}" not in table:
                missing.append(f"{sub}/{name}")

    print(f"扫描到直链 {len(found)} 条 | 原表 {before} 条 | 合并后 {len(table)} 条")
    if missing:
        print(f"仍缺直链 {len(missing)} 张（经本地处理的封面类可填本地路径或 base64，无需图床令牌）：")
        for m in missing[:20]:
            print("  - " + m)

    if args.dry:
        print("--dry 模式，未写文件")
        return 0

    with open(target, "w", encoding="utf-8") as f:
        json.dump(table, f, ensure_ascii=False, indent=1, sort_keys=True)
    print("已写入 " + target)
    return 0


if __name__ == "__main__":
    sys.exit(main())

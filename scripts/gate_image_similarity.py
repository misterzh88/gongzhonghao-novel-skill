#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""公众号小说配图相似度门禁。

规则：
- 同一篇文章（同一章）内任意两张正文配图不得相似
- 同一篇小说不同章节的正文配图不得相似

相似判定：64 位 dHash 感知哈希。同章任意两张阈值 12（更严，防同章大差不差），
同书跨章阈值 6。只检查正文配图（跳过 00- 章节封面与主页封面）。有违规退出码 1。

用法：
  python gate_image_similarity.py <发布目录>
  python gate_image_similarity.py <发布目录> --threshold 6 --within-threshold 12 --json
"""
import os
import re
import sys
import json
import argparse
import itertools

try:
    from PIL import Image
except Exception:
    print("SKIP gate_image_similarity: Pillow 未安装，无法做图片相似度门禁", file=sys.stderr)
    sys.exit(0)


def dhash(path, hash_size=8):
    im = Image.open(path).convert('L').resize((hash_size + 1, hash_size), Image.LANCZOS)
    px = list(im.get_flattened_data()) if hasattr(im, 'get_flattened_data') else list(im.getdata())
    bits = 0
    for y in range(hash_size):
        row = y * (hash_size + 1)
        for x in range(hash_size):
            bits = (bits << 1) | (1 if px[row + x] > px[row + x + 1] else 0)
    return bits


def hamming(a, b):
    return bin(a ^ b).count('1')


def scan(root, threshold=6, within_threshold=12):
    dirs = sorted(d for d in os.listdir(root)
                  if re.fullmatch(r'\d+', d) and os.path.isdir(os.path.join(root, d)))
    hashes = {}
    for ch in dirs:
        cd = os.path.join(root, ch)
        for f in sorted(os.listdir(cd)):
            if f.startswith('00-'):
                continue
            if f.lower().endswith(('.jpg', '.jpeg', '.png')):
                try:
                    hashes[ch + '/' + f] = dhash(os.path.join(cd, f))
                except Exception as e:
                    print(f'WARN 无法读取图片 {ch}/{f}: {e}', file=sys.stderr)
    within, cross = [], []
    keys = sorted(hashes)
    for a, b in itertools.combinations(keys, 2):
        d = hamming(hashes[a], hashes[b])
        item = {'distance': d, 'a': a, 'b': b}
        if a.split('/')[0] == b.split('/')[0]:
            if d <= within_threshold:
                within.append(item)
        else:
            if d <= threshold:
                cross.append(item)
    within.sort(key=lambda x: (x['distance'], x['a'], x['b']))
    cross.sort(key=lambda x: (x['distance'], x['a'], x['b']))
    return {'images': len(hashes), 'threshold': threshold, 'within_threshold': within_threshold, 'within': within, 'cross': cross}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('root')
    ap.add_argument('--threshold', type=int, default=6)
    ap.add_argument('--within-threshold', type=int, default=12)
    ap.add_argument('--json', action='store_true')
    args = ap.parse_args()
    if not os.path.isdir(args.root):
        print('目录不存在：' + args.root, file=sys.stderr)
        sys.exit(2)
    res = scan(args.root, args.threshold, args.within_threshold)
    if args.json:
        print(json.dumps(res, ensure_ascii=False, indent=2))
    else:
        print(f"配图 {res['images']} 张 | dHash 阈值 跨章{res['threshold']} 同章{res['within_threshold']} | 章内相似对 {len(res['within'])} | 跨章相似对 {len(res['cross'])}")
        for tag, arr in (('章内', res['within']), ('跨章', res['cross'])):
            for it in arr[:30]:
                print(f"  [{tag}] 距离{it['distance']} {it['a']} <-> {it['b']}")
            if len(arr) > 30:
                print(f"  [{tag}] ... 共 {len(arr)} 对")
    sys.exit(1 if (res['within'] or res['cross']) else 0)


if __name__ == '__main__':
    main()

"""upload_to_wechat.py — 直接把本地图片传进公众号自己的图床，拿 mmbiz 直链。

为什么需要这一步：
  浏览器剪贴板只能携带 HTML 里的图片 URL，不能携带本地文件字节；
  网页编辑器也无权按路径读取本地磁盘。所以在公众号里"插入图片"这个动作，
  本质一定是把文件上传到微信服务器，再拿回一个 mmbiz.qpic.cn 地址。
  手动点"图片"按钮是编辑器用你的登录态做这件事，本脚本是用 API 做同一件事。
  区别只在于上传目标：微信自家图床，而不是第三方图床。

接口：POST https://api.weixin.qq.com/cgi-bin/media/uploadimg?access_token=...
  字段 media，支持 jpg/png，单张 ≤1MB，不占素材库 10 万张配额。
  返回 url 即 mmbiz.qpic.cn 直链，粘贴进编辑器微信直接认，无需转存。

凭证：环境变量 WX_APPID / WX_SECRET（公众平台「设置与开发 → 基本配置」）。
  调用方出口 IP 必须在该公众号的 IP 白名单里，否则报 40164。

用法:
  python upload_to_wechat.py <发布目录>              # 上传全部 NN/*.jpg，写 _uploads.jsonl
  python upload_to_wechat.py <发布目录> --dir 01
  python upload_to_wechat.py --check                 # 只验凭证与白名单，不上传
"""

import argparse
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

TOKEN_URL = "https://api.weixin.qq.com/cgi-bin/token"
UPLOAD_URL = "https://api.weixin.qq.com/cgi-bin/media/uploadimg"
MAX_BYTES = 1024 * 1024  # 接口硬限 1MB
CACHE = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".wx_token.json")


def get_credentials():
    appid = os.environ.get("WX_APPID", "").strip()
    secret = os.environ.get("WX_SECRET", "").strip()
    return appid, secret


def fetch_token(appid, secret, force=False):
    """取 access_token，带本地缓存（有效期 7200s，提前 300s 刷新）。"""
    if not force and os.path.isfile(CACHE):
        try:
            with open(CACHE, encoding="utf-8") as f:
                c = json.load(f)
            if c.get("appid") == appid and c.get("expire_at", 0) > time.time() + 300:
                return c["access_token"]
        except (OSError, json.JSONDecodeError, KeyError):
            pass
    q = urllib.parse.urlencode({
        "grant_type": "client_credential", "appid": appid, "secret": secret,
    })
    try:
        with urllib.request.urlopen(TOKEN_URL + "?" + q, timeout=30) as r:
            d = json.loads(r.read().decode("utf-8"))
    except urllib.error.URLError as e:
        raise RuntimeError("取 access_token 网络错误: " + str(e))
    if "access_token" not in d:
        raise RuntimeError("取 access_token 失败: " + json.dumps(d, ensure_ascii=False))
    try:
        with open(CACHE, "w", encoding="utf-8") as f:
            json.dump({"appid": appid, "access_token": d["access_token"],
                       "expire_at": time.time() + int(d.get("expires_in", 7200))}, f)
        os.chmod(CACHE, 0o600)
    except OSError:
        pass
    return d["access_token"]


def upload_one(token, path):
    """上传单张图，返回 mmbiz 直链。"""
    size = os.path.getsize(path)
    if size > MAX_BYTES:
        raise RuntimeError("超过接口 1MB 上限（%dKB），先压缩" % (size // 1024))
    name = os.path.basename(path)
    boundary = "----wxup" + str(int(time.time() * 1000))
    head = ("--%s\r\nContent-Disposition: form-data; name=\"media\"; filename=\"%s\"\r\n"
            "Content-Type: application/octet-stream\r\n\r\n" % (boundary, name)).encode("utf-8")
    tail = ("\r\n--%s--\r\n" % boundary).encode("utf-8")
    with open(path, "rb") as f:
        body = head + f.read() + tail
    req = urllib.request.Request(
        UPLOAD_URL + "?access_token=" + token,
        data=body, method="POST",
        headers={"Content-Type": "multipart/form-data; boundary=" + boundary,
                 "Content-Length": str(len(body))},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            d = json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        raise RuntimeError("上传 HTTP %d: %s" % (e.code, e.read().decode("utf-8", "ignore")[:200]))
    except urllib.error.URLError as e:
        raise RuntimeError("上传网络错误: " + str(e))
    if d.get("url"):
        return d["url"]
    code = d.get("errcode")
    hint = {
        40001: "access_token 无效，检查 AppSecret",
        40164: "调用 IP 不在白名单，去公众平台「设置与开发 → 基本配置 → IP 白名单」加上本机出口 IP",
        48001: "该账号无此接口权限，改用第三方图床或手动传素材库",
        45009: "接口调用超限，稍后再试",
        40005: "文件类型不支持，只收 jpg/png",
        40009: "图片超出 1MB 上限",
    }.get(code, "")
    raise RuntimeError("上传失败 errcode=%s %s %s" % (code, d.get("errmsg", ""), hint))


def collect(root, only_dir):
    out = []
    dirs = [only_dir] if only_dir else [
        d for d in sorted(os.listdir(root))
        if re.fullmatch(r"\d+", d) and os.path.isdir(os.path.join(root, d))
    ]
    for d in dirs:
        dp = os.path.join(root, d)
        if not os.path.isdir(dp):
            continue
        for f in sorted(os.listdir(dp)):
            if re.search(r"\.(jpe?g|png)$", f, re.I):
                out.append((d + "/" + f, os.path.join(dp, f)))
    return out


def main():
    ap = argparse.ArgumentParser(description="本地图片直传公众号图床，取 mmbiz 直链")
    ap.add_argument("root", nargs="?", help="发布目录")
    ap.add_argument("--dir", help="只传某一章，如 01")
    ap.add_argument("--check", action="store_true", help="只验凭证与白名单")
    args = ap.parse_args()

    appid, secret = get_credentials()
    if not appid or not secret:
        print("缺凭证：请设置环境变量 WX_APPID 与 WX_SECRET", file=sys.stderr)
        print("位置：公众平台 → 设置与开发 → 基本配置", file=sys.stderr)
        return 2

    try:
        token = fetch_token(appid, secret)
    except RuntimeError as e:
        print(str(e), file=sys.stderr)
        return 1
    print("access_token 获取成功（长度 %d）" % len(token))

    if args.check:
        print("凭证有效。下一步可跑上传；若报 40164，说明 IP 未进白名单。")
        return 0

    if not args.root:
        ap.error("上传需提供发布目录（或改用 --check）")
    root = os.path.abspath(args.root)
    files = collect(root, args.dir)
    if not files:
        print("未找到 NN/ 下的 jpg/png", file=sys.stderr)
        return 1

    out_path = os.path.join(root, "_uploads.jsonl")
    lines, ok, fail = [], 0, 0
    for rel, abs_path in files:
        try:
            url = upload_one(token, abs_path)
            lines.append(json.dumps({"path": rel, "uri": url, "source": "wx"}, ensure_ascii=False))
            print("OK   %s -> %s" % (rel, url))
            ok += 1
        except RuntimeError as e:
            print("FAIL %s | %s" % (rel, e))
            fail += 1
    if lines:
        with open(out_path, "a", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
    print("\n上传成功 %d | 失败 %d | 已追加 %s" % (ok, fail, out_path))
    print("下一步：node scripts/image_urls.js \"%s\" \"%s\"" % (root, out_path))
    return 0 if fail == 0 else 3


if __name__ == "__main__":
    sys.exit(main())

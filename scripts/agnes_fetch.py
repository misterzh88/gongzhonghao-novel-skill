"""Agnes AI 取图，内置实现，不依赖任何外部技能或第三方库。

模型默认 agnes-image-2.5-flash（可用 AGNES_IMAGE_MODEL 覆盖）。
默认端点为中国站 https://api.agnes-ai.cn，
2026-12-13 21:56 复测：新 key（sk-6sh4 开头）在 api.agnes-ai.cn 连续 4 次 200，
在 apihub.agnes-ai.cn 返回 401 无效令牌，故新 key 归属 api.agnes-ai.cn。
旧 key（sk-V1Ed 开头）曾于同日在 api.agnes-ai.cn 401，两代 key 归属端点不同。
可用 AGNES_API_BASE 覆盖切换（如旧 key 走 apihub.agnes-ai.cn）。
国际站 https://apihub.agnes-ai.com 本机代理不通。

两站请求体差异（2026-12-13 实测核对）：
  国际站：size 用显式像素串（如 "768x1024"）或档位 1K-4K，无 ratio 参数；
          图生图 image 只放 extra_body，顶层 image 字段无效。
  中国站：size 档位 "1K" + ratio 参数；图生图 image 顶层与 extra_body 双写。

关键设计：
  全书出图同源。主书封（Step 2 纯文生图产出）是全链人物基准，
  其余图（后台头图、章节封面、正文配图）以它作 --ref-image 走图生图，
  同一模型同一人物基准，一致性从源头保证。
  Agnes 输出无平台水印，全书无去水印环节。

网络路径：本机 shell 代理 (127.0.0.1:27036) 拒绝国际站 CONNECT，
Windows 系统代理 (127.0.0.1:10809) 可达。代理优先级：
  AGNES_PROXY 环境变量 > Windows 系统代理（注册表）> 默认。

key 读取顺序（中国站优先）：AGNES_AI_CN_KEY（可逗号分隔多 key）>
AGNES_AI_CN_KEYS（可逗号分隔多 key）> AGNES_API_KEY（国际站）。
环境变量缺失时回退读 Windows 用户级注册表（HKCU 的 Environment 键），
覆盖 WorkBuddy 子进程读不到 User 级变量的情形。仍缺失时明确报错退出，不静默降级。

多 key 轮换（2026-12-15 定案）：中国站可配多个 key，生图请求按顺序尝试，
遇 401/403（令牌无效）或 429（限流）自动换下一个 key 重试，全部耗尽才报错。
key 池顺序为 AGNES_AI_CN_KEY 中的 key 在前，AGNES_AI_CN_KEYS 中的 key 在后。

统一入口已迁到 novel_image.py，本脚本保留底层调用函数与旧命令兼容（main 转交 novel_image）。

用法:
  python agnes_fetch.py --prompt "..." --ref-image 主书封.jpg --ratio 3:4 --output NN/01-场景.jpg
  python agnes_fetch.py --selftest
"""

import argparse
import base64
import json
import mimetypes
import os
import sys
import urllib.error
import urllib.parse
import urllib.request

API_BASE_DEFAULT = "https://api.agnes-ai.cn"
GENERATE_PATH = "/v1/images/generations"
DEFAULT_MODEL = os.environ.get("AGNES_IMAGE_MODEL", "agnes-image-2.5-flash")
KEY_ENVS = ("AGNES_AI_CN_KEY", "AGNES_API_KEY")
KEYS_ENVS = ("AGNES_AI_CN_KEYS",)  # 中国站多 key 池，逗号分隔
RATIOS = ("1:1", "3:4", "4:3", "16:9", "9:16", "2:3", "3:2", "21:9")
# 国际站按显式像素取图，非标准比例由服务端自动映射到最近标准输出尺寸
SIZE_BY_RATIO = {
    "1:1": "1024x1024",
    "3:4": "768x1024",
    "4:3": "1024x768",
    "16:9": "1344x768",
    "9:16": "768x1344",
    "2:3": "832x1216",
    "3:2": "1216x832",
    "21:9": "1536x640",
}


class FetchError(RuntimeError):
    pass


def get_api_base():
    base = os.environ.get("AGNES_API_BASE", "").strip().rstrip("/")
    return base or API_BASE_DEFAULT


def _read_user_env(name):
    """读 Windows 用户级注册表环境变量（HKCU\\Environment）。非 Windows 或失败返回空串。"""
    try:
        import winreg  # noqa: PLC0415
    except ImportError:
        return ""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            val, _ = winreg.QueryValueEx(k, name)
            return (val or "").strip()
    except OSError:
        return ""


def _split_keys(raw):
    """把逗号/分号/换行分隔的 key 串拆成去重保序列表。"""
    if not raw:
        return []
    out, seen = [], set()
    for part in raw.replace(";", ",").replace("\n", ",").replace("\r", ",").split(","):
        v = part.strip()
        if v and v not in seen:
            seen.add(v)
            out.append(v)
    return out


def pick_keys():
    """按优先级收集中国站 key 池，再补国际站兜底 key。

    返回 [(来源, key), ...]，顺序即轮换顺序：AGNES_AI_CN_KEY 的 key 在前，
    AGNES_AI_CN_KEYS 的 key 在后，最后是国际站 AGNES_API_KEY（无轮换，单 key）。
    """
    keys = []
    seen = set()
    for env in ("AGNES_AI_CN_KEY", "AGNES_AI_CN_KEYS", "AGNES_API_KEY"):
        v = os.environ.get(env, "").strip()
        for k in _split_keys(v):
            if k not in seen:
                seen.add(k)
                keys.append((env, k))
    # 环境变量读不到时回退注册表（WorkBuddy 子进程可能不继承 User 级变量）
    for env in ("AGNES_AI_CN_KEY", "AGNES_AI_CN_KEYS", "AGNES_API_KEY"):
        v = _read_user_env(env)
        for k in _split_keys(v):
            if k not in seen:
                seen.add(k)
                keys.append((env, k))
    # 国际站 key 只做兜底，不参与中国站轮换池；剔除后单独放回末尾
    cn_keys = [(e, k) for e, k in keys if e == "AGNES_AI_CN_KEY" or e == "AGNES_AI_CN_KEYS"]
    intl_keys = [(e, k) for e, k in keys if e == "AGNES_API_KEY"]
    return cn_keys + intl_keys


def build_proxy():
    """AGNES_PROXY > Windows 注册表系统代理 > 默认（env 变量由 urllib 处理）。"""
    p = os.environ.get("AGNES_PROXY", "").strip()
    if p:
        return {"http": p, "https": p}
    try:
        reg = urllib.request.getproxies_registry()
        if isinstance(reg, dict) and (reg.get("https") or reg.get("http")):
            return reg
    except Exception:
        pass
    return None


def make_opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler(build_proxy() or {}))


def http_json(url, payload, headers, timeout=180):
    opener = make_opener()
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with opener.open(req, timeout=timeout) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        detail = e.read().decode("utf-8", errors="ignore")[:400]
        raise FetchError("生图 HTTP " + str(e.code) + ": " + detail)
    except urllib.error.URLError as e:
        raise FetchError("生图网络错误: " + str(e))


def download(url_or_data, output, timeout=120):
    opener = make_opener()
    if url_or_data.startswith("data:"):
        b64 = url_or_data.split(",", 1)[1]
        data = base64.b64decode(b64)
    else:
        req = urllib.request.Request(url_or_data, headers={"User-Agent": "Mozilla/5.0"})
        try:
            with opener.open(req, timeout=timeout) as resp:
                data = resp.read()
        except urllib.error.HTTPError as e:
            raise FetchError("图片下载 HTTP " + str(e.code))
        except urllib.error.URLError as e:
            raise FetchError("图片下载网络错误: " + str(e))
    if len(data) < 1024:
        raise FetchError("图片数据过小，疑似失败响应: " + str(len(data)) + "B")
    parent = os.path.dirname(os.path.abspath(output))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    with open(output, "wb") as f:
        f.write(data)
    return len(data)


def normalize_ref(ref):
    """公网 URL 原样返回；本地文件转 base64 data URL。
    MIME 按文件头魔数判定（扩展名常与真实格式不符，如 .jpg 实为 PNG，
    sensenova /images/edits 会因此报 data URL media type does not match）。"""
    parsed = urllib.parse.urlparse(ref)
    if parsed.scheme in ("http", "https"):
        return ref
    if not os.path.isfile(ref):
        raise FetchError("参考图文件不存在: " + ref)
    with open(ref, "rb") as f:
        raw = f.read()
    mime = None
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        mime = "image/png"
    elif raw[:3] == b"\xff\xd8\xff":
        mime = "image/jpeg"
    elif raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        mime = "image/webp"
    elif raw[:6] in (b"GIF87a", b"GIF89a"):
        mime = "image/gif"
    if not mime:
        mime, _ = mimetypes.guess_type(ref)
        if not mime or not mime.startswith("image/"):
            ext = os.path.splitext(ref)[1].lower().lstrip(".")
            mime = "image/" + ext if ext else "image/png"
            if mime == "image/jpg":
                mime = "image/jpeg"
    b64 = base64.b64encode(raw).decode("ascii")
    return "data:" + mime + ";base64," + b64


def build_payload(prompt, ratio, ref_images, model=DEFAULT_MODEL):
    """按端点构造请求体。国际站与请求体规格见模块 docstring。"""
    if ratio not in RATIOS:
        raise FetchError("不支持的比例: " + ratio)
    is_cn = get_api_base().rstrip("/").endswith("agnes-ai.cn")
    extra = {"response_format": "url"}
    if ref_images:
        normalized = [normalize_ref(r) for r in ref_images]
        extra["image"] = normalized
    payload = {"model": model, "prompt": prompt.strip()}
    if is_cn:
        payload["size"] = "1K"
        payload["ratio"] = ratio
        if ref_images:
            payload["image"] = extra["image"]
    else:
        payload["size"] = SIZE_BY_RATIO[ratio]
    payload["extra_body"] = extra
    return payload


def extract_url(result):
    """从响应取图片 URL，兼容 b64_json。"""
    try:
        item = result["data"][0]
    except (KeyError, IndexError, TypeError):
        raise FetchError("响应格式异常: " + json.dumps(result, ensure_ascii=False)[:300])
    if item.get("url"):
        return item["url"]
    if item.get("b64_json"):
        return "data:image/png;base64," + item["b64_json"]
    raise FetchError("响应无 url 或 b64_json")


def fetch(prompt, ratio, ref_images, output):
    keys = pick_keys()
    if not keys:
        raise FetchError(
            "缺少 Agnes key 环境变量，请配置 " + " 或 ".join(KEY_ENVS)
            + " 或 " + " 或 ".join(KEYS_ENVS)
            + "（中国站 key 对应 AGNES_AI_CN_KEY / AGNES_AI_CN_KEYS，国际站 key 对应 AGNES_API_KEY）"
        )
    payload = build_payload(prompt, ratio, ref_images)
    url = None
    last_err = None
    for idx, (src, key) in enumerate(keys):
        try:
            result = http_json(
                get_api_base() + GENERATE_PATH,
                payload,
                {"Content-Type": "application/json", "Authorization": "Bearer " + key},
            )
            url = extract_url(result)
            break
        except FetchError as e:
            last_err = e
            # 令牌失效（401/403）或限流（429）时换下一个 key 重试，其余错误直接失败
            if idx + 1 < len(keys) and ("HTTP 401" in str(e) or "HTTP 403" in str(e) or "HTTP 429" in str(e)):
                print("key 不可用（" + src + "），换下一个 key 重试", file=sys.stderr)
                continue
            raise
    if url is None:
        raise FetchError("全部 " + str(len(keys)) + " 个 key 均失败：" + str(last_err))
    size = download(url, output)
    # 旁注公网直链：零令牌模式下可直接作为 image-urls.json 取值，省去上传
    try:
        with open(output + ".url.txt", "w", encoding="utf-8") as f:
            f.write(url)
    except OSError:
        pass
    return url, size


def selftest():
    """离线自检：双端点 payload、参考图、比例、key 前置、代理探测、落盘。不联网。"""
    # 1 国际站文生图 payload：显式 size，无 ratio 键
    os.environ["AGNES_API_BASE"] = "https://apihub.agnes-ai.com"
    p1 = build_payload("一只猫", "3:4", [])
    assert "ratio" not in p1, "国际站不应带 ratio"
    assert p1["size"] == "768x1024", "3:4 应映射 768x1024"
    assert p1["extra_body"]["response_format"] == "url", "response_format 缺失"
    assert p1["model"] == DEFAULT_MODEL, "模型名不符"

    # 2 国际站图生图：image 只在 extra_body，顶层不得有 image
    import tempfile
    tmp = tempfile.NamedTemporaryFile(suffix=".png", delete=False)
    tmp.write(b"\x89PNG\r\n\x1a\n" + b"0" * 2048)
    tmp.close()
    try:
        p2 = build_payload("人物保持不变", "21:9", [tmp.name])
        assert "image" not in p2, "国际站顶层不得有 image"
        assert len(p2["extra_body"]["image"]) == 1, "extra_body.image 缺失"
        assert p2["extra_body"]["image"][0].startswith("data:image/png;base64,"), "本地参考图未转 data URL"
        assert p2["size"] == "1536x640", "21:9 应映射 1536x640"

        # 3 中国站 payload：1K + ratio，image 顶层与 extra_body 双写
        os.environ["AGNES_API_BASE"] = "https://apihub.agnes-ai.cn"
        p3 = build_payload("人物保持不变", "3:4", [tmp.name])
        assert p3["size"] == "1K" and p3["ratio"] == "3:4", "中国站应带 1K + ratio"
        assert p3["image"] == p3["extra_body"]["image"], "中国站 image 应双写"

        # 4 比例校验
        try:
            build_payload("x", "5:7", [])
            raise AssertionError("非法比例未被拦截")
        except FetchError:
            pass

        # 5 data URL 解包落盘
        out = tmp.name + ".out.png"
        n = download(p2["extra_body"]["image"][0], out)
        assert n > 1024, "data URL 落盘失败"
        os.remove(out)
    finally:
        os.remove(tmp.name)
        os.environ.pop("AGNES_API_BASE", None)

    # 6 key 缺失明确报错（不联网）。注册表兜底须临时隔离，否则会读到真实 key 而联网。
    saved = {e: os.environ.pop(e, None) for e in KEY_ENVS + KEYS_ENVS}
    orig_read = globals().get("_read_user_env")
    globals()["_read_user_env"] = lambda name: ""
    try:
        try:
            fetch("x", "3:4", [], os.devnull)
            raise AssertionError("缺 key 未被拦截")
        except FetchError as e:
            assert "AGNES_AI_CN_KEYS" in str(e), "缺 key 报错未提示多 key 变量"
    finally:
        for e, v in saved.items():
            if v is not None:
                os.environ[e] = v
        if orig_read is not None:
            globals()["_read_user_env"] = orig_read

    # 6b 多 key 拆分与顺序：逗号分隔去重保序，CN key 在前，国际站兜底在后
    saved2 = {e: os.environ.pop(e, None) for e in KEY_ENVS + KEYS_ENVS}
    globals()["_read_user_env"] = lambda name: ""
    try:
        os.environ["AGNES_AI_CN_KEY"] = "k1,k1,k2"
        os.environ["AGNES_AI_CN_KEYS"] = "k2,k3"
        os.environ["AGNES_API_KEY"] = "k-intl"
        ks = pick_keys()
        assert [k for _, k in ks] == ["k1", "k2", "k3", "k-intl"], "key 池顺序或去重错误: " + str(ks)
        assert ks[0][0] == "AGNES_AI_CN_KEY" and ks[2][0] == "AGNES_AI_CN_KEYS", "来源标记错误"
        os.environ.pop("AGNES_AI_CN_KEYS")
        assert [k for _, k in pick_keys()] == ["k1", "k2", "k-intl"], "剔除 KEYS 后顺序错误"
    finally:
        for e, v in saved2.items():
            if v is not None:
                os.environ[e] = v
        globals()["_read_user_env"] = orig_read

    # 7 代理探测返回 dict 或 None，结构合法
    px = build_proxy()
    assert px is None or (isinstance(px, dict) and all(isinstance(v, str) for v in px.values())), "代理结构非法"

    print("agnes_fetch selftest 通过：双端点 payload、参考图、比例、key 前置、代理探测、落盘")


def main():
    """兼容旧命令：非自检调用一律转交统一入口 novel_image.py
    （默认 agnes 三 key 顺序轮换，耗尽自动切 sensenova，可 --provider sensenova 指定）。"""
    if "--selftest" in sys.argv:
        selftest()
        return 0
    import novel_image  # noqa: PLC0415
    return novel_image.main(sys.argv[1:])


if __name__ == "__main__":
    sys.exit(main())

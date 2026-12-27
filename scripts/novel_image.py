"""全书统一取图入口（2026-12-19 定案）：可指定生图模型，池化轮换，耗尽自动通知。

规则（用户定案，任何大模型照此执行结果一致）：
  1. 未指定模型：默认 agnes（agnes-image-2.5-flash）。
  2. 指定 sensenova（--provider sensenova 或 --model sensenova-*）：只用 sensenova，不回退 agnes。
  3. agnes 三个中国站 key 顺序使用，一个用完或不可用自动换下一个；三个全部用完自动切 sensenova。
  4. sensenova 固定只用 sensenova-u1.6-lite；两个 key 顺序使用，一个额度用完或不可用自动换另一个，两个全耗尽才算耗尽。
  5. 任一 key 或模型用完/不可用立即打印 [通知] 行；全部耗尽打印 [通知] 并退出码 2，写状态文件。
  6. 停用状态持久化在 ~/.novel_image/state.json，跨多次取图累计，不会每次重试已耗尽 key。
     python scripts/novel_image.py --status           查看池状态
     python scripts/novel_image.py --reset-exhausted  清空停用记录（换新 key 后执行）

key 来源：
  agnes     AGNES_AI_CN_KEY / AGNES_AI_CN_KEYS（环境变量，缺失回退 Windows 用户级注册表）→ ~/.agnes/config.json
  sensenova SENSENOVA_API_KEYS / SENSENOVA_API_KEY（环境变量或注册表）
            → ~/.sensenova/config.json 的 api_keys（数组）或 api_key
密钥不写进技能文件与交付文档。

sensenova 端点 https://token.sensenova.cn/v1（Bearer 鉴权）：
  纯文生图 POST /images/generations
  图生图   POST /images/edits，参考图放 images[].image_url（data URI，最多 5 张）
  2026-12-19 实测：两个 key 均可生图，response_format=url 返回 https 直链（约 11s 出 1024x1024）。
  /v1/models 仅 sensenova-u1.6-lite 一个图像输出模型，本技能锁定该模型，--model 只接受它。
  两个 key 顺序消耗：key1 可用就一直用 key1，额度用完或 401/403/429 才停用并换 key2。
  prompt_extend 固定关闭，保证逐字 prompt 不被改写（封面标题字句依赖原文）。
  size 映射（宽高为 32 的倍数）：3:4→1152x1536，1:1→1024x1024，4:3→1536x1152，
  16:9→1536x864，9:16→864x1536，2:3→1024x1536，3:2→1536x1024，21:9→1568x672。

用法:
  python scripts/novel_image.py --prompt "..." --ratio 3:4 --output NN/01-处境.jpg
  python scripts/novel_image.py --prompt "..." --ratio 3:4 -o NN/01.jpg --ref-image 主页/主书封_base.jpg
  python scripts/novel_image.py --provider sensenova --prompt "..." --ratio 3:4 -o NN/01.jpg
  python scripts/novel_image.py --status
  python scripts/novel_image.py --reset-exhausted
  python scripts/novel_image.py --selftest
"""

import argparse
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import agnes_fetch  # noqa: E402

STATE_FILE = os.path.expanduser("~/.novel_image/state.json")
SENSENOVA_CONFIG = os.path.expanduser("~/.sensenova/config.json")
AGNES_CONFIG = os.path.expanduser("~/.agnes/config.json")

AGNES_DEFAULT_MODEL = os.environ.get("AGNES_IMAGE_MODEL", "agnes-image-2.5-flash")
SENSENOVA_BASE = "https://token.sensenova.cn/v1"
SENSENOVA_DEFAULT_MODELS = ["sensenova-u1.6-lite"]
SENSENOVA_SIZES = {
    "1:1": "1024x1024",
    "3:4": "1152x1536",
    "4:3": "1536x1152",
    "16:9": "1536x864",
    "9:16": "864x1536",
    "2:3": "1024x1536",
    "3:2": "1536x1024",
    "21:9": "1568x672",
}
QUOTA_HINTS = (
    "quota", "insufficient", "balance", "credit", "exhausted", "limit exceeded",
    "too many requests", "rate limit", "额度", "积分", "余额", "不足", "超限", "限流",
)


class AllExhausted(RuntimeError):
    """全部生图通道已用完或不可用，须通知用户补充 key。"""


class PromptRejected(RuntimeError):
    """内容审核或参数错误，与 key 无关，不消耗 key。"""


def notify(msg):
    print("[通知] " + msg, flush=True)


# ---------- 状态文件 ----------

def _empty_state():
    return {
        "exhausted_agnes_keys": [],
        "exhausted_sensenova_keys": [],
        "exhausted_sensenova_models": [],
        "notices": [],
        "updated": "",
    }


def load_state():
    st = _empty_state()
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            for k in st:
                if k in data and isinstance(data[k], type(st[k])):
                    st[k] = data[k]
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    return st


def save_state(st):
    st["updated"] = time.strftime("%Y-%m-%d %H:%M:%S")
    parent = os.path.dirname(STATE_FILE)
    try:
        if parent and not os.path.isdir(parent):
            os.makedirs(parent, exist_ok=True)
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, indent=2)
    except OSError:
        pass


def reset_exhausted():
    st = _empty_state()
    save_state(st)
    print("已清空生图停用记录：" + STATE_FILE)


def _key_id(provider, key):
    """密钥指纹（不落盘明文）：sha1 前 10 位 + 末 4 位。"""
    h = hashlib.sha1(key.encode("utf-8")).hexdigest()[:10]
    return provider + ":" + h + ":" + key[-4:]


def _tail(key):
    return key[-4:]


def _mark(st, field, item_id, human, reason):
    if item_id not in st[field]:
        st[field].append(item_id)
    line = human + " 已用完或不可用（" + reason + "），已停用。"
    st["notices"] = (st["notices"] + [time.strftime("%Y-%m-%d %H:%M:%S") + " " + line])[-30:]
    save_state(st)
    notify(line)


def _record_notice(st, line):
    st["notices"] = (st["notices"] + [time.strftime("%Y-%m-%d %H:%M:%S") + " " + line])[-30:]
    save_state(st)
    notify(line)


# ---------- key 收集 ----------

def _read_user_env(name):
    return agnes_fetch._read_user_env(name)


def _split(raw):
    return agnes_fetch._split_keys(raw)


def agnes_keys():
    """agnes 中国站 key 池（顺序固定）：AGNES_AI_CN_KEY → AGNES_AI_CN_KEYS。
    无中国站 key 时回退 AGNES_API_KEY。环境变量缺失回退注册表，再回退 ~/.agnes/config.json。"""
    cn, other = [], []
    for src, key in agnes_fetch.pick_keys():
        if src in ("AGNES_AI_CN_KEY", "AGNES_AI_CN_KEYS"):
            cn.append(key)
        else:
            other.append(key)
    if not cn:
        cn = other
    if not cn:
        try:
            with open(AGNES_CONFIG, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            cn = _split(cfg.get("api_key", "")) if isinstance(cfg, dict) else []
        except (FileNotFoundError, json.JSONDecodeError, OSError):
            pass
    return cn


def sensenova_keys():
    pool = []
    for name in ("SENSENOVA_API_KEYS", "SENSENOVA_API_KEY"):
        for k in _split(os.environ.get(name, "")):
            if k not in pool:
                pool.append(k)
    for name in ("SENSENOVA_API_KEYS", "SENSENOVA_API_KEY"):
        for k in _split(_read_user_env(name)):
            if k not in pool:
                pool.append(k)
    try:
        with open(SENSENOVA_CONFIG, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        if isinstance(cfg, dict):
            vals = cfg.get("api_keys")
            if isinstance(vals, list):
                for k in vals:
                    k = str(k).strip()
                    if k and k not in pool:
                        pool.append(k)
            for k in _split(str(cfg.get("api_key", ""))):
                if k not in pool:
                    pool.append(k)
    except (FileNotFoundError, json.JSONDecodeError, OSError):
        pass
    return pool


def sensenova_models(explicit=None):
    """sensenova 固定只用 sensenova-u1.6-lite（2026-12-19 用户定案）。
    --model 传其他 sensenova-* 直接拒绝；环境变量与配置文件的 models 字段不再生效。"""
    locked = SENSENOVA_DEFAULT_MODELS[0]
    if explicit and explicit.strip() != locked:
        raise PromptRejected("sensenova 只允许模型 " + locked + "，收到 " + explicit.strip())
    return [locked]


# ---------- agnes ----------

def _err_status(msg):
    # agnes_fetch.http_json 抛 "生图 HTTP 429: ..."
    if "HTTP " in msg:
        try:
            return int(msg.split("HTTP ", 1)[1][:3])
        except (ValueError, IndexError):
            return 0
    return 0


def _is_key_dead(status, msg):
    low = msg.lower()
    return status in (401, 403, 429) or any(h in low for h in QUOTA_HINTS)


def _agnes_call(prompt, ratio, ref_images, model, key):
    """单 key 单次调用。返回 url。抛 FetchError。"""
    payload = agnes_fetch.build_payload(prompt, ratio, ref_images, model=model)
    result = agnes_fetch.http_json(
        agnes_fetch.get_api_base() + agnes_fetch.GENERATE_PATH,
        payload,
        {"Content-Type": "application/json", "Authorization": "Bearer " + key},
    )
    return agnes_fetch.extract_url(result)


def _agnes_generate(st, prompt, ratio, ref_images, explicit_model=None):
    """顺序消耗 agnes key 池。返回 (url, model, key)。全部不可用抛 AllExhausted 由上层决定。"""
    keys = agnes_keys()
    if not keys:
        return None
    model = explicit_model or AGNES_DEFAULT_MODEL
    pool = [k for k in keys if _key_id("agnes", k) not in st["exhausted_agnes_keys"]]
    skipped = len(keys) - len(pool)
    if skipped and not pool:
        notify("agnes 三个 key 均已停用（累计耗尽 " + str(skipped) + " 个），切换 sensenova。")
        return None
    for key in pool:
        kid = _key_id("agnes", key)
        for attempt in (1, 2):
            try:
                url = _agnes_call(prompt, ratio, ref_images, model, key)
                return url, model, key
            except agnes_fetch.FetchError as e:
                msg = str(e)
                status = _err_status(msg)
                if _is_key_dead(status, msg):
                    _mark(st, "exhausted_agnes_keys", kid,
                          "agnes key ****" + _tail(key), "HTTP " + str(status) if status else msg[:60])
                    break
                if status in (500, 502, 503, 504) or status == 0:
                    if attempt == 1:
                        time.sleep(3)
                        continue
                    notify("agnes key ****" + _tail(key) + " 临时不可用（" + msg[:80] + "），换下一个 key。")
                    break
                raise PromptRejected("agnes 请求被拒绝（与 key 无关）：" + msg[:200])
    left = len([k for k in keys if _key_id("agnes", k) not in st["exhausted_agnes_keys"]])
    if left == 0:
        notify("agnes 三个 key 已全部用完或不可用，自动切换 sensenova。")
    else:
        notify("本轮 agnes 未取到图，剩余可用 key " + str(left) + " 个。")
    return None


# ---------- sensenova ----------

def _no_proxy_opener():
    return urllib.request.build_opener(urllib.request.ProxyHandler({}))


def _sensenova_request(method, url, key, body=None, timeout=300):
    headers = {"Authorization": "Bearer " + key}
    data = None
    if body is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(body, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with _no_proxy_opener().open(req, timeout=timeout) as r:
            raw = r.read().decode("utf-8", "replace")
            status = r.status
    except urllib.error.HTTPError as e:
        raw = e.read().decode("utf-8", "replace")
        status = e.code
    except Exception as e:  # noqa: BLE001
        return 0, None, type(e).__name__ + ": " + str(e)
    try:
        js = json.loads(raw)
    except Exception:  # noqa: BLE001
        js = None
    return status, js, raw


def _sensenova_err(js, raw):
    if isinstance(js, dict):
        err = js.get("error")
        if isinstance(err, dict):
            return str(err.get("message") or err)
        if err:
            return str(err)
        if js.get("message"):
            return str(js["message"])
    return (raw or "")[:300]


def _sensenova_payload(model, prompt, ratio, ref_images, output=None):
    if ratio not in SENSENOVA_SIZES:
        raise PromptRejected("sensenova 不支持比例 " + ratio)
    payload = {
        "model": model,
        "prompt": prompt.strip(),
        "n": 1,
        "size": SENSENOVA_SIZES[ratio],
        "watermark": False,
        "response_format": "url",
        "output_format": "jpeg" if str(output or "").lower().endswith((".jpg", ".jpeg")) else "png",
        "prompt_extend": False,
        "self_correction": True,
    }
    if ref_images:
        payload["images"] = [{"image_url": agnes_fetch.normalize_ref(r)} for r in ref_images[:5]]
    return payload


def _sensenova_generate(st, prompt, ratio, ref_images, explicit_model=None, only=False, output=None):
    """sensenova：固定模型 sensenova-u1.6-lite，两个 key 顺序消耗。
    只试当前第一个可用 key，额度用完或不可用才停用并换下一个，成功返回 (url, model, key) 或 None。"""
    keys = sensenova_keys()
    models = sensenova_models(explicit_model)
    model = models[0]
    if not keys:
        notify("未配置 sensenova key（SENSENOVA_API_KEYS 或 ~/.sensenova/config.json），sensenova 不可用。")
        return None
    live_keys = [k for k in keys if _key_id("sensenova", k) not in st["exhausted_sensenova_keys"]]
    if not live_keys:
        notify("sensenova 两个 key 均已用完或不可用。")
        return None
    if model in st["exhausted_sensenova_models"]:
        notify("sensenova 模型 " + model + " 已标记不可用。")
        return None
    is_edits = bool(ref_images)
    url_path = "/images/edits" if is_edits else "/images/generations"
    try:
        payload = _sensenova_payload(model, prompt, ratio, ref_images, output)
    except agnes_fetch.FetchError as e:
        raise PromptRejected(str(e))
    for key in live_keys:
        kid = _key_id("sensenova", key)
        if kid in st["exhausted_sensenova_keys"]:
            continue
        for attempt in (1, 2):
            status, js, raw = _sensenova_request("POST", SENSENOVA_BASE + url_path, key, payload)
            if status == 200 and isinstance(js, dict) and js.get("data"):
                item = js["data"][0]
                url = item.get("url") or ""
                if not url and item.get("b64_json"):
                    url = "data:image/png;base64," + item["b64_json"]
                if not url:
                    raise PromptRejected("sensenova 响应无 url/b64_json")
                return url, model, key
            msg = _sensenova_err(js, raw)
            low = msg.lower()
            if status == 404 or "model is not found" in low:
                _mark(st, "exhausted_sensenova_models", model,
                      "sensenova 模型 " + model, "404 model is not found")
                return None
            if status in (401, 403):
                _mark(st, "exhausted_sensenova_keys", kid, "sensenova key ****" + _tail(key),
                      "HTTP " + str(status) + " 令牌无效")
                break
            if status == 429 or any(h in low for h in QUOTA_HINTS):
                _mark(st, "exhausted_sensenova_keys", kid, "sensenova key ****" + _tail(key),
                      "HTTP " + str(status) if status else msg[:60])
                break
            if status in (500, 502, 503, 504) or status == 0:
                if attempt == 1:
                    time.sleep(3)
                    continue
                notify("sensenova key ****" + _tail(key) + " / " + model
                       + " 临时不可用（" + msg[:80] + "），换下一个 key。")
                break
            raise PromptRejected("sensenova 请求被拒绝（与 key 无关）：HTTP " + str(status) + " " + msg[:200])
    left_k = len([k for k in keys if _key_id("sensenova", k) not in st["exhausted_sensenova_keys"]])
    if left_k == 0:
        notify("sensenova 两个 key 已全部用完或不可用。")
    return None


# ---------- 下载落盘 ----------

def _write_url_sidecar(output, url):
    if url.startswith("data:"):
        return
    try:
        with open(output + ".url.txt", "w", encoding="utf-8") as f:
            f.write(url)
    except OSError:
        pass


def _download(url, output):
    parent = os.path.dirname(os.path.abspath(output))
    if parent and not os.path.isdir(parent):
        os.makedirs(parent, exist_ok=True)
    if url.startswith("data:"):
        return agnes_fetch.download(url, output)
    # 先直连下载（sensenova 结果域名国内直连可达），失败再走 agnes 的网络路径
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
        with _no_proxy_opener().open(req, timeout=120) as r:
            data = r.read()
        if len(data) < 1024:
            raise ValueError("data too small")
        with open(output, "wb") as f:
            f.write(data)
        return len(data)
    except Exception:  # noqa: BLE001
        return agnes_fetch.download(url, output)


# ---------- 统一入口 ----------

def resolve_provider_provider(provider=None, model=None):
    p = (provider or os.environ.get("NOVEL_IMAGE_PROVIDER") or "auto").strip().lower()
    if p in ("", "auto", "default"):
        p = "auto"
    if p not in ("auto", "agnes", "sensenova"):
        raise PromptRejected("未知 provider：" + p + "，可选 auto / agnes / sensenova")
    explicit_sensenova_model = None
    explicit_agnes_model = None
    if model:
        m = model.strip()
        if m.startswith("sensenova-"):
            explicit_sensenova_model = m
            if p == "agnes":
                raise PromptRejected("--provider agnes 与 sensenova 模型冲突：" + m + "，请去掉 --provider 或改用 --provider sensenova")
            p = "sensenova"
        elif m.startswith("agnes-"):
            explicit_agnes_model = m
            if p == "sensenova":
                raise PromptRejected("--provider sensenova 与 agnes 模型冲突：" + m + "，请去掉 --provider 或改用 --model sensenova-u1.6-lite")
            p = "agnes"
        else:
            raise PromptRejected("无法识别模型：" + m + "（agnes-* 或 sensenova-*）")
    return p, explicit_agnes_model, explicit_sensenova_model


def fetch(prompt, ratio="3:4", ref_images=(), output=None, provider=None, model=None, no_fallback=False):
    """统一取图。返回 dict(url, size, provider, model, key_tail, output)。全耗尽抛 AllExhausted。"""
    st = load_state()
    p, agnes_model, sn_model = resolve_provider_provider(provider, model)
    if ratio not in agnes_fetch.RATIOS and ratio not in SENSENOVA_SIZES:
        raise PromptRejected("不支持的比例：" + str(ratio))

    got = None
    if p in ("auto", "agnes"):
        got = _agnes_generate(st, prompt, ratio, ref_images, agnes_model)
        if got:
            url, used_model, key = got
            return _finish(url, ratio, output, "agnes", used_model, key, st)
        # agnes 不可用：auto/agnes 均按用户口径自动切 sensenova（--no-fallback 时直接通知）
        if no_fallback:
            msg = "agnes 已全部耗尽，未启用 sensenova 回退（--no-fallback）。请补充 agnes key 或去掉该参数。"
            _record_notice(st, msg)
            raise AllExhausted(msg)
        got = _sensenova_generate(st, prompt, ratio, ref_images, sn_model, output=output)
        if got:
            url, used_model, key = got
            return _finish(url, ratio, output, "sensenova", used_model, key, st)
        keys_a, keys_s = agnes_keys(), sensenova_keys()
        msg = ("生图全部用完或不可用：agnes " + str(len(keys_a)) + " 个 key 均已停用，"
               + "sensenova " + str(len(keys_s)) + " 个 key × " + str(len(sensenova_models(sn_model)))
               + " 个模型均已停用。请补充或更换 key，换好后执行 python scripts/novel_image.py --reset-exhausted。")
        _record_notice(st, msg)
        raise AllExhausted(msg)

    # 显式 sensenova：只用 sensenova，不回退 agnes
    got = _sensenova_generate(st, prompt, ratio, ref_images, sn_model, only=True, output=output)
    if got:
        url, used_model, key = got
        return _finish(url, ratio, output, "sensenova", used_model, key, st)
    keys_s = sensenova_keys()
    msg = ("sensenova 已用完或不可用：key " + str(len(keys_s)) + " 个，模型 "
           + "、".join(sensenova_models(sn_model)) + "。已按指定模型停在此处，未改用 agnes。"
           + "请更换 key 或改回默认 agnes；换好后执行 python scripts/novel_image.py --reset-exhausted。")
    _record_notice(st, msg)
    raise AllExhausted(msg)


def _finish(url, ratio, output, provider, used_model, key, st):
    if not output:
        raise PromptRejected("缺少输出路径")
    size = _download(url, output)
    _write_url_sidecar(output, url)
    return {
        "url": url,
        "size": size,
        "provider": provider,
        "model": used_model,
        "key_tail": _tail(key),
        "output": output,
        "ratio": ratio,
    }


# ---------- 状态查询 / 自检 ----------

def _pool_status():
    st = load_state()
    ak = agnes_keys()
    sk = sensenova_keys()
    sm = sensenova_models()
    lines = []
    lines.append("agnes key 池 " + str(len(ak)) + " 个：")
    for i, k in enumerate(ak, 1):
        dead = _key_id("agnes", k) in st["exhausted_agnes_keys"]
        lines.append("  " + str(i) + ". ****" + _tail(k) + ("  已停用" if dead else "  可用"))
    lines.append("sensenova key 池 " + str(len(sk)) + " 个：")
    for i, k in enumerate(sk, 1):
        dead = _key_id("sensenova", k) in st["exhausted_sensenova_keys"]
        lines.append("  " + str(i) + ". ****" + _tail(k) + ("  已停用" if dead else "  可用"))
    lines.append("sensenova 模型（锁定）：" + "、".join(
        m + ("（已停用）" if m in st["exhausted_sensenova_models"] else "") for m in sm))
    if st.get("notices"):
        lines.append("最近通知：")
        for n in st["notices"][-5:]:
            lines.append("  " + n)
    return "\n".join(lines)


def selftest():
    """离线自检：模型选择、key 顺序、耗尽切换、sensenova 固定模型与双 key 顺序消耗、不落明文 key。不联网。"""
    import tempfile
    global STATE_FILE, SENSENOVA_CONFIG, AGNES_CONFIG
    td = tempfile.mkdtemp(prefix="novel_image_test_")
    old_state, old_sn, old_ag = STATE_FILE, SENSENOVA_CONFIG, AGNES_CONFIG
    old_env = {k: os.environ.get(k) for k in
               ("AGNES_AI_CN_KEY", "AGNES_AI_CN_KEYS", "AGNES_API_KEY",
                "SENSENOVA_API_KEYS", "SENSENOVA_API_KEY", "SENSENOVA_IMAGE_MODELS",
                "NOVEL_IMAGE_PROVIDER")}
    old_read = agnes_fetch._read_user_env
    old_agnes_call = globals()["_agnes_call"]
    old_sn_req = globals()["_sensenova_request"]
    old_dl = globals()["_download"]
    try:
        STATE_FILE = os.path.join(td, "state.json")
        SENSENOVA_CONFIG = os.path.join(td, "sens.json")
        AGNES_CONFIG = os.path.join(td, "agnes.json")
        for e in old_env:
            os.environ.pop(e, None)
        agnes_fetch._read_user_env = lambda name: ""
        with open(SENSENOVA_CONFIG, "w", encoding="utf-8") as f:
            json.dump({"api_keys": ["sk-aaa1111", "sk-bbb2222"]}, f)
        os.environ["AGNES_AI_CN_KEYS"] = "sk-ag1,sk-ag2,sk-ag3"

        # 1 默认 auto 用 agnes
        p, am, sm = resolve_provider_provider(None, None)
        assert p == "auto" and am is None and sm is None
        # 2 指定 sensenova / 指定模型名自动识别
        assert resolve_provider_provider("sensenova", None)[0] == "sensenova"
        assert resolve_provider_provider(None, "sensenova-u1.6-lite")[0] == "sensenova"
        assert resolve_provider_provider(None, "agnes-image-2.5-flash")[0] == "agnes"
        # 3 key 顺序：3 个 agnes，2 个 sensenova，模型链默认
        assert agnes_keys() == ["sk-ag1", "sk-ag2", "sk-ag3"], agnes_keys()
        assert sensenova_keys() == ["sk-aaa1111", "sk-bbb2222"], sensenova_keys()
        assert sensenova_models() == ["sensenova-u1.6-lite"]
        os.environ["SENSENOVA_IMAGE_MODELS"] = "sensenova-u1.6-lite,sensenova-u2"
        assert sensenova_models() == ["sensenova-u1.6-lite"], "sensenova 模型应锁定 u1.6-lite"
        os.environ.pop("SENSENOVA_IMAGE_MODELS")
        try:
            sensenova_models("sensenova-u2")
            raise AssertionError("非 u1.6-lite 模型未被拒绝")
        except PromptRejected:
            pass
        assert sensenova_models("sensenova-u1.6-lite") == ["sensenova-u1.6-lite"]

        # 4 agnes：key1 429 停用换 key2 成功
        calls = []
        def fake_agnes(prompt, ratio, refs, model, key):
            calls.append(key)
            if key == "sk-ag1":
                raise agnes_fetch.FetchError("生图 HTTP 429: quota exceeded")
            return "https://x/agnes.png"
        globals()["_agnes_call"] = fake_agnes
        st = load_state()
        got = _agnes_generate(st, "p", "3:4", [])
        assert got and got[2] == "sk-ag2" and calls == ["sk-ag1", "sk-ag2"], (got, calls)
        assert _key_id("agnes", "sk-ag1") in load_state()["exhausted_agnes_keys"]
        with open(STATE_FILE, encoding="utf-8") as f:
            assert "sk-ag1" not in f.read(), "状态文件不得落明文 key"
        def fake_dl(url, out):
            with open(out, "wb") as f:
                f.write(b"0" * 2048)
            return 2048
        globals()["_download"] = fake_dl

        # 5 agnes 三个全耗尽，自动切 sensenova
        def all_dead(prompt, ratio, refs, model, key):
            raise agnes_fetch.FetchError("生图 HTTP 401: invalid token")
        globals()["_agnes_call"] = all_dead
        sn_calls = []

        def fake_sn(method, url, key, body=None, timeout=300):
            sn_calls.append((key, body["model"], url.rsplit("/", 1)[-1], body.get("size")))
            return 200, {"data": [{"url": "https://x/sn.png"}]}, ""

        globals()["_sensenova_request"] = fake_sn
        out1 = os.path.join(td, "o1.png")
        r1 = fetch("p", "3:4", [], output=out1)
        assert r1["provider"] == "sensenova" and r1["key_tail"] == "1111", r1
        assert sn_calls[-1] == ("sk-aaa1111", "sensenova-u1.6-lite", "generations", "1152x1536"), sn_calls[-1]
        assert os.path.isfile(out1) and os.path.isfile(out1 + ".url.txt")
        assert len(load_state()["exhausted_agnes_keys"]) == 3

        # 6 sensenova 两个 key 顺序消耗：key1 可用就持续用 key1，不轮流
        r2 = fetch("p", "21:9", [], output=os.path.join(td, "o2.png"))
        assert r2["key_tail"] == "1111", r2
        assert sn_calls[-1][3] == "1568x672", sn_calls[-1]
        r3 = fetch("p", "3:4", [], output=os.path.join(td, "o3.png"))
        assert r3["key_tail"] == "1111", r3

        # 7 key1 额度用完 429，自动停用并换 key2，之后一直用 key2
        def fake_sn_quota(method, url, key, body=None, timeout=300):
            sn_calls.append((key, body["model"], url.rsplit("/", 1)[-1], body.get("size")))
            if key == "sk-aaa1111":
                return 429, {"error": {"message": "quota exhausted"}}, ""
            return 200, {"data": [{"url": "https://x/sn2.png"}]}, ""
        globals()["_sensenova_request"] = fake_sn_quota
        r4 = fetch("p", "3:4", [], output=os.path.join(td, "o4.png"))
        assert r4["key_tail"] == "2222", r4
        assert _key_id("sensenova", "sk-aaa1111") in load_state()["exhausted_sensenova_keys"]
        r5 = fetch("p", "3:4", [], output=os.path.join(td, "o5.png"))
        assert r5["key_tail"] == "2222", r5
        assert sn_calls[-1][1] == "sensenova-u1.6-lite", sn_calls[-1]
        globals()["_sensenova_request"] = fake_sn

        # 8 显式 sensenova 只走 sensenova，不回退 agnes（即使 agnes 可用）
        reset_exhausted()
        agnes_up = lambda prompt, ratio, refs, model, key: "https://x/agnes.png"
        globals()["_agnes_call"] = agnes_up
        def sn_dead(method, url, key, body=None, timeout=300):
            return 429, {"error": {"message": "quota exhausted"}}, ""
        globals()["_sensenova_request"] = sn_dead
        try:
            fetch("p", "3:4", [], output=os.path.join(td, "x.png"), provider="sensenova")
            raise AssertionError("sensenova 全耗尽未抛 AllExhausted")
        except AllExhausted as e:
            assert "未改用 agnes" in str(e), str(e)
        assert len(load_state()["exhausted_sensenova_keys"]) == 2

        # 9 默认模式 agnes 可用时优先 agnes
        reset_exhausted()
        r9 = fetch("p", "3:4", [], output=os.path.join(td, "a9.png"))
        assert r9["provider"] == "agnes" and r9["model"] == "agnes-image-2.5-flash", r9

        # 10 比例非法、未知模型、非 u1.6-lite 模型报错
        try:
            resolve_provider_provider(None, "flux-1")
            raise AssertionError("未知模型未拦截")
        except PromptRejected:
            pass
        try:
            fetch("p", "3:4", [], output=os.path.join(td, "badm.png"), model="sensenova-u2")
            raise AssertionError("非 u1.6-lite 模型未被拒绝")
        except PromptRejected:
            pass
        try:
            fetch("p", "5:7", [], output=os.path.join(td, "bad.png"))
            raise AssertionError("非法比例未拦截")
        except PromptRejected:
            pass

        txt = _pool_status()
        assert "agnes key 池 3 个" in txt and "sensenova key 池 2 个" in txt, txt
        assert "锁定" in _pool_status(), _pool_status()
        print("novel_image selftest 通过：默认 agnes、显式 sensenova 不回退、agnes 3 key 顺序耗尽自动切、"
              "sensenova 固定 u1.6-lite 且 2 key 顺序耗尽切换、全部耗尽通知与退出码、状态不落明文")
    finally:
        globals()["_agnes_call"] = old_agnes_call
        globals()["_sensenova_request"] = old_sn_req
        globals()["_download"] = old_dl
        agnes_fetch._read_user_env = old_read
        for k, v in old_env.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        STATE_FILE, SENSENOVA_CONFIG, AGNES_CONFIG = old_state, old_sn, old_ag
        try:
            import shutil
            shutil.rmtree(td, ignore_errors=True)
        except OSError:
            pass


def main(argv=None):
    ap = argparse.ArgumentParser(description="公众号小说统一取图：默认 agnes，可指定 sensenova，池化轮换")
    ap.add_argument("--prompt", help="画面描述")
    ap.add_argument("--ref-image", action="append", default=[], help="参考图，可多次传；封面类传主书封无字底图")
    ap.add_argument("--ratio", default="3:4", help="比例，默认 3:4")
    ap.add_argument("-o", "--output", help="输出 jpg/png 路径")
    ap.add_argument("--provider", default=None, choices=["auto", "agnes", "sensenova"],
                    help="生图源：不指定=默认 agnes；sensenova=只用 sensenova")
    ap.add_argument("--model", default=None, help="指定模型：agnes-image-2.5-flash / sensenova-u1.6-lite")
    ap.add_argument("--no-fallback", action="store_true", help="agnes 耗尽时不自动切 sensenova")
    ap.add_argument("--status", action="store_true", help="查看 key 与模型池状态、最近通知")
    ap.add_argument("--reset-exhausted", action="store_true", help="清空停用记录（换新 key 后执行）")
    ap.add_argument("--selftest", action="store_true", help="离线自检，不联网")
    args = ap.parse_args(argv)

    if args.selftest:
        selftest()
        return 0
    if args.status:
        print(_pool_status())
        return 0
    if args.reset_exhausted:
        reset_exhausted()
        return 0
    if not args.prompt or not args.output:
        ap.error("正常取图需同时提供 --prompt 与 -o/--output")
    try:
        r = fetch(args.prompt, args.ratio, args.ref_image, output=args.output,
                  provider=args.provider, model=args.model, no_fallback=args.no_fallback)
    except AllExhausted as e:
        print("取图失败：" + str(e), file=sys.stderr)
        return 2
    except (PromptRejected, agnes_fetch.FetchError) as e:
        print("取图失败：" + str(e), file=sys.stderr)
        return 1
    mode = "图生图" if args.ref_image else "文生图"
    print("取图成功：" + mode + " 源 " + r["provider"] + " 模型 " + r["model"]
          + "（key ****" + r["key_tail"] + "）" + str(round(r["size"] / 1024)) + "KB -> " + r["output"])
    return 0


if __name__ == "__main__":
    sys.exit(main())

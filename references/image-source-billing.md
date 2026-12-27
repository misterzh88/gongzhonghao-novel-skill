# 出图源实测细节与引用来源（搬移存档）

本文件为 SKILL.md 计费段的细节存档，agent 正常流程不需要读。仅在以下情况读取：

- 收到 `[通知]` 或 `novel_image.py` 退出码 2 且无法处置时，查端点与排查路径
- 用户询问「agnes 与 sensenova 出图尺寸为何不同」「直链 24 小时过期」等实测细节
- 更换 key 或切换源后需要核对实现行为

## 实测事实（2026-12-19，本机）

sensenova 端点 `https://token.sensenova.cn/v1`，Bearer 鉴权，纯文生图 `POST /images/generations`，图生图 `POST /images/edits`（`images[].image_url` 放 data URI，最多 5 张）。两个 key 均已实测出图，文本生图约 11 秒返回 https 直链（`response_format=url`），3:4 出 1152×1536 JPEG，21:9 出 1568×672 JPEG，图生图 21:9 实测通过。`/v1/models` 仅 `sensenova-u1.6-lite` 为图像输出模型；探测 `sensenova-u1.6`、`sensenova-u1.6-pro`、`sensenova-u1.5` 均 404 `model is not found`。2026-12-19 用户确认：sensenova 只用 `sensenova-u1.6-lite` 一个模型，两个 key 的额度一个用完换另一个，脚本按此锁定。sensenova 直链为签名地址，`X-Amz-Expires=86400`，24 小时过期，交付后尽快发布。尺寸映射 3:4 1152×1536、21:9 1568×672、1:1 1024×1024、4:3 1536×1152、16:9 1536×864、9:16 864×1536、2:3 1024×1536、3:2 1536×1024。

agnes 端点与网络路径（2026-12-13 实测，仍有效）。默认中国站 `api.agnes-ai.cn`，`AGNES_API_BASE` 可切 `apihub.agnes-ai.cn` 或国际站 `apihub.agnes-ai.com`。脚本按 `AGNES_PROXY`、Windows 系统代理（注册表）、默认的顺序选代理。中国站请求体用 `size=1K` 加 `ratio`，图生图 `image` 顶层与 `extra_body` 双写；国际站用显式像素 size，无 ratio，图生图 image 只放 `extra_body`。差异已内置 agnes_fetch.py，调用方只传 `--ratio`。agnes 3:4 出 864×1152，21:9 出 1568×672。key 返回 401 属令牌无效或过期，去 `platform.agnes-ai.cn` 重新生成后 `--reset-exhausted`。

## 辩证补充

双源互备解决了单点 key 耗尽即全书阻塞的问题，代价有二。其一，两源画风与人物还原存在差异，同一本书必须同源到底，中途换源会导致人物风格漂移，脚本只按用户指令或 agnes 全耗尽被动切换，切换后已出图需目视核对是否同风格，漂移即整本按新源重出。其二，sensenova 3:4 出 1152×1536，与 agnes 864×1152 尺寸不同，混用会让后期定尺口径分叉，故同书同源同样必要。sensenova 输出经本地定尺后直链失效，只能内联或重新上传，与 agnes 同一约束。

## 引用来源

- Agnes 模型名、图生图参数、免费政策、key 机制：调用逻辑已内置到 `scripts/agnes_fetch.py` 与 `scripts/novel_image.py`，不依赖任何外部技能。默认端点 api.agnes-ai.cn（注册表 key 尾号 OdNs 等 3 个归属此站），计费规则会变，以平台页面显示与实测为准。
- SenseNova 模型名、端点、尺寸、积分口径：调用逻辑已内置到 `scripts/novel_image.py`，2026-12-19 用两个 key 实测 `/v1/models` 与图像接口，参考小红书爆款工坊 `scripts/sensenova_image.py` 的 2026-12-18 实测记录（6.8-flash-lite 与 6.9-flash 为对话模型不可生图）。sensenova 输出无平台水印（请求固定 `watermark:false`）。计费规则会变，以平台页面与实测为准。
- ImageGen 角标实测与反混合擦除失败：本机 2026-12-13 实测记录，见工作日志 `D:\DateStorage\技能安装\.workbuddy\memory\2026-12-13.md`。计费规则会变，以平台页面显示与实测为准。

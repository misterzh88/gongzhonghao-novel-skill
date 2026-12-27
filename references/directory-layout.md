# 目录、命名与上传取链

本文件是 Step 6、Step 7 的执行规范，规定落盘目录结构、文件命名、上传取链流程与外链表结构。

## 一、目录结构

一次完整交付的目录树：

```
小说目录/                       小说根目录
├── 发布信息.md                  输入，用户提供
├── 封面图.jpg                   1080×1440，3:4 带标题主书封成品
├── 封面图.overlay.json          叠字记录（标题、字号、断行）
├── 合集封面.jpg                 800×1000，4:5，公众号小说合集认证专用
├── 合集封面.overlay.json        合集封面叠字记录
└── 发布分篇/公众号-XXXX/        发布目录
├── 人物形象卡.md                Step 1 产出
├── 主页/                        全书封面
│   ├── 主书封_base.jpg          无字底图，全书参考图
│   └── 后台头图.jpg             900×383
├── 01/                          第 1 章目录
│   ├── 00-章节封面.jpg          900×383，正文第一张
│   ├── 01-场景关键词.jpg        1080×1440
│   ├── 02-场景关键词.jpg
│   └── 03-场景关键词.jpg
│   ├── 章节01.txt               输入，章节正文
│   ├── 01.html                  带复制按钮的图文
│   └── 01-配图清单.md           外链对照表
├── 02/                          第 2 章目录，结构同上
├── ...
├── image-urls.json              全书外链表
├── _uploads.jsonl              上传原始返回，留档
└── 外链清单.md                  全书外链汇总（可选）
```

HTML 与其 `NN/` 编号文件夹必须保持相对位置。移动 HTML 时连同编号文件夹一起移动。粘贴进后台只依赖公网直链，与本地文件夹无关。

## 二、命名规则

- 章节目录用两位数字：`01` `02` `03`。
- 章节封面固定 `00-章节封面.jpg`，00 前缀是脚本识别封面的依据，不可改。
- 正文配图用 `01` 到 `03` 前缀加场景关键词，前缀决定插入顺序。
- 场景关键词用 2 到 4 字，概括该图场景，如 `01-对峙.jpg`。
- HTML 文件名与章节目录同名，如 `01/01.html`。
- 配图清单文件名如 `01/01-配图清单.md`。

## 三、上传取链流程（Step 6）

一键复制带图的前提是每张图都有公网 https 直链。本步不可跳过，但通道有三条，按条件选。

| 通道 | 条件 | 适用范围 | 链接寿命 |
| --- | --- | --- | --- |
| W 公众号图床 | 需 AppID/AppSecret + IP 白名单 | 全部图片，含封面类；链接是 mmbiz.qpic.cn | 永久（微信自家 CDN） |
| A 图床 s.ee | 需 SMMS_TOKEN | 全部图片，含经裁切叠字的封面类 | 永久 |
| B agnes 原生直链 | 零令牌 | 仅 agnes 原图（正文配图），封面类不适用 | 官方未公开，实测 40 分钟有效 |
| C 手动传素材库 | 零令牌 | 个别图补救，或仅 16 张章节封面 | 永久（微信自家 CDN） |

通道 W 说明：公众号接口 `/cgi-bin/media/uploadimg` 直传本地图，返回 mmbiz 直链，微信认自家域名，粘贴即显示。需 AppID/AppSecret，出口 IP 进白名单。官方文档写认证后可用，社区 2026-09 实测个人未认证订阅号亦可调，以接口权限页为准。单张 ≤1MB、仅 jpg/png。

2026-12-13 实测：免令牌第三方图床无可用通道。imgurl.org 要 uid+token、imgloc 405、beeimg 无该接口、catbox 连接被断、0x0.st 已停上传、tmpfiles/uguu 被墙。零令牌只能走通道 B，且封面类必须落到 A 或 C。

### 通道 A 图床（默认，链接永久）

默认使用 s.ee 图床。SM.MS 已于 2026-02-12 并入 S.EE，用户与数据全量迁移，官方提供 SM.MS 兼容 API。技能内置上传脚本 `scripts/upload_images.js`，纯 Node，无第三方依赖。

前置准备（一次性）：
1. 打开 https://s.ee （旧域名 sm.ms / smms.app 指向同一服务），点 Sign Up，用邮箱注册并完成邮箱验证。注意：官方定价页自 2026 年起只列付费档（Lite $5.99/月起），未见免费档；老的 SM.MS 免费账户迁移后仍可免费上传，新注册是否免费以注册页显示为准。若新号无法免费，改用通道 B（agnes 直链）或通道 C（手动素材库）。
2. 登录后进入控制面板（Dashboard），左侧找到 API Token，点 Generate Secret Token，复制令牌。
3. 令牌通过环境变量 `SMMS_TOKEN` 提供，不写进任何交付文件。

执行上传（逐章或全书）：

```
node scripts/upload_images.js <发布目录> --token <令牌>
node scripts/upload_images.js <发布目录> --token <令牌> --dir 01
```

脚本自动做三件事：扫描 `NN/` 下全部 jpg/png（含章节封面），按端点优先级逐张 POST——先 `https://s.ee/api/v1/file/upload`，失败自动兜底 `https://sm.ms/api/v2/upload`，`--host` 可显式指定（multipart 字段名 `smfile`，请求头 s.ee 用 `Authorization: Bearer <令牌>`（官方文档要求 Bearer），sm.ms v2 用裸令牌，脚本按端点自动区分），把每行 `{path, uri, source}` 追加到 `_uploads.jsonl`。重复图返回 `image_repeated` 时脚本取 `images` 字段作为直链，不报错。

API 依据（2026-12-13 核对 s.ee 官方兼容文档 https://s.ee/docs/developers/smms-compatibility ）：s.ee 成功响应 `code` 为数字 200，直链取 `data.url`；sm.ms v2 成功 `code` 为字符串 `success`，脚本两种都兼容。单图上限 5MB。来源见本文末尾「引用来源」。

### 通道 B 零令牌（agnes 原生直链）

agnes 出图返回的 COS 直链（域名 `cos-platform-outputs.agnes-ai.cn`）与 sensenova 出图返回的签名直链（域名 `aoss.cn-sh-01.sensecoreapi-oss.cn`，`X-Amz-Expires=86400`，24 小时过期）都是公网 https，微信服务端可直接下载。`novel_image.py` 每次取图会在图片旁写同名 `<图片>.url.txt` 记录该直链（旧脚本 `agnes_fetch.py` 命令已转交 novel_image，同样写旁注）。

```
python scripts/collect_urls.py <发布目录>          # 汇总写入 image-urls.json
python scripts/collect_urls.py <发布目录> --dry    # 只报告缺链清单
```

限制三条。其一，仅适用于未经本地重采样的 agnes 原图，即正文配图；主书封、合集封面、后台头图、章节封面经过裁切或叠字，像素已变，不能复用无字底图的 agnes 直链。这不代表封面必须上图床。2026-12-14 实测公众号编辑器接受 base64 内联（14 图 2MB 全部显示，权威记录见 `~/.workbuddy/skills/_shared/公众号一键复制带图_实测事实.md`）；本机工作台封面字段支持公网直链、base64 data URI 与工作区内本地绝对路径，直接填 `<小说目录>/合集封面.jpg` 即可前端预览并由后台读取字节上传。通道 A（图床）与通道 C（手动传素材库）降级为可选，仅在需要跨文档复用公网链接时才做。其二，agnes 链接寿命官方未公开，实测 40 分钟仍 200，交付后应尽快发布，长期留档以本地 jpg 为准。其三，零令牌模式下正文配图保持 agnes 原生 864×1152（3:4），不做 1080 放大，宽 ≥800 即可满足公众号显示。

### 通道 C 手动传素材库

个别图直链失效，或只缺少量封面类图片时，按 `-配图清单.md` 到公众号后台「素材管理」逐张上传，取微信自家 CDN 直链（`mmbiz.qpic.cn`），回填 `image-urls.json` 后重跑拼装。链接永久有效，代价是人工操作。

### 生成外链表

```
node scripts/image_urls.js <发布目录> <发布目录>/_uploads.jsonl
```

增量合并：已有条目保留，新条目追加，同名条目用新链接覆盖。重传某图时只需喂新结果。

### 直链校验（必做）

```
node scripts/upload_images.js <发布目录> --verify-only
```

逐条拉 `image-urls.json` 里的直链，确认 HTTP 200 且 Content-Type 以 `image/` 开头。任一条失败即报警，换图床或重传。

### 图床降级规则

上传域名必须国内可访问，微信服务端要能下载。s.ee / sm.ms 若出现直链 200 失败或国内访问异常，按以下顺序处理：
1. 先用 `--verify-only` 定位失败条目。
2. 个别图失败，按 `配图清单.md` 到微信后台「素材管理」手动上传替换。
3. 大面积失败，换国内节点图床（如蜜蜂图床 beeimg.cn、imgurl.org），用 `--host` 指定新端点并确认请求参数匹配后重传。换图床须重新跑 `--verify-only` 全量通过。

注意：正文粘贴进公众号后台后，微信会把图片转存进自家素材库，此后正文图片与图床解耦，图床后续失效不影响已转存的文章。图床直链只在「粘贴那一瞬间」起作用。

禁止把生成图的临时链接写进 `image-urls.json` 以外的交付文件。以本地 jpg 落盘为准。令牌禁止写进任何交付文件。

## 四、image-urls.json 结构

键为相对路径 `NN/文件名`，值为公网直链。示例：

```
{
  "01/00-章节封面.jpg": "https://cdn.example.com/a/00-cover.jpg",
  "01/01-对峙.jpg": "https://cdn.example.com/a/01-01.jpg",
  "01/02-亮底牌.jpg": "https://cdn.example.com/a/01-02.jpg",
  "02/00-章节封面.jpg": "https://cdn.example.com/b/00-cover.jpg"
}
```

校验规则：

- 键的路径分隔符统一用正斜杠。
- 值必须是 https 开头。
- 每条图片（含章节封面）都要有条目。
- 缺条目记为缺外链，脚本日志计数必须为 0。

## 五、上传结果转换规则

`_uploads.jsonl` 每行通常是工具返回的 JSON。image_urls.js 按以下优先级取字段：

- 路径键优先取 `path`，其次 `filename`、`name`、`file_name`。
- 直链值优先取 `uri`，其次 `url`、`link`、`public_url`。
- 路径若含本地前缀，截取到最后一个 `NN/文件名` 形式。
- 字段名对不上时脚本报错并打印该行原文，由 agent 手工映射，禁止猜测。

## 六、外链清单汇总

全书交付时生成 `外链清单.md`，按章节分节列出每张图的本地路径与公网直链。作用：
- 人工核对覆盖是否完整。
- 图片异常时按清单定位替换。
- 交付留档，便于后续复用图片资源。

## 七、引用来源（2026-12-13 核对）

图床 API 参数来自以下公开来源，多源交叉确认：

- sm.ms API 端点、multipart 字段名 smfile、Authorization 令牌头、成功响应 data.url、重复响应 images、单图 5MB 上限：爱码网《python调用sm.ms图床api接口》https://likecs.com/show-308454213.html ，51CTO《python通过接口传图片》https://blog.51cto.com/u_16213614/12841069 ，itzmx《sm.sm图床api》https://m.itzmx.com/archiver/tid-95197.html
- 国内备选图床（蜜蜂、imgurl.org、SM.MS）：腾讯云开发者社区《分享几个好用免费的图床》https://cloud.tencent.com.cn/developer/article/2737726 ，掘金《2026 免费图床精选清单》https://juejin.cn/post/7683735529537191963

图床服务条款与可用性会变化。执行时以 `--verify-only` 实测 200 为准，不依赖本文的历史记录。

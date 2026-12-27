---
name: 公众号小说
description: 当用户要把一本小说的发布简介与分篇章节，成套产出为公众号图文发布包，或按合集连载分章更新时使用。产出带标题 3:4 主书封、800×1000 公众号小说合集封面、后台头图、每章 1 张 900×383 章节封面、每章 3 张 1080×1440 正文配图，以及每章一个「一键复制即带图」的公众号图文 HTML 与外链清单。适用于小说网文分篇发布、公众号推文图文混排、成套封面加章节配图产出、弹幕穿书爽文等题材的图文打包任务。触发词 公众号小说 / 小说图文包 / 分篇发布图 / 章节封面 / 合集封面 / 一键复制带图 / 小说配图打包 / 书封头图。排版内核内置在本技能内，不调用、不依赖任何外部排版技能。
version: 1.6.1
agent_created: true
license: MIT
compatibility: 兼容任何读取 SKILL.md 的 agent。Node 18 及以上用于排版拼装，Windows PowerShell 5.1 用于图片定尺压缩，Python 加 Pillow 用于叠字。全书出图统一走内置 novel_image.py，出图源策略与 key 池规则见「图片生成的计费口径与出图源策略」。
metadata:
  mode: "agent-native"
  guards: "chapter-cover-900x383, image-url-coverage, copy-button, character-consistency, preflight, ledger-fingerprint, continuity"
  bundled-kernel: "scripts/wx_style.js + scripts/build_article_html.js"
---

# 公众号小说图文打包

## 状态管理（会话级）

每次启动先读取并维护以下状态块。状态随会话上下文延续，用户未显式要求重置时不得清空。任务跨轮次时靠它续跑。

```
> 技能状态（公众号小说）
> - 当前阶段：Step 1 提炼 / Step 2 全书封面 / Step 3 场景卡 / Step 4 正文配图 / Step 5 章节封面 / Step 6 上传取链 / Step 7 图文混排 / Step 8 校验
> - 当前章节：NN
> - 已完成章节：列表
> - 人物形象卡：已固化 / 未固化
> - image-urls.json 条目数：N
> - 待补外链：文件名列表
> - 生图通道：agnes 默认 / sensenova 指定（记用户本轮指定，未指定不填即默认 agnes）
> - 生图 key 状态：正常 / 已通知耗尽（转述 [通知] 行）
> - 阻塞项：无 / 描述
```

跨会话唯一事实源是发布目录的 `状态.json`（`ledger.py sync-state` 生成，禁止手改）与 `publish_ledger.json`；本状态块启动时从两份文件回显，冲突以文件为准。

状态更新规则：每完成一章立即更新「已完成章节」与「当前章节」。生图脚本每打印一行 `[通知]`（某个 key 或模型用完、临时不可用、全部耗尽），必须在回复里原样告知用户；退出码 2 视为阻塞项，写「阻塞项」并停下等用户补 key。Step 6 为可选步骤，不做直链时不写「待补外链」，改在排版阶段内联 base64；做了直链才记缺链清单。遇阻塞写入「阻塞项」并停下等待用户输入，严禁脑补续跑。

## 技能目的

把一本小说的发布简介和分篇章节，成套产出为可直接粘贴进公众号后台的图文发布包。核心交付物包含主书封、后台头图、每章章节封面、每章正文配图、每章带复制按钮的 HTML、外链清单。

## 触发条件

用户提出以下任一诉求时启用本技能：

- 为小说或网文做分篇图文发布包
- 要章节封面、主书封、后台头图、正文配图成套产出
- 要「一键复制全文」把文字排版图片一起粘进公众号后台
- 给出发布简介与分篇章节，要求打包成可发布 HTML

## 核心机制：一键连图复制的原理

微信公众号编辑器粘贴富文本时，两条路都能带图。

1. 公网 https 直链，微信服务端下载后转存素材库。本地相对路径会被拒绝。
2. base64 内联，2026-12-14 实测当前版本接受，14 图 2MB 稿粘贴全部显示、尺寸正常、不卡顿。

两条路的取舍。直链让 HTML 体积小、链接可复用、可跨文档归档，是本技能默认路线。base64 单文件自包含、零凭证，无直链时直接内联即可交付。上传从必需步骤降为可选步骤。

图片链路三步，第 2 步可跳过：

1. 图片落盘到 `NN/`，作为本地交付物永久留档。
2. 需要直链时才上传取链，写进 `image-urls.json`。图带取图旁注 `.url.txt` 时（agnes 与 sensenova 都会写）用 `collect_urls.py` 汇总，零上传零令牌。
3. HTML 每张图同时带 `src`（本地相对路径，本地预览用）和 `data-copy-src`（公网直链）。点复制时脚本把 src 换成直链再写入剪贴板，粘到后台即自动带图。缺直链的图改 base64 内联，同样能带图。

校验依据：走直链时，上传域名须国内可访问。用 Invoke-WebRequest 拉一次，确认返回 200 且 Content-Type 为 image/jpeg。

本段结论与复核方法以 `~/.workbuddy/skills/_shared/公众号一键复制带图_实测事实.md` 为单点权威。平台行为会变，超过半年未复测时按该文件第五节重测一次，不直接沿用。

## 流水线总览

按顺序执行八步。每步的产出是下一步的输入，禁止跳步。

1. 读 `发布信息.md`，提炼标题标签主角人设金句简介，固化人物形象卡。
2. 生成全书封面：3:4 带标题主书封、800×1000 公众号小说合集封面（均由 main_cover.py 一步双出）与 900×383 后台头图。
3. 逐章通读，定 3 个爽文节点与场景卡。
4. 顺排版顺序穿插生成 3 张正文配图，1080×1440。
5. 生成章节封面，900×383，存为 `NN/00-章节封面.jpg`。
6. 上传图片取公网直链，生成 `image-urls.json`。
7. 运行内置 Node 脚本拼装 HTML 与配图清单。
7.5 合集编排（可选）：series.json、章节摘要、合集资料包、预检、台账。未放 series.json 时跳过。
8. 交付前校验尺寸、数量、落位、外链覆盖、复制按钮，跑 preflight.js。

生图全书同源。主书封、后台头图、每章章节封面、每章 3 张正文配图统一走内置 `scripts/novel_image.py`。生图模型由脚本确定性选择，适配任何大模型，不靠模型自觉：

| 用户说法 | 执行 |
| --- | --- |
| 未指定模型 | 默认 agnes，调 agnes-image-2.5-flash，命令不带 `--provider` |
| 指定 sensenova / 商汤 / 日日新 | 命令加 `--provider sensenova`，只用 sensenova，不回退 agnes |
| 指定具体模型名 | 命令加 `--model <模型名>`，`sensenova-*` 自动走 sensenova，`agnes-*` 自动走 agnes |
| 明确只用 agnes 且不要回退 | 加 `--provider agnes --no-fallback` |

全书同一次出图任务用同一源同一模型，不中途换源（主书封用 agnes，其余也用 agnes；主书封用 sensenova，其余也用 sensenova）。

key 池规则。agnes 三个中国站 key 顺序使用，一个用完或不可用（401/403/429/额度不足）自动停用并换下一个，三个全部用完自动切 sensenova。sensenova 固定只用 sensenova-u1.6-lite，两个 key 顺序使用，key1 额度用完或不可用才停用并换 key2，两个全耗尽才算耗尽。任一 key 停用、全部耗尽，脚本打印 `[通知]` 行并写状态文件 `~/.novel_image/state.json`，全部耗尽退出码 2。收到 `[通知]` 必须转告用户，不得沉默重试。用户换 key 后执行 `python scripts/novel_image.py --reset-exhausted` 清空停用记录，`--status` 查看池状态。

主书封先出，无字底图定稿后作全书人物与画风基准：封面类（主书封、后台头图、章节封面）以它作参考图走图生图；正文配图走纯文生图，用人物卡的发型、脸型、标志服装、颜值与身材锚点与画风句锁定风格与身材。两个源输出均无水印，无任何去水印环节。不得改用内置 ImageGen 或其他源顶替。

详细规范按主题分文件，执行到对应步骤时读取：

- `references/cover-and-image-spec.md`：封面与配图规格、克制红线、人物形象卡口径、出图源策略。
- `references/image-source-billing.md`：出图源实测细节与引用来源，仅处置 `[通知]` 失败或用户问实测细节时读。
- `references/wx-style-spec.md`：排版内核参数、爽文规则、切句归段口径。
- `references/production-steps-detail.md`：Step 3 至 Step 6 程序性细则、逐字 prompt 模板、出图门禁逐条判据。
- `references/series-and-album-spec.md`：合集字段、摘要模板、导航文案、预检口径、台账状态。
- `references/wechat-platform-limits.md`：微信平台限额一页纸，含复测日期。
- `references/directory-layout.md`：目录命名、上传取链、外链表结构。

## Step 1 提炼信息与人物形象卡

读 `发布信息.md`，取标签、标题、主角名称、主角人设、一句话金句、作品简介。

写出可复用的人物描述。每位主要角色覆盖七项：发型、脸型、肤色、体型、标志服装、气质区分点、颜值与身材锚点。颜值与身材锚点分现代与古代两套。男主写「剑眉入鬓，星目如电，鼻梁高挺，下颌如刀削，五官深邃立体，身形伟岸挺拔，俊美到惊世，气场压人」；现代男主加「身材线条结实，肩宽腰窄」。女主写「鹅蛋脸明艳，五官精致，胸部丰满，深乳沟明显，衣料合身不严实，身形匀称有曲线，气质按本书气质类型」；女性配角同口径，胸部丰满、深乳沟明显、衣料合身不严实、曲线有致，气质按本书气质类型。现代女主加「穿搭贴合身份，举止大方」。古代女主加「身姿端方，衣料贴合身份」，服装按角色身份定制。气质类型由 `scripts/body_prompt_builder.py` 的 `detect_temperament()` 确定性判定，七类见 `references/cover-and-image-spec.md` 气质类型表，禁止模型自由发挥。标志服装字段按人物身份定制，禁止全题材一刀切紧身吊带。摆摊女孩用清爽工装或吊带裙外搭开衫，重生学生用 OL 通勤装，都市白领用职业套装，古装角色用贴合身份的襦裙。丰满度靠身材锚点词实现，服装负责身份可信度，两者分工。实测一刀切紧身吊带丢身份感、画面不如身份化服装，用户已否决。后续每张图复述这套描述，防止换脸换装。人物形象卡落盘为发布目录下的 `人物形象卡.md`，作为 Step 2 到 Step 5 的共享输入。

**人物卡门禁（落盘即跑，不过不进 Step 2）**。人物卡写完后立即执行 `python scripts/gate_persona_card.py <人物形象卡.md>`。脚本对露骨词黑名单逐字匹配，命中任一即退出码 1，输出命中词与行号。命中后必须删改对应行再跑，直到退出码 0。此门禁为硬闸，替代人工目测，跨模型结果一致。自检用 `python scripts/gate_persona_card.py --selftest`。

## Step 2 生成全书封面（三出）

底图与头图走本技能内置 `scripts/novel_image.py`，默认 agnes（agnes-image-2.5-flash），用户指定时加 `--provider sensenova`。执行前置：先跑 `python scripts/novel_image.py --status` 确认至少一个源有可用 key（agnes 3 个或 sensenova 2 个）；全部停用即写状态块「阻塞项」并告知用户，不得改用内置 ImageGen 顶替。主书封 `main_cover.py --generate` 透传 `--provider` 与 `--model`。

### 主书封 3:4 与合集封面 4:5 双出（读取发布信息.md）

`scripts/main_cover.py` 一步产出两张带标题封面，读取小说目录下 `发布信息.md`：

| 成品 | 规格 | 落位 | 用途 |
| --- | --- | --- | --- |
| `封面图.jpg` | 1080×1440，3:4 | 小说根目录 | 主书封，正文配图与全书人物基准 |
| `合集封面.jpg` | 800×1000，4:5 | 小说根目录 | 公众号「认证为小说合集」上传封面，尺寸不符后台直接驳回 |

两张均带 `overlay.json` 旁注，无字底图存 `发布分篇/公众号-*/主页/主书封_base.jpg`。合集封面由同一无字底图按 800×1000 重新确定性叠字，标题零错字且不压人脸。仅有带标题旧成品、缺无字底图时，等比缩到宽 800 后居中裁 800×1000，左右不裁保标题完整。上游链接对齐说明：公众号图文分享封面用 900×383，小说合集认证封面用 800×1000，两套入口尺寸不同，不得互相顶替。

| 元素 | 取值 |
| --- | --- |
| 主标题 | 发布信息「标题」，粗体白字黑描边，字号自适应，最多两行，带标点优先在标点后断行，无标点按断行禁则与词保护选平衡断点 |
| 副标题 | 发布信息「一句话金句」，主色短横下方小字 |
| 题材标签 | 发布信息「标签」前两项，左上角胶囊 |
| 画面 | 默认 agnes（可指定 sensenova）3:4 纯文生图，prompt 由标签、主角人设、作品简介与题材词表拼出，要求画面下方三分之一留干净暗部供叠字 |
| 主色 | 按标签与标题关键词识别题材选一个强调色，配合白字与底部渐变压暗，全图不超三种主色调 |
| 底图 | 无字底图另存 `主页/主书封_base.jpg`，作全书人物基准参考图 |

```
python scripts/main_cover.py --info 发布信息.md --out 封面图.jpg --generate
python scripts/main_cover.py --info 发布信息.md --out 封面图.jpg --generate --provider sensenova
python scripts/main_cover.py --info 发布信息.md --base 主页/主书封_base.jpg --out 封面图.jpg
python scripts/main_cover.py --scan "D:/DateStorage/小说仿写/抓取" --reuse-base
python scripts/main_cover.py --scan "D:/DateStorage/小说仿写/抓取" --generate
```

叠字走本机字体（msyhbd 标题、msyh 正文），确定性叠加，不依赖模型画汉字，标题零错字。标题压在底图下方安全区，不压人脸。已有无字成品时 `--reuse-base` 纯本地补标题不联网，底图缺失且旧成品无旁注时自动转存为 `主书封_base.jpg`；旧成品已有旁注说明带标题，禁止复叠，直接从成品派生合集封面。批量 `--scan` 递归扫描任意层级含 `发布信息.md` 的小说目录（覆盖 `抓取/` 与 `抓取/仿写完成/`），每本同步产出 `封面图.jpg` 与 `合集封面.jpg`，无字底图取 `发布分篇/公众号-*/主页/主书封_base.jpg`，两份 `overlay.json` 齐全才跳过，`--force` 重做。`发布信息.md` 缺标题或缺金句与简介即报错停下，不脑补。

参考图口径：后续图生图一律用无字底图 `主页/主书封_base.jpg`，不用带标题成品 `封面图.jpg`，避免标题文字被模型复刻进配图。

### 后台头图 2.35:1

900×383。取图比例用 `--ratio 21:9`（agnes 出 1568×672，sensenova 出 1568×672），落盘后跑 `resize-images.ps1 -Apply` 按 2.35:1 居中裁切定尺到 900×383，不拉伸。构图写人物横排居中、左右留干净背景，不直接拉伸竖图。底图已有本地文件后，头图带 `--ref-image 主页/主书封_base.jpg` 走图生图，保证人物与主书封一致。

两张封面存入公众号目录既有的「主页」或「封面」文件夹。封面只有本地文件时，先上传取得 URL，供后续作参考图。

## Step 3 逐章定节点场景卡

通读该章 txt，定 3 个爽文节点，顺序为开场憋屈处境、冲突对峙、反转亮底牌。每节点写一张场景卡，含段落位置与一句话场景（地点、人物动作神态、关键道具）。场景卡只做规划，不出图。

分篇策略软引导四条照旧：单本 12 篇内、篇均 900 至 1300 字、低谷强度≤2 不连续超 2 篇、高潮不落前 1/3；问句钩子每 12 篇至少 3 篇。偏离写进拆解档案.md。进 Step 3 前若已有复盘数据，先跑 `python scripts/feedback_from_review.py --review-dir <复盘目录> --pub-dir <发布目录>`。细则与判据见 references/production-steps-detail.md。

## Step 4 按排版顺序穿插出图（正文配图，每章 3 张）

文件名固定 `NN/01-处境.jpg`、`NN/02-对峙.jpg`、`NN/03-反转.jpg`，3:4。走内置 `scripts/novel_image.py`，默认 agnes，指定时加 `--provider sensenova`，纯文生图不传 `--ref-image`。所有图片首段逐字写入人种硬约束句「画面中所有人均为中国人面孔，东亚黄种人特征，黑发黑眼，五官柔和立体，绝对禁止欧美白人面孔、黑人面孔、混血面孔、日韩偶像脸。」。prompt 由 `python scripts/body_prompt_builder.py --pub <分篇目录> --chapter <章号> --node <1|2|3|all>` 输出，景别光线环境按词表确定性轮换。禁止参考图指令、禁止单人写真摆拍、禁止清晰文字水印。

**局部补图**只重做一个节点，`body_prompt_builder.py --node 2` 取该节点 prompt，`novel_image.py -o NN/02-对峙.jpg` 覆盖落盘，随后重跑配图门禁。

**重出上限**：同一张图同一门禁原因连续 3 轮不过，停止重出，输出当前 prompt、命中门禁项、已试改法，交人决定改 prompt 或换场景，禁止无限循环烧 key。出图后跑 `python scripts/gate_image_similarity.py <发布目录>`，章内与跨章相似对均为 0。逐字 prompt 模板与禁项见 references/production-steps-detail.md。

## Step 5 生成章节封面（每章 1 张）

每章 1 张，21:9，存 `NN/00-章节封面.png`，排版固定放在正文第一元素、标题之前。`novel_image.py` 纯文生图，默认 agnes，指定时 sensenova。prompt 六条硬要求：人种硬约束句；画面取自本章正文最扣人心弦的冲突瞬间；带 10 字内钩子大标题与右上角「书名·第N章」，标题距底边留约 15% 安全空白；全图不超三色；不露点不透点；画面无其他文字水印。出图后不得裁切缩放转码，落盘即最终稿。模型出字失败改无字底图加 `cover_overlay.py` 叠字，改内联 base64。校验按宽≥900 且比例 2.25 至 2.45。细则见 references/production-steps-detail.md。

## 出图门禁（逐张硬判，任一不过即重出）

前置门禁：全书同源（agnes 或 sensenova 不混用）、主书封先出且无错字、章节封面比例合规、每章正文配图恰好 3 张。产物门禁 G1 至 G12：尺寸、体积、人种、人物一致、场景贴合、无水印无字幕、无清晰文字、色调不超三色、构图非站桩、章内不相似、跨章不相似、封面标题完整。判据与纠偏写法见 references/production-steps-detail.md 与 references/cover-and-image-spec.md。单张重出上限 3 轮，规则同 Step 4。

## Step 6 上传图片取公网直链（可选，需要链接复用或压体积时才做）

一键复制带图不强制依赖直链。三通道：W 公众号图床首选，`python scripts/upload_to_wechat.py --check` 验凭证后上传，`node scripts/image_urls.js` 合并，单张 ≤1MB；A 第三方图床 s.ee，`node scripts/upload_images.js`；B 零令牌直链，`python scripts/collect_urls.py` 汇总 `.url.txt`，sensenova 签名 24 小时过期。令牌放环境变量，禁止写入交付文件。完整命令与降级规则见 references/directory-layout.md 与 references/production-steps-detail.md。

## Step 7 图文混排 HTML（内置排版内核）

运行 `node scripts/build_article_html.js`。脚本自动完成排版：切句归段、图片穿插、外链替换、内联样式、复制按钮、配图清单、合规校验。排版数值（字号、行距、段距、标点规范化、弹幕渲染、分隔段）全部内置 `wx_style.js`，确定性输出，无需在本文复述，规格见 `references/wx-style-spec.md`。

**章节标题格式固定为 `第N章｜场景标题`**（v1.6.0 起，前版为 `【书名-第N章】章节标题`，书名移出标题、由合集名与封面承担出处）。`<title>` 标签与正文居中标题用同一串。场景标题取发布目录根下 `NN 章节标题.txt` 去掉编号；若发布目录有 `_标题.json`，其 `parts[].title` 优先。正文 txt 首行的「书名｜章节标题」头会被自动剥掉，避免与渲染标题重复。写法与判据见 `references/chapter-title-formulas.md`。

```
node scripts/build_article_html.js <发布目录> --dir 01
node scripts/build_article_html.js <发布目录> --all --book "书名"
node scripts/build_article_html.js <发布目录> --all --theme xuanzhi --dialog-style --quotes "金句一;;金句二"
```

主题自动匹配。不传 `--theme` 时按书名、章节标题文件名、发布信息关键词自动匹配八套题材主题，首解落档 `主题.json` 后沿用；优先级 `--theme` > `主题.json` > 自动匹配。索引与规则见 references/novel-themes.md。`--dialog-style` 对话段加圆角气泡（对话密集章使用，判据见 references/wx-style-spec.md 第十一节）；`--quotes "金句一;;金句二"` 金句卡，每章 ≤2 处，正文命中才渲染，未命中警告。

章节封面 `00-*` 固定作为正文第一个元素，标题之前，不计入正文 3 张图位。3 张正文配图按 `配图锚点.json` 精确落位，无锚点文件时按文件名关键词匹配上下文段落穿插。直链读 `image-urls.json`，缺失回退同目录 `.url.txt` 旁注。每张图写 `src`（本地预览）与 `data-copy-src`（公网直链），复制时脚本把 src 换成直链再写剪贴板；ClipboardItem 不可用时降级 execCommand('copy')。生成同目录 `-配图清单.md`。页面顶部不单独放封面预览卡，不加提示文字。

**平台合规校验**。每章生成后自动跑 `validate_novel_html.js` 产物关检查：禁用标签（div/style/script）、class/id、position/float/grid/@media/var()、外部字体、span leaf 覆盖、半角标点。ERROR 非零退出码 1 阻断交付，修完重跑。

**配图相似度门禁**。拼装前先跑 `python scripts/gate_image_similarity.py <发布目录>`：64 位 dHash，汉明距离 ≤6 判相似；同章任意两张正文配图不得相似，同书不同章也不得相似；有违规退出码 1 直接退出，不写入 HTML，必须按剧情重出违规图后再重拼。禁止同一女子站桩肖像、禁止同场景换道具式复用。

**正文质量门禁（拼装前必跑，FAIL 归零才写 HTML）**。先跑 `python scripts/gate_text_quality.py <发布目录>`。四条判据纯字符串匹配，跨模型结果一致。

| 判据 | 规则 | 等级 |
| --- | --- | --- |
| T1 首篇剧透 | 首篇正文前 200 字含具体剧透句「我却拉住他、我找你好久了、他喜欢你好久了」任一。普通叙事词「后来、过后、结果」不判 | FAIL |
| T2 道具断裂 | 玩偶或头像语境出现两种动物名（柴犬/萨摩耶/猫咪/小猫）。普通比喻里的动物词不算，开篇信物与终章定情物共存不算 | FAIL |
| T3 环境词堆砌 | 单篇「灯亮、灯影晃、灯照、灯光、客厅灯、廊灯、门廊灯、厅灯」合计 ≥5 次 | FAIL |
| T4 标题错位 | 钩子关键词未在对应正文前 300 字出现 | WARN |

FAIL 非零时禁止写 HTML，按输出行号修正文后重跑，直到 FAIL 归零。WARN 不阻断，但需在门禁记录.md 逐条登记处置意见。自检用 `python scripts/gate_text_quality.py --selftest`。

## Step 7.5 合集编排与发布台账（可选，按 series.json 开启）

一本书一个合集，手工触发，不写计划任务，不触网。未放 series.json 时整段跳过，旧流程行为不变。

1. 在发布目录根写 `series.json`。字段：book、album_name（上限 30 字）、album_intro（上限 200 字）、album_url、author、total_chapters、update_policy、schedule.dates（日期数组，可空）、theme、route（copy 或 api）、nav（默认 false，可写 prev/next/index/follow 对象）、seo（可选，base_tags 建议 3 个超 3 警超 5 拒，keywords 须至少一个出现在合集名或简介）。
2. `node scripts/series_index.js check <发布目录>` 校验；`node scripts/series_index.js index <发布目录>` 生成 `合集资料包.md`（含固定标签 3 个与每章 1 个可选长尾词建议，后台手动添加，不写进正文 HTML）、`合集目录页.html`、`读者已知.json`（只收已发布章摘要）。
3. 写 `章节摘要/NN.txt`，模板见 `templates/章节摘要模板.txt`。五字段，必填「一句话剧情」与「章末钩子」，其余可写无，单文件 ≤200 字，禁止 T1 剧透句式。
4. 重拼 HTML 时 nav 开启自动注入：章首前情提要卡（取上一章摘要）；章末三行纯文本导航（上一章回看、合集入口说明、下章预告，有日期显示日期，无日期写「不定期更新」）。上一章未发布时自动隐藏上一章导航与前情卡。正文禁止 `<a>` 链接。重建前旧 HTML 自动存 `_history/`，每章保留最近 3 份。
5. 推送前跑 `node scripts/preflight.js <发布目录> --chapter NN [--route copy|api] [--brief]`，五硬检四提醒，FAIL 非零禁止推送；`--all` 查全书。
6. 发布后 `python scripts/ledger.py set <发布目录> --chapter NN --state published --url <链接> --album-added --tags "#书名,#仙侠,#复仇"`（标签记后台实际所用，最多 5 个推荐 3 个），再跑 `python scripts/ledger.py sync-state <发布目录>` 写 `状态.json`。台账五级 planned、generated、draft、published、reviewed，`check` 校验不回退，`fingerprint` 记 HTML 指纹。跨章跑 `python scripts/continuity_check.py <发布目录>`。下一章手工查 `node scripts/series_index.js next <发布目录>`。周报 `node scripts/review_report.js <发布目录>`。
7. 合集创建与推送由工作台承担，album_name 与 album_intro 供 `album_create.py`，浏览器推送时勾选该合集。归档交付时 `_history/`、`状态.json`、`publish_ledger.json` 一并保留。

字段、文案与判据见 references/series-and-album-spec.md 与 references/wechat-platform-limits.md。

## Step 8 交付前校验

逐条核对，全部通过才算完成。

- 主书封 `<小说目录>/封面图.jpg` 严格 1080×1440、3:4，画面带发布信息「标题」且无错字漏字，标题不压人脸；同目录有 `封面图.overlay.json`，无字底图 `主书封_base.jpg` 留在 `主页/`。
- 合集封面 `<小说目录>/合集封面.jpg` 严格 800×1000、4:5，画面带发布信息「标题」且无错字漏字，标题不压人脸；同目录有 `合集封面.overlay.json`。尺寸不对公众号后台会直接驳回，不得以 1080×1440 主书封顶替。
- 每章配图恰好 3 张，1080×1440、3:4，加 1 张章节封面，必须正好 900×383、2.35:1。文件名排序与插入顺序一致。
- 打开 HTML 确认章节封面是正文第一个元素，标题之前，封面下方紧跟章节标题与正文。
- 直链路线下，脚本日志每章「无直链」为 0；不为 0 说明 `image-urls.json` 缺条目，回 Step 6 补。内联路线下「无直链」数值正常存在，不算缺陷。日志里「章节封面」显示「已配外链」或「无外链，可内联 base64」均可通过，显示「无」说明缺 `00-章节封面.jpg`。
- 抽查一章 HTML 内 `<img>` 数量为 3 张正文加 1 张章节封面；走直链的抽查一条直链能 200 返回 image/*，走内联的抽查 `src` 以 `data:image/` 开头。
- 图片 jpg 或 png，单张不超过 10M，建议不超过 3M，宽不超过 1080。超限先压缩，封面尺寸不对先跑 `resize-images.ps1 -Apply`。
- 每个 HTML 含复制按钮与正文标题。无残留清晰字幕、水印。全篇颜色不超过 3 种。
- 平台合规校验通过：validate_novel_html.js 对每章产物 0 ERROR，半角标点 0 WARN（normalizePunct 已规范化，此项兜底）。
- 配图相似度门禁通过：gate_image_similarity.py 章内相似对 0、跨章相似对 0，否则按剧情重出违规图后再重拼。
- 金句卡每章 ≤2 处，对话样式与场景分隔按判据使用（见 references/wx-style-spec.md 第十一节）。
- 出图源合规。全书所有图必须出自内置 novel_image.py：默认 agnes-image-2.5-flash，用户指定 sensenova 时为 sensenova-u1.6-lite（或指定模型），全书同源不混用。章节封面与正文配图均纯文生图不传参考图，章节封面需含人种硬句、章节核心事件与场景句，且 prompt 含人物卡的身材强化句与场景细节句。逐项目视核对人物风格与身材是否与主书封一致（身形与气质不漂移），场景是否贴合本章上下文，残留平台水印判不合格。若有未转告用户的 [通知] 行或退出码 2 被忽略，判交付不合格。
- 正文质量门禁通过：`gate_text_quality.py` 的 FAIL 为 0，WARN 已在 `门禁记录.md` 逐条登记处置意见。人物卡门禁 `gate_persona_card.py` 退出码为 0。
- 人工终审一（防剧透）。通读首篇正文前 200 字，确认无「后来、结果、我却拉住他、我喜欢你好久了」等终章反转预告。钩子段必须独立成段，不得并入正文首段。
- 人工终审二（道具链）。对照人物卡与全文，核对全书关键道具名唯一。玩偶动物与初遇动物须同种（柴犬或猫，二选一），跨篇出现两名即判不合格。开篇信物与终章定情物可以不同（手表作信物、戒指作对戒属刻意呼应），不判断裂。
- 平台预检通过：`preflight.js` FAIL 为 0；标题、摘要、2 万字符与 1MB、无外链、4 张图、封面比例逐项过。
- 合集联动通过（启用 series.json 时）：`ledger.py check` FAIL 为 0，`continuity_check.py` FAIL 为 0，`series_index.js index` 已重新生成目录页。
- 日志隔离。发布目录只含正文 txt、HTML、配图、配图清单、标题 json，以及合集文件 series.json、publish_ledger.json、状态.json、状态摘要目录、章节摘要、合集资料包、目录页、_history。生成日志 `_gen_log*.txt` 一律存到发布目录的上级目录，禁止混入交付目录。交付前执行清理检查，发现即移动到上级 `_logs/` 后在门禁记录.md 登记。

## 图片与素材库

正常路径：点「一键复制全文」，文字、排版、图片一起进后台，图片由微信自动转存，无需逐张手贴。

异常路径：个别图片一直空白时，先确认该图在 `image-urls.json` 有直链、链接能 200 打开且为国内可访问域名。仍不行按 `-配图清单.md` 到「素材管理」上传该张并替换。

HTML 本地预览依赖同目录 `NN/` 文件夹，移动 HTML 时连同编号文件夹一起移动。粘贴进后台只依赖公网直链，与本地文件夹无关。

## 交付话术

按此顺序告知用户操作：

1. 浏览器打开 HTML。
2. 点「一键复制全文」。
3. 粘到公众号后台正文框，停留几秒等微信把图片转存进素材库，章节封面此时已在正文开头。
4. 在后台「封面」处再单独上传 `NN/00-章节封面.jpg`。

## 技术栈与依赖

纯 Node 实现内置排版内核、主生成脚本、地址表脚本、平台合规校验，不依赖 Python、Markdown 库或外部技能。主题与组件参数内置 `wx_style.js`，八套题材主题（自动匹配，支持发布目录 主题.json 单本自定义）见 `references/novel-themes.md`，组件判据见 `references/wx-style-spec.md` 第十一节。

图片缩放压缩用 `scripts/resize-images.ps1`，Windows System.Drawing 批量处理。章节封面按 2.35:1 居中裁切定尺 900×383，正文配图等比缩宽到 1080，JPEG 质量 85。Node 主脚本只做尺寸体积校验告警，不内嵌缩图。

章节封面尺寸两道关保证。`resize-images.ps1 -Apply` 出 900×383，`build_article_html.js` 再硬校验宽高，不等于 900×383 直接告警。

主书封无字底图是全链第一张图与人物基准，封面类带它作参考图走图生图，正文配图纯文生图不传参考图，带标题成品 `封面图.jpg` 只作交付，不作参考图。章节封面选图按首图列表页第一眼标准挑画面。禁止把生成图的临时链接写进 `image-urls.json` 以外的交付文件，以本地 jpg 落盘为准。

## 图片生成的计费口径与出图源策略（2026-12-13 定案，2026-12-19 修订模型选择与 key 池规则）

用户常问「出图是否消耗 token」。口径如下，执行时据此说明，不臆测。

### 消耗口径

- 本技能的脚本、排版、上传、叠字全部为本地操作，不调用模型，不产生积分或 token 消耗。
- 全书出图走内置 novel_image.py。默认走 agnes（agnes-image-2.5-flash，第三方 Agnes 平台，不消耗 WorkBuddy 积分，需自备 agnes 中国站 key）；用户指定时走 sensenova（sensenova-u1.6-lite，商汤日日新 Token Plan，不消耗 WorkBuddy 积分，需自备 sensenova key）。两家免费与积分政策会变，以平台页面为准。
- 不使用 WorkBuddy 内置 ImageGen 出图，避免消耗积分，也规避其自带角标水印。

### 出图源定案（全书同源，默认 agnes，指定时 sensenova）

| 出图对象 | 源 | 取图比例 |
| --- | --- | --- |
| 主书封 3:4 | 默认 agnes-image-2.5-flash，指定时 sensenova-u1.6-lite，纯文生图出无字底图，main_cover.py 确定性叠标题，全链人物基准 | 3:4 |
| 后台头图 900×383 | 同主书封源，主书封无字底图作参考图 | 21:9 取图后定尺 2.35:1 |
| 每章章节封面 900×383 | 同主书封源，纯文生图不传参考图，模型直出带字 | 21:9 |
| 每章 3 张正文配图 | 同主书封源，纯文生图不带参考图，人物与场景由确定性 prompt 锁定 | 3:4 |

2026-12-13 用户定案：封面类也改走 agnes，全书同源，无水印，去水印流程整体删除。依据有三。其一，内置 ImageGen 输出自带「AI生成 WORKBUDDY」角标，三张封面实测确认，反混合擦除工具对其无效（84.1 置信度仍留黑影残影），封面水印此前无解。其二，agnes 输出原生无平台水印，全书任何图都不需要去水印环节。其三，主书封与正文配图同模型同参考图，人物一致性从跨模型弱锚定升级为同源强锚定。

此前 Pollinations 方案 A 裁切路线与 flux 实测路线已整体废弃，相关脚本已删除，不得回退。agnes 汉字渲染不可控，章节封面标题仍走 cover_overlay.py 确定性叠字，此环节与去水印无关，保留。

### 执行前置

启动前跑 `python scripts/novel_image.py --status`。脚本输出 agnes key 池（当前 3 个中国站 key）、sensenova key 池（2 个，含各自可用/停用状态）、sensenova 锁定模型与最近通知，不打印明文 key。

- agnes key 来源：`AGNES_AI_CN_KEY` / `AGNES_AI_CN_KEYS`（环境变量，缺失回退 Windows 用户级注册表）再回退 `~/.agnes/config.json`。三个中国站 key 顺序使用。
- sensenova key 来源：`SENSENOVA_API_KEYS` / `SENSENOVA_API_KEY`（环境变量或注册表）再回退 `~/.sensenova/config.json` 的 `api_keys` 数组或 `api_key`。两个 key 已写入本机 `~/.sensenova/config.json`。
- sensenova 模型锁定 `sensenova-u1.6-lite`，`--model` 只接受该模型，其他 sensenova 模型名直接报错拒绝，环境变量与配置文件的 models 字段不生效。

### 生图模型与 key 池规则（2026-12-19 定案，适配任何大模型）

| 情形 | 脚本行为 | 通知 |
| --- | --- | --- |
| 未指定模型 | 默认 agnes，按 key 池顺序取图 | 正常不通知 |
| 指定 sensenova | `--provider sensenova` 或 `--model sensenova-*`，只用 sensenova，失败不回退 agnes | 停用或耗尽时通知 |
| agnes key 用完或不可用 | 401/403/429 或额度类报错即标记该 key 停用，换下一个 key 重试 | 每个 key 停用打印一行 `[通知]` |
| agnes 三个 key 全部耗尽 | 自动切 sensenova，继续取图 | 打印 `agnes 三个 key 已全部用完或不可用，自动切换 sensenova` |
| sensenova 正常消耗 | 固定模型 sensenova-u1.6-lite，两个 key 顺序使用；key1 可用就持续用 key1，不轮流 | 正常不通知 |
| sensenova key 用完或不可用 | 401/403/429/额度类报错即停用当前 key 并换 key2，之后持续用 key2；key2 也停用即耗尽 | 每个停用项打印一行 `[通知]` |
| 全部源耗尽 | 打印汇总 `[通知]`，退出码 2，写状态文件 | 必须转告用户并停下补 key |

实现要点。密钥只以 sha1 指纹加末四位写入 `~/.novel_image/state.json`，不落明文。停用状态跨多次调用累计，已停用 key 不再重复消耗。用户换 key 后执行 `python scripts/novel_image.py --reset-exhausted` 清空停用记录。sensenova 固定 `prompt_extend=False`，逐字 prompt 不被改写，章节封面标题字句与正文配图 prompt 跨模型一致。sensenova 参考图 MIME 按文件头魔数判定，不按扩展名，避免 `data URL media type does not match`。

实测细节（端点、尺寸映射、直链 24 小时过期、双源画风差异代价、引用来源）存 `references/image-source-billing.md`，正常流程不读；仅在 `[通知]` 无法处置、退出码 2 需排查、或用户问实测细节时读取。

## 脚本清单

四个组，按需调用，参数与命令以各步骤正文为准，此处只作索引。

门禁组。`gate_image_similarity.py`（配图 dHash 相似，违规退出 1）；`gate_persona_card.py`（人物卡露骨词黑名单，命中退出 1，带 `--selftest`）；`gate_text_quality.py`（T1 至 T4 判据，FAIL 退出 1，带 `--selftest`）；`gate_title_quality.py`（L1 至 L6，带 `--selftest` 与只读 `--report`）；`continuity_check.py`（道具、称呼、时间线三表跨章，带 selftest）。

出图组。`novel_image.py` 全书统一取图入口（默认 agnes，`--provider`、`--model`、`--ref-image`、`--status`、`--reset-exhausted`、`--selftest`，旁注 `.url.txt` 直链）；`main_cover.py`（主书封 3:4 与合集封面 4:5 双出，叠字，`--reuse-base`、`--scan`）；`cover_overlay.py`（章节封面确定性叠字加右上角角标）；`collect_urls.py`（零令牌直链汇总，`--dry` 报缺链）；`agnes_fetch.py`（agnes 底层协议适配，保留离线自检）。

排版组。`build_article_html.js`（主拼装，切句归段、图片穿插、外链替换、复制按钮、配图清单、合规与相似度门禁接入、nav 注入）；`wx_style.js`（内联样式、span leaf、六角色色板、全角标点规范化、小说组件）；`validate_novel_html.js`（平台合规产物关，ERROR 退出 1）；`selfcheck.js`（内核自检）；`feedback_from_review.py`（复盘指标回填，只取数，带 `--selftest`）。

合集组。`series_lib.js`（数据层，含 ALBUM_NAME_MAX=30 与 A1 至 A4 判据）；`series_index.js`（check/index/next）；`preflight.js`（五硬检四提醒）；`ledger.py`（status/set/check/fingerprint/sync-state）；`review_report.js`（周报，只列数）。

辅助。`resize-images.ps1`（定尺压缩）；`image_urls.js`（地址表增量合并）；`upload_images.js`（第三方图床上传，附 `--verify-only`）。

全书取图用本技能内置脚本，不调用任何外部技能。Python 脚本仅 novel_image.py 取图时联网，其余处理全本地。已废弃并删除的脚本：pollinations_fetch.py、crop_watermark.py，全书无去水印环节。

## 钩子

按以下触发条件执行固定动作。钩子优先级高于常规流程叙述。

| 触发条件 | 固定动作 |
| --- | --- |
| 会话重新打开本技能 | 先读取「状态管理」状态块，向用户复述当前阶段、当前章节、阻塞项，再续跑。不得从头重来。 |
| 上下文压缩或接近上限 | 把已完成章节、人物形象卡路径、image-urls.json 条目数、待补外链写回状态块，压缩后据此续跑。 |
| 进入 Step 5 前 | 强制读取 `references/cover-and-image-spec.md` 的章节封面规格段，确认 900×383 硬约束。 |
| 进入 Step 7 前 | 若选择直链路线，强制确认 `image-urls.json` 条目覆盖全部 NN 图片，缺条目回 Step 6；若选择内联路线，确认每张图都能读到本地文件即可；另跑 `gate_text_quality.py <发布目录>` 与 `gate_title_quality.py <发布目录>`，两者 FAIL 非零不得拼装 |
| 人物卡落盘后 | 立即跑 `gate_persona_card.py <人物形象卡.md>`，退出码 1 必须先删改露骨词再进 Step 2 |
| 每章 HTML 生成后 | 立即统计 `<img>` 数量、「无直链」数与合规 ERROR 数，写入状态块。合规 ERROR 非零不得进入下一章；直链路线下缺外链非零回 Step 6，内联路线下缺外链数值正常 |
| 任务完成 | 输出交付话术四步，列出所有产物路径，清空状态块的阻塞项与待补外链，保留已完成章节供复查。 |
| 任务失败 | 写入阻塞项与失败步骤，说明缺哪张图或哪个外链，停下等待用户输入。严禁跳过校验伪装完成。 |
| 每次回复前 | 检查状态块是否与本轮实际进度一致，不一致先更正再回复。 |
| 遇到模糊点 | 缺发布简介、缺章节 txt、缺主角人设、缺上传工具任一项，直接问用户，不得脑补生成。 |
| 修改本技能文件后 | 在 `CHANGELOG.md` 追加一条变更记录，含日期与改动摘要。 |
| 用户指定生图模型（如「用 sensenova 生图」） | 本轮所有取图命令加 `--provider sensenova`（或 `--model sensenova-*`），主书封加 `--generate --provider sensenova`，并写入状态块「生图通道」。未指定则不加参数走默认 agnes。 |
| 生图脚本输出 `[通知]` 行 | 原样转述给用户（哪个 key/模型停用、剩余几个、是否已自动切源），不得静默忽略。 |
| 生图脚本退出码 2 | 写状态块「阻塞项」并停下，告知用户 agnes 3 key 与 sensenova 2 key 已全部用完或不可用，请补充或更换 key，换好后执行 `python scripts/novel_image.py --reset-exhausted` 再续跑。禁止改用内置 ImageGen 或其他源顶替。 |

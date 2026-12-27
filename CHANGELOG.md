## 2026-12-26 v1.6.1：SKILL.md token 瘦身（操作 1 至 5，脚本零改动）

- 背景：用户要求降低常驻 token 消耗且不影响结果。定位 SKILL.md 常驻约 12,090 token，低效段为「计费口径与出图源策略」实测细节、脚本清单逐条详述、frontmatter 重复描述、技术栈色板枚举、Step 7 样式数值复述。
- 改动一（操作 1）：「实测事实」「agnes 端点与网络路径」「辩证补充」「引用来源」四小节整体搬入新建 `references/image-source-billing.md`（原样存档），SKILL.md 只留指针行，挂触发条件「仅处置 [通知] 失败或用户问实测细节时读」。流水线总览参考文件索引同步加该文件。
- 改动二（操作 2）：脚本清单 26 条逐行详述压成「门禁组 / 出图组 / 排版组 / 合集组 / 辅助」五组索引，每个脚本保留功能与关键参数，删与正文步骤重复的复述。
- 改动三（操作 3）：frontmatter compatibility 删 key 池轮换细节，只留一句指向正文计费段。
- 改动四（操作 4）：技术栈与依赖删八套主题名枚举与版式参数枚举、删与计费段重复的全书出图源描述，改指 `references/novel-themes.md`。
- 改动五（操作 5）：Step 7 删样式数值（16px、行距 1.85、字距、段距、切句 2 至 4 句等，均为 wx_style.js 内置确定性行为），保留命令、标题格式、门禁判据表、T1 至 T4 表、配图落位与复制按钮行为。
- 版本修正：SKILL.md 原 version 1.5.1 漏升（v1.6.0 已发），本次随条目升 1.6.1。
- 结果：SKILL.md 从约 12,090 token 降至约 8,600 token（省约 29%）。脚本、门禁判据、钩子、Step 8 校验清单、交付话术全部未动。

## 2026-12-26 v1.6.0：章节标题吸引力改造（第N章｜场景标题）与标题门禁

- 标题前缀：`build_article_html.js` 新增 `buildArticleTitle(chNo, sceneTitle)`，把 `【书名-第N章】章节标题` 改成 `第N章｜场景标题`，`<title>` 与正文居中标题共用，书名移出标题。新增 `loadTitleOverrides()` 读取 `_标题.json` 的 `parts[].title`。
- 新增 `scripts/gate_title_quality.py`：L1 整串去空白超 64 字 FAIL（唯一阻断）；L2 前 8 字锚点（人物、冲突、数字、疑问、具体物件）；L3 组内同质（双段式占比达 60% 或前 6 字重复 3 条以上）；L4 禁用词与连续标点；L5 相邻章编辑相似度 0.7；L6 场景长度 15 至 22 推荐区，26 以上只提示。带 `--selftest`（正负样本各 8 条）与只读 `--report`。来源，微信公众号图文消息编辑规则确认 64 字上限（`fuwu.weixin.qq.com`）；前 8 字、约 20 字展示区间为第三方运营实测，不作官方口径。
- 合集名：`series_lib.js` 新增 `ALBUM_NAME_MAX=30` 与 `CHAPTER_TITLE_MIN=15`、`CHAPTER_TITLE_RECOMMEND=22`、`CHAPTER_TITLE_WARN=26`；`validateSeries` 接入 A1 长度、A2 实体、A3 前 8 字冲突、A4 撞名四条（均 WARN，超 30 为 FAIL）。
- `preflight.js`：标题长度按去空白计字符，超 64 FAIL 不变；新增场景标题长度提示，超 26 只 WARN 不阻断。
- `gate_text_quality.py`：`_标题.json` 读取回退 `mp` 到 `title`。
- 文档：新增 `references/chapter-title-formulas.md`（六类场景标题方向、合集名三类写法、门禁命令），SKILL.md 标题格式段与钩子表、脚本清单同步。
- 验证：`node --check` 四脚本通过，`python -m py_compile` 通过，`gate_title_quality.py --selftest` PASS。现有 97 条只读诊断见交付说明，不回溯改旧书。
- 遗留：`series.json` 现有 5 本合集名未重跑 A1 至 A4，需人工确认后跑 `series_index.js check`。

## 2026-12-25 v1.5.1：封面直链口径按 2026-12-14 实测修正（零图床令牌）

- 背景：用户质疑「正文插图不需要图床令牌，为什么封面需要」。核查发现 2026-12-14 实测已推翻「微信拒绝 base64」，但 `directory-layout.md`、`production-steps-detail.md` 与 `collect_urls.py` 仍留图床必需旧口径，工作台三处也只接受公网直链。
- 技能文档：封面类不可复用无字底图 agnes 直链（像素已变），但可填本地绝对路径或 base64 完成公众号粘贴与后台上传；通道 A（图床）与通道 C（手动传素材库）降为仅在需要跨文档复用公网链接时的可选项。来源 `~/.workbuddy/skills/_shared/公众号一键复制带图_实测事实.md`。
- 工作台联动：新增 `services/cover_source.py`（`read_cover` 支持 https / base64 data URI / 工作区内本地路径并防越界，`browser_src` 转 `/api/local-file`）；`album_create.py`、`services/channels/api.py`、`static/app.js` 三处适配，服务器版镜像同步；28 本 novels 表「封面链接」回填本地 800×1000 `合集封面.jpg`。
- 验证：py_compile 与 node --check 通过，read_cover 四类输入与越界拦截实测通过，/api/local-file 200 image/jpeg，前端已加载新 app.js，80 个封面文件校验 0 异常。
- 版本：1.5.0 升 1.5.1，属文档与口径修订。

## 2026-12-25 v1.5.0：新增 800×1000 公众号小说合集封面双出与递归扫描

- 背景：排查《被落下那天我改回了何小满》（目录 `抓取/仿写完成/一树浮生/`）无合集封面，发现技能只产 1080×1440 主书封（3:4），而公众号「认证为小说合集」上传封面硬规格为竖版 800×1000（4:5），尺寸不符会被后台驳回；`main_cover.py --scan` 只扫一层，漏掉 `抓取/仿写完成/` 二层目录；`collect_urls.py` 只收 `.url.txt`，叠字成品没有公网直链，导致工作台「封面链接」为空。
- 改动一：`scripts/main_cover.py` 新增 ALBUM_COVER_SIZE=(800,1000)、`compose(..., size)` 参数化、`album_cover_from_existing()` 派生、`--album-out` 与 `--no-album`；单本与批量均一步双出 `封面图.jpg`（1080×1440）与 `合集封面.jpg`（800×1000）及各自 overlay.json。无底图且已有带旁注成品时禁止复叠标题，改为等比缩宽 800 居中裁切派生。
- 改动二：新增 `find_books()` 递归扫描任意层级含 `发布信息.md` 的目录，`--scan` 覆盖 `抓取/` 与 `抓取/仿写完成/`；跳过条件改为两份 overlay.json 齐全。
- 改动三：自检新增 800×1000 尺寸与 4:5 比例、标题完整、派生封面、双出、递归扫描六项，`main_cover.py --selftest` 通过。
- 文档：SKILL.md、cover-and-image-spec.md、directory-layout.md 同步三套封面入口尺寸（主书封 1080×1440、图文分享 900×383、小说合集 800×1000）与来源标注，版本 1.4.2 升 1.5.0。
- 遗留：工作台「封面链接」需公网 https 直链，叠字成品像素已变，不能复用无字底图的 agnes 直链；上传回填属 Step 6 通道 A/C，由用户按需执行。

## 2026-12-25 v1.4.2：主书封标题词保护修复（多字保护词跨断点生效）

- 背景：《落月》主书封自动断行把「小白花」切成「重生后我把小 / 白花拉下神坛」，检查发现 `main_cover.py` 的 PROTECT_WORDS 虽收录多个三字以上词，断点判断只比较相邻二字，多字词从未生效。
- 改动：`scripts/main_cover.py` 断点保护改为逐词检查「任一保护词被断点切开即跳过」，并把「小白花」加入词表；`SKILL.md` 版本 1.4.1 升 1.4.2。
- 实测：《落月》用 `--reuse-base` 本地重排（不联网），标题断行为「重生后我把 / 小白花拉下神坛」，字号 131，`main_cover.py --selftest` 通过。
- 版本：1.4.1 升 1.4.2，属 bug 修复。

## 2026-12-25 v1.4.1：话题标签建议与记录（seo 段）

- 背景：用户提供运营文《写文章需要带话题标签？让文章被搜到的概率翻倍》，核对后结论为有限帮助，位于发布设置层。原文 3 至 5 个的上限与微信开发者社区 1 至 3 个最佳、上限 5 个的口径有出入，技能取 3 个为推荐值；「翻倍」无数据来源，不采信为结论。
- series.json 增可选 seo 段：base_tags 建议 3 个上限 5 个，>3 WARN、>5 FAIL、重复与过短 WARN；keywords 须至少一个出现在合集名或简介，否则 WARN。缺省不报错，旧配置零改动。
- series_index.js index 在合集资料包追加「话题标签建议」三块：固定标签（未配置给自动建议并提示写回）、合集搜索关键词、每章可选长尾候选（章节标题首句截 12 字，人工确认，不进正文 HTML）。
- ledger.py 增 tags 字段与 --tags 参数，去 # 去重，超 5 个拒绝，超 3 个提示；check 同步校验。review_report.js 周报增标签列，示例含 # 前缀展示，不做效果判断。
- 文档：SKILL Step 7.5 三处同步；series-and-album-spec.md 新增第二节话题标签并重排章节序号；lessons-learned.md 增「话题标签与合集是两套入口」一条。
- 自检：selfcheck PASS 56（新增 seo 三条）；ledger、review_report selftest 通过；临时副本实测 seo 校验、index 标签建议输出、台账标签记录、周报标签列全部通过。
- 版本：1.4.0 升 1.4.1，属小版本增量。

## 2026-12-25 v1.4.0：合集编排、发布前预检、台账状态落盘、跨章连续性

- 背景：对标 GitHub Top10 与三个专项项目后，用户确认「采纳 7、部分采纳 3、放弃 3」。技能侧缺口收窄为合集元数据未落盘、缺前情与导航、缺章级台账与排期、缺跨章连续性台账。四项决策锁定：一本书一个合集；排期只手工查询不写计划任务；前情只取人工摘要；导航默认关闭按 series.json 开启。
- 新增数据：`series.json`、`publish_ledger.json`、`状态.json`、`章节摘要/NN.txt`、`_history/` 每章保留最近 3 份。
- 新增脚本：`series_lib.js`（数据层与校验单点）、`series_index.js`（check/index/next，产出 合集资料包.md、合集目录页.html、读者已知.json）、`preflight.js`（五硬检四提醒）、`ledger.py`（status/set/check/fingerprint/sync-state）、`continuity_check.py`（道具 FAIL、人物与时间线 WARN，带豁免与 selftest）、`review_report.js`（连载周报，只列数）。
- 修改脚本：`build_article_html.js` 注入前情提要卡与三行纯文本导航，上一章未发布自动隐藏，重建前存快照；`wx_style.js` 新增 renderRecap 与 renderNav，复用主题色板；`selfcheck.js` 新增 6 条合集用例。未配置 series.json 时产物与旧版逐字节一致（已实测）。
- 文档：`SKILL.md` 从 522 行压到 387 行，Step 3 至 Step 6 程序性细则下沉 `references/production-steps-detail.md`，新增 Step 7.5 与 Step 8 两条校验；新增 `references/series-and-album-spec.md`、`references/wechat-platform-limits.md`、`references/lessons-learned.md`、`templates/章节摘要模板.txt`。
- 放弃项：三层记忆、章内目录卡、独立 readiness 命令（并入 preflight）。局部补图复核后无需新代码，`body_prompt_builder.py --node` 加 `novel_image.py -o` 已等价实现，SKILL Step 4 补写法。
- 自检：`node selfcheck.js` PASS 53；`ledger.py --selftest`、`continuity_check.py --selftest`、`review_report.js --selftest` 全过；临时副本集成实测 check、index、next、build 导航注入、preflight 拦截外链与超长标题、指纹、连续性、周报、旧流程逐字节一致全部通过。
- 版本：1.2.0 升 1.4.0，按评审稿约定跳号。

## 2026-12-21 v1.2.0：新增复盘指标回填，只取数不判断

- 背景：三号七部小说合集后台复盘完成，阅读量由选题与账号分发决定，同账号题材差达千倍。原计划新增首章钩子与题材标签两道门禁，回放后发现首章钩子结构同级而阅读差 15796 倍，题材标签样本量为 1，两者均不足以规则化，用户确认不做。
- 改动：新增 `scripts/feedback_from_review.py`，读复盘目录的 articles.json 与 details.json，按 mid 匹配章节，输出发布目录的 `复盘回填.json`。字段含阅读、点赞、喜欢、评论、分享、收藏、完读率与汇总统计。缺失写 null，评论 0 照实写 0，不判断好坏、不设阈值、不阻断交付。
- 挂载：SKILL.md Step 3 增加复盘回填步骤，无复盘数据时跳过。脚本清单同步。
- 自检：--selftest 覆盖取数、缺失、零值、匹配与汇总，五项全过。垫底师姐合集实跑 7 章匹配 6 章，阅读合计 29，中位 1。
- 版本：1.1.3 升 1.2.0，属新增能力，按次版本规则。

## 2026-12-20 v1.1.3：正文配图女性全员深乳沟加气质类型确定性判定
- 用户要求正文配图与封面一致，所有女性角色（不分主角配角）胸部丰满、深乳沟明显、衣料合身不严实、胸部轮廓突出，不露点不透点不走光，符合公众号规范。
- body_prompt_builder.py 新增 TEMPERAMENT_RULES 气质类型表与 detect_temperament() 确定性判定（关键词命中数取最高，平局按表序，不靠模型自由发挥，跨模型结果一致），七类：霸气型、OL型、小女生型、可爱型、淑女型、成熟型、御姐型，无命中时古代兜底淑女型、现代兜底御姐型。
- 新增 ALL_FEMALE_TPL「所有女性角色同口径句」，插入每条正文配图 prompt；女主身材句气质词改取气质类型句。
- main_cover.py 女主身材句改「深乳沟明显，衣料合身不严实」。
- cover-and-image-spec.md 第 34/100/127/153 行同步，新增气质类型表；SKILL.md 第 105/184/214/217 行同步 v1.1.2 残留旧口径并补所有女性同口径句与气质判定说明；visual-scene-lexicon.md 身材强化句同步。
- 清理 v1.1.0 遗留漂移：SKILL.md 第 105/214 行与 visual-scene-lexicon.md 第 87 行的「体态匀称、气质清纯」「身形匀称挺拔、气质自然」旧口径全部替换。

## 2026-12-20 v1.1.2：放开深乳沟口径，门禁只守真违规红线
- 用户要求深乳沟、胸部丰满、曲线有致但不露点不透点，须符合公众号规范。
- gate_persona_card.py 黑名单从六条缩减为五条真违规红线：露点、透点、裸露、走光、三点全露。乳沟、低胸、胸部高耸、胸腰臀、衣料紧贴、前凸后翘、臀腿曲线七词全部放开。
- 规范第 34/100/127 行、body_prompt_builder.py、main_cover.py、人物卡身材锚点统一加「深乳沟」。
- 克制红线改为「胸部丰满、深乳沟、曲线有致，但不露点不透点，禁止裸露走光」。

## 2026-12-20 v1.1.1：恢复胸部丰满口径
- 用户明确要求男帅女美、女人胸部丰满，v1.1.0 的体态匀称口径过度矫正，吸引力下降。
- 规范第 34/100/127 行、body_prompt_builder.py、main_cover.py 恢复「胸部丰满、身形匀称有曲线」。
- gate_persona_card.py 黑名单移除「胸部高耸、胸腰臀、衣料紧贴、臀腿曲线」，保留乳沟、低胸、前凸后翘、撑起衣襟、领口收在胸口、露肩露背六条真露骨红线。
- 克制红线改为「不露点不透点，丰满靠合身衣料与身形曲线呈现」，丰满与合规并存。

# 变更记录

## 2026-12-13

- 初始创建技能「公众号小说」。
- 落地 SKILL.md 八步流水线、图片三步链路、状态管理与钩子。
- 落地三份规范：cover-and-image-spec.md、wx-style-spec.md、directory-layout.md。
- 落地内置脚本：wx_style.js 排版内核、build_article_html.js 主拼装、image_urls.js 外链合并、resize-images.ps1 定尺压缩、selfcheck.js 自检。

## 2026-12-13 19:25 补充

- 固定图床通道：新增 upload_images.js（默认 sm.ms，环境变量 SMMS_TOKEN，含 --verify-only 直链 200 校验），写入 directory-layout.md 第三节并附引用来源。
- 章节封面确定性叠字：新增 cover_overlay.py（移植 cover_bridge.py，扩展 900×383 档位，simhei 叠标题与右上角小字，输出 overlay.json），Step 5 与 cover-and-image-spec.md 改为走此脚本。
- SKILL.md 新增「图片生成的计费口径」节，标注内置出图消耗积分、免费文本模型限免不含生图，附来源。
- 自检：cover_overlay.py --selftest 通过，upload_images.js 语法通过。

## 2026-12-13 20:03 生图源分层定案

- 用户决策：锁定内置 ImageGen 为默认，按分层策略执行。主书封、后台头图、每章章节封面固定内置，不得降级。正文配图默认内置，满足条件方可降级。
- 降级两条前提写入 SKILL.md 与 cover-and-image-spec.md：输出无水印（免费源 nologo=true 无效）、能以主书封为参考稳定复现同一人物（免费源图生图参考未验证）。降级须写降级记录.md 留证，无记录判不合格。
- 改动位置：SKILL.md 的 compatibility、流水线总览、Step 2、Step 4、Step 5、Step 8、技术栈、计费口径节；cover-and-image-spec.md 开头分层表与 Step 4 段。计费口径节重命名为「图片生成的计费口径与分层策略」。
- 理由与依据：免费源水印与限流来自本机 2026-12-13 17:05 实测记录；人物一致性依赖内置 ImageGen 图生图参考能力。分层保留低成本通道，高档画面确定性锁死。

## 2026-12-13 20:15 正文配图出图源改定

- 用户决策：封面类三类继续走内置 ImageGen；每章 4 张正文配图改走 free-image-gen 的图生图源，用户要求同时满足无水印与人物一致两条前提。
- 方案定案：正文配图用 SenseNova 优先、Agnes 中国站备选，走 `--ref-image` 传主书封保证人物一致，脚本固定 `watermark:false` 保证无水印。两条前提从生成侧根治，不靠事后去水印。
- Pollinations 禁用。核对事实两条：免费档 pollinations.ai 水印 `nologo=true` 无效且本机 watermark-remover 蒙版对不上；Pollinations 无图生图接口，人物一致性无解。
- 执行前置：`SENSENOVA_API_KEY` 或 `AGNES_AI_CN_KEY` 至少一个，两者都无写阻塞项停下，不得改用 Pollinations 或内置顶替。图生图临时链接须立即落盘。实测换脸或残留水印则回退内置 ImageGen 并写降级记录。
- 改动位置：SKILL.md 的 compatibility、流水线总览、Step 4、Step 8、技术栈、计费口径节；cover-and-image-spec.md 开头分层表与 Step 4 段。脚本清单注明图生图脚本来自 free-image-gen。
- 依据：本机 free-image-gen/SKILL.md 与 references/api_reference.md，2026-12-13 核对。

## 2026-12-13 20:35 方案 A 去水印落地（用户定案维持 A）

- 用户决策：必须保证人物一致性与推荐 A 方案。经辨析指出 A 方案无法保证人物一致性，用户三选一后明确维持 A 方案，接受概率性稳定，不承诺跨图完全一致。
- 新增脚本：`scripts/pollinations_fetch.py`（Pollinations 免 key 取图，自定义 1080×1560 尺寸与 seed，单次 GET 加限流重试，含 --selftest）；`scripts/crop_watermark.py`（方案 A 去水印，右下角深色标签检测、水平整条切除、居中定尺 1080×1440，检测失败返回非零，含 --selftest）。两者自检通过。
- 出图口径改为两步：取图 1080×1560 底部留 120px 水印带，整章固定 seed，prompt 人物形象卡逐字复述只换场景句；裁切脚本检测并切除水印带定尺 1080×1440。反混合擦除本机实测失败，永久否决。
- 人物一致性口径：概率性稳定，Step 8 逐项目视核对发型脸型服装，漂移即重出该张。无需任何 API key。45 秒限流按 Retry-After 自动重试，连续失败写阻塞项等待，不改调内置 ImageGen。
- 改动位置：SKILL.md 的 compatibility、流水线总览、Step 4、Step 8、技术栈、计费口径节、脚本清单；cover-and-image-spec.md 分层表、Step 4 段、正文配图规格表。
- 脚本自检：pollinations_fetch 与 crop_watermark 均通过，crop 算法初版阈值 0.35 漏检，经实测暗像素占比约 0.33 后改阈值 0.22、min_run 8，复测通过。

## 2026-12-13 21:05 首次实战修正（人生很长，我只爱你）

- 用户反馈三点：ImageGen 封面带 AI生成角标水印、章节标题压住人脸、出图耗积分要改走免费源并先看图。
- 修 pollinations_fetch.py：加 `--model` 默认 flux，绕开 classic 端点 503 满载；selftest 补 flux 参数断言，全过。实测 flux 出图正常但仍带 pollinations.ai 水印，方案 A 裁切继续生效；flux 忽略尺寸参数返回约 639×923，裁切脚本按实际尺寸等比切除放大到 1080×1440。402 为 45 秒限流、503 为满载。
- 修 cover_overlay.py：标题垂直位置常量从 0.28 改 0.5 居中，加 `--title-y` 参数可覆盖，y0 按文字块中心对齐并钳制防溢出；selftest 通过。原 0.28 压脸，改 0.5 后标题落在两人中间。
- SKILL.md 同步：Step 4 加 flux 与英文 prompt 建议、402/503 口径；Step 5 加 --title-y；计费口径节加 flux 实测补充；脚本清单两处更新。
- 实战产物：第 1 章 01-拒药.jpg 已用 flux 取图加裁切，右下角 pollinations.ai 水印切除干净，1080×1440。但 flux 对长中文 prompt 理解差，出图为现代短发单人和服，偏离古言设定，已如实告知用户待定。

## 2026-12-13 21:18 正文配图定案改走 agnes-image-2.5-flash

- 用户最终指令：封面类回内置 ImageGen；正文配图自动走 agnes-image-2.5-flash，不耗 WorkBuddy 积分；删除 free-image-gen 相关内容；确保正文配图与封面类图一致。
- 新增 scripts/agnes_fetch.py：内置 agnes-cn API 调用，不依赖外部技能；模型默认 agnes-image-2.5-flash（AGNES_IMAGE_MODEL 可覆盖）；支持 --ref-image 主书封走图生图；key 前置校验；含离线自检 5 项，全过。
- 一致性机制：正文配图以主书封（内置 ImageGen 产出）作参考图走图生图，跨模型共用人物基准，prompt 首句固定「人物发型脸型服装保持不变，延续参考图」。封面与正文分属两模型属强约束对齐，非同源保证，Step 8 保留逐张目视核对。
- 无水印：agnes 输出无平台水印，取消方案 A 裁切带；删除 scripts/pollinations_fetch.py 与 scripts/crop_watermark.py 及其 pyc。
- 阻塞项：AGNES_AI_CN_KEY 未设置，正文配图 Step 4 缺 key 即停下，不得改其他源顶替。
- 文档同步：SKILL.md compatibility、流水线总览、Step 4、Step 8、技术栈、计费口径整节、脚本清单；cover-and-image-spec.md 分层表与正文配图段。核查无旧口径残留，agnes_fetch selftest 过。

## 2026-12-13 21:35 全书同源 agnes 定案（方案 A 批准执行）
- 用户批准：封面类也改走 agnes-image-2.5-flash，全书同源无水印，去水印流程整体删除。
- SKILL.md 改 9 处：compatibility、流水线总览、Step 2（agnes 取图，3:4 与 21:9，后台头图定尺 900×383）、Step 4 同源口径、Step 5（agnes 21:9 底图 + cover_overlay 叠字）、Step 8 合规、技术栈、计费口径节更名「图片生成的计费口径与出图源策略」并重写为全书同源表、脚本清单。
- cover-and-image-spec.md 改 4 处：出图源定案表、主书封参考图定位、后台头图来源、章节封面底图说明。
- agnes_fetch.py 注释改为全书同源口径。
- 一致性升级：主书封 agnes 纯文生图为全链人物基准，其余图同模型参考图图生图，从跨模型弱锚定升级为同源强锚定。
- 自检全过：agnes_fetch selftest、cover_overlay selftest、selfcheck.js 18/18、py 编译。
- 阻塞未解：AGNES_AI_CN_KEY 实测 401 无效令牌，需去 platform.agnes-ai.cn 重新生成；SMMS_TOKEN 未配置。

## 2026-12-13 21:50 agnes_fetch.py 双端点改造，国际站实测全通
- 根因定位：用户两个 key 均属国际站 apihub.agnes-ai.com（本机 Agnes多模态.disabled/.env.example 存有同一 key 佐证），此前 401 是端点用错（误用中国站 api.agnes-ai.cn）。
- 网络路径实测：shell 代理 127.0.0.1:27036 拒绝国际站 CONNECT（502），直连超时（10060）；Windows 系统代理 127.0.0.1:10809 可达，Invoke-WebRequest 返回 200。
- 脚本重写：默认端点国际站，AGNES_API_BASE 可切中国站；双站请求体差异内置（国际站无 ratio 用显式 size，3:4→768x1024、21:9→1536x640，图生图 image 只放 extra_body；中国站 1K+ratio 双写）；代理优先级 AGNES_PROXY > 注册表系统代理 > 默认；key 读取 AGNES_API_KEY > AGNES_AI_CN_KEY。
- 实测：/v1/models 返回 200，agnes-image-2.5-flash 在列；文生图实测出图 1024×1024 无水印，$0/图。
- 文档同步：SKILL.md 与 cover-and-image-spec.md 的 AGNES_AI_CN_KEY 全部改 AGNES_API_KEY，执行前置补网络路径与双站差异。
- 环境变量：AGNES_API_KEY 已写用户级。

## 2026-12-13 22:10 agnes_fetch 端点修正为中国站，key 与文档口径统一
- 实测修正：用户本次新 key 在 apihub.agnes-ai.cn 返回 200 出图成功，apihub.agnes-ai.com 本机代理不通（502/超时），api.agnes-ai.cn 返回 401。21:50 条按国际站为默认，本机现不可达，改为默认中国站 apihub.agnes-ai.cn。
- 脚本：agnes_fetch.py 与两小说技能共用同一份，默认端点中国站，key 顺序 AGNES_AI_CN_KEY 优先、AGNES_API_KEY 兜底，环境变量缺失回退 Windows 用户级注册表（子进程读不到 User 级变量）。
- 文档：SKILL.md 与 cover-and-image-spec.md 的 AGNES_API_KEY 口径统一为 AGNES_AI_CN_KEY，补端点写法警示（apihub.agnes-ai.cn 非 api.agnes-ai.cn）。
- 环境变量：AGNES_AI_CN_KEY 与 AGNES_API_KEY 均更新为用户本次提供的新 key。
- 实测：脚本文生图 1024×1024 无水印出图成功。

## 2026-12-13 21:58 新 Agnes key 配置与默认端点修正
- 用户更换 key（sk-6sh4 开头），写入用户级环境变量 AGNES_AI_CN_KEY。
- 发现 agnes_fetch.py 在会话外被改写（320 行版），默认端点为 apihub.agnes-ai.cn，新 key 在该端点 401。
- 实测：新 key 在 api.agnes-ai.cn 连续 4 次 200（含中文 prompt），在 apihub.agnes-ai.cn 两次 401。判定新 key 归属 api.agnes-ai.cn，旧 key（sk-V1Ed）曾归属 apihub 或均 401。
- 修正：API_BASE_DEFAULT 改回 https://api.agnes-ai.cn，docstring 记录两代 key 端点归属差异，AGNES_API_BASE 可覆盖。
- 端到端验证通过：selftest 过，文生图取图 200 落盘 1024×1024 PNG 1447KB，画面无水印。

## 2026-12-13 22:16 图床切换 s.ee（SM.MS 并入）
- 官方事实：SM.MS 于 2026-02-12 并入 S.EE，用户与数据全量迁移，官方提供 SM.MS 兼容 API。
- upload_images.js 升级：端点优先级 s.ee /api/v1/file/upload → sm.ms /api/v2 兜底，--host 可覆盖；响应解析兼容 s.ee 数字 code 200 与 sm.ms 字符串 success；令牌头改裸 Authorization（两家官方文档均不带 Bearer）。
- directory-layout.md：注册步骤更新为 s.ee，端点与来源更新，补充「粘贴后微信转存素材库，正文与图床解耦」说明。

## 2026-12-13 22:32 全书同源 agnes 实战：封面与第 1 章样板
- 主书封：agnes 3:4 文生图，4 次迭代定稿（v1 墙面字画违规、v2 男主头饰错为木簪、v3 又出挂轴汉字、v4 达标），定尺 1080×1440 jpg 260KB。经验：prompt 须写「室内素色空墙，无挂轴字画匾额对联」并加「不出现任何汉字书法」，Agnes 仍会偶发墙面书法，出图必须逐张核。
- 后台头图：agnes 21:9 带主书封参考图，裁切定尺 900×383 jpg 57KB，人物与主书封一致。
- 第 1 章：4 张正文配图（1080×1440，agnes 3:4 带参考图，1 张网络中断重试成功）+ 章节封面（21:9 底图 + 叠字「夫君等我咽气」--title-y 0.72 --no-corner）900×383 达标。
- cover_overlay.py 修复两处：分隔符 U+30FB「・」simhei 缺字形渲染成方块，改 U+00B7「·」；右上角小字加半透明底板并新增 --no-corner，人物占右上时可省略。selftest 同步更新，通过。
- 01/场景卡.md 出图源口径更新为 agnes 3:4 无水印。

## 2026-12-13 22:45 角标、标题格式、零令牌通道
- cover_overlay.py：右上角「书名·第N章」改为默认必叠。分隔符 U+30FB 在 simhei 缺字形渲染成方块 → 改 U+00B7 中点；字号超画面宽 42% 自动收窄；字后加半透明底板。新增 --no-corner（人物占右上时用）。
- build_article_html.js：章节标题固定为「【书名-第N章】章节标题」。新增 --book（缺省取目录名去「公众号-」前缀）；章节标题取根目录「NN 标题.txt」去编号；修两个 bug——① 章节 txt 实际在发布目录根下，原来只在章节目录找，导致正文为空；② agnes 的 .url.txt 旁注被当成正文读入，导致段落只切出 1 段；③ 正文首行「书名｜章节标题」头会自动剥掉。
- agnes_fetch.py：取图后写同名 .url.txt 旁注公网直链。
- 新增 collect_urls.py：零令牌通道，汇总旁注直链写 image-urls.json。
- 免令牌图床实测全灭（imgurl 需 uid+token、imgloc 405、beeimg 无接口、catbox 断连、0x0.st 停上传、tmpfiles/uguu 被墙）。唯一零令牌通道为 agnes 原生直链，实测 40 分钟仍 200。
- directory-layout.md 增三通道对照表；SKILL Step 5/6/7 与脚本清单同步。

## 2026-12-13 22:52 角标字号下调、上传认证口径修正
- cover_overlay.py：CORNER_RATIO 0.032→0.022（900 宽下约 20px），超宽收窄上限 42%→38%，角标清晰可读且不压人。第 1 章封面已重出验证。
- upload_images.js：s.ee 官方文档要求 Authorization: Bearer <token>，sm.ms v2 用裸令牌。原实现统一去 Bearer 会导致 s.ee 401，改为按端点自动区分。
- directory-layout.md：注册步骤补「官方定价页自 2026 年起只列付费档（Lite $5.99/月起），老 SM.MS 免费账户迁移后仍可免费上传，新注册是否免费以注册页为准」。
- 正文尺寸核对：微信正文显示宽约 677px，通行做法上传 1080 宽。实测本书全部 1080×1440 / 231-260KB，封面类 900×383 / 57-63KB，全部合规。

## 2026-12-13 23:00 新增通道 W：本地图直传公众号图床
- 新增 scripts/upload_to_wechat.py：调 /cgi-bin/media/uploadimg 把 NN/ 图直传公众号自家图床，返回 mmbiz.qpic.cn 直链，写 _uploads.jsonl 供 image_urls.js 合并。带 access_token 缓存、1MB 前置校验、40164/48001 等错误中文提示、--check 只验凭证与白名单。
- SKILL Step 6 补原理段：剪贴板只带 URL 不带文件字节，手动插图本质也是上传，可选的只是上传目标。三通道排序 W > A > B。
- directory-layout.md 通道表加 W 行。

## 2026-12-13 23:30 章节封面改模型直出带字（取消本地叠字为默认）
- 实测 agnes 中文渲染稳定：两版 21:9 均一次成字，「夫君等我咽气」六字无误，右上「亡妻她不肯按剧本死·第1章」连中点都准确，无多余文字。
- 新默认：模型直出带字封面 → 落盘即最终稿 → .url.txt 旁注直链 → 零图床。硬约束：出图后不得裁切/缩放/转码，否则字节变、直链对不上。
- 正文配图同步改为不重采样：agnes 原生 864×1152（3:4），直链与文件一致；走图床时才放大到 1080×1440。
- build_article_html.js 封面校验放宽：精确 900×383 或「宽 ≥900 且比例 2.25-2.45」均放行，日志标注「比例合规 1568x672」。
- cover_overlay.py 降为兜底（模型出字失败时用）。
- 第 1 章实战：封面 1568×672 + 4 张配图 864×1152，5 条直链全部 200 image/png，重建 HTML 缺外链 0、封面「有(已配外链) 比例合规」。

## 2026-12-14 08:30 全书 16 章批量出图完成（全书同源 agnes，零图床）
- 章节封面定版：模型直出带字，21:9 / 1568×672，标题在下部衣摆、右上角「书名·第N章」。用户确认此版式后批量套用。
- 批量结果：02-16 共 15 章 × 5 张 = 75 张，单张约 9 秒，总耗时 10 分 6 秒，失败 0，重试 0。
- 全书 80 条直链（含 01 章 5 张）逐条校验 200 image/png，失败 0。
- 16 章 HTML 全部拼装：缺外链 0，章节封面均「有(已配外链) 比例合规 1568x672」，每章 <img> 5 张，段落 10-14 段。
- 抽查 09/12/16 三张封面，标题与章节号均无错字。
- 批量流程：_batch_manifest.json（每章 4 场景 + 封面钩子标题）+ _batch_gen.py（断点续跑，已存在 .url.txt 即跳过）。

## 2026-12-14 10:45 修图片不显示与配图雷同
- 显示 bug：HTML 保存在 NN/ 内，但 img src 写成「NN/文件名」，浏览器解析成 NN/NN/文件名，全部裂图。改为 src 只写文件名，copySrc 仍用地址表键，重建后 80 个本地 src 全部可解析。
- 雷同根因两条：① 场景描述只换动作，景别机位全同；② 图生图带主书封参考时，模型强制保留双人构图，道具特写与单人镜头都被拉回双人对坐。
- 修法：场景卡改为「景别 + 机位 + 主体 + 道具」四要素，同章四张分别用中景/过肩近景/道具特写/单人仰拍；无脸镜头（只拍道具、只拍手、环境为主、背影、单人全景）不传参考图，改纯文生图。
- 重出：60 张带机位描述，19 张无参考图重出，1 张游街修正年龄与招牌文字。全部 0 失败。
- 校验：80 条直链 200，80 个本地 src 全部存在，16 章缺外链 0、封面异常 0。

## 2026-12-14 12:05 配图与上下文贴合度审核（第一批）
- 核对方法：逐张比对场景卡与正文情节，重点查道具是否出现、景别是否执行、场景内外是否正确。
- 确认不符并重出 6 张：01-拒药（表情带笑，应为绝望）、02-求签（无签文，只有药碗）、02-吼他（双人非单人背影）、04-揉腹（露腹过多，改隔衣）、14-血帕（双人非道具特写，且发现者错位）、16-上京与16-牡丹（室内非室外长街/官衙）。
- 有效手法：prompt 里显式否定参考图元素（没有药碗、没有第二个人、不在室内、没有被褥），比正面描述更能纠偏；无脸镜头一律不传参考图。
- 环境图仍需写「幌子招牌字迹模糊不可辨」，否则生成可读汉字。

## 2026-12-14 12:22 修药碗特写诡异构图
- 问题：02/03-药碗 出成碗悬在衣袍正上方，视觉上像「碗当脑袋」，恐怖且不符正文。
- 根因：道具特写只写「碗倾倒、药汁泼在衣袍上」，未约束碗的空间位置，模型把碗浮在躯干上方。
- 修法：改为「碗侧倒在青砖地面上、碗口朝外、药汁淌地、旁边垂着被洇湿的衣摆」，并加「碗稳稳躺在地上，绝不悬空」「画面里没有躯干、没有悬空物体」。
- 经验：无脸特写必须交代物体与支撑面的接触关系，否则容易出悬浮或拟人化的诡异画面。

## 2026-12-14 12:35 出图门禁八条写入技能
- 依据全书 80 张实测失败归纳，新增「出图门禁」章节，八条硬判：G1 道具在场、G2 景别不雷同、G3 无脸镜头不用参考图、G4 物体有支撑面、G5 室内外正确、G6 画面零文字、G7 年龄身份、G8 红线与观感。
- 新增「纠偏写法」三段式：正面写动作与道具成为主体 + 显式否定参考图元素 + 写光线时间。实测正面描述拉不回构图，必须同时否定。
- 新增「交付前动作」：逐章打开 4 张对照场景卡与正文，记录 PASS/FAIL，FAIL 先重出再进下一章，禁止凭 prompt 判断。
- 本轮审核修正：03-01 守炉（室内站立改室外蹲守）、03-04 同榻（白天坐姿改深夜并卧）、04-01 床角（双人改单人夜戏）。

## 2026-12-14 12:50 审核第二批（03-06 章）
- 03 章：守炉室内站立改室外蹲守；同榻白天坐姿改深夜并卧。
- 04 章：床角双人改单人夜戏（加「只有她一个人，他不在画面里」）；揉腹露腹改隔衣。
- 05 章：力竭与软枕都退回喂药构图，加「没有药碗、没有递药动作」并明确姿态后修正。
- 06 章：推拒改单人；医馆与落泪的配角苏晚从未出现，改纯文生图并单独写苏晚形象；医馆药柜标签出可读汉字，补「签纸空白或模糊墨迹」重出。
- 新发现：配角场景（苏晚、温霜、戚婶、陆川）不能靠主书封参考图，必须无参考图并单独写配角形象，否则模型只画男女主。

## 2026-12-14 14:10 配图审核第三批与门禁扩至十二条
- 07-15 章逐张核对，按 G1-G8 判定，新增重出 13 张：07-旧事/起身、08-坦白/抱起/抵门、09-赌气、10-痛哭、11-相见/拭泪、12-戚婶、13-起誓/服药、15-转圈/讲述/跪地、16-抹灰/上京。
- 门禁新增四条：G9 配角镜头不用参考图且单独写配角形象、G10 不得出现多余人物、G11 人物身份不得张冠李戴、G12 牌匾药柜标签必须无字。
- 全书 16 章配图审核完成，累计重出 31 张。

## 2026-12-14 15:15 前置门禁方案定案（解决大差不差）
- 新增 _scenes_v3.py 结构化场景库、gate_v3.py 前置门禁、gen_v3.py 门禁驱动出图（在工作区 D:/DateStorage/技能安装）。
- 核心：地点/光线/情绪/景别四维度显式化，同章互不相同，出图前校验，不过拒绝出图。光线与情绪映射成具体画面句写进prompt。
- SKILL.md 出图门禁章节新增"前置门禁优先"段，G-A到G-F六条前置规则，与事后G1-G12并存。
- 全书64张重出0失败，80直链全200。

## 2026-12-14 17:12 内置模型验证尝试作废，锁定 agnes 单路

- 用户 16:28 要求在生图环节增设备选路线，一条走 WorkBuddy 内置 ImageGen，一条走写死的 agnes，并先验证内置路线。
- 实际只做工具探查与一次内置模型测试图生成，随后用户否决该图效果，16:44 与 16:57 两次明确回退，只保留写死 agnes 由后台直接出图。
- 核查结论：两条路改动从未落盘。SKILL.md 最后写入 15:15:52，CHANGELOG 15:16:57，均早于 16:28 请求，此后零次文件写入。
- 当前状态维持 agnes 单路。SKILL.md 第 77、93、117、119、322、333、339 行与 cover-and-image-spec.md 第 14 行均限定 agnes_fetch.py 调 agnes-image-2.5-flash，禁止改用内置 ImageGen 或其他源。
- 文中「两条路」措辞（SKILL.md 第 47、50、52、209 行）指图片进公众号编辑器的直链与 base64 内联两种带图通道，与生图后端无关，保留。

## 2026-12-14 19:55 修复排版内核 pxpx 样式缺陷
- 缺陷：wx_style.js 的 THEME.paraGap 定义为 '16px'，而 section/title/tip/img 四处样式均以 `${THEME.paraGap}px` 拼接，产出 `16pxpx` 非法值，公众号后台会忽略这些 margin 声明。
- 修复：paraGap 改为纯数字 '16'，四处拼接保持不变。selfcheck.js 18 项全过，全书 12 章 HTML 重拼后 pxpx 归零。
- 影响：仅修复样式合法性，不改颜色主题与布局结构。

## 2026-12-15 agnes 中国站多 key 轮换

- 用户新增两个 agnes 国内 key，加上原有 key 共三个，任一不可用自动换下一个。
- agnes_fetch.py 改造：新增 AGNES_AI_CN_KEYS 多 key 池变量（逗号分隔），pick_key 改 pick_keys 按 AGNES_AI_CN_KEY、AGNES_AI_CN_KEYS、AGNES_API_KEY 顺序收集去重保序；fetch 遇 401/403/429 自动换下一个 key 重试，全部耗尽才报错。
- 三个 key 写入 Windows 用户级注册表 AGNES_AI_CN_KEYS（原有 key 在前，两个新 key 在后），环境变量与注册表双通道读取。
- 验证：selftest 新增多 key 拆分与顺序断言全过；实测坏 key 打头自动轮换到好 key 取图成功（1295KB 落盘），临时文件已清理。

## 2026-12-15 排版内核升级：主题角色化 + 小说组件 + 平台合规校验

- 用户审核通过五阶段方案（依据 gzh-design-skill / wechat-article-skills / doocs/md / md2wechat-skill 调研），一次性落地。
- 阶段一：新增 scripts/validate_novel_html.js 产物关校验（禁用标签/属性/CSS 写法 ERROR 阻断、span leaf 覆盖、半角标点 WARN），build_article_html.js 每章生成后自动接入，ERROR 退出码 1；CLI 自动提取 __article__ 正文区校验，预览脚手架不误报。
- 阶段二：wx_style.js THEME 扩为六角色色板（primary/primaryLight/border/highlight/underline/text），新增 THEMES 注册表与 setTheme（原地更新保导出引用），内置 mohei 墨黑刊读（默认）/nuanhui 暖灰文青两套主题，build 脚本 --theme 参数；主题索引 references/novel-themes.md。
- 阶段三：小说组件。章节标题主色左竖条（格式不变）、金句卡（--quotes 传入，每章 ≤2，命中才渲染）、对话样式（--dialog-style）、场景分隔（正文独占行「· · ·」）；组件判据表落 references/wx-style-spec.md 第十一节。
- 阶段四：封面安全区，封面日志附标题避让上下 15% 裁切带提示。
- 阶段五：selfcheck.js 扩至 35 项全过；全角标点规范化 normalizePunct（紧邻中文才转，保护数字小数）；SKILL.md Step 7/Step 8/技术栈/脚本清单/钩子同步。
- 验证：端到端样张实测，合规 ERROR 0、金句卡 2、对话样式与分隔落位正常，测试夹具已清理。

## 2026-12-15 修复【弹幕】断段 + 弹幕段专属样式

- 问题：切句归段按句号断句，【弹幕】块在】前无标点时，】被甩成独立段，【与】割裂；截图反馈排版层级仍偏素。
- 修复：wx_style.js 新增 extractUnits，【…】块整体原子保留成段（danmu 标记），绝不在【】中间切断；新增 renderDanmu 弹幕段样式（14px 浅灰底 primaryLight + underline 细左边框，与叙述区分）；build_article_html.js 弹幕段独立渲染，日志加弹幕段计数。
- 文档：references/wx-style-spec.md 切句规则与组件判据补弹幕段条目；SKILL.md Step 7 与脚本清单同步。
- 验证：selfcheck 37 项全过（新增弹幕原子保留与渲染 2 项）；全书 16 章重拼，合规 ERROR 0，每章弹幕段完整原子渲染（抽查第 1 章 14 处弹幕全部【】闭合同段）。

## 2026-12-15 删除提示文字 + 修复图片穿插逻辑

- 问题一：页面顶部提示文字「封面已在正文开头，后台封面槽位另需上传本图。」与小说内容无关，用户要求删除。
- 问题二：图片落位按全段落索引取模，弹幕/分隔/对话段 return 跳过后图片落位错位扎堆，图片与正文未穿插。
- 修复：删除 renderTip 调用；图片落位改为只统计内容段（叙述/金句），弹幕/分隔/对话不算入 slot 计算，图片随内容段均匀穿插。
- 文档：SKILL.md 与 references/wx-style-spec.md 去掉提示文字描述。
- 验证：selfcheck 37 项全过；全书 16 章重拼，合规 ERROR 0，提示文字 0 残留，图片分散在正文段间。

## 2026-12-15 修复半括号 + 图片上下文贴合落位

- 问题一：【弹幕】块在】前无标点时，】被甩成独立段；原文截断导致未闭合【；弹幕块间叙述文本含多余】未清除。
- 修复一：extractUnits 正则改为 `【[^】]*】|【[^】]*$` 处理未闭合【；弹幕块间叙述文本与末尾剩余文本均清除多余】；renderDanmu 对未闭合弹幕补】。
- 问题二：图片按固定间隔机械落位，与上下文脱节。
- 修复二：图片落位改为按图片文件名关键词匹配正文段落，命中段落之后插入；未命中按内容段均匀兜底；仍未落位补在末尾。
- 验证：selfcheck 40 项全过；全书 16 章重拼，合规 ERROR 0，第 01/05/10/16 章括号全部配对，图片按上下文关键词落位。

## 2026-12-15 排版审美升级：六套题材主题自动匹配 + 组件重设计

- 用户反馈排版偏素、不符合图文风格、未体现单本小说独立风格。
- 主题：新增六套题材主题（mohei 墨黑刊读 / xuanzhi 宣纸古言 / tianmi 甜宠糖心 / xuanyi 悬疑暗涌 / qingchun 校园清浅 / nuanhui 暖灰文青），build 脚本不传 --theme 时按书名/章节标题/发布信息关键词自动匹配；新增发布目录 主题.json 自定义色板（setCustomTheme），优先级 --theme > 主题.json > 自动匹配。
- 排版参数：正文 16px / 行距 1.85 / 字距 0.5px / 段距 18px / 两端对齐；标题 21px。
- 组件重设计：章节标题居中装饰（❖ 顶饰 + 主色下划短线）；弹幕圆角气泡；金句卡圆角浅底大引号；对话圆角气泡；场景分隔居中装饰「· ❖ ·」；图片圆角 8px。
- 验证：selfcheck 42 项全过；全书 16 章重拼自动匹配 mohei，合规 ERROR 0。

## 2026-12-15 修复引号内标点拆句导致的半括号断段

- 问题：切句按句号问号断句，把「…？」引号内的问号当句末，」被甩到下一段，出现半括号跨段。
- 修复：wx_style.js 新增 splitSentences 引号感知断句，跟踪「」『』“”（）引号层级，引号内标点不断句，闭合引号且引号内以句末标点结尾时在闭合引号后断句；pushSentences 改用 splitSentences 并按句首引号标记 dialog；移除按行判对话的旧分支。
- 验证：selfcheck 44 项全过（新增引号内问号不拆段、直角引号整句保留 2 项）；全书 16 章重拼，逐段扫描「」『』【】全部配对、无边界异常段。

## 2026-12-15 每本小说独立主题排版：八套版式档案 + 18本全量重拼

- 用户反馈排版无特色、不符合每篇小说主题，需按主题配置不同排版。
- 主题扩展为八套，每套带独立版式风格字段（titleStyle 标题版式、sepMarker 分隔符、radius 圆角、fontFamily 字体、textIndent 首行缩进）：新增 xianxia 青岚仙侠、xihuan 星夜西幻；八种标题版式 ornament/classic/heart/sharp/fresh/minimal/cloud/star；组件圆角、分隔符、字体随主题变化。
- 18 本小说发布目录各写入 主题.json 绑定题材主题（mohei 5本、nuanhui 3本、xuanzhi 4本、xianxia 2本、xuanyi 1本、tianmi 1本、qingchun 2本、xihuan 1本），全书按主题渲染不同排版。
- 新增 fixQuotes 引号失衡自动修复（连续两个「补」、孤立」丢弃），切句引号容错改为单层深度。
- 验证：selfcheck 47 项全过；18 本 288 章全部重拼通过，合规 ERROR 0、缺外链 0；逐段扫描括号配对异常 0；八种版式全部落地。

## 2026-12-15 新书自动落 主题.json 留档

- build_article_html.js 新增 archiveTheme：首次解析出主题（自动匹配或 --theme 显式指定）后，自动在发布目录写入 主题.json（{"base": "主题id"}），已有 主题.json/novel-theme.json 不覆盖。
- setCustomTheme 名称优化：主题.json 仅含 base 时沿用原主题名，不追加「·定制」；resolveTheme 来源日志区分「主题.json 留档」与「主题.json 自定义」。
- 验证：临时样张实测自动命中 xianxia 并写入 主题.json，二次运行读留档；selfcheck 47 项全过；测试夹具已清理。

## 2026-12-15 主书封升级为 3:4 带标题封面（读发布信息.md）

- 用户指令：每本小说目录的 发布信息.md 要驱动生成一张 3:4 微信公众号封面，封面带标题且吸引读者。
- 新增 scripts/main_cover.py：解析 发布信息.md（标签、标题、主角名称、主角人设、一句话金句、作品简介），缺标题或缺金句与简介即报错停下；build_prompt 由标签、人设、简介与题材词表拼无字底图 prompt，要求画面下方三分之一留干净暗部供叠字；agnes 3:4 出无字底图存 主书封_base.jpg；本机字体确定性叠字输出 1080×1440 严格 3:4 主书封.jpg，含底部渐变压暗、题材标签胶囊、粗体白字黑描边主标题（字号自适应、标点优先断行、断行禁则加词保护）、主色短横与金句副标题，旁注 主书封.overlay.json；支持 --reuse-base 本地补标题、--scan 批量扫描、--force 重做、--selftest 离线自检。
- 参考图口径调整：后续图生图一律用无字底图 主书封_base.jpg，带标题成品 主书封.jpg 只作交付，避免标题被复刻进正文配图；SKILL.md、references/cover-and-image-spec.md、references/directory-layout.md 同步。
- 验证：main_cover.py --selftest 通过；对 D:/DateStorage/小说仿写/抓取 下 16 本小说 --scan --reuse-base 全部成功，成品均 1080×1440、3:4、带标题与金句，断行逐本目视核对无词内断字。

## 2026-12-15 《谢七娘把表兄告了》52张正文配图全部按剧情重出

- 问题：13章配图文件名固定为 01-处境/02-对峙/03-反转/04-收尾，图片均为同一女子站桩肖像，篇内篇间高度雷同，与上下文脱节。
- 修复：按13章真实剧情重写52个场景 prompt（地点/人物/动作/景别/光线/情绪各异），云娘出场场景以主书封作参考图保人物一致；文件名改为场景关键词（如 01-律条震厅、04-袖箭钉窗）；每章写 配图锚点.json 记录图片与情节段落锚点。
- 内核：build_article_html.js 支持 配图锚点.json 精确落位（锚点跨段回退前8字前缀），直链缺失回退同目录 .url.txt；image-urls.json 重建65条直链。
- 验证：52张图唯一哈希52个无重复，13章重拼合规 ERROR 0、缺外链 0；抽查第1/3/9章图片内容与锚点段落吻合，图片顺序与剧情时间线一致。

## 2026-12-15 主书封落位调整：小说根目录 封面图.jpg

- 用户指令：封面统一放每本小说根目录并命名 封面图。main_cover.py --scan 成品路径改为 `<小说目录>/封面图.jpg`，旁注 `封面图.overlay.json`，无字底图仍留 `发布分篇/公众号-*/主页/主书封_base.jpg`。
- 存量处理：D:/DateStorage/小说仿写/抓取 下 16 本已生成的主书封由 主页/主书封.jpg 移动到各自根目录 封面图.jpg（叠字记录同步改名为 封面图.overlay.json），16/16 校验 1080×1440。
- 同步 SKILL.md Step 2/Step 8/脚本清单、references/cover-and-image-spec.md、references/directory-layout.md。

## 2026-12-15 配图相似度门禁上线 + 工作区18本全量修复

- 新增 scripts/gate_image_similarity.py：64位dHash感知哈希，汉明距离≤6判相似；同章内任意两张正文配图不得相似、同一小说不同章节正文配图不得相似；违规退出码1阻断交付。
- build_article_html.js 构建后自动调用门禁，未通过阻断；SKILL.md 步骤7与验收清单、references/image-similarity-gate.md 同步。
- 全量扫描18本1206张正文配图：15本共141张违规（同场景同姿势跨章复用），按章节文本+锚点重写prompt重出（构图/光线轮换，禁止站桩肖像），自动复检至0违规。
- 修复后18本重拼：合规ERROR 0、缺外链 0、门禁章内相似对 0、跨章相似对 0；selfcheck 47项全过。

## 2026-12-15 配图相似度门禁改为前置阻断

- build_article_html.js：门禁从构建后移到拼装前，在解析主题与写 主题.json 之前执行；未通过即 exit 1 退出，不写入任何 HTML 与 主题.json。
- 实测：违规样张 3 张同图 exit 1，目录内无 HTML、无 主题.json；合规小说《谢七娘》重建 exit 0，52 张图章内/跨章相似对均为 0。
- SKILL.md 步骤 7 与 references/image-similarity-gate.md 同步改为前置阻断口径。

## 2026-12-16 章节封面提示词升级：精彩+按本章内容+带标题+吸引点击

- 用户指令：章节封面必须非常精彩、必须根据本章节小说内容生成、必须带章节标题、必须让读者看到就想点进去。
- 提示词四硬要求写进 SKILL.md Step 5 与 references/cover-and-image-spec.md 第五节：电影海报级视觉大片（戏剧光影/构图/眼神有戏/冲击力/引点击）、出图前通读该章 txt 提取真实冲突场景（禁套话）、下部 6-10 字钩子大标题加右上角书名·第N章且距底边留约 15% 安全空白防裁切、全图不超三色。
- 修复旧口径缺陷：旧 prompt 只把章节标题塞进「高潮定格瞬间」且写「压在衣摆上方」致模型把字贴底边、末字被切半；规格文档曾写「统一走本地叠字」与 SKILL.md 模型直出带字冲突，本次统一为模型直出带字为正、本地叠字仅在出字失败时兜底。
- 出图方式不变，仍走 agnes 原生直链，不动其他图片与正文，保证 HTML 复制按钮直链与文件字节一致。
- 2026-12-16 补：标题钩子由 6-10 字压到 5-8 字，10 字在 21:9 下部会被裁末字；正文纯心理/对白导致场景无肢体动作时，用章节标题构造通用冲突动作链兜底防站桩。本机无 OCR 与视觉模型，程序无法自动判「精彩/站桩/标题裁字」，达标靠出图后按弱动作清单人工抽查 + 定向重出，不宣称脚本自动达标。

## 2026-12-16 主书封题材词净化：规避 agnes 内容审核误拦

- 问题：为《赵屹惦记上了室友那位》生成主书封时，build_prompt 把发布信息标签前四项拼进 prompt，其中「耽美/绿茶攻/温柔受/撬墙角」与人物段「冷淡心机学霸VS温柔体弱美人」组合后稳定触发 agnes content_policy_violation（单词单独可用，组合必拦）。
- 修复：main_cover.py 的 build_prompt 加 FILTER_TAGS 集合，生成前剔除关系向标签与敏感词，仅用于 prompt，不改发布信息原文与交付封面文字。
- 验证：两本主书封均一次成功生成 1080×1440 3:4，标题零错字。

## 2026-12-16 人物颜值与身材锚点上线（分现代/古代）

- 用户指令：男主帅到掉渣，女主现代低胸装前凸后翘、古代丰满，封面与正文人物统一，不越公众号删文线。
- 人物形象卡六项改七项，新增「颜值与身材锚点」，分现代/古代两套：男主「剑眉星目下颌线利落帅到夺目」，现代加「线条结实肩宽腰窄」；女主「鹅蛋脸明艳曲线饱满」，现代加「低胸装领口压胸口胸前饱满轮廓清晰前凸后翘」，古代加「身段丰满衣料贴合显身段」。
- 封面与正文配图 prompt 模板均插入 `<颜值与身材锚点句>` 占位符，按题材填入现代或古代句，封面与正文同源同句保证人物统一。
- 克制红线加两条：绝不露点/透点/深乳沟/露沟，露的是曲线轮廓皮肤控制在一臂内；女主可穿低胸装吊带抹胸领口压到胸口，轮廓曲线清晰可见是合规激进上限。
- 落地：SKILL.md Step 1/4/5、cover-and-image-spec.md 第一/四/五/六节、现有 21 份人物卡女主段与男主段。

## 2026-12-17 服装贴身化 + 构图句 + 现代领口收扣

- 用户指令：现代女主图收一颗扣降删图风险；古代服装改露肩露背贴身襦裙；古今女主都要更丰满。
- 根因判定：身材不丰满的根因在服装字段（宽袍/T恤/背带裙掩盖曲线）与构图（正面平视无曲线视角），仅加「丰满」形容词无效。三处同改。
- 标志服装字段：现代女主改紧身针织或紧身吊带（领口收在胸口上方，衣料贴身勾勒胸腰臀），古代女主改露肩露背贴身襦裙（束腰、撑起衣襟、勾勒臀腿）。禁用宽袍/T恤/背带裙。
- 锚点措辞：现代女主领口从「压到胸口」收为「收在胸口上方」，乳沟微现不变；古代女主加「露肩露背贴身襦裙」。
- 构图句插入封面与正文配图 prompt 模板：「构图为微侧身中近景，人物身体正面朝向镜头略侧转，突出胸腰臀曲线与长腿，衣料紧贴身体显丰腴体态」。
- 克制红线加「古代女主可穿露肩露背贴身襦裙，露肩露背属安全档，不得露点透点」。
- 落地：SKILL.md Step 1/4/5、cover-and-image-spec.md 第一/四/五/六节、22 份人物卡、regen_cover_prompts.py 构图句。
- 删图风险判定（现代重生女主图）：白衬衫领口敞到胸口上沿、乳沟上半可见、无点无乳晕无透视，属擦边上沿低到中风险，大概率不删；收一颗扣后更安全。公众号阈值未公开，属判断非保证。

## 2026-12-17 服装按人物身份定制，否决一刀切紧身吊带

- 用户实测反馈：第三轮把现代女主全改成紧身吊带后，吻颜（摆摊女孩）与商店火字（重生学生）两本封面不如原图。摆摊女孩要原清爽装扮加丰满，重生学生 OL 装比吊带更有吸引力。
- 根因：把服装写成全题材统一规则，忽略人物身份。丰满度与服装身份感是两个变量，前者靠身材锚点词，后者靠身份化服装，一刀切吊带牺牲了后者。
- 定案：标志服装按人物身份定制，摆摊女孩用清爽工装/吊带裙外搭开衫，重生学生用 OL 通勤装，都市白领职业套装，古装用露肩露背贴身襦裙。禁止全题材一律紧身吊带。
- 落地：SKILL.md Step 1、cover-and-image-spec.md 第一节、吻颜与商店火字两份人物卡。

## 2026-12-17 技能一致性修复 + 正文配图 4 改 3

- 一致性修复：文档标题字数「五到八字」与脚本 10 字上限冲突，统一为 10 字以内；11 份人物卡残留一刀切紧身吊带，按各自身份改写（校园校服/都市OL/仙侠弟子服/西幻公主裙/复仇嫁衣等），残留清零。
- 正文配图每章 4 张改 3 张：3 节点为开场憋屈处境、冲突对峙、反转亮底牌；收尾钩子由章节封面承担，不再单独出图。
- 落地：SKILL.md 全文、cover-and-image-spec.md、directory-layout.md、wx-style-spec.md、抓取/_batch_pipeline.py（range(4)→range(3)、场景数组去收尾）。
- build_article_html.js 动态扫描图片目录、无硬编码 4 张限制，改 3 张不破坏排版与校验。
- 兼容说明：已产出的章节仍有 4 张正文配图，脚本按实际扫描落位，不受影响；新出图按 3 张。

## 2026-12-18 正文三图确定性差异化 + 全链路统一硬规则

- 用户指令：封面图、章节封面、正文插图风格与人物统一；正文 3 张插图必须贴合上下文且互不相同；规则写入技能并适配任何大模型、结果一致。
- 根因（实测）：其一，所有 主书封_base 停留在 12-13 至 12-16 旧版，晚于 12-17 人物卡改版，旧底图压过新颜值锚点；其二，hero_brief 的 drop 词表含「挺拔」，误删整条颜值与身材锚点行；其三，body_prompt 三节点共用同一 extract_scene 全章 top2，三张图场景句完全相同；其四，正文配图误用封面构图句「微侧身中近景、正面朝向镜头」，把每张锁成正面摆拍，dHash 距离 0 到 3，被门禁拦。
- 定案（纯确定性规则，任何大模型执行结果一致）：
  1. 段落绑定：正文按句序切前中后三段，01-处境取前段、02-对峙取中段、03-反转取后段，各段固定词表打分取最高分句作场景句，三节点必然不同且对应各自段落。
  2. 景别互斥：同章三张景别强制不同，按 (章号 + 节点号) 从六种景别池轮换。
  3. 光线与地点按 (章号乘系数 + 节点号) 轮换，系数与池长互质。
  4. dHash 门禁（同章任意两张、同书跨章任意两张汉明距离 ≤6 判相似），违规即换该段第二候选句加下一景别重出，循环到违规对数归零，门禁不归零不交付。
  5. 正文配图首句改反锚定句，去掉封面构图句，场景前置；实测同书跨章 dHash 距离从 0 到 3 升到 26。
- 全链路统一硬规则：主书封无字底图为全链唯一人物与画风基准，封面图、后台头图、章节封面、正文配图全部以它作参考图；人物卡或锚点变更后必须按「重出主书封_base → 重出封面图与后台头图 → 重出章节封面 → 重出正文配图」顺序整链重出，顺序不可逆，禁止只改 prompt 不换底图。
- 落地：SKILL.md Step 4、references/cover-and-image-spec.md 第四节、tools/regen_cover_prompts.py（hero_brief 白名单保留锚点行）、tools/regen_all_images.py（body_prompt 段落绑定与轮换）、tools/fix_similarity.py（按节点段落取候选句）。
- 执行：重出 23 本主书封_base 与封面图，再重出 386 张章节封面与 1158 张正文配图，逐本门禁修复后重拼 HTML。

## 2026-12-18 同章门禁阈值升 12 + 姿态动作互斥

- 背景：抽检发现部分章节三张正文图 dHash 过 6 但姿态雷同（均站姿，仅背景与景别不同），属大差不差边缘。
- 改法一：gate_image_similarity.py 同章阈值由 6 升到 12（新增 --within-threshold，默认 12），跨章维持 6，输出增加 within_threshold 字段。
- 改法二：body_prompt 与 fix_similarity 增加 POSE_POOL 姿态动作池，同章三张按节点固定类别（处境低姿态、对峙对抗姿态、反转占上风姿态），按章号轮换具体动作，prompt 增「人物姿态动作：<pose>」句。
- 落地：SKILL.md Step 4 规则 4 与 5、cover-and-image-spec.md 第四节、gate_image_similarity.py、tools/regen_all_images.py、tools/fix_similarity.py。
- 执行：按新阈值全量门禁，对违规分篇用 fix_similarity 定向重出违规图，重拼 HTML。

## 2026-12-18 正文配图改纯文生图 + 场景前置

- 实测：正文配图带主书封参考图时，模型复刻封面的单人写真摆拍构图，prompt 里的正文情节被压过，画面与上下文不符。多级提示词调整无效。
- 定案：正文配图改纯文生图，不传 --ref-image；人物风格由人物卡的发型、脸型、标志服装与画风句逐字锁定；画面内容由本章该段落提取的视觉动作句决定，场景前置并写明必须画出动作、道具与在场人物；禁用摆拍肖像与看镜头。
- 人物一致性口径由逐张同脸改为人物风格一致，封面类仍带主书封参考图。
- 落地：SKILL.md Step 4 与全链统一段、cover-and-image-spec.md 第四节、tools/regen_all_images.py（body_prompt v5、场景抽取、hero_core 精简）。
- 执行样本：谢七娘 09 至 13 章 15 张正文图重出，门禁章内 0 跨章 0，HTML 重拼，缺外链 0。

## 2026-12-18 正文配图 v10：纯文生图保留身材锚点 + 场景前置

- 用户反馈两轮：带参考图时场景弱全是人像摆拍；去掉参考图后人物身材与封面偏差大。
- 三组对照验证：v9 带参考图加场景远景仍被参考图构图锁成站桩；v7 纯文生图去身材锚点场景尚可但身材偏瘦；v10 纯文生图保留身材锚点并场景前置，池子浮尸、室内对峙、夜间押人入柴房都画出，身材维持露肩露背丰满曲线。
- 定案：正文配图纯文生图，不传参考图；人物卡的颜值与身材锚点必须逐字复述；场景句前置写成画面主体，人物全身入画，禁止摆拍；画风句用真人实拍质感。
- 落地：tools/regen_all_images.py（body_prompt v10、hero_core 含身材锚点）、tools/fix_similarity.py、SKILL.md、cover-and-image-spec.md。
- 执行：谢七娘 09 至 13 章 15 张重出，门禁 0 违规，HTML 重拼完成。

## 2026-12-18 v11：身材强化句 + 场景细节与道具充实

- 用户口径：脸色与服装颜色漂移可接受，重点是女主胸与腿长不能漂移，画面要有更多上下文场景。
- 加 FEMALE_BODY / MALE_BODY 身材强化句，纯文生图逐字追加。
- 加 ENV_ANCIENT / ENV_MODERN 环境池与 PLACE_ANCIENT 古代地点池，按章号轮换；extract_props 从该段提取道具词（茶盏、柴房、门、院等）写入场景细节；要求环境占画面一半以上。
- 落地：tools/regen_all_images.py、tools/fix_similarity.py、SKILL.md、cover-and-image-spec.md。
- 执行：谢七娘 09 至 13 章 15 张重出，门禁 0 违规，HTML 重拼。

## 2026-12-18 v12：取消全身入画强制，景别按情节需要

- 用户口径：不需要每张人物全身入画，只要符合上下文的场景即可。
- 改法：景别句由「大全景或中远景，人物全身入画，环境占画面一半以上」改为「景别按情节需要选择，全景中景近景皆可，人物不必全身入画，以交代场景、道具与事件为主」。
- 落地：tools/regen_all_images.py、tools/fix_similarity.py、SKILL.md、cover-and-image-spec.md。
- 执行：谢七娘 09 至 13 章 15 张重出，门禁 0 违规，HTML 重拼。

## 2026-12-18 技能定稿：正文配图确定性流水线（适配任何大模型）

- 新增 references/visual-scene-lexicon.md，集中十节词表与轮换公式（视觉动词、道具、抽象词、景别、光线、地点、环境、姿态、身材句、性别题材判定、段落算法）。
- 新增 scripts/body_prompt_builder.py，纯标准库确定性构建正文配图 prompt，任何模型可直接调用，与词表文件同源。
- 重写 SKILL.md Step 4 为 4.1 到 4.5 五节：出图模式硬规则、八步确定性流水线、逐字模板、禁止项、收尾。
- 重写 cover-and-image-spec.md 第四节，清除旧口径残留（参考图反锚定句、全身入画、环境占一半、场景关键词命名）。
- 修正场景句残留引号问题（去掉「」后清洗残留字符）。
- 下一步：按此口径逐本重出其余 26 本正文配图（422 章 1266 张）。

## 2026-12-18 定稿：中国人面孔硬约束 + 章节封面场景强化 + 颜值合规锚点

- 用户指令：所有图片只允许中国人面孔；章节封面充分体现本章内容；男人尽可能帅气，女人尽可能美丽诱人且不违规；技能适配任何大模型。
- 人种硬句逐字写入四类 prompt 首段（主书封、后台头图、章节封面、正文配图）：「画面中所有人均为中国人面孔，东亚黄种人特征，黑发黑眼，五官柔和立体，绝对禁止欧美白人面孔、黑人面孔、混血面孔、日韩偶像脸。」。- 主书封底图若非中国面孔，必须先重出底图再重出全本，因图生图会复刻参考图五官。
- 章节封面改 extract_visual_scene 场景前置，写明本章核心事件与地点、在场人物、关键道具，删除摆拍构图句。
- 颜值合规锚点：男主帅气，女主美丽诱人，低胸或贴身衣料显曲线与长腿，露曲线露轮廓，绝不露点露沟底。
- 落地：main_cover.py、regen_cover_prompts.py、regen_all_images.py、body_prompt_builder.py、SKILL.md、cover-and-image-spec.md、visual-scene-lexicon.md。
- 执行：先抽检主书封底图面孔，非中国面孔重出底图，再全量重出抓取目录全部封面与正文。

## 2026-12-19 章节封面改纯文生图 + 场景事件前置

- 实测带参考图的章节封面复刻主书封单人站姿，章节场景画不出来；改纯文生图后画面出现完整事件（倒饭进垃圾桶、两人对峙），标题横排底部居中，中国人面孔正常。
- build_prompt 改口径：人种硬句 + 章节核心事件 + 整章视觉动作句（extract_visual_scene）+ 环境道具 + 标题横排底部居中。
- 落地：regen_cover_prompts.py、regen_grab_all.py（封面 refs 传空）、SKILL.md、cover-and-image-spec.md。
- 全量重出抓取目录 23 本 381 章封面与正文配图。

## 2026-12-19 三处身材句统一（封面、章节封面、正文配图）

- 用户指令：正文插图与封面、章节封面一致，特别是女人身材与胸部曲线，适配任何大模型。
- 统一身材句：女主角身材与主书封一致：胸部高耸饱满撑起衣襟，胸部曲线明显，乳沟微现，腰肢纤细盈盈一握，双腿修长笔直，臀腿曲线饱满，前凸后翘，全身比例修长。 / 男主角身材与主书封一致：身形挺拔，肩宽腰窄，双腿修长，线条结实，气场压人。
- 落地：regen_all_images.py、regen_cover_prompts.py（章节封面加 _cover_female 与身材句）、main_cover.py（底图加 _body_line）、body_prompt_builder.py、visual-scene-lexicon.md、SKILL.md、cover-and-image-spec.md。


## 2026-12-19 生图模型可指定 + agnes 三 key 耗尽自动切 sensenova + 双源池化轮换与通知

- 用户指令：生图可指定模型，未指定默认 agnes，指定 sensenova 用 sensenova；agnes 三个 key 一个用完换下一个，三个全用完切 sensenova；sensenova 两个 key 与模型轮流使用；用完或不能使用通知用户；适配任何大模型。
- 新增 scripts/novel_image.py（统一取图入口）：`--provider auto|agnes|sensenova` 与 `--model`（前缀自动归源），默认 agnes-image-2.5-flash；显式 sensenova 只用 sensenova 不回退；agnes 三 key 顺序轮换，401/403/429/额度类报错停用并换下一个，三个全耗尽自动切 sensenova；sensenova 两 key × 模型链组合轮流，游标持久化；停用状态写 ~/.novel_image/state.json（只存 sha1 指纹加末四位，不落明文），每项停用打印 `[通知]`，全耗尽打印汇总通知并退出码 2；`--status` 查池、`--reset-exhausted` 清空停用、`--selftest` 离线自检通过。旁注 `.url.txt` 直链。
- sensenova 实测（本机 2026-12-19）：端点 https://token.sensenova.cn/v1，文生图 /images/generations、图生图 /images/edits；两个 key 均实测出图，response_format=url 返回 https 签名直链（X-Amz-Expires=86400，24 小时过期）；3:4 出 1152×1536 JPEG，21:9 出 1568×672 JPEG；prompt_extend 固定关闭保逐字 prompt；/v1/models 仅 sensenova-u1.6-lite 一个图像模型，探测 u1.6 / u1.6-pro / u1.5 均 404，模型链做成可配置（SENSENOVA_IMAGE_MODELS 或 ~/.sensenova/config.json models），第二个模型名填入即参与轮换。
- 两个 sensenova key 写入用户目录 ~/.sensenova/config.json（api_key 与 api_keys 数组），不写进技能文件。
- 修 agnes_fetch.normalize_ref：参考图 MIME 改按文件头魔数判定，修复 .jpg 实为 PNG 时 sensenova /images/edits 报 data URL media type does not match。
- agnes_fetch.py 命令入口转交 novel_image.py，旧命令兼容；main_cover.py 新增 --provider/--model 并接入 novel_image。
- 文档同步：SKILL.md（compatibility、状态块、流水线总览模型选择表与 key 池规则、Step 2/4/5、Step 8、通道 B、计费口径整节、脚本清单、钩子三条：指定模型、[通知] 转述、退出码 2 阻塞）、cover-and-image-spec.md、directory-layout.md。
- 自检：novel_image --selftest 过（默认 agnes、显式 sensenova 不回退、3 key 顺序耗尽切源、2 key 与模型链轮换、全耗尽抛错、状态无明文），agnes_fetch --selftest 过，main_cover --selftest 过；联网冒烟 agnes 默认、sensenova 文生图 3:4 与图生图 21:9 全部成功，轮换游标按调用推进。

## 2026-12-19 修订：sensenova 锁定 u1.6-lite，双 key 顺序消耗

- 用户确认：sensenova 只用 sensenova-u1.6-lite；两个 key 的额度一个用完使用另一个。
- novel_image.py：去掉 sensenova 模型链、轮换游标与 key 轮流逻辑；锁定模型 sensenova-u1.6-lite，其他 sensenova 模型名直接拒绝，环境变量与配置文件 models 字段不生效；两个 key 顺序消耗，key1 可用就一直用 key1，401/403/429/额度用完才停用并换 key2，两个全耗尽通知并退出码 2。--status 改显示「模型（锁定）」。
- 自检改为覆盖固定模型拒绝非 u1.6-lite、key1 连续成功不换 key、key1 429 后永久切 key2。SKILL.md 与 cover-and-image-spec.md 同步；联网实测连续两次 sensenova 调用均命中同一 key ****kY7k。

## 2026-12-20 v1.1.0：全库审计整改，身材口径统一 + 两道正文门禁 + 分篇引导

- 背景：全库 8 部作品审计，4 部已发布共 87 篇。标题钩子 16 至 20 字全合规，156 条门禁全 PASS，问题集中在脚本盲区：3 部人物卡露骨词、首篇剧透终章反转、道具链断裂、环境词堆砌、情绪曲线拉平。
- 根因：`cover-and-image-spec.md` 克制红线禁止深乳沟，身材锚点行与构图句却要求露骨词，新旧规则并存。门禁只判样式与图片，无正文层与人物卡层检查。
- 改动一（身材口径统一）：删除全部露骨词，改为五官精致、体态匀称、线条自然、姿态自然、情绪真实。落地 SKILL.md、cover-and-image-spec.md、visual-scene-lexicon.md、body_prompt_builder.py、main_cover.py 五文件，精确黑名单复查零残留。
- 改动二（人物卡门禁）：新增 `scripts/gate_persona_card.py`，黑名单逐字匹配，命中退出码 1 并输出词与行号，挂 Step 1 落盘后。自检 1 合规样本加 5 违规样本全过。
- 改动三（正文质量门禁）：新增 `scripts/gate_text_quality.py`，T1 首篇剧透、T2 道具断裂、T3 环境词堆砌、T4 标题错位四判据，FAIL 阻断拼装，挂 Step 7 拼装前。自检 T1 至 T4 正负样本全过。
- 改动四（Step 8 终审）：加两条人工终审，通读首篇前 200 字防剧透，对照人物卡核道具链唯一；加日志隔离规则，`_gen_log*.txt` 禁入发布目录。
- 改动五（分篇与问句软引导）：Step 3 加四条分篇策略，单本 12 篇以内、篇均 900 至 1300 字、低谷不连续超 2 篇、高潮不落前 1/3；问句钩子每 12 篇至少 3 篇，软引导不硬化。
- 版本：1.0.0 升 1.1.0，新增两道门禁属新增能力，按次版本规则。

## 2026-12-19 v1.0.0：确立语义版本与打包命名

- 用户指令：给技能 frontmatter 补 version 字段并同步 CHANGELOG，后续打包按语义版本命名。
- 改动：`SKILL.md` frontmatter 在 description 之后新增 `version: 1.0.0`。此前无版本字段，本版为第一个语义版本基线，仅加字段，SKILL.md 正文与脚本零改动。
- 版本规则：主版本用于不兼容改动（产物结构、脚本入口或必填参数变更）；次版本用于新增能力、新增脚本或新增规范；修订版用于修 bug、调阈值参数、补文档。每次改技能同步升版本并在本文件追加一条，打包名统一为 `公众号小说技能_v<version>.zip`。

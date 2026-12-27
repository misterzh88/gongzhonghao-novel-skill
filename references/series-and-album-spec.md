# 合集与连载台账规范（series.json / 章节摘要 / 导航 / 预检 / 台账）

适用版本 v1.4.0。一本书一个合集，手工触发，不写计划任务，不触网。

## 一、series.json

放发布目录根。缺此文件时 Step 7.5 整段跳过，旧流程行为不变。

```json
{
  "book": "书名",
  "album_name": "合集名",
  "album_intro": "合集简介",
  "album_url": "",
  "author": "作者名",
  "total_chapters": 12,
  "update_policy": "不定期更新，每周不少于 1 章",
  "schedule": { "dates": ["2026-12-28", "2027-01-03"] },
  "theme": "xianxia",
  "route": "copy",
  "nav": { "prev": true, "next": true, "index": true, "follow": false }
}
```

| 字段 | 必填 | 约束 | 用途 |
| --- | --- | --- | --- |
| book | 是 | 非空 | 章末终章文案、合集资料包、周报 |
| album_name | 是 | ≤30 字 | 后台合集名，工作台 album_create.py 读此字段 |
| album_intro | 是 | ≤200 字 | 后台合集简介，工作台 album_create.py 读此字段 |
| album_url | 否 | 发布后回填 | 合集资料包显示 |
| author | 否 | ≤16 字 | 草稿 API 路线有上限，粘贴路线不影响 |
| total_chapters | 是 | 正整数 | 与实际章节目录数核对，多于判 FAIL，少于判 WARN |
| update_policy | 否 | ≤60 字 | 合集资料包与更新说明 |
| schedule.dates | 否 | YYYY-MM-DD 严格递增 | 手工查下一章日期用，空数组表示不定期 |
| theme | 否 | 八套主题 id 之一 | 记录用 |
| route | 否 | copy 或 api | 预检标题上限分档，默认 copy |
| nav | 否 | 布尔或对象 | 默认 false；对象可逐项开关，enabled 为 false 时全关 |
| seo.base_tags | 否 | 1 至 3 个建议，上限 5 | 后台话题标签固定组，>3 WARN，>5 FAIL，重复与过短 WARN |
| seo.keywords | 否 | 字符串数组 | 合集名与合集简介的搜索关键词，两者都不含任一词时 WARN |

nav 字段含义。

- prev：章首前情提要卡与章末上一章回看行，仅当上一章台账状态为 published 或 reviewed 时才渲染。
- next：章末下章预告行，最后一张显示终章感谢语。
- index：章末合集说明行「本章属于《合集名》合集，合集内可查看全部章节与更新」。
- follow：关注引导行，仅当三行未满时补入，保证导航最多三行。

## 二、话题标签（seo 段）

话题标签在公众号后台发布时手动添加，主攻搜一搜曝光，与合集（连续阅读与分类）互补。技能只出建议，不写进正文 HTML，也不设机器无法校验的门禁。

规则：每篇 3 至 5 个，推荐 3 个；优先具体长尾词，避开泛化大词与无关热点；必须与本章正文情节相符，不符会拉低完读率。微信开发者社区建议 1 至 3 个最佳、上限 5 个。

series.json 示例。

```json
"seo": {
  "keywords": ["师姐复仇", "被诬陷后翻案"],
  "base_tags": ["垫底师姐不好惹小说", "仙侠小说", "被诬陷后当众翻案"]
}
```

`series_index.js index` 在合集资料包输出三块。固定标签（base_tags，未配置时给三个自动建议并提示写回配置）；合集搜索关键词（用于合集名与简介，不是标签）；本章可选长尾（取章节标题首句截 12 字，人工确认与正文相符后使用，每章最多 1 个）。`ledger.py set --tags "#a,#b,#c"` 记录后台实际使用标签，>5 拒绝，>3 提示；周报按章展示标签列，样本足够前不做效果判断。

## 三、章节摘要 章节摘要/NN.txt

五字段，等号冒号均可，必填两项。

```
一句话剧情：不超过六十个字，只写本章已公开事实。
人物变化：谁 从什么变成什么，无则写无。
道具变化：本章被提到或易主的道具，用正式叫法，无则写无。
章末钩子：一句话写本章留下的悬念。
下章承诺：一句话写下一章要兑现什么，无则写无。
```

校验规则（`series_lib.js` 单点定义，preflight 与 index 共用）。

1. 一句话剧情、章末钩子缺一即 FAIL，写「无」也算缺。
2. 全文去空白 ≤200 字，超出 FAIL；一句话剧情 >60 字 WARN。
3. 含 T1 固定剧透句任一条（我却拉住他、我却拉住她说、我喜欢你好久了、我找你好久了、他喜欢你好久了）判 FAIL。
4. 出现未识别行只 WARN，提示字段名固定。
5. 已发布章缺摘要，目录页只显示「本章已发布」，不阻断；下一章开启前情时 WARN 且不渲染前情卡。

## 四、前情卡与章末导航文案

前情卡固定取上一章摘要的「一句话剧情」，标签「前情提要」，样式为浅底圆角加主色左竖条，复用主题色板，不新增承重色。

章末导航为纯文本，最多三行，不含任何 `<a>` 链接。公众号会屏蔽普通订阅号正文外链，粘贴后只剩不可点蓝字。

| 行 | 文案 | 条件 |
| --- | --- | --- |
| 上一章 | 上一章《书名-第N章 标题》已收入合集，可在合集内回看 | nav.prev 且上一章已发布 |
| 合集 | 本章属于《合集名》合集，合集内可查看全部章节与更新 | nav.index 且 album_name 非空 |
| 下章 | 下章预告：标题（预计 YYYY-MM-DD 更新） | nav.next 且存在下一章，有日期写日期，无日期写「不定期更新」 |
| 终章 | 本章为《书名》合集终章，感谢追更 | nav.next 且无下一章 |
| 关注 | 喜欢本书可关注本号，合集内追更不迷路 | nav.follow 且上述不足三行 |

上一章未发布时，上一章导航行与前情卡同时省略，日志打印 WARN，不阻断构建。

## 五、预检 preflight.js

命令：`node scripts/preflight.js <发布目录> --chapter NN [--route copy|api] [--brief] [--json]`；`--all` 查全书。

五硬检，任一 FAIL 退出码 1，禁止推送。

1. 标题长度。copy 路线 >64 FAIL，>44 WARN；api 路线 >32 FAIL。标题取 HTML 的 title 标签。
2. 摘要 ≤120 字。优先读 `摘要/NN.txt`，没有则用章节摘要的一句话剧情。
3. 正文 HTML 字符数 <20000 且 UTF-8 体积 <1MB。字符数按去标签前原文计（含标签），与微信口径一致。
4. 正文不含 `<a>`、`<script>`、`<style>`、`<div>` 标签。
5. 正文图片恰好 4 张（章节封面 1 加正文配图 3），章节封面宽 ≥900 且比例 2.25 至 2.45；章节摘要模板合规。

四提醒，WARN 不阻断。

1. 上一章未发布，或上一章摘要缺失（对应模块会自动隐藏）。
2. 当前章缺章节摘要。
3. 导航模块存在与 series.json 的 nav 开关不一致（需重拼）。
4. 台账记录了 html_sha256 且与当前 HTML 不一致（内容已改，需重新推送）。

## 六、台账 publish_ledger.json 与 状态.json

台账在发布目录根，单章一条，字段：state、title、html_sha256、html_version、article_url、published_at、scheduled_date、album_added、review_filled、note。

状态五级单调，不得回退，确需回退用 `--force`。

| 状态 | 含义 | 进入方式 |
| --- | --- | --- |
| planned | 已规划未排版 | 默认 |
| generated | 已拼 HTML 出图 | fingerprint 自动从 planned 推进 |
| draft | 已进草稿或待推送队列 | ledger set --state draft |
| published | 已群发并加入合集 | ledger set --state published --url 链接 --album-added |
| reviewed | 已回填复盘数据 | ledger set --state reviewed |

`check` 硬项：状态非法、published 缺链接或发布时间、reviewed 未置 review_filled、状态非 planned 却缺 HTML。提醒项：缺指纹、指纹不一致、跳章发布、目录未登记。

`状态.json` 由 `ledger.py sync-state` 从台账与目录生成，六项：技能、更新日期、当前阶段、当前章节、已完成章节、生图通道、阻塞项、最近一次命令、台账摘要。禁止手改，会话启动先读它。

## 七、`_history/` 快照

每次重建 HTML 前，旧文件复制为 `_history/NN_yyyyMMdd_HHmmss.html`，每章保留最近 3 份，超出自动清理。历史版本不进入交付粘贴流程，仅本地回退用。归档交付时 `_history/` 一并保留。

## 八、手工更新一轮的固定顺序

1. 写或改 `series.json`，跑 `series_index.js check`。
2. 拼装 HTML，跑 `ledger.py fingerprint`。
3. 写 `章节摘要/NN.txt`。
4. 跑 `preflight.js --chapter NN`，FAIL 归零。
5. 复制粘贴或工作台推送，勾选合集。
6. `ledger.py set --state published --url 链接 --album-added`，再 `sync-state`。
7. `series_index.js index` 重出合集资料包与目录页；`series_index.js next` 查下一章日期。
8. 跨章跑 `continuity_check.py`，有复盘数据跑 `review_report.js`。

# 小说主题索引（八套题材主题 + 版式风格档案）

来源：doocs/md 的 CSS 变量体系 + gzh-design-skill 的色板角色分工。2026-12-15 升级为八套题材主题，每套主题除色板外还带独立版式风格（标题版式、分隔符号、圆角、字体、首行缩进），实现按小说主题配置不同排版。

## 角色分工

| 角色 | 用途 | 取色思路 |
| --- | --- | --- |
| primary | 章节标题装饰、金句卡竖条、复制按钮、下划线标记 | 有辨识度的品牌色 |
| primaryLight | 金句卡底、对话段底、弹幕气泡底 | 主色 + 大量白 |
| border | 组件浅边框 | 主色同色系浅色 |
| highlight | 段内高亮（每段 ≤2 处） | 与主色冷暖对比的第二色 |
| underline | 场景分隔色、弹幕细边 | 主色浅色版 |
| text / bg | 正文灰阶 / 底色 | 中性灰阶承担约 90% 文字 |

克制三原则（照 gzh-design-skill）

1. 主色只出现在锚点，全文 ≤5 处
2. 大面积白底加灰阶，彩色只做点缀
3. 一段内高亮 ≤2 种

承重色不超过 3 种：正文灰阶（text）+ 主色（primary）+ 高亮色（highlight）。

## 八套题材主题

| 主题 id | 名称 | 适配题材 | 主色 | 底色 | 标题版式 | 分隔符 | 圆角 | 字体 | 首行缩进 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| mohei | 墨黑刊读（默认） | 弹幕穿书、爽文、打脸逆袭、系统文 | #8c1f2b | #ffffff | ornament ❖ ❖ ❖ + 下划短线 | · ❖ · | 10px | 无衬线 | 无 |
| xuanzhi | 宣纸古言 | 古言、宫廷、宅斗、王府侯府、重生 | #7a4a32 | #fffdf8 | classic ❖ + 细线 | ❖ | 4px | 宋体 | 2em |
| tianmi | 甜宠糖心 | 甜宠、青梅竹马、校园恋爱、暗恋 | #c25a7a | #ffffff | heart ♡ ♡ ♡ + 下划短线 | ♡ | 16px | 无衬线 | 无 |
| xuanyi | 悬疑暗涌 | 悬疑、惊悚、犯罪、凶案、推理 | #3d4a5c | #ffffff | sharp 左对齐粗竖条 + 底线 | —— | 2px | 无衬线 | 无 |
| qingchun | 校园清浅 | 校园、青春、校霸、同桌学长 | #2f7d6d | #ffffff | fresh ✧ ✧ ✧ + 短横线 | · · · | 12px | 无衬线 | 无 |
| nuanhui | 暖灰文青 | 情感、婚恋、现实题材、治愈 | #3f5a78 | #ffffff | minimal 上下细线 | ··· | 8px | 宋体 | 无 |
| xianxia | 青岚仙侠 | 仙侠、修仙、宗门、师姐、共修 | #356859 | #fbfdfc | cloud ☁ ☁ ☁ + 细线 | ☁ | 6px | 宋体 | 2em |
| xihuan | 星夜西幻 | 西幻、恶龙、魔法、骑士、王国 | #5b3f72 | #fdfcff | star ✦ ✦ ✦ + 下划短线 | ✦ | 6px | 西文衬线 | 无 |

完整六角色色值与风格字段见 `scripts/wx_style.js` 的 THEMES 注册表。统一尺寸：正文 16px / 行距 1.85 / 字距 0.5px / 段距 18px / 标题 21px / 提示 13px。

## 自动匹配规则

`build_article_html.js` 不传 `--theme` 且发布目录无 主题.json 时，按书名、章节标题文件名、发布信息关键词打分匹配，命中多者胜：

1. 西幻、恶龙、魔法、骑士、王国、精灵 → xihuan
2. 仙侠、修仙、宗门、灵根、丹药、师尊、师姐、共修、飞升 → xianxia
3. 古言、古代、宫廷、宅斗、王府、侯府、皇后、王妃、嫡女、庶女、和离、重生、太子、王爷、将军 → xuanzhi
4. 悬疑、惊悚、犯罪、凶案、密室、推理、诡、谜、尸 → xuanyi
5. 校园、青春、校霸、同桌、班长、学长、学妹、高考 → qingchun
6. 甜宠、青梅、校草、竹马、恋爱、心动、甜文、暗恋、直球 → tianmi
7. 婚恋、离婚、婚姻、前妻、情感、现实题材、女性成长、家庭伦理、虐恋、破镜 → nuanhui
8. 弹幕、穿书、爽文、打脸、逆袭、系统、沙雕、反套路 → mohei

全不命中回落 mohei。

## 单本小说独立风格（主题.json）

在发布目录放 `主题.json`（或 `novel-theme.json`），自动加载并覆盖色板与版式字段，优先级高于自动匹配，低于 `--theme` 显式指定。首次运行 build 脚本解析出主题后，会自动在发布目录落一份 `主题.json`（只含 `{"base": "主题id"}`）留档，已有主题文件不覆盖，后续重跑沿用留档：

```json
{
  "base": "xuanzhi",
  "name": "本书专属·青瓷",
  "primary": "#3f6a5a",
  "primaryLight": "#f0f6f3",
  "underline": "#9cc4b6",
  "text": "#26302c",
  "radius": "6px",
  "sepMarker": "❖"
}
```

`base` 选一套内置主题作底，其余字段覆盖对应角色或版式，未写字段沿用 base。可覆盖字段：primary、primaryLight、border、highlight、underline、text、bg、titleStyle、sepMarker、radius、fontFamily、textIndent。当前工作区 18 本小说均已写入 主题.json 按题材绑定主题：

| 小说 | 主题 |
| --- | --- |
| 看见弹幕后我识破了双胞胎、离婚协议我拍在桌上、余晓这姑娘不好惹、穿成假千金她反手当了爹 | mohei |
| 我搬出家后全家慌了、十年后业主认出了我、前妻回来后他装不下去了 | nuanhui |
| 亡妻她不肯按剧本死、谢七娘把表兄告了、和离后裴大人他红了眼、和离三年她嫁给了江南少主 | xuanzhi |
| 垫底师姐不好惹、共修之后我全都要 | xianxia |
| 新婚夜罗晴讲了个故事 | xuanyi |
| 撸不到猫就把校草领回家 | tianmi |
| 何苗顺走了校霸的表、校霸把零花钱全给我 | qingchun |
| 我给恶龙生了个蛋 | xihuan |

## 用法

```
node scripts/build_article_html.js <发布目录> --all                       # 读取 主题.json 或自动匹配
node scripts/build_article_html.js <发布目录> --all --theme xuanzhi      # 显式指定
node scripts/build_article_html.js <发布目录> --all --dialog-style       # 对话段加气泡样式
```

主题缺失时报错并列出可用主题。日志首行输出「主题 名称（id） | 来源」。

## 组件映射

| 组件 | 主题取值 |
| --- | --- |
| 章节标题装饰 ❖ / 下划短线 | primary |
| 金句卡底 / 竖条 / 大引号 | primaryLight / primary / primary |
| 对话段底 / 竖条 | primaryLight / primary |
| 弹幕气泡底 / 细边 | primaryLight / underline |
| 场景分隔 | underline |
| 复制按钮底 | primary |

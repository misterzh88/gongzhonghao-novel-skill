#!/usr/bin/env node
/**
 * build_article_html.js — 公众号小说主拼装脚本
 * 输入：发布目录（含 NN/ 图片、章节 txt、image-urls.json）
 * 输出：每章 HTML（带一键复制按钮）+ 配图清单 + 日志
 * 纯 Node，不联网、不出图，只做确定性拼装、外链替换与平台合规校验
 *
 * 用法：
 *   node build_article_html.js <发布目录> [--dir 01] [--title 章节标题]
 *   node build_article_html.js <发布目录> --all [--theme mohei] [--dialog-style]
 *   node build_article_html.js <发布目录> --all --quotes "金句一;;金句二"
 */
'use strict';

const fs = require('fs');
const path = require('path');
const K = require('./wx_style.js');
const V = require('./validate_novel_html.js');
const L = require('./series_lib.js');

function parseArgs(argv) {
  const args = { root: null, dir: null, title: null, all: false, imageUrls: null, book: null, theme: null, dialogStyle: false, quotes: null };
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--all') args.all = true;
    else if (a === '--dir') args.dir = argv[++i];
    else if (a === '--title') args.title = argv[++i];
    else if (a === '--image-urls') args.imageUrls = argv[++i];
    else if (a === '--book') args.book = argv[++i];
    else if (a === '--theme') args.theme = argv[++i];
    else if (a === '--dialog-style') args.dialogStyle = true;
    else if (a === '--quotes') args.quotes = argv[++i];
    else if (!a.startsWith('--') && !args.root) args.root = a;
  }
  return args;
}

/** 书名：--book 显式指定 > 目录名去掉「公众号-」前缀 */
function resolveBook(root, explicit) {
  if (explicit) return explicit;
  return path.basename(root).replace(/^公众号[-_]?/, '') || '本书';
}

function loadUrls(root, override) {
  const p = override || path.join(root, 'image-urls.json');
  if (!fs.existsSync(p)) return {};
  try {
    const obj = JSON.parse(fs.readFileSync(p, 'utf8'));
    // 归一化 key 用正斜杠
    const out = {};
    for (const k of Object.keys(obj)) out[k.replace(/\\/g, '/')] = obj[k];
    return out;
  } catch (e) {
    console.error('[WARN] image-urls.json 解析失败：' + e.message);
    return {};
  }
}

function listImages(chapterDir) {
  if (!fs.existsSync(chapterDir)) return [];
  return fs.readdirSync(chapterDir)
    .filter(f => /\.(jpe?g|png)$/i.test(f))
    .sort();
}

function isCover(name) {
  return /^00[-_]/i.test(name);
}

function readChapterText(chapterDir, dirName, root) {
  const candidates = [
    path.join(chapterDir, dirName + '.txt'),
    path.join(chapterDir, '章节.txt'),
    path.join(chapterDir, '正文.txt')
  ];
  const isBodyTxt = f => f.endsWith('.txt') && !f.includes('清单') && !f.endsWith('.url.txt');
  for (const c of candidates) if (fs.existsSync(c)) return stripHeader(fs.readFileSync(c, 'utf8'));
  const txts = fs.readdirSync(chapterDir).filter(isBodyTxt);
  if (txts.length) return stripHeader(fs.readFileSync(path.join(chapterDir, txts[0]), 'utf8'));
  // 兼容分篇布局：章节 txt 放在发布目录根下，文件名以编号开头，如「01 我的夫君是…txt」
  if (root && fs.existsSync(root)) {
    const hit = fs.readdirSync(root)
      .filter(f => isBodyTxt(f) && new RegExp('^' + dirName + '\\s').test(f))
      .sort()[0];
    if (hit) return stripHeader(fs.readFileSync(path.join(root, hit), 'utf8'));
  }
  return '';
}

/** 去掉正文首行的「书名｜章节标题」头，该行由渲染的标题承担 */
function stripHeader(text) {
  const lines = String(text || '').split(/\r?\n/);
  let i = 0;
  while (i < lines.length && !lines[i].trim()) i++;
  if (i < lines.length) {
    const first = lines[i].trim();
    // 章节头形如「书名｜章节标题」，标题本身可能带问号/叹号，只排除句号防误删正文
    const looksHeader = /[｜|]/.test(first) && first.length <= 60 && !first.includes('。');
    if (looksHeader) lines.splice(i, 1);
  }
  return lines.join('\n');
}

/** 章节标题：优先取根目录「01 标题.txt」去掉编号；否则取正文首行 */
function resolveChapterTitle(root, chapterDir, dirName, text, fallback) {
  if (root && fs.existsSync(root)) {
    const hit = fs.readdirSync(root)
      .filter(f => f.endsWith('.txt') && new RegExp('^' + dirName + '\\s').test(f))
      .sort()[0];
    if (hit) return hit.replace(/^\d+\s*/, '').replace(/\.txt$/i, '').trim();
  }
  const first = (text || '').split(/\r?\n/).map(s => s.trim()).filter(Boolean)[0];
  if (first && first.length <= 40) return first;
  return fallback;
}

/** 读 _标题.json 的可选覆盖：parts[] 里 no 对齐章号，取 title 字段作为场景标题 */
function loadTitleOverrides(root) {
  if (!root) return {};
  const f = path.join(root, '_标题.json');
  if (!fs.existsSync(f)) return {};
  try {
    const data = JSON.parse(fs.readFileSync(f, 'utf8'));
    const out = {};
    for (const p of (data.parts || [])) {
      if (p && p.no != null && p.title) out[String(p.no).padStart(2, '0')] = String(p.title).trim();
    }
    return out;
  } catch (e) {
    console.error('[WARN] _标题.json 解析失败：' + e.message);
    return {};
  }
}

/**
 * 文章标题（公众号后台标题栏 / <title> / 正文居中标题）统一格式：第N章｜场景标题
 * 书名不进标题，出处交给合集名与封面承担；整串字数上限 64 由 preflight / gate_title_quality 校验。
 */
function buildArticleTitle(chNo, sceneTitle) {
  return `第${chNo}章｜${sceneTitle}`;
}

/**
 * 金句解析：--quotes "金句一;;金句二"，;; 分隔
 * 每章 ≤2 处（判据 references/wx-style-spec.md），超出截断并警告
 */
function parseQuotes(raw) {
  if (!raw) return [];
  const list = String(raw).split(';;').map(s => s.trim()).filter(Boolean);
  if (list.length > 2) {
    console.error('[WARN] 金句超过 2 处，仅取前 2 处（判据：references/wx-style-spec.md）');
    return list.slice(0, 2);
  }
  return list;
}

/** 合集资料保存：重建前把旧 HTML 移入 _history，保留最近 3 份 */
function snapshotHtml(root, dirName, outHtml) {
  if (!fs.existsSync(outHtml)) return;
  const histDir = path.join(root, '_history');
  try {
    fs.mkdirSync(histDir, { recursive: true });
    const d = new Date();
    const pad = n => String(n).padStart(2, '0');
    const ts = `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`;
    fs.copyFileSync(outHtml, path.join(histDir, `${dirName}_${ts}.html`));
    const olds = fs.readdirSync(histDir).filter(f => f.startsWith(dirName + '_') && f.endsWith('.html')).sort();
    while (olds.length > 3) fs.unlinkSync(path.join(histDir, olds.shift()));
  } catch (e) {
    console.error('[WARN] 快照写入失败：' + e.message);
  }
}

/** 前情提要卡与章末纯文本导航：仅 series.json 的 nav 开启时注入；上一章未发布时自动隐藏 */
function buildSeriesBlocks(root, dirName, book, seriesInfo, ledger) {
  const s = seriesInfo && seriesInfo.series;
  const nav = seriesInfo && seriesInfo.nav;
  if (!s || !nav || !nav.enabled) return { recap: '', nav: '' };
  const dirs = L.listChapterDirs(root);
  const idx = dirs.indexOf(dirName);
  const prev = idx > 0 ? dirs[idx - 1] : null;
  const next = idx >= 0 && idx < dirs.length - 1 ? dirs[idx + 1] : null;
  let recap = '';
  if (nav.prev && prev && L.isPublished(ledger, prev)) {
    const ps = L.readSummary(root, prev);
    if (ps.exists && ps.ok) recap = K.renderRecap('前情提要', ps.fields['一句话剧情']);
    else console.error(`[WARN] 上一章 ${prev} 摘要缺失或不完整，前情卡不渲染`);
  } else if (nav.prev && prev) {
    console.error(`[WARN] 上一章 ${prev} 未发布，上一章导航与前情卡自动隐藏`);
  }
  const lines = [];
  if (nav.prev && prev && L.isPublished(ledger, prev)) {
    const pt = L.chapterTitle(root, prev) || `第${parseInt(prev, 10)}章`;
    lines.push(`上一章《${book}-第${parseInt(prev, 10)}章 ${pt}》已收入合集，可在合集内回看`);
  }
  if (nav.index && s.album_name) lines.push(`本章属于《${s.album_name}》合集，合集内可查看全部章节与更新`);
  if (nav.next) {
    if (next) {
      const nt = L.chapterTitle(root, next) || `第${parseInt(next, 10)}章`;
      let date = '';
      const rec = (ledger.chapters || {})[next];
      if (rec && rec.scheduled_date) date = rec.scheduled_date;
      if (!date) {
        const ni = L.nextPending(root, s, ledger);
        if (ni && ni.nn === next) date = ni.date;
      }
      lines.push(`下章预告：${nt}（${date ? '预计 ' + date + ' 更新' : '不定期更新'}）`);
    } else {
      lines.push(`本章为《${s.book || book}》合集终章，感谢追更`);
    }
  }
  if (nav.follow && lines.length < 3) lines.push('喜欢本书可关注本号，合集内追更不迷路');
  return { recap, nav: K.renderNav(lines) };
}

function buildChapter(root, dirName, urls, globalTitle, book, opts) {
  const chapterDir = path.join(root, dirName);
  if (!fs.existsSync(chapterDir)) {
    console.log(`章节 ${dirName} | 目录不存在，跳过`);
    return null;
  }

  const images = listImages(chapterDir);
  const cover = images.find(isCover) || null;
  const bodyImgs = images.filter(f => !isCover(f));

  let missing = 0;
  const imageRecords = []; // { file, copySrc, w, h, kind, anchor }

  for (const f of images) {
    const rel = `${dirName}/${f}`;
    let copySrc = urls[rel] || '';
    // 回退读同目录 .url.txt 旁注直链（新出图未回写 image-urls.json 时）
    if (!copySrc) {
      const uf = path.join(chapterDir, f + '.url.txt');
      if (fs.existsSync(uf)) copySrc = fs.readFileSync(uf, 'utf8').trim();
    }
    if (!copySrc) missing++;
    const info = K.inspectImage(path.join(chapterDir, f), fs, path);
    imageRecords.push({ file: f, rel, copySrc, w: info.w, h: info.h, size: info.size, warn: info.warn, kind: isCover(f) ? 'cover' : 'body' });
  }

  // 章节封面硬校验 + 安全区提示
  let coverCheck = '无';
  let coverOk = false;
  if (cover) {
    const rec = imageRecords.find(r => r.file === cover);
    // 章节封面尺寸：官方规格 900×383（2.35:1）。模型直出带字时保留原生尺寸，
    // 只要比例落在 2.25-2.45 且宽 ≥900 即视为合规，公众号后台上传会自动裁到 2.35:1。
    const ratio = rec.h ? rec.w / rec.h : 0;
    const dimOk = (rec.w === 900 && rec.h === 383) ||
      (rec.w >= 900 && ratio >= 2.25 && ratio <= 2.45);
    coverOk = dimOk;
    const exact = rec.w === 900 && rec.h === 383;
    // 安全区：分享卡片与列表会把封面裁成中间方块，标题避让上下各 15% 裁切带
    coverCheck = `有(${rec.copySrc ? '已配外链' : '无外链，可内联 base64'})${dimOk ? (exact ? '' : ' 比例合规 ' + rec.w + 'x' + rec.h) : ' 尺寸告警 ' + rec.w + 'x' + rec.h} | 标题避让上下15%裁切带`;
  }

  const text = readChapterText(chapterDir, dirName, root);
  const paras = K.splitParagraphsWithMeta(text);

  // 图片落位：封面第一，标题紧跟，4 张配图均匀落在正文四等分节点
  const chNo = parseInt(dirName, 10) || dirName;
  const titleOverrides = loadTitleOverrides(root);
  const chapterTitle = globalTitle || titleOverrides[String(chNo).padStart(2, '0')]
    || resolveChapterTitle(root, chapterDir, dirName, text, `第 ${chNo} 章`);
  const displayTitle = buildArticleTitle(chNo, chapterTitle);

  const parts = [];

  if (cover) {
    const rec = imageRecords.find(r => r.file === cover);
    parts.push(K.renderImage({ src: rec.file, copySrc: rec.copySrc, w: rec.w, h: rec.h, alt: '章节封面' }));
  }
  parts.push(K.renderChapterTitle(displayTitle));
  const seriesBlocks = (opts && opts.series) ? buildSeriesBlocks(root, dirName, book, opts.series, opts.ledger || L.loadLedger(root)) : { recap: '', nav: '' };
  if (seriesBlocks.recap) parts.push(seriesBlocks.recap);

  // 4 张正文配图按上下文关键词匹配落位，图片贴合正文内容
  const bodyRecords = imageRecords.filter(r => r.kind === 'body');

  // 从图片文件名提取关键词（如「01-拒药」→「拒药」）
  function imgKeywords(rec) {
    const base = rec.file.replace(/\.[^.]+$/, '').replace(/^\d+[-_]?/, '');
    // 按常见分隔符拆词
    return base.split(/[-_·]/).filter(s => s.length >= 2);
  }

  // 为每张图找最佳落位段落索引（分隔符段不参与，弹幕段可作锚点目标）
  const contentParas = paras.map((p, idx) => ({ p, idx })).filter(x => !x.p.sep);
  const imgPlacements = []; // { rec, paraIdx }
  const usedParaIdx = new Set();
  // 优先读取 配图锚点.json（文件名 -> 锚点原文），精确落位到对应情节段落
  let anchorMap = {};
  const anchorFile = path.join(chapterDir, '配图锚点.json');
  if (fs.existsSync(anchorFile)) {
    try { anchorMap = JSON.parse(fs.readFileSync(anchorFile, 'utf8')); } catch (e) { console.error('[WARN] 配图锚点.json 解析失败：' + e.message); }
  }
  // 锚点命中：原样 → 剥离开头跨段标点（「」「】等）→ 去引号，逐级退化
  function findAnchorPara(anchorKey) {
    const variants = [anchorKey];
    const stripped = anchorKey.replace(/^[」』】）〉》”，。！？、；：\s]+/, '');
    if (stripped && stripped !== anchorKey) variants.push(stripped);
    const noQuote = anchorKey.replace(/[「」『』【】“”"]/g, '');
    if (noQuote && !variants.includes(noQuote)) variants.push(noQuote);
    for (const v of variants) {
      if (!v) continue;
      let hit = contentParas.find(x => x.p.text.includes(v));
      if (hit) return hit;
      if (v.length > 8) {
        hit = contentParas.find(x => x.p.text.includes(v.slice(0, 8)));
        if (hit) return hit;
      }
    }
    return null;
  }
  for (const rec of bodyRecords) {
    const anchorKey = anchorMap[rec.file] || anchorMap[rec.file.replace(/\.[^.]+$/, '')] || '';
    if (anchorKey) {
      const hit = findAnchorPara(anchorKey);
      if (hit) {
        imgPlacements.push({ rec, paraIdx: hit.idx });
        usedParaIdx.add(hit.idx);
        continue;
      }
    }
    const kws = imgKeywords(rec);
    let bestIdx = -1, bestScore = 0;
    for (const { p, idx } of contentParas) {
      if (usedParaIdx.has(idx)) continue;
      let score = 0;
      for (const kw of kws) {
        if (p.text.includes(kw)) score += kw.length;
      }
      if (score > bestScore) { bestScore = score; bestIdx = idx; }
    }
    if (bestIdx >= 0 && bestScore > 0) {
      imgPlacements.push({ rec, paraIdx: bestIdx });
      usedParaIdx.add(bestIdx);
    } else {
      imgPlacements.push({ rec, paraIdx: -1 }); // 未命中，均匀兜底
    }
  }
  // 未命中的图按内容段均匀分配
  const unmatched = imgPlacements.filter(x => x.paraIdx < 0);
  const matchedCount = imgPlacements.length - unmatched.length;
  if (unmatched.length > 0) {
    const slot = contentParas.length > 0 ? Math.max(1, Math.floor(contentParas.length / (unmatched.length + 1))) : 1;
    let uIdx = 0;
    for (const { p, idx } of contentParas) {
      if (uIdx < unmatched.length && idx % slot === 0 && !usedParaIdx.has(idx)) {
        unmatched[uIdx].paraIdx = idx;
        usedParaIdx.add(idx);
        uIdx++;
      }
    }
  }

  // 按段落顺序输出，图片插在匹配段落之后
  const imgAfterPara = {}; // paraIdx -> [recs]
  for (const { rec, paraIdx } of imgPlacements) {
    if (paraIdx >= 0) {
      if (!imgAfterPara[paraIdx]) imgAfterPara[paraIdx] = [];
      imgAfterPara[paraIdx].push(rec);
    }
  }

  const quotes = parseQuotes(opts.quotes);
  const usedQuotes = new Set();
  // 图片插在命中段落之后（叙述段与弹幕段都支持落位）
  const emitImgs = (p, idx) => {
    const imgs = imgAfterPara[idx];
    if (!imgs) return;
    for (const rec of imgs) {
      rec.anchor = p.text.slice(0, 24);
      parts.push(K.renderImage({ src: rec.file, copySrc: rec.copySrc, w: rec.w, h: rec.h, alt: rec.file.replace(/\.[^.]+$/, '') }));
    }
  };

  paras.forEach((p, idx) => {
    // 金句卡：段落命中金句文本时替换渲染，命中即用
    const hitQuote = quotes.find(q => !usedQuotes.has(q) && p.text.includes(q));
    if (hitQuote) {
      usedQuotes.add(hitQuote);
      parts.push(K.renderQuoteCard(hitQuote));
      return;
    }
    if (p.sep) {
      parts.push(K.renderSep(p.text));
      return;
    }
    // 弹幕段：【】块原子渲染，与叙述区分
    if (p.danmu) {
      parts.push(K.renderDanmu(p.text));
      emitImgs(p, idx);
      return;
    }
    if (p.dialog && opts.dialogStyle) {
      parts.push(K.renderDialog(p.text));
      return;
    }
    parts.push(K.renderParagraph(p.text));
    emitImgs(p, idx);
  });
  // 安全网：仍未落位的图按顺序补在末尾
  for (const { rec, paraIdx } of imgPlacements) {
    if (paraIdx < 0) {
      rec.anchor = '（正文末尾）';
      parts.push(K.renderImage({ src: rec.file, copySrc: rec.copySrc, w: rec.w, h: rec.h, alt: rec.file.replace(/\.[^.]+$/, '') }));
    }
  }
  for (const q of quotes) {
    if (!usedQuotes.has(q)) console.error(`[WARN] 金句未在正文命中，未渲染：${q.slice(0, 20)}`);
  }

  if (seriesBlocks.nav) parts.push(seriesBlocks.nav);
  const articleInner = parts.join('\n');
  // 平台合规校验（产物关），ERROR 阻断
  const compliance = V.validateHtml(articleInner);
  for (const e of compliance.errors) console.error(`[合规 ERROR] ${dirName} ${e}`);

  const html = `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${K.esc(displayTitle)}</title>
</head>
<body style="margin:0;padding:16px;background:${K.THEME.bg};">
<div style="max-width:677px;margin:0 auto;">
  ${K.renderCopyButton()}
  <div id="__article__" style="font-family:${K.THEME.fontFamily || "-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif"};">
${articleInner}
  </div>
</div>
<script>${K.COPY_SCRIPT}</script>
</body>
</html>`;

  const outHtml = path.join(chapterDir, `${dirName}.html`);
  snapshotHtml(root, dirName, outHtml);
  fs.writeFileSync(outHtml, html, 'utf8');

  // 配图清单
  const lines = [`# 第 ${dirName} 章 配图清单`, '', '| 位置 | 文件 | 规格 | 公网直链 | 锚点段落 |', '| --- | --- | --- | --- | --- |'];
  for (const r of imageRecords) {
    const spec = r.kind === 'cover' ? '900×383' : `${r.w}×${r.h}`;
    const pos = r.kind === 'cover' ? '章节开头封面' : '正文锚点';
    lines.push(`| ${pos} | ${r.rel} | ${spec} | ${r.copySrc || '（缺外链）'} | ${K.esc(r.anchor || '')} |`);
  }
  fs.writeFileSync(path.join(chapterDir, `${dirName}-配图清单.md`), lines.join('\n'), 'utf8');

  const imgCount = (html.match(/<img /g) || []).length;
  const danmuCount = (html.match(/【[^】]*】/g) || []).length;
  console.log(`章节 ${dirName} | 章节封面 ${coverCheck} | 正文配图 ${bodyRecords.length} | 无直链 ${missing}（内联路线下正常） | <img> ${imgCount} | 段落 ${paras.length} | 合规 ERROR ${compliance.errors.length} | 金句卡 ${usedQuotes.size} | 弹幕段 ${danmuCount}`);
  return { dir: dirName, missing, coverOk, imgCount, complianceErrors: compliance.errors.length };
}

/** 按书名、章节标题、发布信息关键词打分匹配题材主题，命中多者胜 */
function pickThemeByText(sample) {
  const rules = [
    ['xihuan', /西幻|恶龙|魔法|骑士|王国|精灵/g],
    ['xianxia', /仙侠|修仙|宗门|灵根|丹药|师尊|师姐|共修|飞升/g],
    ['xuanzhi', /古言|古代|宫廷|宅斗|王府|侯府|皇后|王妃|嫡女|庶女|和离|重生|太子|王爷|将军/g],
    ['xuanyi', /悬疑|惊悚|犯罪|凶案|密室|推理|诡|谜|尸/g],
    ['qingchun', /校园|青春|校霸|同桌|班长|学长|学妹|高考/g],
    ['tianmi', /甜宠|青梅|校草|竹马|恋爱|心动|甜文|暗恋|直球/g],
    ['nuanhui', /婚恋|离婚|婚姻|前妻|情感|现实题材|女性成长|家庭伦理|虐恋|破镜/g],
    ['mohei', /弹幕|穿书|爽文|打脸|逆袭|系统|沙雕|反套路/g]
  ];
  let best = 'mohei', bestScore = 0;
  for (const [id, re] of rules) {
    const m = sample.match(re);
    const score = m ? m.length : 0;
    if (score > bestScore) { bestScore = score; best = id; }
  }
  return best;
}

/** 收集题材判断样本：书名 + 章节标题文件名 + 发布信息（发布目录或其上级小说根目录） */
function collectThemeSample(root, book) {
  let sample = book || '';
  try {
    sample += ' ' + fs.readdirSync(root).filter(f => f.endsWith('.txt')).join(' ');
    for (const dir of [root, path.dirname(root), path.dirname(path.dirname(root))]) {
      const info = path.join(dir, '发布信息.md');
      if (fs.existsSync(info)) sample += ' ' + fs.readFileSync(info, 'utf8').slice(0, 1200);
    }
  } catch (e) { /* 读取失败按书名判断 */ }
  return sample;
}

/** 首次解析出主题后落一份 主题.json 留档，已有主题文件不覆盖 */
function archiveTheme(root, id) {
  const existing = ['主题.json', 'novel-theme.json'].map(f => path.join(root, f)).some(p => fs.existsSync(p));
  if (existing) return false;
  try {
    fs.writeFileSync(path.join(root, '主题.json'), JSON.stringify({ base: id }, null, 2) + '\n', 'utf8');
    return true;
  } catch (e) {
    console.error('[WARN] 写入 主题.json 失败：' + e.message);
    return false;
  }
}

/**
 * 主题解析优先级：--theme 显式指定 > 发布目录 主题.json 自定义 > 按题材自动匹配
 * 解析结果首次落一份 主题.json 留档（已存在则不覆盖）
 * 返回 { ok, id, name, source }
 */
function resolveTheme(root, book, explicit) {
  if (explicit) {
    if (!K.setTheme(explicit)) return { ok: false };
    const archived = archiveTheme(root, explicit);
    return { ok: true, id: explicit, name: K.THEME.name, source: '显式指定' + (archived ? '，已写入 主题.json 留档' : '') };
  }
  const customFile = ['主题.json', 'novel-theme.json'].map(f => path.join(root, f)).find(p => fs.existsSync(p));
  if (customFile) {
    try {
      const obj = JSON.parse(fs.readFileSync(customFile, 'utf8'));
      K.setCustomTheme(obj.base || 'mohei', obj);
      const extra = Object.keys(obj).filter(k => k !== 'base' && k !== 'name').length > 0;
      return { ok: true, id: obj.base || 'mohei', name: K.THEME.name, source: path.basename(customFile) + (extra ? ' 自定义' : ' 留档') };
    } catch (e) {
      console.error('[WARN] 主题文件解析失败，改用自动匹配：' + e.message);
    }
  }
  const id = pickThemeByText(collectThemeSample(root, book));
  K.setTheme(id);
  const archived = archiveTheme(root, id);
  return { ok: true, id, name: K.THEME.name, source: '按题材自动匹配' + (archived ? '，已写入 主题.json 留档' : '') };
}

/** 配图相似度门禁：同章内、跨章配图不得相似（dHash 感知哈希） */
function runImageGate(root) {
  const { spawnSync } = require('child_process');
  const gate = path.join(__dirname, 'gate_image_similarity.py');
  if (!fs.existsSync(gate)) return { ok: true };
  for (const py of ['python', 'python3']) {
    const r = spawnSync(py, [gate, root], { encoding: 'utf8' });
    if (r.error && r.error.code === 'ENOENT') continue;
    if (r.stdout && r.stdout.trim()) console.log(r.stdout.trim());
    if (r.stderr && r.stderr.trim() && !/DeprecationWarning/.test(r.stderr)) console.error(r.stderr.trim());
    return { ok: r.status === 0, status: r.status };
  }
  console.error('[WARN] 未找到 python，跳过配图相似度门禁');
  return { ok: true };
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.root) {
    console.error('用法：node build_article_html.js <发布目录> [--dir 01] [--title 标题] [--book 书名] [--theme mohei|nuanhui|xuanzhi|tianmi|xuanyi|qingchun|xianxia|xihuan] [--dialog-style] [--quotes "金句一;;金句二"] [--all]');
    process.exit(1);
  }
  const root = path.resolve(args.root);
  let dirs = [];
  if (args.all) {
    dirs = fs.readdirSync(root).filter(d => /^\d+$/.test(d) && fs.statSync(path.join(root, d)).isDirectory()).sort();
  } else if (args.dir) {
    dirs = [args.dir];
  } else {
    console.error('需指定 --dir NN 或 --all');
    process.exit(1);
  }

  // 配图相似度门禁前置：拼装前先跑，未通过直接退出，不写任何文件
  const gateRes = runImageGate(root);
  if (!gateRes.ok) {
    console.log('配图相似度门禁未通过：同章或跨章存在相似配图，按剧情重出后再重拼（本次未写入 HTML）');
    process.exit(1);
  }

  const book = resolveBook(root, args.book);
  const theme = resolveTheme(root, book, args.theme);
  if (!theme.ok) {
    console.error(`主题不存在：${args.theme}，可用主题：${Object.keys(K.THEMES).join(' / ')}`);
    process.exit(1);
  }
  console.log(`主题 ${theme.name}（${theme.id}） | 来源 ${theme.source}`);
  const urls = loadUrls(root, args.imageUrls);

  const seriesInfo = L.loadSeries(root);
  if (seriesInfo.exists && !seriesInfo.ok) {
    console.error('series.json 校验失败：' + seriesInfo.errors.join('；'));
    process.exit(1);
  }
  const ledger = L.loadLedger(root);
  const opts = {
    quotes: args.quotes, dialogStyle: args.dialogStyle,
    series: seriesInfo.exists ? { series: seriesInfo.series, nav: seriesInfo.nav } : null,
    ledger
  };
  console.log('合集编排：' + (seriesInfo.exists && seriesInfo.nav.enabled ? '导航开启' : '关闭'));
  const results = dirs.map(d => buildChapter(root, d, urls, args.title, book, opts)).filter(Boolean);
  const totalMissing = results.reduce((s, r) => s + r.missing, 0);
  const badCover = results.filter(r => !r.coverOk).length;
  const badCompliance = results.filter(r => r.complianceErrors > 0).length;
  console.log(`\n汇总：章节 ${results.length} | 缺外链合计 ${totalMissing} | 章节封面异常 ${badCover} | 合规 ERROR 章 ${badCompliance}`);
  if (totalMissing > 0 || badCover > 0) {
    console.log('校验未通过：回 Step 6 补外链，或检查 00-章节封面.jpg 是否为 900×383');
    process.exitCode = 2;
  }
  if (badCompliance > 0) {
    console.log('平台合规校验未通过，修完重跑 validate_novel_html.js');
    process.exitCode = 1;
  }
}

if (require.main === module) main();
module.exports = { buildChapter, loadUrls, splitParagraphs: K.splitParagraphs };

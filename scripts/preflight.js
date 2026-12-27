#!/usr/bin/env node
/**
 * preflight.js — 发布前总预检（平台数值硬检 + 依赖提醒）
 * 用法：
 *   node preflight.js <发布目录> --chapter 03 [--route copy|api] [--brief]
 *   node preflight.js <发布目录> --all
 * 硬检（FAIL，退出码 1）：标题长度、摘要 120 字、正文 2 万字符与 1MB、无 <a> 外链、图片 4 张、章节封面比例、摘要模板
 * 提醒（WARN）：标题 44 字、上一章未发布、缺摘要、指纹不一致、导航模块与开关不匹配
 */
'use strict';

const fs = require('fs');
const path = require('path');
const K = require('./wx_style.js');
const L = require('./series_lib.js');

function parseArgs(argv) {
  const a = { root: null, chapter: null, all: false, route: null, brief: false, json: false };
  for (let i = 0; i < argv.length; i++) {
    const s = argv[i];
    if (s === '--chapter') a.chapter = argv[++i];
    else if (s === '--all') a.all = true;
    else if (s === '--route') a.route = argv[++i];
    else if (s === '--brief') a.brief = true;
    else if (s === '--json') a.json = true;
    else if (!s.startsWith('--') && !a.root) a.root = s;
  }
  return a;
}

function decodeEntities(s) {
  return String(s || '').replace(/&lt;/g, '<').replace(/&gt;/g, '>').replace(/&quot;/g, '"').replace(/&#39;/g, "'").replace(/&amp;/g, '&');
}

function extractArticle(html) {
  const m = /id="__article__"[^>]*>([\s\S]*?)<\/div>\s*(?:<script|$)/i.exec(String(html || ''));
  return m ? m[1] : String(html || '');
}

function htmlTitle(html) {
  const m = /<title>([\s\S]*?)<\/title>/i.exec(String(html || ''));
  return m ? decodeEntities(m[1].trim()) : '';
}

function checkChapter(root, nn, ctx) {
  const out = [];
  const add = (level, msg) => out.push({ level, msg });
  const dir = path.join(root, nn);
  const htmlPath = path.join(dir, nn + '.html');
  if (!fs.existsSync(htmlPath)) {
    add('FAIL', nn + ' 缺 HTML：' + htmlPath);
    return out;
  }
  const html = fs.readFileSync(htmlPath, 'utf8');
  const article = extractArticle(html);
  const title = htmlTitle(html) || L.chapterTitle(root, nn);
  const tl = [...title.replace(/\s+/g, '')].length;
  const maxT = ctx.route === 'api' ? L.TITLE_API_MAX : L.TITLE_COPY_MAX;
  if (tl > maxT) add('FAIL', `${nn} 标题 ${tl} 字超 ${ctx.route} 路线上限 ${maxT} 字：${title}`);
  else if (ctx.route === 'copy' && tl > L.TITLE_WARN_COPY) add('WARN', `${nn} 标题 ${tl} 字超 ${L.TITLE_WARN_COPY} 字，列表约 20 字会截断：${title}`);
  // 场景标题长度仅提示，不阻断；唯一 FAIL 是整串超 64 字
  // 新格式「第N章｜场景标题」剥前缀；旧格式「【书名-第N章】场景标题」剥到第一个】之后
  let scene = String(title).replace(/^第\d+章[｜|]\s*/, '');
  const legacy = /】([^】]+)$/.exec(scene);
  if (legacy) scene = legacy[1];
  const scLen = [...scene.replace(/\s+/g, '')].length;
  if (scLen < L.CHAPTER_TITLE_MIN) add('WARN', `${nn} 场景标题 ${scLen} 字，低于推荐区 ${L.CHAPTER_TITLE_MIN} 至 ${L.CHAPTER_TITLE_RECOMMEND} 字：${scene}`);
  else if (scLen > L.CHAPTER_TITLE_WARN) add('WARN', `${nn} 场景标题 ${scLen} 字，超 ${L.CHAPTER_TITLE_WARN} 字提示线：${scene}`);

  if (/<a[\s>]/i.test(article)) add('FAIL', nn + ' 正文含 <a> 链接，普通订阅号粘贴后会被屏蔽成死文字，导航只能纯文本');
  if (/<script[\s>]/i.test(article) || /<style[\s>]/i.test(article) || /<div[\s>]/i.test(article)) add('FAIL', nn + ' 正文含 script/style/div 禁用标签');

  const chars = [...article].length;
  const bytes = Buffer.byteLength(article, 'utf8');
  if (chars >= L.CONTENT_MAX_CHARS) add('FAIL', `${nn} 正文 HTML ${chars} 字符，超 2 万字符上限`);
  if (bytes >= L.CONTENT_MAX_BYTES) add('FAIL', `${nn} 正文 HTML ${(bytes / 1024 / 1024).toFixed(2)}MB，超 1MB 上限`);

  const imgs = (article.match(/<img\s/gi) || []).length;
  if (imgs !== 4) add('FAIL', `${nn} 正文图片 ${imgs} 张，应为 4 张（章节封面 1 + 正文配图 3）`);

  // 章节封面尺寸：宽 ≥900 且比例落在 2.25 至 2.45
  let cover = null;
  try { cover = fs.readdirSync(dir).filter(f => /^00[-_]/i.test(f) && /\.(jpe?g|png)$/i.test(f)).sort()[0] || null; } catch (e) { cover = null; }
  if (!cover) add('FAIL', nn + ' 缺章节封面 00-*.jpg');
  else {
    const info = K.inspectImage(path.join(dir, cover), fs, path);
    const ratio = info.h ? info.w / info.h : 0;
    if (!(info.w >= 900 && ratio >= 2.25 && ratio <= 2.45)) add('FAIL', `${nn} 章节封面 ${info.w}x${info.h} 不合规（需宽≥900 且比例 2.25-2.45）`);
  }

  // 摘要与摘要字段
  const sm = L.readSummary(root, nn);
  if (!sm.exists) add('WARN', nn + ' 缺 章节摘要/' + nn + '.txt，目录页与下一章前情卡无内容可引');
  else {
    if (!sm.ok) for (const e of sm.errors) add('FAIL', nn + ' 摘要：' + e);
    for (const w of sm.warns) add('WARN', nn + ' 摘要：' + w);
  }

  // 后台摘要（可选 摘要/NN.txt），缺省用一句话剧情兜底
  const digestPath = path.join(root, '摘要', nn + '.txt');
  let digest = '';
  if (fs.existsSync(digestPath)) digest = fs.readFileSync(digestPath, 'utf8').trim();
  else if (sm.exists && sm.fields['一句话剧情']) digest = sm.fields['一句话剧情'];
  if (digest && [...digest].length > L.DIGEST_MAX) add('FAIL', `${nn} 摘要 ${[...digest].length} 字超 ${L.DIGEST_MAX} 字上限`);

  // 链式依赖：上一章是否已发布，决定前情卡与上一章导航是否渲染
  const idx = ctx.dirs.indexOf(nn);
  const prev = idx > 0 ? ctx.dirs[idx - 1] : null;
  if (ctx.nav.enabled && ctx.nav.prev && prev) {
    if (!ctx.ledger.exists || !L.isPublished(ctx.ledger, prev)) {
      add('WARN', `${nn} 上一章 ${prev} 未发布，构建时自动隐藏上一章导航与前情卡`);
    } else {
      const ps = L.readSummary(root, prev);
      if (!ps.exists || !ps.ok) add('WARN', `${nn} 上一章 ${prev} 摘要缺失或不完整，前情卡不渲染`);
    }
  }

  // 导航模块与开关一致性
  const hasNav = article.includes('本章属于');
  if (ctx.nav.enabled && !hasNav) add('WARN', nn + ' 已开启导航但产物未检测到导航模块，需重跑 build_article_html.js');
  if (!ctx.nav.enabled && hasNav) add('WARN', nn + ' 产物含导航模块但 series.json 的 nav 未开启，旧书重排应关闭');

  // 台账指纹一致性
  const rec = (ctx.ledger.chapters || {})[nn];
  if (rec && rec.html_sha256) {
    const cur = L.sha256(html);
    if (cur !== rec.html_sha256) add('WARN', nn + ' 台账指纹与当前 HTML 不一致，内容已改，需重新推送');
  }
  return out;
}

function main() {
  const args = parseArgs(process.argv.slice(2));
  if (!args.root) { console.error('用法：node preflight.js <发布目录> --chapter NN | --all [--route copy|api] [--brief]'); process.exit(1); }
  const root = path.resolve(args.root);
  if (!fs.existsSync(root)) { console.error('发布目录不存在：' + root); process.exit(1); }
  const dirs = L.listChapterDirs(root);
  let targets = args.all ? dirs : (args.chapter ? [args.chapter] : []);
  if (!targets.length) { console.error('需指定 --chapter NN 或 --all'); process.exit(1); }

  const sres = L.loadSeries(root);
  const ledger = L.loadLedger(root);
  const route = args.route || (sres.series && sres.series.route) || 'copy';
  const ctx = { dirs, ledger, nav: sres.nav, route };
  const report = [];
  if (sres.exists && !sres.ok) for (const e of sres.errors) report.push({ chapter: '系列', level: 'FAIL', msg: 'series.json：' + e });
  if (sres.exists) for (const w of sres.warns) report.push({ chapter: '系列', level: 'WARN', msg: w });

  for (const nn of targets) {
    const rows = checkChapter(root, nn, ctx);
    for (const r of rows) report.push({ chapter: nn, level: r.level, msg: r.msg });
    if (!rows.some(r => r.level === 'FAIL' || r.level === 'WARN')) report.push({ chapter: nn, level: 'PASS', msg: nn + ' 预检通过' });
  }
  const fails = report.filter(r => r.level === 'FAIL');
  const warns = report.filter(r => r.level === 'WARN');
  if (args.json) {
    console.log(JSON.stringify({ route, chapters: targets, fails: fails.length, warns: warns.length, items: report }, null, 2));
  } else {
    for (const r of report) {
      if (args.brief && r.level !== 'FAIL' && r.level !== 'WARN') continue;
      console.log(`${r.level} [${r.chapter}] ${r.msg}`);
    }
    console.log(`预检 ${targets.length} 章 · 路线 ${route} · FAIL ${fails.length} · WARN ${warns.length}`);
    if (fails.length) console.log('存在硬项未过，修完重跑 preflight.js');
  }
  process.exit(fails.length ? 1 : 0);
}

main();

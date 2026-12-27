#!/usr/bin/env node
/**
 * series_index.js — 合集编排（一本书一个合集）
 * 用法：
 *   node series_index.js check <发布目录>
 *   node series_index.js index <发布目录>      生成 合集资料包.md、合集目录页.html、读者已知.json
 *   node series_index.js next  <发布目录>      手工查下一章与应发日期（不触网）
 * 纯 Node，不联网，不调用任何外部服务
 */
'use strict';

const fs = require('fs');
const path = require('path');
const L = require('./series_lib.js');
const V = require('./validate_novel_html.js');

function esc(s) {
  return String(s == null ? '' : s).replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
}

function readRoot(arg) {
  if (!arg) { console.error('用法：node series_index.js check|index|next <发布目录>'); process.exit(1); }
  const root = path.resolve(arg);
  if (!fs.existsSync(root)) { console.error('发布目录不存在：' + root); process.exit(1); }
  return root;
}

function cmdCheck(root) {
  const res = L.loadSeries(root);
  if (!res.exists) { console.log('未找到 series.json：旧流程可不配置，合集编排不启用'); return 1; }
  for (const e of res.errors) console.log('FAIL ' + e);
  for (const w of res.warns) console.log('WARN ' + w);
  if (res.ok) {
    console.log(`PASS series.json 合规 | 合集名 ${res.series.album_name} | 总章数 ${res.series.total_chapters} | 导航 ${res.nav.enabled ? '开启' : '关闭'}`);
    return 0;
  }
  console.log(`合集配置校验未通过：FAIL ${res.errors.length}`);
  return 1;
}

/** 已发布章的摘要集合，仅收 published 与 reviewed，未发布章不进入读者已知 */
function collectKnown(root, ledger) {
  const data = { book: '', generated_at: new Date().toISOString(), rule: '只收已发布章节的摘要，未发布章不进入读者已知', chapters: {} };
  for (const nn of L.listChapterDirs(root)) {
    if (!L.isPublished(ledger, nn)) continue;
    const s = L.readSummary(root, nn);
    if (!s.ok) continue;
    data.chapters[nn] = {
      title: L.chapterTitle(root, nn),
      '一句话剧情': s.fields['一句话剧情'] || '',
      '章末钩子': s.fields['章末钩子'] || '',
      '下章承诺': s.fields['下章承诺'] || ''
    };
  }
  return data;
}


const THEME_GENRE = { mohei: '都市', xuanzhi: '古言', tianmi: '甜宠', xuanyi: '悬疑', qingchun: '校园', nuanhui: '文艺', xianxia: '仙侠', xihuan: '西幻' };

function normTag(t) { return String(t || '').trim().replace(/^#+/, '').trim(); }

/** 从章节标题首句取一个可确认的长尾标签候选，只作建议，不进正文 HTML */
function chapterTagCandidate(root, nn) {
  const t = L.chapterTitle(root, nn) || '';
  const clause = t.split(/[，,。！？!?；;：:｜|]/)[0].replace(/[「」『』【】“”"'·\s]/g, '');
  const core = [...clause].slice(0, 12).join('');
  return core ? '#' + core : '';
}

/** 话题标签建议：固定 3 个加每章最多 1 个候选；平台后台手动添加，技能不注入正文 */
function buildTagSection(root, series, rows) {
  const lines = [];
  lines.push('## 话题标签建议（后台发布时手动添加，不写进正文 HTML）');
  lines.push('');
  lines.push('规则：每篇总数 3 至 5 个，推荐 3 个；只用与本章正文相符的长尾词，大词与无关热点不加。');
  lines.push('');
  const seo = (series && series.seo) || {};
  const configured = Array.isArray(seo.base_tags) ? seo.base_tags.map(normTag).filter(Boolean) : [];
  let baseTags = configured;
  if (!baseTags.length) {
    const book = series.book || '';
    const genre = THEME_GENRE[series.theme] || '小说';
    const kw = Array.isArray(seo.keywords) ? seo.keywords.map(normTag).filter(Boolean) : [];
    baseTags = [book + '小说', genre + '小说', kw[0] || (series.album_name || book)];
  }
  lines.push('### 固定标签（每章都加）');
  lines.push('');
  baseTags.forEach((t, i) => lines.push(`${i + 1}. #${t}`));
  if (!configured.length) lines.push('', '> 以上为自动建议，确认后写入 series.json 的 seo.base_tags 固定下来。');
  if (Array.isArray(seo.keywords) && seo.keywords.length) {
    lines.push('', '### 合集搜索关键词（用于合集名与简介，不是话题标签）', '');
    lines.push(seo.keywords.map(normTag).filter(Boolean).join('、'));
  }
  lines.push('', '### 本章可选长尾（每章最多 1 个，与本章正文不符则不加）', '');
  lines.push('| 章 | 候选标签 | 说明 |', '| --- | --- | --- |');
  for (const r of rows) lines.push(`| ${r.nn} | ${chapterTagCandidate(root, r.nn) || '（无）'} | 取章节标题首句，人工确认与正文相符后再用 |`);
  lines.push('');
  return lines;
}

function buildIndexHtml(series, rows, ledger) {
  const S = 'margin:0 0 14px 0;line-height:1.85;font-size:15px;color:#26282b;';
  const parts = [];
  parts.push(`<section style="margin:0 0 8px 0;line-height:1.4;"><span style="font-size:22px;font-weight:bold;color:#8c1f2b;">${esc(series.album_name)}</span></section>`);
  parts.push(`<section style="${S}"><span style="font-size:14px;color:#555;">${esc(series.album_intro)}</span></section>`);
  parts.push(`<section style="${S}"><span style="font-size:14px;color:#555;">${esc(series.update_policy || '不定期更新')} ｜ 共 ${series.total_chapters} 章</span></section>`);
  parts.push(`<section style="margin:18px 0 10px 0;border-top:1px solid #e6d5d8;line-height:1;font-size:0;"><span style="font-size:0;">&nbsp;</span></section>`);
  for (const r of rows) {
    if (r.published) {
      parts.push(`<section style="margin:0 0 10px 0;line-height:1.75;"><span style="font-size:14px;font-weight:bold;color:#26282b;">第${r.no}章 ${esc(r.title)}</span><br/><span style="font-size:13px;color:#666;">${esc(r.summary || '本章已发布')}</span></section>`);
    } else {
      parts.push(`<section style="margin:0 0 10px 0;line-height:1.75;"><span style="font-size:14px;font-weight:bold;color:#999;">第${r.no}章 ${esc(r.title || '待更新')}</span><br/><span style="font-size:13px;color:#999;">${esc(r.date ? '预计 ' + r.date + ' 更新' : '不定期更新，敬请期待')}</span></section>`);
    }
  }
  parts.push(`<section style="margin:18px 0 0 0;line-height:1.8;text-align:center;"><span style="font-size:12px;color:#999;">本页为合集目录，公众号合集内可直接查看全部章节</span></section>`);
  return `<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(series.album_name)} · 合集目录</title>
</head>
<body style="margin:0;padding:20px;background:#ffffff;">
${parts.join('\n')}
</body>
</html>
`;
}

function cmdIndex(root) {
  const res = L.loadSeries(root);
  if (!res.exists) { console.log('未找到 series.json，不生成合集资料'); return 1; }
  if (!res.ok) { cmdCheck(root); return 1; }
  const series = res.series;
  const ledger = L.loadLedger(root);
  const dirs = L.listChapterDirs(root);
  const nextInfo = L.nextPending(root, series, ledger);
  const dates = (series.schedule && Array.isArray(series.schedule.dates)) ? series.schedule.dates : [];
  const today = new Date().toISOString().slice(0, 10);
  const upcoming = dates.filter(d => d >= today);
  const rows = [];
  for (const nn of dirs) {
    const pub = L.isPublished(ledger, nn);
    const s = L.readSummary(root, nn);
    const c = ledger.chapters[nn] || {};
    let date = c.scheduled_date || '';
    if (!pub && !date && nextInfo && nextInfo.nn === nn) date = upcoming[0] || '';
    rows.push({
      nn, no: parseInt(nn, 10),
      title: L.chapterTitle(root, nn),
      published: pub,
      summary: pub && s.ok ? s.fields['一句话剧情'] : '',
      summaryMissing: pub && !s.ok,
      date
    });
    if (pub && !s.ok) console.log(`WARN 已发布章 ${nn} 缺可用摘要，目录页只显示已发布：${s.errors[0]}`);
  }
  // 未发布章只允许出现标题与日期，摘要字段不读取
  const known = collectKnown(root, ledger);
  fs.writeFileSync(path.join(root, '读者已知.json'), JSON.stringify(known, null, 2) + '\n', 'utf8');

  const html = buildIndexHtml(series, rows, ledger);
  const val = V.validateHtml(html);
  if (val.errors.length) {
    for (const e of val.errors) console.log('FAIL 目录页合规：' + e);
    return 1;
  }
  fs.writeFileSync(path.join(root, '合集目录页.html'), html, 'utf8');

  const pubRows = rows.filter(r => r.published);
  const pendRows = rows.filter(r => !r.published);
  const md = [];
  md.push(`# 合集资料包｜${series.album_name}`);
  md.push('');
  md.push(`- 书名：${series.book}`);
  md.push(`- 合集名：${series.album_name}（上限 30 字，后台合集名用此字段）`);
  md.push(`- 合集简介：${series.album_intro}（上限 200 字，后台简介用此字段）`);
  md.push(`- 作者：${series.author || '（未填）'}`);
  md.push(`- 合集链接：${series.album_url || '（发布后把合集链接填回 series.json 的 album_url）'}`);
  md.push(`- 合集封面：发布目录/主页/主书封.jpg，后台合集封面取 2.35:1 或 1:1 裁切`);
  md.push(`- 总章数：${series.total_chapters} ｜ 已发布：${pubRows.length} ｜ 待发布：${pendRows.length}`);
  md.push(`- 更新说明：${series.update_policy || '不定期更新'}`);
  md.push(`- 下一章：${nextInfo ? `第${nextInfo.nn}章 ${nextInfo.title || ''}，${nextInfo.date ? nextInfo.date + ' 发布' : '不定期更新'}` : '全部已发布'}`);
  md.push(`- 章节数核对：目录 ${dirs.length} 个，配置 total_chapters ${series.total_chapters}`);
  md.push('');
  md.push('## 已发布章节');
  md.push('');
  if (!pubRows.length) md.push('（暂无）');
  else {
    md.push('| 章 | 标题 | 一句话剧情 | 发布日期 | 链接 | 合集已加入 |');
    md.push('| --- | --- | --- | --- | --- | --- |');
    for (const r of pubRows) {
      const c = ledger.chapters[r.nn] || {};
      md.push(`| ${r.nn} | ${r.title} | ${r.summary || '（缺摘要）'} | ${c.published_at || ''} | ${c.article_url || ''} | ${c.album_added ? '是' : '否'} |`);
    }
  }
  md.push('');
  md.push('## 待发布章节');
  md.push('');
  if (!pendRows.length) md.push('（暂无）');
  else {
    md.push('| 章 | 标题 | 计划日期 | 当前状态 |');
    md.push('| --- | --- | --- | --- |');
    for (const r of pendRows) md.push(`| ${r.no} | ${r.title || '待定'} | ${r.date || '不定期更新'} | ${L.stateOf(ledger, r.nn)} |`);
  }
  md.push('');
  md.push(...buildTagSection(root, series, rows));
  md.push('## 后台与工作台操作三步');
  md.push('');
  md.push('1. 后台「合集」新建或核对合集，名称与简介复制上面两行，封面用主书封裁切。');
  md.push('2. 复制 HTML 粘进后台，或用工作台浏览器推送，推送时勾选本合集（一本书一个合集）。');
  md.push('3. 发布后跑 `python scripts/ledger.py set <发布目录> --chapter NN --state published --url <链接> --album-added`，然后写 `章节摘要/NN.txt`。');
  fs.writeFileSync(path.join(root, '合集资料包.md'), md.join('\n') + '\n', 'utf8');

  console.log(`已生成 合集资料包.md（已发布 ${pubRows.length} 章，待发布 ${pendRows.length} 章）与 合集目录页.html（合规 ERROR ${val.errors.length}）`);
  console.log('已生成 读者已知.json，收录已发布章 ' + Object.keys(known.chapters).length + ' 个');
  return 0;
}

function cmdNext(root) {
  const res = L.loadSeries(root);
  if (!res.exists) { console.log('未找到 series.json'); return 1; }
  if (!res.ok) { cmdCheck(root); return 1; }
  const ledger = L.loadLedger(root);
  const n = L.nextPending(root, res.series, ledger);
  if (!n) { console.log('全部章节已发布，无下一章'); return 0; }
  console.log(`下一章：第${n.nn}章 ${n.title || ''}`);
  console.log(`应发日期：${n.date || '不定期更新'}`);
  if (n.date) {
    const diff = Math.round((new Date(n.date + 'T00:00:00') - new Date(new Date().toISOString().slice(0, 10) + 'T00:00:00')) / 86400000);
    console.log(diff > 0 ? `距今 ${diff} 天` : diff === 0 ? '今天到期，可手工推送' : `已过 ${-diff} 天，手工确认是否补发`);
  }
  return 0;
}

function main() {
  const [cmd, dir] = process.argv.slice(2);
  const root = readRoot(dir);
  if (cmd === 'check') process.exit(cmdCheck(root));
  if (cmd === 'index') process.exit(cmdIndex(root));
  if (cmd === 'next') process.exit(cmdNext(root));
  console.error('用法：node series_index.js check|index|next <发布目录>');
  process.exit(1);
}

main();

#!/usr/bin/env node
/**
 * review_report.js — 连载周报（只列数与差值，不下结论、不设阈值）
 * 数据：publish_ledger.json + 复盘回填.json（由 feedback_from_review.py 生成）
 * 用法：node review_report.js <发布目录> [--out 路径] [--selftest]
 */
'use strict';

const fs = require('fs');
const path = require('path');

function loadJson(p, fb) { try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch (e) { return fb; } }

function num(v) { return typeof v === 'number' && isFinite(v) ? v : null; }
function fmt(v, suffix) { return v === null || v === undefined ? '-' : v + (suffix || ''); }

function build(root) {
  const ledger = loadJson(path.join(root, 'publish_ledger.json'), { chapters: {} });
  const rev = loadJson(path.join(root, '复盘回填.json'), null);
  if (!rev || !Array.isArray(rev.chapters) || !rev.chapters.length) return { ok: false, reason: '无复盘回填数据，跳过' };

  const ledgerChapters = Object.keys(ledger.chapters || {}).sort();
  const byNo = {};
  const used = new Set();
  // 一级匹配：标题内带「第N章」
  for (const r of rev.chapters) {
    const m = /第\s*(\d+)\s*章/.exec(r.title || '');
    if (m) { byNo[String(m[1]).padStart(2, '0')] = r; used.add(r); }
  }
  // 二级匹配：复盘标题与台账章节标题相同或互相包含
  for (const r of rev.chapters) {
    if (used.has(r)) continue;
    const hit = ledgerChapters.find(nn => {
      if (byNo[nn]) return false;
      const lt = (ledger.chapters[nn] || {}).title || '';
      return lt && r.title && (lt === r.title || lt.includes(r.title) || r.title.includes(lt));
    });
    if (hit) { byNo[hit] = r; used.add(r); }
  }
  // 三级兜底：剩余复盘数据按发布日期顺序依次补给未匹配的已发布章
  const rest = rev.chapters.filter(r => !used.has(r)).sort((a, b) => String(a.date || '').localeCompare(String(b.date || '')));
  const unmatchedNn = ledgerChapters.filter(nn => !byNo[nn] && ['published', 'reviewed'].includes((ledger.chapters[nn] || {}).state));
  for (let i = 0; i < Math.min(rest.length, unmatchedNn.length); i++) byNo[unmatchedNn[i]] = rest[i];
  const chapters = ledgerChapters;
  const rows = [];
  for (const nn of chapters) {
    const c = ledger.chapters[nn] || {};
    if (!['published', 'reviewed'].includes(c.state)) continue;
    const r = byNo[nn] || {};
    rows.push({
      nn, title: c.title || r.title || '',
      read: num(r['阅读']), like: num(r['点赞']), love: num(r['喜欢']), comment: num(r['评论']),
      share: num(r['分享']), collect: num(r['收藏']), finish: num(r['完读率']),
      published: c.published_at || '', tags: Array.isArray(c.tags) ? c.tags : [], matched: Object.keys(r).length > 0
    });
  }
  if (!rows.length) return { ok: false, reason: '台账无已发布章，跳过' };

  const reads = rows.map(r => r.read).filter(v => v !== null);
  const finishes = rows.map(r => r.finish).filter(v => v !== null);
  const avg = xs => xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null;
  const meanRead = avg(reads), meanFinish = avg(finishes);
  for (let i = 0; i < rows.length; i++) {
    const r = rows[i];
    r.flags = [];
    if (i > 0 && r.read !== null && rows[i - 1].read !== null && r.read < rows[i - 1].read) {
      if (i > 1 && rows[i - 1].read !== null && rows[i - 2].read !== null && rows[i - 1].read < rows[i - 2].read) {
        r.flags.push('阅读连续两章下滑');
      }
    }
    if (r.finish !== null && meanFinish !== null && r.finish < meanFinish) r.flags.push('完读率低于均值');
    if (i > 0 && r.published && rows[i - 1].published) {
      const d = Math.round((new Date(r.published.replace(/-/g, '/')) - new Date(rows[i - 1].published.replace(/-/g, '/'))) / 86400000);
      r.interval = isFinite(d) ? d : null;
    } else r.interval = null;
    if (!r.matched) r.flags.push('未匹配到复盘数据');
  }

  const lines = [];
  lines.push(`# 连载周报｜${ledger.book || path.basename(root)}`);
  lines.push('');
  lines.push(`- 已发布章数：${rows.length}`);
  lines.push(`- 阅读：合计 ${reads.length ? reads.reduce((a, b) => a + b, 0) : '-'} ｜ 均值 ${meanRead === null ? '-' : meanRead.toFixed(1)}`);
  lines.push(`- 完读率均值：${meanFinish === null ? '-' : (meanFinish * 100).toFixed(1) + '%'}`);
  lines.push('- 规则：只列数与差值，不下结论、不设阈值');
  lines.push('');
  lines.push('| 章 | 标题 | 阅读 | 点赞 | 喜欢 | 留言 | 分享 | 收藏 | 完读率 | 标签 | 距上一章天数 | 提示 |');
  lines.push('| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |');
  for (const r of rows) {
    lines.push(`| ${r.nn} | ${r.title} | ${fmt(r.read)} | ${fmt(r.like)} | ${fmt(r.love)} | ${fmt(r.comment)} | ${fmt(r.share)} | ${fmt(r.collect)} | ${r.finish === null ? '-' : (r.finish * 100).toFixed(1) + '%'} | ${r.tags.length ? r.tags.map(t => '#' + t).join(' ') : '-'} | ${r.interval === null ? '-' : r.interval} | ${r.flags.join('；') || '-'} |`);
  }
  lines.push('');
  lines.push('## 差值');
  lines.push('');
  for (let i = 1; i < rows.length; i++) {
    const a = rows[i - 1], b = rows[i];
    if (a.read !== null && b.read !== null) lines.push(`- 第${b.nn}章较第${a.nn}章阅读 ${b.read - a.read >= 0 ? '+' : ''}${b.read - a.read}`);
    if (a.finish !== null && b.finish !== null) lines.push(`- 第${b.nn}章较第${a.nn}章完读率 ${((b.finish - a.finish) * 100).toFixed(1)} 个百分点`);
  }
  lines.push('');
  return { ok: true, text: lines.join('\n') };
}

function selftest() {
  const os = require('os');
  const root = fs.mkdtempSync(path.join(os.tmpdir(), 'review_report_selftest_'));
  const ledger = { book: '测试书', chapters: {
    '01': { state: 'published', title: '【书-第1章】起', published_at: '2026-12-01 10:00:00', tags: ['书名', '仙侠'] },
    '02': { state: 'published', title: '【书-第2章】承', published_at: '2026-12-04 10:00:00' },
    '03': { state: 'planned', title: '【书-第3章】转' }
  } };
  const rev = { chapters: [
    { title: '【书-第1章】起', '阅读': 100, '点赞': 5, '喜欢': 2, '评论': 1, '分享': 3, '收藏': 4, '完读率': 0.5 },
    { title: '【书-第2章】承', '阅读': 80, '点赞': 4, '喜欢': 2, '评论': 0, '分享': 2, '收藏': 3, '完读率': 0.3 }
  ] };
  fs.writeFileSync(path.join(root, 'publish_ledger.json'), JSON.stringify(ledger));
  fs.writeFileSync(path.join(root, '复盘回填.json'), JSON.stringify(rev));
  const r = build(root);
  if (!r.ok) throw new Error('应生成周报');
  const checks = [
    r.text.includes('| 02 |') && r.text.includes('| 01 |'),
    !r.text.includes('| 03 |'),
    r.text.includes('距上一章天数') && r.text.includes('| 3 |'),
    r.text.includes('完读率低于均值'),
    r.text.includes('较第01章阅读 -20'),
    r.text.includes('#书名 #仙侠') && r.text.includes('| 标签 |')
  ];
  if (checks.includes(false)) throw new Error('周报断言失败：' + JSON.stringify(checks));
  const empty = fs.mkdtempSync(path.join(os.tmpdir(), 'review_empty_'));
  if (build(empty).ok) throw new Error('无数据应跳过');
  console.log('[SELFTEST PASS] 周报行数、未发布章排除、发布间隔、均值标记、差值、无数据跳过 全过');
}

function main() {
  const args = process.argv.slice(2);
  if (args.includes('--selftest')) { selftest(); return; }
  const rootArg = args.find(a => !a.startsWith('--'));
  if (!rootArg) { console.error('用法：node review_report.js <发布目录> [--out 路径] [--selftest]'); process.exit(1); }
  const root = path.resolve(rootArg);
  const r = build(root);
  if (!r.ok) { console.log(r.reason); process.exit(0); }
  const i = args.indexOf('--out');
  const out = i >= 0 ? args[i + 1] : path.join(root, '连载周报.md');
  fs.writeFileSync(out, r.text, 'utf8');
  console.log('已写入 ' + out);
}
main();

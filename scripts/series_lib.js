#!/usr/bin/env node
/**
 * series_lib.js — 连载合集共享数据层（纯函数，不联网）
 * 读取与校验 series.json、publish_ledger.json、章节摘要/NN.txt
 * 供 series_index.js、preflight.js、build_article_html.js 共用，口径单点定义
 */
'use strict';

const fs = require('fs');
const path = require('path');

const STATES = ['planned', 'generated', 'draft', 'published', 'reviewed'];
const SUMMARY_FIELDS = ['一句话剧情', '人物变化', '道具变化', '章末钩子', '下章承诺'];
// 与 gate_text_quality.py 的 T1 剧透词表保持一致，只拦固定句式，避免误伤正常叙事
const SPOILERS = ['我却拉住他', '我却拉住她说', '我喜欢你好久了', '我找你好久了', '他喜欢你好久了'];
const SUMMARY_MAX = 200;
const STORY_MAX = 60;
const TITLE_COPY_MAX = 64;
const TITLE_API_MAX = 32;
const TITLE_WARN_COPY = 44;
// 合集名后台硬上限 30 字；章节场景标题推荐区 15 至 22 字，仅提示不阻断
const ALBUM_NAME_MAX = 30;
const CHAPTER_TITLE_MIN = 15;
const CHAPTER_TITLE_RECOMMEND = 22;
const CHAPTER_TITLE_WARN = 26;
const DIGEST_MAX = 120;
const CONTENT_MAX_CHARS = 20000;
const CONTENT_MAX_BYTES = 1024 * 1024;

function readJson(p, fallback) {
  try { return JSON.parse(fs.readFileSync(p, 'utf8')); } catch (e) { return fallback; }
}

function isDateStr(s) {
  if (!/^\d{4}-\d{2}-\d{2}$/.test(String(s || ''))) return false;
  const [y, m, d] = s.split('-').map(Number);
  const dt = new Date(Date.UTC(y, m - 1, d));
  return dt.getUTCFullYear() === y && dt.getUTCMonth() === m - 1 && dt.getUTCDate() === d;
}

function listChapterDirs(root) {
  try {
    return fs.readdirSync(root).filter(d => /^\d{2,3}$/.test(d) && fs.statSync(path.join(root, d)).isDirectory()).sort();
  } catch (e) { return []; }
}

function chapterTitle(root, nn) {
  try {
    const hit = fs.readdirSync(root)
      .filter(f => f.endsWith('.txt') && new RegExp('^' + nn + '\\s').test(f))
      .sort()[0];
    if (hit) return hit.replace(/^\d+\s*/, '').replace(/\.txt$/i, '').trim();
  } catch (e) { /* ignore */ }
  return '';
}

/** 规整 nav：缺省关闭；true 表示全开；对象可逐项关闭 */
function normalizeNav(nav) {
  if (nav === true) return { enabled: true, prev: true, next: true, index: true, follow: true };
  if (nav && typeof nav === 'object') {
    if (nav.enabled === false) return { enabled: false, prev: false, next: false, index: false, follow: false };
    return {
      enabled: true,
      prev: nav.prev !== false,
      next: nav.next !== false,
      index: nav.index !== false,
      follow: nav.follow !== false
    };
  }
  return { enabled: false, prev: false, next: false, index: false, follow: false };
}

function validateSeries(obj) {
  const errors = [], warns = [];
  if (!obj || typeof obj !== 'object' || Array.isArray(obj)) return { ok: false, errors: ['series.json 不是合法对象'], warns };
  if (!obj.book || typeof obj.book !== 'string') errors.push('缺 book 书名');
  if (!obj.album_name) errors.push('缺 album_name 合集名');
  else {
    const an = String(obj.album_name);
    const anLen = [...an].length;
    if (anLen > ALBUM_NAME_MAX) errors.push(`album_name 超 ${ALBUM_NAME_MAX} 字（后台合集名上限）：${anLen} 字`);
    // A1 合集名长度：去空白计字符，过短提示
    else if ([...an.replace(/\s+/g, '')].length < 6) warns.push(`album_name 仅 ${[...an.replace(/\s+/g, '')].length} 字，合集名建议 6 至 ${ALBUM_NAME_MAX} 字，避免空泛`);
    // A2 实体：须含具体人名、道具、身份，空泛词开头提示
    const VAGUE_START = /^(关于|那些|一个|她的|他的|你的|我们)/;
    const ENTITY = /[A-Za-z0-9]|老板|业主|校霸|保安|师姐|先生|夫人|大人|婆婆|姑娘|皇上|王爷|将军|老师|医生|同桌|学长|学弟|公主|太子|世子|公子|姑娘|项链|戒指|手表|红眼|离婚|和离|重生|穿书|白月光|前夫|前男友|校花|校草|她|他|倒数第一|第一/;
    if (VAGUE_START.test(an) && !ENTITY.test(an)) warns.push('album_name 以空泛词开头且无具体实体（人名、道具、身份），点击力弱');
    else if (!ENTITY.test(an)) warns.push('album_name 未含具体实体（人名、道具、身份），建议用可指认的人或物替代抽象词');
    // A3 前 8 字：须有冲突或悬念，避免纯标题式陈述
    const head8 = [...an].slice(0, 8).join('');
    if (!/[？?！!，,、：:｜|]/.test(head8) && !/(谁|为什么|怎么|竟|却|被|让|只|就|才|原来|到底|结果|不该|不能|认出了|红了眼|怎么办)/.test(head8)) {
      warns.push('album_name 前 8 字未见冲突词或疑问，列表首屏辨识度低：' + head8);
    }
    // A4 与书名撞名
    if (obj.book && String(obj.book).trim() === an.trim()) warns.push('album_name 与 book 书名完全相同，合集名建议另起，承担出处分担');
  }
  if (!obj.album_intro) errors.push('缺 album_intro 合集简介');
  else if ([...String(obj.album_intro)].length > 200) errors.push(`album_intro 超 200 字（后台合集简介上限）：${[...String(obj.album_intro)].length} 字`);
  if (!Number.isInteger(obj.total_chapters) || obj.total_chapters <= 0) errors.push('total_chapters 须为正整数');
  if (obj.author && [...String(obj.author)].length > 16) warns.push('author 超 16 字，草稿 API 路线会拒收（粘贴路线不影响）');
  if (obj.update_policy && [...String(obj.update_policy)].length > 60) warns.push('update_policy 超 60 字，章末导航会偏长');
  if (obj.route && !['copy', 'api'].includes(obj.route)) errors.push('route 只能为 copy 或 api');
  if (obj.schedule !== undefined) {
    const sc = obj.schedule;
    if (!sc || typeof sc !== 'object') errors.push('schedule 须为对象');
    else if (sc.dates !== undefined) {
      if (!Array.isArray(sc.dates)) errors.push('schedule.dates 须为数组');
      else {
        let prev = '';
        for (const d of sc.dates) {
          if (!isDateStr(d)) { errors.push(`schedule.dates 日期格式错误：${d}（需 YYYY-MM-DD）`); continue; }
          if (prev && d <= prev) errors.push(`schedule.dates 须严格递增且不重复：${prev} 后出现 ${d}`);
          prev = d;
        }
      }
    }
  }
  if (obj.nav !== undefined && typeof obj.nav !== 'boolean' && (typeof obj.nav !== 'object' || Array.isArray(obj.nav))) {
    errors.push('nav 须为布尔值或对象');
  }
  // seo 段：话题标签与搜索关键词，缺省不报错，配置后按规则校验
  if (obj.seo !== undefined) {
    const seo = obj.seo;
    if (!seo || typeof seo !== 'object' || Array.isArray(seo)) {
      errors.push('seo 须为对象');
    } else {
      if (seo.base_tags !== undefined) {
        if (!Array.isArray(seo.base_tags)) errors.push('seo.base_tags 须为数组');
        else {
          const tags = seo.base_tags.map(x => String(x || '').trim().replace(/^#+/, '')).filter(Boolean);
          if (tags.length > 5) errors.push(`seo.base_tags ${tags.length} 个，超平台上限 5 个`);
          else if (tags.length > 3) warns.push(`seo.base_tags ${tags.length} 个，官方建议 1 至 3 个`);
          if (new Set(tags).size !== tags.length) warns.push('seo.base_tags 有重复标签');
          for (const t of tags) if ([...t].length < 2) warns.push('seo.base_tags 出现过短标签：' + t);
        }
      }
      if (seo.keywords !== undefined) {
        if (!Array.isArray(seo.keywords)) errors.push('seo.keywords 须为数组');
        else {
          const kws = seo.keywords.map(x => String(x || '').trim()).filter(Boolean);
          const pool = String(obj.album_name || '') + ' ' + String(obj.album_intro || '');
          if (kws.length && !kws.some(k => pool.includes(k))) warns.push('合集名与合集简介均未出现 seo.keywords 中的任何词');
        }
      }
    }
  }
  return { ok: errors.length === 0, errors, warns };
}

function loadSeries(root) {
  const p = path.join(root, 'series.json');
  if (!fs.existsSync(p)) return { exists: false, series: null, errors: [], warns: [], nav: normalizeNav(false) };
  const obj = readJson(p, null);
  if (obj === null) return { exists: true, series: null, errors: ['series.json 解析失败'], warns: [], nav: normalizeNav(false) };
  const v = validateSeries(obj);
  const dirs = listChapterDirs(root);
  if (v.ok && dirs.length > obj.total_chapters) v.errors.push(`实际章节目录 ${dirs.length} 个，多于 total_chapters ${obj.total_chapters}`);
  if (v.ok && dirs.length < obj.total_chapters) v.warns.push(`章节目录 ${dirs.length} 个，少于 total_chapters ${obj.total_chapters}（未生成章节可后补）`);
  return Object.assign({ exists: true, series: obj, nav: normalizeNav(obj.nav) }, v, { ok: v.errors.length === 0 });
}

function parseSummary(text) {
  const fields = {};
  const extra = [];
  for (const line of String(text || '').split(/\r?\n/)) {
    const s = line.trim();
    if (!s) continue;
    const m = /^([^:：]+)[:：]\s*(.*)$/.exec(s);
    if (m && SUMMARY_FIELDS.includes(m[1].trim())) fields[m[1].trim()] = m[2].trim();
    else extra.push(s);
  }
  return { fields, extra };
}

/** 读并校验单章摘要，返回 {exists, ok, errors, warns, fields, raw} */
function readSummary(root, nn) {
  const p = path.join(root, '章节摘要', nn + '.txt');
  if (!fs.existsSync(p)) return { exists: false, ok: false, errors: ['缺少 章节摘要/' + nn + '.txt'], warns: [], fields: {}, raw: '' };
  const raw = fs.readFileSync(p, 'utf8');
  const { fields, extra } = parseSummary(raw);
  const errors = [], warns = [];
  for (const f of ['一句话剧情', '章末钩子']) {
    if (!fields[f] || fields[f] === '无') errors.push(`摘要缺必填字段「${f}」`);
  }
  const total = [...raw.replace(/\s+/g, '')].length;
  if (total > SUMMARY_MAX) errors.push(`摘要总字数 ${total} 超限 ${SUMMARY_MAX}`);
  if (fields['一句话剧情'] && [...fields['一句话剧情']].length > STORY_MAX) warns.push(`一句话剧情超 60 字：${[...fields['一句话剧情']].length} 字`);
  for (const w of SPOILERS) if (raw.includes(w)) errors.push('摘要含剧透句式：' + w);
  if (extra.length) warns.push('摘要含未识别行 ' + extra.length + ' 行（字段须用 一句话剧情/人物变化/道具变化/章末钩子/下章承诺）');
  return { exists: true, ok: errors.length === 0, errors, warns, fields, raw };
}

function loadLedger(root) {
  const p = path.join(root, 'publish_ledger.json');
  const obj = readJson(p, null);
  if (!obj || typeof obj !== 'object') return { exists: false, book: '', chapters: {} };
  if (!obj.chapters || typeof obj.chapters !== 'object') return { exists: true, book: obj.book || '', chapters: {} };
  return { exists: true, book: obj.book || '', chapters: obj.chapters };
}

function stateOf(ledger, nn) {
  const c = (ledger && ledger.chapters && ledger.chapters[nn]) || null;
  return c && STATES.includes(c.state) ? c.state : 'planned';
}

function isPublished(ledger, nn) {
  const s = stateOf(ledger, nn);
  return s === 'published' || s === 'reviewed';
}

/** 下一章待发：目录存在且状态未到 published。返回 {nn, title, date} */
function nextPending(root, series, ledger) {
  const dirs = listChapterDirs(root);
  const nn = dirs.find(d => !isPublished(ledger, d));
  if (!nn) return null;
  const c = (ledger.chapters && ledger.chapters[nn]) || {};
  let date = c.scheduled_date || '';
  if (!date) {
    const dates = (series && series.schedule && Array.isArray(series.schedule.dates)) ? series.schedule.dates : [];
    const today = new Date().toISOString().slice(0, 10);
    date = dates.find(d => d >= today) || '';
  }
  return { nn, title: chapterTitle(root, nn), date };
}

function sha256(text) {
  return require('crypto').createHash('sha256').update(text, 'utf8').digest('hex');
}

module.exports = {
  STATES, SUMMARY_FIELDS, SPOILERS,
  SUMMARY_MAX, STORY_MAX, TITLE_COPY_MAX, TITLE_API_MAX, TITLE_WARN_COPY,
  ALBUM_NAME_MAX, CHAPTER_TITLE_MIN, CHAPTER_TITLE_RECOMMEND, CHAPTER_TITLE_WARN,
  DIGEST_MAX, CONTENT_MAX_CHARS, CONTENT_MAX_BYTES,
  readJson, isDateStr, listChapterDirs, chapterTitle, normalizeNav,
  validateSeries, loadSeries, parseSummary, readSummary, loadLedger,
  stateOf, isPublished, nextPending, sha256
};

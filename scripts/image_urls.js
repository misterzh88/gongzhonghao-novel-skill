#!/usr/bin/env node
/**
 * image_urls.js — 外链表增量合并
 * 输入：_uploads.jsonl（每行一条上传返回）+ 已有 image-urls.json
 * 输出：image-urls.json（键 NN/文件名，值公网直链）
 * 已存在条目保留，同名条目用新链接覆盖
 *
 * 用法：node image_urls.js <发布目录> <上传结果.jsonl...>
 */
'use strict';

const fs = require('fs');
const path = require('path');

const PATH_KEYS = ['path', 'filename', 'name', 'file_name', 'file', 'key', 'objectKey'];
const URL_KEYS = ['uri', 'url', 'link', 'public_url', 'publicUrl', 'download_url', 'src'];

function pick(obj, keys) {
  for (const k of keys) {
    if (obj[k] != null && obj[k] !== '') return String(obj[k]);
  }
  return '';
}

/** 从各种路径形态里抽取 NN/文件名 */
function normalizePath(raw) {
  let s = String(raw || '').replace(/\\/g, '/');
  // 取最后一个 NN/文件名 形态（NN 为数字目录）
  const m = s.match(/(\d+\/[^/]+\.(?:jpe?g|png))/i);
  if (m) return m[1];
  const base = s.split('/').pop();
  if (/\.(jpe?g|png)$/i.test(base)) return base;
  return '';
}

function loadExisting(p) {
  if (!fs.existsSync(p)) return {};
  try { return JSON.parse(fs.readFileSync(p, 'utf8')); }
  catch (e) { console.error('[WARN] 已有 image-urls.json 解析失败，将重建：' + e.message); return {}; }
}

function main() {
  const argv = process.argv.slice(2);
  if (argv.length < 2) {
    console.error('用法：node image_urls.js <发布目录> <上传结果.jsonl...>');
    process.exit(1);
  }
  const root = path.resolve(argv[0]);
  const files = argv.slice(1);
  const outPath = path.join(root, 'image-urls.json');
  const table = loadExisting(outPath);
  let added = 0, updated = 0, skipped = 0;

  for (const f of files) {
    if (!fs.existsSync(f)) { console.error('[WARN] 文件不存在：' + f); continue; }
    const lines = fs.readFileSync(f, 'utf8').split(/\r?\n/).filter(x => x.trim());
    for (let i = 0; i < lines.length; i++) {
      const line = lines[i].trim();
      let obj;
      try { obj = JSON.parse(line); }
      catch (e) {
        // 兼容 "path url" 或 "path\turl" 纯文本
        const parts = line.split(/\s+/);
        if (parts.length >= 2) obj = { path: parts[0], uri: parts[1] };
        else { console.error(`[WARN] 无法解析 ${f}:${i + 1}：${line}`); skipped++; continue; }
      }
      // 兼容数组包裹
      if (Array.isArray(obj)) {
        for (const item of obj) processItem(item);
        continue;
      }
      processItem(obj);
    }
  }

  function processItem(obj) {
    const rawPath = pick(obj, PATH_KEYS);
    const rawUrl = pick(obj, URL_KEYS);
    const key = normalizePath(rawPath);
    if (!key || !rawUrl) {
      console.error('[WARN] 缺少路径或直链字段，原文：' + JSON.stringify(obj));
      skipped++;
      return;
    }
    if (!/^https:\/\//i.test(rawUrl)) {
      console.error(`[WARN] 直链非 https，跳过：${key} -> ${rawUrl}`);
      skipped++;
      return;
    }
    if (table[key] && table[key] !== rawUrl) updated++;
    else if (!table[key]) added++;
    table[key] = rawUrl;
  }

  // 稳定排序输出
  const ordered = {};
  Object.keys(table).sort().forEach(k => { ordered[k] = table[k]; });
  fs.writeFileSync(outPath, JSON.stringify(ordered, null, 2) + '\n', 'utf8');
  console.log(`image-urls.json：新增 ${added} | 覆盖 ${updated} | 跳过 ${skipped} | 现有条目 ${Object.keys(ordered).length}`);
  if (skipped) process.exitCode = 1;
}

if (require.main === module) main();
module.exports = { normalizePath, pick };

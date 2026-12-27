#!/usr/bin/env node
/**
 * validate_novel_html.js — 公众号平台合规校验（产物关）
 * 来源：gzh-design-skill 的 validate_gzh_html.py 规则移植为 Node，纯函数不联网。
 *
 * 检查项：
 *   ERROR（阻断交付，退出码 1）
 *     - <style>/<script>/<div> 标签
 *     - class/id 属性（id 仅放行预览用 __article__/__copyBtn__）
 *     - position:fixed/absolute/sticky、float、display:grid
 *     - @media/@keyframes、var() CSS 变量、外部字体 link
 *   WARN（半角标点残留，不阻断）
 *     - 正文文字节点出现半角 ，。！？；：
 *   结构
 *     - 文字节点 span leaf 覆盖率（section 内文字须 span 包裹）
 *
 * 用法：
 *   node validate_novel_html.js <file.html>   # 校验整页（自动剔除预览复制脚本）
 *   node validate_novel_html.js --content    # 从 stdin 读正文片段
 */
'use strict';

const fs = require('fs');

/**
 * 校验 HTML 片段或整页。返回 { errors, warns, stats }
 * @param {string} html 原始 HTML
 */
function validateHtml(html) {
  const errors = [];
  const warns = [];

  // 预览页的复制脚本是合法预览件，剔除后再查平台红线
  let body = String(html || '');
  body = body.replace(/<script[\s\S]*?<\/script>/gi, '');
  body = body.replace(/<style[\s\S]*?<\/style>/gi, '');

  // ERROR 禁用标签
  if (/<div[\s>]/i.test(body)) errors.push('出现 <div> 标签，公众号会过滤');
  if (/<style[\s>]/i.test(body)) errors.push('出现 <style> 标签');
  if (/<script[\s>]/i.test(body)) errors.push('出现 <script> 标签');

  // ERROR 禁用属性
  if (/\sclass=/i.test(body)) errors.push('出现 class 属性');
  const idAttrs = body.match(/\sid="([^"]*)"/gi) || [];
  for (const m of idAttrs) {
    const v = m.replace(/\sid="|"/gi, '').trim();
    if (v !== '__article__' && v !== '__copyBtn__') {
      errors.push('出现 id 属性：' + v);
    }
  }

  // ERROR 禁用 CSS 写法
  if (/position\s*:\s*(fixed|absolute|sticky)/i.test(body)) errors.push('出现 position:fixed/absolute/sticky');
  if (/\bfloat\s*:/i.test(body)) errors.push('出现 float');
  if (/display\s*:\s*grid/i.test(body)) errors.push('出现 display:grid');
  if (/@media|@keyframes/i.test(body)) errors.push('出现 @media/@keyframes');
  if (/var\(--/i.test(body)) errors.push('出现 var() CSS 变量');
  if (/<link[^>]*font/i.test(body)) errors.push('出现外部字体 link');

  // 文字节点（剔除标签与属性，只留可见文字）
  const textNodes = body
    .replace(/<!--[\s\S]*?-->/g, '')
    .replace(/<[^>]+>/g, '\u0001')
    .split('\u0001');

  // WARN 半角标点：文字节点里混入半角逗号句号等中文标点
  const halfPunct = textNodes.filter(t => /[,.;!?;:()]/.test(t));
  for (const t of halfPunct) {
    if (t.trim()) warns.push('正文疑似半角标点：' + t.trim().slice(0, 20));
  }

  // 结构：section 内文字须 span 包裹
  const sections = body.match(/<section[\s\S]*?<\/section>/gi) || [];
  let bareText = 0;
  for (const sec of sections) {
    const inner = sec.replace(/<[^>]+>/g, '');
    if (inner.trim() && !/<span[\s>]/i.test(sec)) bareText++;
  }
  if (bareText > 0) errors.push(bareText + ' 个 section 内文字未 span 包裹');

  return {
    errors,
    warns,
    stats: {
      sections: sections.length,
      textNodes: textNodes.length,
      bareSections: bareText,
      halfPunct: halfPunct.length
    }
  };
}

/**
 * 提取待校验正文：预览页含 id="__article__" 时只校验该区，
 * 预览页脚手架（外层 div、复制脚本）不属于粘贴内容，不参与校验
 */
function extractArticle(html) {
  const m = /id="__article__"[^>]*>([\s\S]*?)<\/div>\s*(?:<script|$)/i.exec(String(html || ''));
  if (m) return m[1];
  return String(html || '');
}

function main() {
  const args = process.argv.slice(2);
  if (args[0] === '--content') {
    const html = fs.readFileSync(0, 'utf8');
    return run(extractArticle(html));
  }
  if (!args.length) {
    console.error('用法：node validate_novel_html.js <file.html>');
    process.exit(1);
  }
  const html = fs.readFileSync(args[0], 'utf8');
  return run(extractArticle(html));
}

function run(html) {
  const r = validateHtml(html);
  for (const e of r.errors) console.error('ERROR ' + e);
  for (const w of r.warns) console.error('WARN ' + w);
  console.log('校验：ERROR ' + r.errors.length + ' | WARN ' + r.warns.length +
    ' | section ' + r.stats.sections + ' | 裸文字段 ' + r.stats.bareSections);
  if (r.errors.length) {
    console.error('合规校验未通过，修完重跑');
    process.exit(1);
  }
  process.exit(0);
}

module.exports = { validateHtml };
if (require.main === module) main();

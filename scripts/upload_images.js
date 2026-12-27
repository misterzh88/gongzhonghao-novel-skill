#!/usr/bin/env node
/**
 * upload_images.js — 固定图床上传（默认 s.ee，SM.MS 已于 2026-02 并入 S.EE）
 * 把一个发布目录下全部 NN/*.jpg 上传到图床，逐行输出 _uploads.jsonl
 * 每行结构 { "path": "01/00-章节封面.jpg", "uri": "https://...", "source": "s.ee" }
 * 供 image_urls.js 消费生成 image-urls.json
 *
 * 端点优先级（2026-12-13 核对 s.ee 官方兼容文档）：
 *   1. --host 显式指定
 *   2. https://s.ee/api/v1/file/upload   （现官网，SM.MS 兼容接口）
 *   3. https://sm.ms/api/v2/upload       （旧端点，存续期未明确，作兜底）
 * 令牌头：s.ee 用 Authorization: Bearer <令牌>；sm.ms v2 用裸令牌，脚本按端点自动区分
 *
 * 纯 Node 内置 https，无第三方依赖，不调用模型，不消耗推理资源
 *
 * 用法：
 *   SMMS_TOKEN=xxx node upload_images.js <发布目录>
 *   node upload_images.js <发布目录> --token xxx --dir 01
 *   node upload_images.js <发布目录> --host https://s.ee/api/v1/file/upload --token xxx
 *   node upload_images.js <发布目录> --verify-only   （只校验已有直链 200 与 image/*）
 */
'use strict';

const fs = require('fs');
const path = require('path');
const https = require('https');

const API_HOSTS = ['https://s.ee/api/v1/file/upload', 'https://sm.ms/api/v2/upload'];

function parseArgs(argv) {
  const a = { root: null, token: process.env.SMMS_TOKEN || '', dir: null, verifyOnly: false, out: null, host: null };
  for (let i = 0; i < argv.length; i++) {
    const x = argv[i];
    if (x === '--token') a.token = argv[++i];
    else if (x === '--dir') a.dir = argv[++i];
    else if (x === '--verify-only') a.verifyOnly = true;
    else if (x === '--out') a.out = argv[++i];
    else if (x === '--host') a.host = argv[++i];
    else if (!x.startsWith('--') && !a.root) a.root = x;
  }
  return a;
}

function collectImages(root, onlyDir) {
  const dirs = onlyDir ? [onlyDir] : fs.readdirSync(root).filter(d => /^\d+$/.test(d) && fs.statSync(path.join(root, d)).isDirectory()).sort();
  const files = [];
  for (const d of dirs) {
    const dp = path.join(root, d);
    if (!fs.existsSync(dp)) continue;
    fs.readdirSync(dp)
      .filter(f => /\.(jpe?g|png)$/i.test(f))
      .sort()
      .forEach(f => files.push({ rel: `${d}/${f}`, abs: path.join(dp, f) }));
  }
  return files;
}

function postUpload(filePath, token, api) {
  return new Promise((resolve, reject) => {
    const boundary = '----wxnovel' + Date.now();
    const fname = path.basename(filePath);
    const head = Buffer.from(
      `--${boundary}\r\nContent-Disposition: form-data; name="smfile"; filename="${fname}"\r\n` +
      `Content-Type: application/octet-stream\r\n\r\n`
    );
    const tail = Buffer.from(`\r\n--${boundary}--\r\n`);
    const body = Buffer.concat([head, fs.readFileSync(filePath), tail]);
    const headers = {
      'Content-Type': `multipart/form-data; boundary=${boundary}`,
      'Content-Length': body.length,
      'User-Agent': 'wx-novel-uploader/1.0'
    };
    if (token) {
      const t = String(token).trim().replace(/^Bearer\s+/i, '');
      // s.ee 官方文档要求 Bearer 前缀；sm.ms v2 用裸令牌，按端点区分
      const isSee = /(^|\.)s\.ee$/i.test(new URL(api).hostname);
      headers['Authorization'] = isSee ? ('Bearer ' + t) : t;
    }
    const req = https.request(api, { method: 'POST', headers }, res => {
      let data = '';
      res.on('data', c => data += c);
      res.on('end', () => {
        try {
          const j = JSON.parse(data);
          // s.ee 成功响应 code 为数字 200；sm.ms v2 为字符串 "success"
          const ok = j.code === 200 || j.code === 'success' || j.success === true;
          if (ok && j.data && j.data.url) {
            return resolve({ url: j.data.url, delete: j.data.delete || '' });
          }
          if (j.code === 'image_repeated' && j.images) {
            return resolve({ url: j.images, delete: '' });
          }
          const err = new Error(`上传返回异常：${data.slice(0, 200)}`);
          err.statusCode = res.statusCode;
          reject(err);
        } catch (e) { reject(new Error(`解析失败：${data.slice(0, 200)}`)); }
      });
    });
    req.on('error', reject);
    req.setTimeout(30000, () => req.destroy(new Error('上传超时')));
    req.write(body);
    req.end();
  });
}

async function postUploadWithFallback(filePath, token, hostOverride) {
  const hosts = hostOverride ? [hostOverride] : API_HOSTS;
  let lastErr = null;
  for (const api of hosts) {
    try {
      const r = await postUpload(filePath, token, api);
      return { ...r, source: new URL(api).host };
    } catch (e) {
      lastErr = e;
      // 图片重复属确定性结果，直接抛出，不换端点重试
      if (String(e.message).includes('image_repeated')) throw e;
    }
  }
  throw lastErr || new Error('全部端点失败');
}

function verifyUrl(url) {
  return new Promise(resolve => {
    const lib = url.startsWith('https:') ? https : require('http');
    const req = lib.get(url, { headers: { 'User-Agent': 'wx-novel-verify/1.0' } }, res => {
      const ct = res.headers['content-type'] || '';
      res.resume();
      resolve({ status: res.statusCode, ct, ok: res.statusCode === 200 && /^image\//.test(ct) });
    });
    req.on('error', e => resolve({ status: 0, ct: '', ok: false, err: e.message }));
    req.setTimeout(15000, () => req.destroy(new Error('verify timeout')));
  });
}

async function main() {
  const a = parseArgs(process.argv.slice(2));
  if (!a.root) {
    console.error('用法：node upload_images.js <发布目录> [--token XXX] [--dir 01] [--verify-only]');
    process.exit(1);
  }
  const root = path.resolve(a.root);
  const outFile = a.out || path.join(root, '_uploads.jsonl');

  if (a.verifyOnly) {
    const urlPath = path.join(root, 'image-urls.json');
    if (!fs.existsSync(urlPath)) { console.error('缺 image-urls.json'); process.exit(1); }
    const table = JSON.parse(fs.readFileSync(urlPath, 'utf8'));
    let bad = 0;
    for (const [k, v] of Object.entries(table)) {
      const r = await verifyUrl(v);
      console.log(`${r.ok ? 'OK  ' : 'FAIL'} ${k} | ${r.status} ${r.ct} | ${v}`);
      if (!r.ok) bad++;
    }
    console.log(`\n校验 ${Object.keys(table).length} 条 | 失败 ${bad}`);
    process.exitCode = bad ? 2 : 0;
    return;
  }

  if (!a.token) {
    console.error('缺图床 API Token。设置环境变量 SMMS_TOKEN，或用 --token 传入。');
    console.error('获取方式：登录 https://s.ee（SM.MS 已并入）→ 控制面板 → API Token → Generate Secret Token');
    process.exit(1);
  }

  const files = collectImages(root, a.dir);
  if (!files.length) { console.error('未找到 NN/ 下的图片'); process.exit(1); }
  const lines = [];
  let ok = 0, fail = 0;
  for (const f of files) {
    try {
      const r = await postUploadWithFallback(f.abs, a.token, a.host);
      const line = JSON.stringify({ path: f.rel, uri: r.url, source: r.source });
      lines.push(line);
      console.log(`OK   ${f.rel} -> ${r.url}`);
      ok++;
    } catch (e) {
      console.error(`FAIL ${f.rel} | ${e.message}`);
      fail++;
    }
  }
  fs.appendFileSync(outFile, lines.join('\n') + (lines.length ? '\n' : ''), 'utf8');
  console.log(`\n上传成功 ${ok} | 失败 ${fail} | 已追加 ${outFile}`);
  console.log('下一步：node image_urls.js ' + root + ' "' + outFile + '"');
  if (fail) process.exitCode = 2;
}

if (require.main === module) main();
module.exports = { collectImages, postUpload, postUploadWithFallback, verifyUrl, API_HOSTS };

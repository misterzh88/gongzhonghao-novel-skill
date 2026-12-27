/**
 * wx_style.js — 公众号小说内置排版内核
 * 职责：内联样式、span leaf 包裹、主题色板（角色化）、切句归段、
 *       小说组件（章节标题/金句卡/对话/场景分隔）、全角标点规范、图片元素、复制按钮
 * 纯 Node，无第三方依赖，不联网、不出图
 *
 * 主题来源：doocs/md 的 CSS 变量体系 + gzh-design-skill 的色板角色分工。
 * 全篇承重色不超过 3 种（正文灰阶 + 主色 + 高亮色），彩色只做点缀。
 */
'use strict';

// 主题注册表：每套主题六角色色板 + 尺寸（按小说题材自动匹配，也可 --theme 显式指定）
// 主色只出现在锚点（章节标题/金句卡/下划线），全文 ≤5 处
const THEMES = {
  mohei: {
    name: '墨黑刊读',
    primary: '#8c1f2b',
    primaryLight: '#f8f2f2',
    border: '#e6d5d8',
    highlight: '#e8c34a',
    underline: '#c98a92',
    text: '#26282b',
    bg: '#ffffff',
    bodySize: '16px',
    lineHeight: '1.85',
    paraGap: '18',
    titleSize: '21px',
    tipSize: '13px',
    letterSpacing: '0.5px',
    titleStyle: 'ornament',
    sepMarker: '· ❖ ·',
    radius: '10px',
    fontFamily: "-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif",
    textIndent: '0'
  },
  nuanhui: {
    name: '暖灰文青',
    primary: '#3f5a78',
    primaryLight: '#f2f6fa',
    border: '#dce6ef',
    highlight: '#e5b567',
    underline: '#9fb3c8',
    text: '#33353a',
    bg: '#ffffff',
    bodySize: '16px',
    lineHeight: '1.85',
    paraGap: '18',
    titleSize: '21px',
    tipSize: '13px',
    letterSpacing: '0.5px',
    titleStyle: 'minimal',
    sepMarker: '···',
    radius: '8px',
    fontFamily: "'Songti SC','SimSun',serif",
    textIndent: '0'
  },
  xuanzhi: {
    name: '宣纸古言',
    primary: '#7a4a32',
    primaryLight: '#faf5ec',
    border: '#e8dcc8',
    highlight: '#c9a86a',
    underline: '#c8b294',
    text: '#2f2a24',
    bg: '#fffdf8',
    bodySize: '16px',
    lineHeight: '1.85',
    paraGap: '18',
    titleSize: '21px',
    tipSize: '13px',
    letterSpacing: '0.5px',
    titleStyle: 'classic',
    sepMarker: '❖',
    radius: '4px',
    fontFamily: "'Songti SC','SimSun',serif",
    textIndent: '2em'
  },
  tianmi: {
    name: '甜宠糖心',
    primary: '#c25a7a',
    primaryLight: '#fdf3f5',
    border: '#f2d7de',
    highlight: '#f0b7a4',
    underline: '#e3a7b8',
    text: '#2e2a2c',
    bg: '#ffffff',
    bodySize: '16px',
    lineHeight: '1.85',
    paraGap: '18',
    titleSize: '21px',
    tipSize: '13px',
    letterSpacing: '0.5px',
    titleStyle: 'heart',
    sepMarker: '♡',
    radius: '16px',
    fontFamily: "-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif",
    textIndent: '0'
  },
  xuanyi: {
    name: '悬疑暗涌',
    primary: '#3d4a5c',
    primaryLight: '#f2f4f7',
    border: '#d9e0e8',
    highlight: '#d9a441',
    underline: '#9aa7b8',
    text: '#23272e',
    bg: '#ffffff',
    bodySize: '16px',
    lineHeight: '1.85',
    paraGap: '18',
    titleSize: '21px',
    tipSize: '13px',
    letterSpacing: '0.5px',
    titleStyle: 'sharp',
    sepMarker: '——',
    radius: '2px',
    fontFamily: "-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif",
    textIndent: '0'
  },
  qingchun: {
    name: '校园清浅',
    primary: '#2f7d6d',
    primaryLight: '#f0f8f6',
    border: '#d3e8e2',
    highlight: '#f2c14e',
    underline: '#9ccfc4',
    text: '#26302e',
    bg: '#ffffff',
    bodySize: '16px',
    lineHeight: '1.85',
    paraGap: '18',
    titleSize: '21px',
    tipSize: '13px',
    letterSpacing: '0.5px',
    titleStyle: 'fresh',
    sepMarker: '· · ·',
    radius: '12px',
    fontFamily: "-apple-system,BlinkMacSystemFont,'PingFang SC','Microsoft YaHei',sans-serif",
    textIndent: '0'
  },
  xianxia: {
    name: '青岚仙侠',
    primary: '#356859',
    primaryLight: '#f1f7f5',
    border: '#d5e6e0',
    highlight: '#d9b86c',
    underline: '#8fc0b3',
    text: '#26302c',
    bg: '#fbfdfc',
    bodySize: '16px',
    lineHeight: '1.85',
    paraGap: '18',
    titleSize: '21px',
    tipSize: '13px',
    letterSpacing: '0.5px',
    titleStyle: 'cloud',
    sepMarker: '☁',
    radius: '6px',
    fontFamily: "'Songti SC','SimSun',serif",
    textIndent: '2em'
  },
  xihuan: {
    name: '星夜西幻',
    primary: '#5b3f72',
    primaryLight: '#f6f2fa',
    border: '#e4d9ee',
    highlight: '#d9a441',
    underline: '#a98bc4',
    text: '#2b2630',
    bg: '#fdfcff',
    bodySize: '16px',
    lineHeight: '1.85',
    paraGap: '18',
    titleSize: '21px',
    tipSize: '13px',
    letterSpacing: '0.5px',
    titleStyle: 'star',
    sepMarker: '✦',
    radius: '6px',
    fontFamily: "Georgia,'Times New Roman',serif",
    textIndent: '0'
  }
};

const DEFAULT_THEME = 'mohei';
let THEME = Object.assign({}, THEMES[DEFAULT_THEME]);

// 内联样式片段，禁止依赖 class
function buildStyles(t) {
  const indent = (t.textIndent && t.textIndent !== '0') ? `text-indent:${t.textIndent};` : '';
  return {
    section: `margin:0 0 ${t.paraGap}px 0;line-height:${t.lineHeight};font-size:${t.bodySize};color:${t.text};letter-spacing:${t.letterSpacing};text-align:justify;${indent}font-family:${t.fontFamily};`,
    span: `font-size:${t.bodySize};color:${t.text};line-height:${t.lineHeight};letter-spacing:${t.letterSpacing};font-family:${t.fontFamily};`,
    title: `margin:24px 0 ${t.paraGap}px 0;line-height:1.5;font-size:${t.titleSize};font-weight:bold;color:${t.text};letter-spacing:${t.letterSpacing};font-family:${t.fontFamily};`,
    titleSpan: `font-size:${t.titleSize};font-weight:bold;color:${t.text};letter-spacing:${t.letterSpacing};font-family:${t.fontFamily};`,
    hook: `color:${t.primary};`,
    tip: `margin:0 0 ${t.paraGap}px 0;font-size:${t.tipSize};color:${t.text};line-height:1.6;`,
    tipSpan: `font-size:${t.tipSize};color:${t.text};`,
    img: `width:100%;display:block;margin:20px 0;border:0;border-radius:8px;`,
    btn: `display:inline-block;padding:10px 22px;margin:12px 0;font-size:15px;color:${t.bg};background:${t.primary};border:0;border-radius:6px;cursor:pointer;`
  };
}

let S = buildStyles(THEME);

/** 切换主题，尺寸与样式随之重建（原地更新，保持导出引用稳定） */
function setTheme(name) {
  const t = THEMES[name];
  if (!t) return false;
  Object.assign(THEME, t);
  const ns = buildStyles(THEME);
  for (const k of Object.keys(S)) delete S[k];
  Object.assign(S, ns);
  return true;
}

/** 自定义主题：以 base 为底叠加 overrides（来自发布目录 主题.json），实现单本小说独立风格 */
function setCustomTheme(base, overrides) {
  const b = THEMES[base] || THEMES[DEFAULT_THEME];
  const ov = overrides || {};
  const extraKeys = Object.keys(ov).filter(k => k !== 'base' && k !== 'name');
  const name = ov.name || (extraKeys.length ? b.name + '·定制' : b.name);
  const t = Object.assign({}, b, ov, { name });
  Object.assign(THEME, t);
  const ns = buildStyles(THEME);
  for (const k of Object.keys(S)) delete S[k];
  Object.assign(S, ns);
  return true;
}

function esc(s) {
  return String(s == null ? '' : s)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;');
}

/**
 * 引号失衡修复：原稿偶发「未闭合、连续两个「只配一个」、孤立」无「。
 * 规则：深度已为1时再遇「先补」，结尾未闭合补」，孤立」直接丢弃。
 */
function fixQuotes(text) {
  const s = String(text == null ? '' : text);
  // 修复「」
  let out = '';
  let depth = 0;
  for (let i = 0; i < s.length; i++) {
    const ch = s[i];
    if (ch === '「') {
      if (depth === 1) out += '」';
      out += ch;
      depth = 1;
      continue;
    }
    if (ch === '」') {
      if (depth === 0) continue;
      out += ch;
      depth = 0;
      continue;
    }
    out += ch;
  }
  if (depth === 1) out += '」';
  // 修复『』
  let out2 = '';
  depth = 0;
  for (let i = 0; i < out.length; i++) {
    const ch = out[i];
    if (ch === '『') {
      if (depth === 1) out2 += '』';
      out2 += ch;
      depth = 1;
      continue;
    }
    if (ch === '』') {
      if (depth === 0) continue;
      out2 += ch;
      depth = 0;
      continue;
    }
    out2 += ch;
  }
  if (depth === 1) out2 += '』';
  return out2;
}

/**
 * 全角标点规范化（来源 gzh-design-skill）
 * 半角逗号句号等转全角，仅当紧邻中文字符时生效，保护英文与数字
 */
function normalizePunct(text) {
  return fixQuotes(String(text == null ? '' : text))
    .replace(/([\u4e00-\u9fff]),/g, '$1，')
    .replace(/,([\u4e00-\u9fff])/g, '，$1')
    .replace(/([\u4e00-\u9fff])\.(?!\d)/g, '$1。')
    .replace(/([\u4e00-\u9fff])!(?![\w])/g, '$1！')
    .replace(/([\u4e00-\u9fff])\?(?![\w])/g, '$1？')
    .replace(/([\u4e00-\u9fff]);/g, '$1；')
    .replace(/([\u4e00-\u9fff]):(?!\d)/g, '$1：')
    .replace(/([\u4e00-\u9fff])\(/g, '$1（')
    .replace(/\)([\u4e00-\u9fff])/g, '）$1');
}

/**
 * 切句归段：按 2-4 句、60-80 字拆段
 * 对话与钩子句单独成段，不重排顺序
 */
function splitParagraphs(text, opts) {
  return splitParagraphsWithMeta(text, opts).map(m => m.text);
}

/**
 * 从原始行提取原子单元：【弹幕】块整体保留，绝不在【】中间切分。
 * 处理未闭合【（到行尾或下一个【为止）和多余】（跳过）。
 * 其余按句号问号叹号断句。返回 [{ text, dialog, sep, danmu }]
 */
function extractUnits(line) {
  const units = [];
  let rest = line;
  // 逐个摘出【...】块（含内嵌标点，整体成单元）
  // 优先匹配完整【...】，再处理未闭合的【...（到行尾或下一个【）
  const re = /【[^】]*】|【[^】]*$/g;
  let last = 0;
  let m;
  while ((m = re.exec(rest)) !== null) {
    if (m.index > last) {
      // 弹幕块之间的叙述文本也清除多余】
      let narration = rest.slice(last, m.index).replace(/】/g, '');
      pushSentences(units, narration);
    }
    units.push({ text: m[0], dialog: false, sep: false, danmu: true });
    last = m.index + m[0].length;
  }
  if (last < rest.length) {
    // 剩余文本：去掉多余的孤立】（无匹配【的）
    let remaining = rest.slice(last);
    remaining = remaining.replace(/】/g, '');
    if (remaining.trim()) pushSentences(units, remaining);
  }
  return units;
}

/**
 * 引号感知断句：不在「」『』“”（）内部断句；
 * 闭合引号时若引号内以句末标点结束，则在闭合引号后断句。
 */
function splitSentences(text) {
  const out = [];
  let buf = '';
  let depth = 0;
  const openers = '「『“（‘';
  const closers = '」』”）’';
  for (let i = 0; i < text.length; i++) {
    const ch = text[i];
    buf += ch;
    if (ch === '"') {
      depth = depth === 0 ? 1 : Math.max(0, depth - 1);
      if (depth === 0) {
        const before = buf.slice(0, -1).replace(/[」』”’"]+$/, '');
        if (/[。！？!?]$/.test(before)) { out.push(buf.trim()); buf = ''; }
      }
      continue;
    }
    if (openers.includes(ch)) { depth = 1; continue; }
    if (closers.includes(ch)) {
      if (depth === 0) continue; // 原稿孤立闭合引号，忽略不拆句
      depth = 0;
      const before = buf.slice(0, -1).replace(/[」』”’"]+$/, '');
      if (/[。！？!?]$/.test(before)) { out.push(buf.trim()); buf = ''; }
      continue;
    }
    if (depth === 0 && '。！？!?'.includes(ch)) {
      out.push(buf.trim());
      buf = '';
    }
  }
  if (buf.trim()) out.push(buf.trim());
  return out.filter(Boolean);
}

/** 非弹幕文本按句断句，引号内标点不拆句，对话句标 dialog */
function pushSentences(units, text) {
  for (const p of splitSentences(text)) {
    if (!p) continue;
    const dialog = /^[「『“"‘]/.test(p);
    units.push({ text: p.trim(), dialog, sep: false, danmu: false });
  }
}

/**
 * 带元数据的切句归段：返回 { text, dialog, sep, danmu }
 * sep：原文以分隔符独占一行（· · · / *** / ——）时标记为场景分隔
 * danmu：【弹幕】块原子保留，绝不与叙述割裂
 */
function splitParagraphsWithMeta(text, opts) {
  opts = opts || {};
  const minLen = opts.minLen || 60;
  const maxLen = opts.maxLen || 80;
  const minSent = opts.minSent || 2;
  const maxSent = opts.maxSent || 4;

  const rawLines = String(text || '').split(/\r?\n/).map(x => x.trim()).filter(Boolean);
  const sentences = [];
  for (const line of rawLines) {
    if (/^[·・…—\-*＿\s]{3,}$/.test(line)) {
      sentences.push({ text: line, dialog: false, sep: true, danmu: false });
      continue;
    }
    for (const u of extractUnits(line)) sentences.push(u);
  }

  const paras = [];
  let buf = [];
  let bufLen = 0;
  const flush = () => {
    if (!buf.length) return;
    paras.push({ text: buf.join(''), dialog: false, sep: false, danmu: false });
    buf = [];
    bufLen = 0;
  };
  for (const s of sentences) {
    // 弹幕块、对话、分隔符：独立成段，绝不与叙述混排
    if (s.sep || s.dialog || s.danmu) {
      flush();
      paras.push(s);
      continue;
    }
    buf.push(s.text);
    bufLen += s.text.length;
    if (buf.length >= maxSent || bufLen >= maxLen) {
      flush();
    } else if (buf.length >= minSent && bufLen >= minLen) {
      flush();
    }
  }
  flush();
  return paras;
}

/**
 * 段落转 HTML：section + span leaf 双层内联样式，标点先规范化
 */
function renderParagraph(text) {
  return `<section style="${S.section}"><span style="${S.span}">${esc(normalizePunct(text))}</span></section>`;
}

/** 对话段：圆角浅底加主色左竖条，与叙述区分（--dialog-style 开启时使用） */
function renderDialog(text) {
  return `<section style="margin:0 0 ${THEME.paraGap}px 0;padding:8px 14px;background:${THEME.primaryLight};border-left:3px solid ${THEME.primary};border-radius:${THEME.radius};line-height:${THEME.lineHeight};font-size:${THEME.bodySize};color:${THEME.text};"><span style="font-size:${THEME.bodySize};color:${THEME.text};line-height:${THEME.lineHeight};">${esc(normalizePunct(text))}</span></section>`;
}

/** 弹幕段：圆角气泡，浅底加细左边框，与叙述区分（弹幕穿书题材核心视觉） */
function renderDanmu(text) {
  // 确保【】闭合：原文截断导致未闭合时补】
  let t = String(text || '');
  if (t.startsWith('【') && !t.endsWith('】')) t += '】';
  return `<section style="margin:10px 0;padding:8px 14px;background:${THEME.primaryLight};border-left:3px solid ${THEME.underline};border-radius:${THEME.radius};line-height:1.7;font-size:14px;color:${THEME.text};"><span style="font-size:14px;color:${THEME.text};line-height:1.7;">${esc(normalizePunct(t))}</span></section>`;
}

/** 场景分隔：居中装饰分隔，标记按主题取 THEME.sepMarker */
function renderSep(text) {
  const marker = THEME.sepMarker || '· ❖ ·';
  return `<section style="margin:24px 0;text-align:center;line-height:1;"><span style="font-size:13px;color:${THEME.underline};letter-spacing:6px;">${marker}</span></section>`;
}

/** 金句卡：圆角浅底加主色左竖条与大引号，每章 ≤2 处（判据见 references/wx-style-spec.md） */
function renderQuoteCard(text) {
  return `<section style="margin:22px 0;padding:12px 16px;background:${THEME.primaryLight};border-left:4px solid ${THEME.primary};border-radius:${THEME.radius};line-height:1.8;font-size:${THEME.bodySize};color:${THEME.text};"><span style="font-size:24px;color:${THEME.primary};line-height:1;font-weight:bold;">“</span><span style="font-size:${THEME.bodySize};color:${THEME.text};line-height:1.8;">${esc(normalizePunct(text))}</span></section>`;
}

/** 章节标题：按主题 titleStyle 渲染八种版式，格式保持【书名-第N章】章节标题 */
function renderChapterTitle(text) {
  const t = THEME;
  const style = t.titleStyle || 'ornament';
  const tt = esc(normalizePunct(text));
  const titleBlock = (align, extra) => `<section style="margin:0 0 10px 0;text-align:${align};line-height:1.5;font-size:${t.titleSize};font-weight:bold;color:${t.text};letter-spacing:0.5px;${extra || ''}"><span style="font-size:${t.titleSize};font-weight:bold;color:${t.text};letter-spacing:0.5px;">${tt}</span></section>`;
  const bar = (w, h) => `<section style="margin:0 auto ${t.paraGap}px auto;width:${w};height:${h};background:${t.primary};border-radius:2px;font-size:0;line-height:${h};"></section>`;
  const line = (w, color) => `<section style="margin:0 auto ${t.paraGap}px auto;width:${w};height:1px;background:${color};font-size:0;line-height:1px;"></section>`;
  const top = (symbol, ls) => `<section style="margin:30px 0 6px 0;text-align:center;line-height:1;"><span style="font-size:12px;color:${t.primary};letter-spacing:${ls};">${symbol}</span></section>`;
  if (style === 'classic') return top('❖', '10px') + titleBlock('center') + line('70%', t.border);
  if (style === 'heart') return top('♡ ♡ ♡', '6px') + titleBlock('center') + bar('44px', '3px');
  if (style === 'sharp') return titleBlock('left', `border-left:5px solid ${t.primary};padding-left:12px;`) + `<section style="margin:0 0 ${t.paraGap}px 0;height:1px;background:${t.border};font-size:0;line-height:1px;"></section>`;
  if (style === 'fresh') return top('✧ ✧ ✧', '6px') + titleBlock('center') + bar('36px', '2px');
  if (style === 'minimal') return line('28px', t.primary) + titleBlock('center') + line('28px', t.primary);
  if (style === 'cloud') return top('☁ ☁ ☁', '8px') + titleBlock('center') + line('60%', t.border);
  if (style === 'star') return top('✦ ✦ ✦', '8px') + titleBlock('center') + bar('44px', '3px');
  return top('❖ ❖ ❖', '6px') + titleBlock('center') + bar('44px', '3px');
}

function renderTitle(text) {
  return `<section style="${S.title}"><span style="${S.titleSpan}">${esc(normalizePunct(text))}</span></section>`;
}

function renderTip(text) {
  return `<section style="${S.tip}"><span style="${S.tipSpan}">${esc(normalizePunct(text))}</span></section>`;
}

/**
 * 图片元素：src 本地预览，data-copy-src 公网直链
 */
function renderImage(img) {
  const {
    src, copySrc, w, h, alt
  } = img;
  const copyAttr = copySrc ? ` data-copy-src="${esc(copySrc)}"` : '';
  const whAttr = (w && h) ? ` data-w="${w}" data-h="${h}"` : '';
  return `<img src="${esc(src)}"${copyAttr}${whAttr} alt="${esc(alt || '')}" style="${S.img}">`;
}

/**
 * 复制按钮 + 脚本
 * 复制前把 src 换成 data-copy-src，ClipboardItem 不可用时降级 execCommand
 */
const COPY_SCRIPT = String.raw`
(function () {
  var btn = document.getElementById('__copyBtn__');
  if (!btn) return;
  function buildHtml() {
    var root = document.getElementById('__article__').cloneNode(true);
    var imgs = root.querySelectorAll('img');
    for (var i = 0; i < imgs.length; i++) {
      var real = imgs[i].getAttribute('data-copy-src');
      if (real) imgs[i].setAttribute('src', real);
      imgs[i].removeAttribute('data-copy-src');
      imgs[i].removeAttribute('data-w');
      imgs[i].removeAttribute('data-h');
    }
    return root.innerHTML;
  }
  function buildPlain() {
    var root = document.getElementById('__article__').cloneNode(true);
    var imgs = root.querySelectorAll('img');
    for (var j = 0; j < imgs.length; j++) imgs[j].parentNode.removeChild(imgs[j]);
    return (root.innerText || root.textContent || '').replace(/\n{3,}/g, '\n\n').trim();
  }
  function fallback(html) {
    var holder = document.createElement('div');
    holder.style.position = 'fixed';
    holder.style.left = '-99999px';
    holder.innerHTML = html;
    document.body.appendChild(holder);
    var range = document.createRange();
    range.selectNodeContents(holder);
    var sel = window.getSelection();
    sel.removeAllRanges();
    sel.addRange(range);
    try { document.execCommand('copy'); btn.textContent = '已复制，去公众号后台粘贴'; }
    catch (e) { btn.textContent = '复制失败，请手动全选正文'; }
    setTimeout(function () { document.body.removeChild(holder); sel.removeAllRanges(); }, 300);
  }
  btn.addEventListener('click', function () {
    var html = buildHtml();
    var plain = buildPlain();
    if (window.ClipboardItem && navigator.clipboard && navigator.clipboard.write) {
      try {
        var item = new ClipboardItem({
          'text/html': new Blob([html], { type: 'text/html' }),
          'text/plain': new Blob([plain], { type: 'text/plain' })
        });
        navigator.clipboard.write([item]).then(function () {
          btn.textContent = '已复制，去公众号后台粘贴';
        }).catch(function () { fallback(html); });
      } catch (e) { fallback(html); }
    } else {
      fallback(html);
    }
  });
})();
`;

function renderCopyButton() {
  return `<button id="__copyBtn__" style="${S.btn}">一键复制全文</button>`;
}

/**
 * 图片尺寸与体积校验（读取文件头，不依赖图片库）
 * 返回 { w, h, ok, warn }
 */
function inspectImage(filePath, fs, path) {
  const result = { w: 0, h: 0, ok: false, warn: '' };
  try {
    const buf = fs.readFileSync(filePath);
    result.size = buf.length;
    // JPEG SOF 解析
    if (buf[0] === 0xff && buf[1] === 0xd8) {
      let i = 2;
      while (i < buf.length - 9) {
        if (buf[i] !== 0xff) { i++; continue; }
        const marker = buf[i + 1];
        if ([0xc0, 0xc1, 0xc2, 0xc3, 0xc5, 0xc6, 0xc7, 0xc9, 0xca, 0xcb, 0xcd, 0xce, 0xcf].includes(marker)) {
          result.h = buf.readUInt16BE(i + 5);
          result.w = buf.readUInt16BE(i + 7);
          break;
        }
        const len = buf.readUInt16BE(i + 2);
        i += 2 + len;
      }
    } else if (buf.slice(1, 4).toString() === 'PNG') {
      result.w = buf.readUInt32BE(16);
      result.h = buf.readUInt32BE(20);
    }
    if (!result.w || !result.h) {
      result.warn = '无法解析尺寸';
      return result;
    }
    if (result.size > 10 * 1024 * 1024) {
      result.warn = '体积超过 10M';
    }
    result.ok = true;
  } catch (e) {
    result.warn = '读取失败 ' + e.message;
  }
  return result;
}

/** 前情提要卡：浅底圆角加主色左竖条，label 为小字标签，text 为人工摘要一句话剧情 */
function renderRecap(label, text) {
  return `<section style="margin:18px 0;padding:10px 14px;background:${THEME.primaryLight};border-left:3px solid ${THEME.primary};border-radius:${THEME.radius};line-height:1.7;"><span style="font-size:13px;color:${THEME.primary};line-height:1.7;font-weight:bold;">${esc(normalizePunct(label))}</span><br/><span style="font-size:14px;color:${THEME.text};line-height:1.7;">${esc(normalizePunct(text))}</span></section>`;
}

/** 章末导航条：纯文本三行，不含任何链接。公众号会屏蔽正文外部 <a>，这里只用文字引导 */
function renderNav(lines) {
  const arr = (lines || []).filter(Boolean);
  if (!arr.length) return '';
  const body = arr.map(l => esc(normalizePunct(l))).join('<br/>');
  return `<section style="margin:26px 0 8px 0;padding:10px 14px;border-top:1px solid ${THEME.border};border-bottom:1px solid ${THEME.border};line-height:1.9;text-align:center;"><span style="font-size:13px;color:${THEME.text};line-height:1.9;">${body}</span></section>`;
}

module.exports = {
  THEMES,
  THEME,
  S,
  setTheme,
  setCustomTheme,
  esc,
  fixQuotes,
  normalizePunct,
  splitParagraphs,
  splitParagraphsWithMeta,
  renderParagraph,
  renderDialog,
  renderDanmu,
  renderSep,
  renderQuoteCard,
  renderRecap,
  renderNav,
  renderChapterTitle,
  renderTitle,
  renderTip,
  renderImage,
  renderCopyButton,
  inspectImage,
  COPY_SCRIPT
};

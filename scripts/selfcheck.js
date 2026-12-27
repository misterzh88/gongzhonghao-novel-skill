#!/usr/bin/env node
/**
 * selfcheck.js — 内置自检
 * 验证排版内核样式、切段、组件、复制按钮、图片元素、外链表逻辑、平台合规校验
 * 纯函数级自检，不依赖真实图片
 */
'use strict';

const K = require('./wx_style.js');
const U = require('./image_urls.js');
const V = require('./validate_novel_html.js');
const SL = require('./series_lib.js');

let pass = 0, fail = 0;
function check(name, fn) {
  try {
    const r = fn();
    if (r) { pass++; console.log('PASS ' + name); }
    else { fail++; console.log('FAIL ' + name); }
  } catch (e) { fail++; console.log('FAIL ' + name + ' | ' + e.message); }
}

// 主题
check('主题颜色不超过3种', () => new Set([K.THEME.text, K.THEME.primary, K.THEME.bg]).size === 3);
check('八套题材主题注册', () => Object.keys(K.THEMES).length >= 8 && ['mohei', 'nuanhui', 'xuanzhi', 'tianmi', 'xuanyi', 'qingchun', 'xianxia', 'xihuan'].every(id => K.THEMES[id]));
check('主题风格字段齐全', () => Object.keys(K.THEMES).every(id => {
  const t = K.THEMES[id];
  return t.titleStyle && t.sepMarker && t.radius && t.fontFamily;
}));
check('主题切换重建样式', () => {
  const before = K.THEME.primary;
  K.setTheme('nuanhui');
  const switched = K.THEME.primary !== before;
  K.setTheme('mohei');
  return switched && K.THEME.primary === before && /8c1f2b/i.test(K.THEME.primary);
});
check('非法主题拒绝', () => K.setTheme('不存在') === false);
check('自定义主题覆盖色板', () => {
  K.setCustomTheme('mohei', { primary: '#123456', name: '测试定制' });
  const ok = K.THEME.primary === '#123456' && /#123456/.test(K.renderChapterTitle('x'));
  K.setTheme('mohei');
  return ok && K.THEME.primary === '#8c1f2b';
});
check('正文参数 16px/1.85', () => K.THEME.bodySize === '16px' && K.THEME.lineHeight === '1.85');

// 样式与包裹
check('section 内联样式', () => /margin:/.test(K.S.section) && /line-height:1.85/.test(K.S.section));
check('span leaf 双层包裹', () => {
  const h = K.renderParagraph('测试句子。');
  return h.includes('<section') && h.includes('<span');
});
check('标题转义', () => K.renderTitle('<b>x</b>').includes('&lt;b&gt;'));
check('提示行渲染', () => K.renderTip('后台封面槽位另需上传').includes('后台封面'));

// 全角标点规范化
check('全角标点转换', () => {
  const h = K.renderParagraph('他说了一句话,然后走了。');
  return h.includes('，') && !h.includes('一句话,');
});
check('数字小数不受影响', () => K.normalizePunct('涨了3.5个点') === '涨了3.5个点');
check('引号失衡自动修复', () => {
  const a = K.fixQuotes('「别碰！昨晚谁来过？「你喝糊涂了吧！」');
  const b = K.fixQuotes('怎么还不走？」');
  const c = K.fixQuotes('「谁？」那还用说。」我答。');
  return a === '「别碰！昨晚谁来过？」「你喝糊涂了吧！」' && b === '怎么还不走？' && c === '「谁？」那还用说。我答。';
});

// 小说组件
check('章节标题装饰居中', () => {
  const h = K.renderChapterTitle('【书-第1章】标题');
  return h.includes('text-align:center') && h.includes('❖') && h.includes('【书-第1章】标题') && h.includes('width:44px');
});
check('金句卡圆角浅底大引号', () => {
  const h = K.renderQuoteCard('这一句是金句。');
  return h.includes('background:') && h.includes('border-left:4px solid') && h.includes('border-radius:10px') && h.includes('“') && h.includes('这一句是金句。');
});
check('不同主题版式不同', () => {
  K.setTheme('xuanzhi');
  const a = K.renderChapterTitle('【书-第1章】标题');
  K.setTheme('tianmi');
  const b = K.renderChapterTitle('【书-第1章】标题');
  K.setTheme('xuanyi');
  const c = K.renderChapterTitle('【书-第1章】标题');
  K.setTheme('mohei');
  return a.includes('width:70%') && b.includes('♡ ♡ ♡') && c.includes('border-left:5px solid') && a !== b && b !== c;
});
check('对话样式圆角左竖条', () => {
  const h = K.renderDialog('"我不走。"');
  return h.includes('border-left:3px solid') && h.includes('border-radius:10px') && h.includes('我不走');
});
check('场景分隔装饰渲染', () => {
  const h = K.renderSep('· · ·');
  return h.includes('· ❖ ·') && h.includes('text-align:center');
});
check('带元数据切段标出分隔与对话', () => {
  const meta = K.splitParagraphsWithMeta('叙述一句话。\n· · ·\n"对话一句。"');
  return meta.some(m => m.sep) && meta.some(m => m.dialog);
});
check('弹幕块原子保留不割裂', () => {
  const meta = K.splitParagraphsWithMeta('叙述文字。【弹幕一句。】继续叙述。');
  const d = meta.filter(m => m.danmu);
  return d.length === 1 && d[0].text === '【弹幕一句。】' && meta.some(m => m.text.includes('继续叙述'));
});
check('弹幕圆角气泡样式', () => {
  const h = K.renderDanmu('【弹幕一句。】');
  return h.includes('【弹幕一句。】') && h.includes('background:') && h.includes('border-left:3px solid') && h.includes('border-radius:10px');
});
check('图片圆角样式', () => {
  const h = K.renderImage({ src: '01/a.jpg', copySrc: '', w: 0, h: 0 });
  return h.includes('border-radius:8px');
});
check('未闭合【到行尾原子保留', () => {
  const meta = K.splitParagraphsWithMeta('叙述。【未闭合弹幕');
  const d = meta.filter(m => m.danmu);
  return d.length === 1 && d[0].text === '【未闭合弹幕';
});
check('弹幕渲染补闭合括号', () => {
  const h = K.renderDanmu('【未闭合弹幕');
  return h.includes('【未闭合弹幕】');
});
check('多余】被清除', () => {
  const meta = K.splitParagraphsWithMeta('多余】的叙述文字。');
  return !meta.some(m => m.text.includes('】'));
});
check('切句归段产出段落', () => {
  const t = '他走进房间，看见桌上放着信。信上只有一句话，说他已经走了。他愣住了。第二句来了。第三句收尾。第四句继续。';
  const ps = K.splitParagraphs(t);
  return ps.length >= 2 && ps.every(p => p.length > 0);
});
check('对话单独成段', () => {
  const ps = K.splitParagraphs('他说了一句话。\n“我不去。”\n然后转身离开。');
  return ps.some(p => p.startsWith('“'));
});
check('引号内问号不拆段', () => {
  const ps = K.splitParagraphsWithMeta('他低声问：「你吃了吗？」我摇了摇头。');
  const joined = ps.map(p => p.text).join('|');
  return !ps.some(p => p.text.startsWith('」')) && joined.includes('「你吃了吗？」');
});
check('直角引号整句保留', () => {
  const ps = K.splitParagraphs('我望着药碗，轻声问：「阿行，这病不治了，行不行？」陆景行喂药的手一顿。');
  return ps.every(p => !p.startsWith('」')) && ps.some(p => p.includes('行不行？」'));
});

// 图片
check('图片带 data-copy-src', () => {
  const h = K.renderImage({ src: '01/a.jpg', copySrc: 'https://x/a.jpg', w: 1080, h: 1440 });
  return h.includes('src="01/a.jpg"') && h.includes('data-copy-src="https://x/a.jpg"') && h.includes('data-w="1080"');
});
check('图片缺外链时不写属性', () => {
  const h = K.renderImage({ src: '01/a.jpg', copySrc: '', w: 0, h: 0 });
  return !h.includes('data-copy-src') && !h.includes('data-w');
});

// 复制按钮与脚本
check('复制按钮文案', () => K.renderCopyButton().includes('一键复制全文'));
check('复制脚本含 ClipboardItem', () => K.COPY_SCRIPT.includes('ClipboardItem'));
check('复制脚本含 execCommand 降级', () => K.COPY_SCRIPT.includes("execCommand('copy')"));
check('复制脚本替换 src', () => K.COPY_SCRIPT.includes("setAttribute('src', real)"));

// 平台合规校验（来源 gzh-design-skill 产物关）
check('合规校验干净稿通过', () => {
  const h = K.renderChapterTitle('【书-第1章】标题') + K.renderParagraph('干净的正文句子。') + K.renderQuoteCard('金句。');
  return V.validateHtml(h).errors.length === 0;
});
check('合规校验拦截 div 标签', () => {
  const h = '<div style="x">文字</div>';
  return V.validateHtml(h).errors.some(e => e.includes('<div>'));
});
check('合规校验拦截 class 属性', () => {
  const h = '<section class="a"><span style="x">文字</span></section>';
  return V.validateHtml(h).errors.some(e => e.includes('class'));
});
check('合规校验拦截 position absolute', () => {
  const h = '<section style="position:absolute;"><span style="x">文字</span></section>';
  return V.validateHtml(h).errors.some(e => e.includes('position'));
});
check('合规校验拦截半角标点 WARN', () => {
  const h = '<section style="margin:0;"><span style="x">他说了一句话,然后走了。</span></section>';
  return V.validateHtml(h).warns.length > 0;
});
check('合规校验放行预览 id', () => {
  const h = '<div id="__article__"><section style="margin:0;"><span style="x">文字</span></section></div>';
  // div 本身 ERROR，但 id 放行项须单独验证：仅 id 不触发 id 报错
  return !V.validateHtml(h).errors.some(e => e.includes('id 属性'));
});
check('合规校验拦截裸文字段', () => {
  const h = '<section style="margin:0;">裸文字段</section>';
  return V.validateHtml(h).errors.some(e => e.includes('span 包裹'));
});

// 外链表
check('路径归一化 NN/文件名', () => U.normalizePath('C:\\img\\01\\00-章节封面.jpg') === '01/00-章节封面.jpg');
check('路径归一化带数字目录', () => U.normalizePath('/a/b/02/03-对峙.png') === '02/03-对峙.png');
check('字段取值优先级 path', () => U.pick({ path: 'a', url: 'b' }, ['path', 'filename']) === 'a');
check('字段取值回退 url', () => U.pick({ url: 'b' }, ['uri', 'url']) === 'b');


// 合集编排：前情卡与纯文本导航（默认关闭，series.json 开关）
check('前情卡与导航通过平台合规', () => {
  const h = K.renderRecap('前情提要', '上一章她被诬陷，这一章当众翻案。') +
    K.renderNav(['上一章《书-第1章 起》已收入合集，可在合集内回看', '本章属于《书》合集，合集内可查看全部章节与更新', '下章预告：终局（不定期更新）']);
  const r = V.validateHtml(h);
  return r.errors.length === 0 && h.includes('前情提要') && h.includes('下章预告');
});
check('导航条不含任何链接', () => {
  const h = K.renderNav(['上一章已收入合集', '本章属于《书》合集']);
  return !/<a[\s>]/i.test(h) && h.includes('<section') && h.includes('<span');
});
check('导航默认关闭', () => {
  const a = SL.normalizeNav(undefined);
  const b = SL.normalizeNav(false);
  const c = SL.normalizeNav(true);
  const d = SL.normalizeNav({ prev: true, next: false });
  return a.enabled === false && b.enabled === false && c.prev === true && d.enabled === true && d.next === false && d.prev === true;
});
check('摘要模板解析与必填校验', () => {
  const p = SL.parseSummary('一句话剧情：她翻案。\n人物变化：无\n道具变化：无\n章末钩子：真凶现身。\n下章承诺：无');
  return p.fields['一句话剧情'] === '她翻案。' && p.fields['章末钩子'] === '真凶现身。' && p.extra.length === 0;
});
check('series 校验拦截超长合集名', () => {
  const r = SL.validateSeries({ book: '书', album_name: '合'.repeat(31), album_intro: '简介', total_chapters: 3 });
  return r.ok === false && r.errors.some(e => e.includes('album_name'));
});
check('series 校验通过合规样例', () => {
  const r = SL.validateSeries({ book: '书', album_name: '一本合集', album_intro: '简介', total_chapters: 3, nav: { prev: true, next: true } });
  return r.ok === true;
});

check('seo 标签超过 5 个判 FAIL', () => {
  const r = SL.validateSeries({ book: '书', album_name: '合集', album_intro: '简介', total_chapters: 3, seo: { base_tags: ['a1','b1','c1','d1','e1','f1'] } });
  return r.ok === false && r.errors.some(e => e.includes('超平台上限 5'));
});
check('seo 标签 4 至 5 个判 WARN 不阻断', () => {
  const r = SL.validateSeries({ book: '书', album_name: '合集', album_intro: '简介', total_chapters: 3, seo: { base_tags: ['书名标签','仙侠小说','复仇长尾','第四个'] } });
  return r.ok === true && r.warns.some(w => w.includes('1 至 3'));
});
check('seo 关键词未出现在合集名简介判 WARN', () => {
  const r = SL.validateSeries({ book: '书', album_name: '合集', album_intro: '简介', total_chapters: 3, seo: { keywords: ['师姐复仇'] } });
  return r.ok === true && r.warns.some(w => w.includes('未出现'));
});

console.log(`\n自检结果：PASS ${pass} | FAIL ${fail}`);
process.exit(fail ? 1 : 0);

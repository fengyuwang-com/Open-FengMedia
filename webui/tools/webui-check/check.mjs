// WebUI 全局体检：真实渲染 + 静态规则双通道。
// 用法: node check.mjs [--base http://127.0.0.1:23457] [--widths 390,768,1280] [--out report.json] [--static]
// --static 只跑 S 节 UI 防复发静态规则（S1 单边色条/S2 裸文字入口/S3 按钮粘连），免服务免浏览器。
// 只读：不写业务数据，只在 tools/webui-check/ 下落报告。
// playwright 延迟加载：静态模式不依赖浏览器依赖。
import { execSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const args = Object.fromEntries(
  process.argv.slice(2).flatMap((a, i, arr) =>
    a.startsWith('--') ? [[a.slice(2), arr[i + 1]?.startsWith('--') ? true : arr[i + 1]]] : [],
  ),
);
const BASE = args.base || 'http://127.0.0.1:23457';
const WIDTHS = String(args.widths || '390,768,1280').split(',').map(Number);
const OUT = args.out || path.join(import.meta.dirname, 'report.json');

const PAGES = [
  '/hotspots', '/', '/draft', '/prompt', '/projects', '/pipeline', '/publish',
  '/calendar', '/topics', '/videos', '/checkin', '/aifeng', '/harness', '/leads',
];

function findEdge() {
  const cands = [
    'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe',
    'C:/Program Files/Microsoft/Edge/Application/msedge.exe',
  ];
  for (const c of cands) if (fs.existsSync(c)) return c;
  try {
    const out = execSync('where msedge', { encoding: 'utf8' }).split(/\r?\n/).find(Boolean);
    if (out && fs.existsSync(out.trim())) return out.trim();
  } catch {}
  return null;
}

const WEBUI_DIR = path.resolve(import.meta.dirname, '../..');
// --css-dir / --views-dir 可指向替代目录（如 git HEAD 旧版快照），做"旧值自检"验证抓捕力
const VIEWS_DIR = args['views-dir'] ? path.resolve(String(args['views-dir'])) : path.join(WEBUI_DIR, 'views');
const CSS_DIR = args['css-dir'] ? path.resolve(String(args['css-dir'])) : path.join(WEBUI_DIR, 'public', 'css');
// 裸 --static/--quick 无后接值时解析值为 undefined，用 in 判存在
const STATIC_ONLY = 'static' in args || 'quick' in args;

if ('help' in args || 'h' in args) {
  console.log('用法: node check.mjs [--base http://127.0.0.1:23457] [--widths 390,768,1280] [--out report.json] [--static]');
  console.log('  --static  静态规则免服务免浏览器：S1-S3 UI 防复发 + T 对比度WCAG + U 溢出pre/flex');
  console.log('  --css-dir DIR / --views-dir DIR  指向替代 css/views 目录（旧值自检用）');
  console.log('  S1 单边彩色条 / S2 入口裸文字链接 / S3 相邻按钮无 gap 容器');
  process.exit(0);
}

const issues = [];
const add = (page, width, kind, severity, where, detail) =>
  issues.push({ page, width, kind, severity, where, detail });

// ============ S) UI 防复发静态规则（用户抱怨过、已修完，收进回归防复发）============
// S1 单边彩色粗条：border-left/top/right/bottom + 彩色（如 #7c3aed 紫色/语义色）→ warn。
//     中性灰结构分隔线（--border/--stone-100/--subtle、1-2px 细线、灰色 title 下划线/table header/row 分隔/sidebar 分隔）合法，不告警。
// S2 入口按钮形状：知识库/查看全部/全部N条类入口必须是圆角矩形按钮（含 btn/fm-btn 类），裸 <a> 文字链接 → warn。
// S3 按钮粘连：同一父元素内相邻两个以上 <a class="*btn*"> 且父容器无 flex/grid/gap（换行即上下粘连，见 FengInvest research.ejs:51 病灶）→ warn。
function staticUI() {
  const lineOf = (src, idx) => src.slice(0, idx).split('\n').length;
  let views = [];
  try { views = fs.readdirSync(VIEWS_DIR).filter((f) => f.endsWith('.ejs')); } catch {}
  const readViews = (f) => { try { return fs.readFileSync(path.join(VIEWS_DIR, f), 'utf8'); } catch { return ''; } };
  let cssList = [];
  try { cssList = fs.readdirSync(CSS_DIR).filter((f) => f.endsWith('.css')); } catch {}
  const readCss = (f) => { try { return fs.readFileSync(path.join(CSS_DIR, f), 'utf8'); } catch { return ''; } };

  // --- S1：单边彩色粗条 ---
  const NEUTRAL = /--border|--stone-100|--stone-300|--subtle|--muted|--bg-card|--bg-hover|transparent|inherit|currentcolor|#fff\b|#ffffff|#fafafa|#f8fafc|#f9fafb|#e2e8f0|#cbd5e1|rgba\(\s*255\s*,\s*255\s*,\s*255/i;
  const COLOR_VAR = /--[a-z-]*(primary|orange|rose|red|green|yellow|blue|purple|pink|amber|emerald|teal|cyan|ink)[a-z-]*/i;
  const NAMED_COLOR = /\b(red|purple|green|blue|orange|pink|violet|indigo|amber|emerald|teal|crimson|tomato)\b/i;
  const grayHex = (h) => {
    let s = h.slice(1);
    if (s.length === 3) s = s.split('').map((c) => c + c).join('');
    if (!/^[0-9a-fA-F]{6}$/.test(s)) return false;
    const v = [0, 2, 4].map((i) => parseInt(s.slice(i, i + 2), 16));
    return Math.max(...v) - Math.min(...v) <= 12;
  };
  const scanBorders = (name, text) => {
    text.split('\n').forEach((ln, i) => {
      for (const m of ln.matchAll(/border-(left|top|right|bottom)\s*:\s*([^;}]+)/gi)) {
        const val = m[2].trim();
        if (/^\s*none\b/i.test(val)) continue;
        const w = (val.match(/(\d+(?:\.\d+)?)px/i) || [])[1];
        const hexes = [...val.matchAll(/#[0-9a-fA-F]{3,6}\b/g)].map((x) => x[0]);
        const strong = hexes.some((h) => !grayHex(h)) || COLOR_VAR.test(val) || NAMED_COLOR.test(val);
        if (w !== undefined && parseFloat(w) < 3 && !strong) continue; // 1-2px 细分隔线：合法
        if (!strong && NEUTRAL.test(val)) continue; // 中性灰结构线：合法
        if (!strong) continue; // 颜色不明：放过，防误报
        add('*', 0, 'ui-color-bar', 'warn', `${name}:${i + 1}`, `单边彩色条防复发(S1): ${m[0].trim().slice(0, 90)}`);
      }
    });
  };
  for (const f of cssList) scanBorders(`css/${f}`, readCss(f));
  for (const f of views) scanBorders(f, readViews(f));

  // --- S2：知识库/查看全部类入口必须是圆角按钮 ---
  const ENTRY_TXT = /知识库|查看全部|全部\s*\d*\s*条/;
  for (const f of views) {
    const src = readViews(f);
    for (const m of src.matchAll(/<a\b([^>]*)>([\s\S]{0,120}?)<\/a>/gi)) {
      const inner = m[2].replace(/<%[\s\S]*?%>/g, '').replace(/<[^>]+>/g, '').trim();
      if (!ENTRY_TXT.test(inner)) continue;
      if (/\bbtn\b/i.test(m[1])) continue; // .btn/.fm-btn（\b 覆盖 fm-btn 的 - 分隔）：合规圆角按钮
      add('*', 0, 'ui-entry-btn', 'warn', `${f}:${lineOf(src, m.index)}`, `入口裸文字链接防复发(S2):「${inner.slice(0, 40)}」缺 btn/fm-btn 圆角按钮类`);
    }
  }

  // --- S3：相邻按钮无 gap 容器（换行粘连，见 FengInvest research.ejs:51 病灶）---
  for (const f of views) {
    const src = readViews(f);
    for (const m of src.matchAll(/<a[^>]*class="[^"]*\bbtn\b[^"]*"[^>]*>[\s\S]*?<\/a>(?:\s|<%[\s\S]*?%>)*<a[^>]*class="[^"]*\bbtn\b/gi)) {
      // 取最近的块级父容器（div/td/li/section…）：行内 span 只是兄弟标签（如 pw-jump-label），
      // 真正决定换行粘连的是外层块级 div 是否带 flex/grid/gap。
      const before = src.slice(Math.max(0, m.index - 600), m.index);
      const opens = [...before.matchAll(/<(div|td|th|li|ul|ol|section|form|nav|header|main|article|aside)[^>]*>/gi)];
      const parent = opens.length ? opens[opens.length - 1][0] : '';
      if (!/display\s*:\s*(flex|inline-flex|grid)|gap\s*:|btn-group|d-flex|fm-toolbar|fm-actions|toolbar/i.test(parent)) {
        add('*', 0, 'ui-btn-gap', 'warn', `${f}:${lineOf(src, m.index)}`, `相邻btn无gap容器防复发(S3): 父=${(parent || '(无块级父标签)').slice(0, 90)}`);
        break; // 每文件一条，沿 FengInvest 写法风格
      }
    }
  }

  // --- T：WCAG 对比度静态核查（var(--muted) 灰字小字类病灶防复发，/hotspots 大量此类文本）---
  // 局限（纯静态、无浏览器）：背景取「同块 background 声明，否则 --bg 页底色，ejs 内联样式按卡片 #fff 近似」，
  // 无法感知真实层叠/覆盖；rgba(<1) 按 alpha 混白近似。字号取同块 font-size，缺省按 14px 正文。
  // 阈值：>=24px 或 (>=18.66px 且 >=700) 为大字 3:1，其余 4.5:1；ratio<3 连大字线都不达，无条件 error。
  const tokens = {};
  for (const f of cssList) {
    for (const m of readCss(f).matchAll(/(--[\w-]+)\s*:\s*([^;{}]+)/g)) tokens[m[1]] = m[2].trim();
  }
  const toRgb = (v) => {
    let s = String(v).trim();
    for (let i = 0; i < 3; i++) {
      // var() 解引用（含 fallback var(--x, #fff)），最多三层
      const next = s.replace(/var\(\s*(--[\w-]+)\s*(?:,\s*([^()]+?))?\)/g, (_, n, fb) => (tokens[n] || fb || '').trim());
      if (next === s) break;
      s = next;
    }
    let m = s.match(/^#([0-9a-f]{6})$/i) || s.match(/^#([0-9a-f]{3})$/i);
    if (m) {
      let h = m[1];
      if (h.length === 3) h = h.split('').map((c) => c + c).join('');
      return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
    }
    m = s.match(/rgba?\(\s*([\d.]+)\s*,\s*([\d.]+)\s*,\s*([\d.]+)\s*(?:,\s*([\d.]+))?\s*\)/i);
    if (m) {
      if (m[4] === undefined) return [+m[1], +m[2], +m[3]];
      const a = parseFloat(m[4]);
      return [0, 1, 2].map((i) => Math.round(+m[i + 1] * a + 255 * (1 - a))); // alpha 混白近似
    }
    return null;
  };
  const lumOf = (rgb) => {
    const lin = (c) => { const x = c / 255; return x <= 0.03928 ? x / 12.92 : Math.pow((x + 0.055) / 1.055, 2.4); };
    return 0.2126 * lin(rgb[0]) + 0.7152 * lin(rgb[1]) + 0.0722 * lin(rgb[2]);
  };
  // 白名单（须带理由）：品牌字标等装饰强调，非正文信息；以及已无视图/JS引用的死 CSS（老 dashboard 主题遗留）
  const T_WHITELIST = [
    { re: /\.fm-brand\s+em/i, reason: 'brand logo accent, decorative mark, not body text' },
    { re: /\.fm-guide-arrow/i, reason: 'decorative arrow glyph between guide chips, not informational text' },
    { re: /\.fm-cmd button/i, reason: 'button sits on dark .fm-cmd ink background (real ratio ~13.6:1); static checker cannot resolve ancestor bg' },
    { re: /^\.sidebar|^\.nav-item|^\.md-content|^\.alert-tag|^\.sc-tag|^\.pnl-|^\.big-btn|^\.calc-form|^\.entry-item|^\.holdings-table|^\.activity-ticker|^\.stat-value\.(positive|negative)/i,
      reason: 'legacy dashboard/sidebar theme classes: zero references in views/src/js (dead CSS kept for reference), not rendered anywhere' },
  ];
  const bgDefault = toRgb(tokens['--bg']) || [255, 255, 255];
  const tally = { contrastChecked: 0, preOk: 0 };
  const judge = (where, sel, colorVal, bgVal, size, weight, line) => {
    const fg = toRgb(colorVal);
    if (!fg) return;
    const bg = toRgb(bgVal) || bgDefault;
    const r = (Math.max(lumOf(fg), lumOf(bg)) + 0.05) / (Math.min(lumOf(fg), lumOf(bg)) + 0.05);
    tally.contrastChecked++;
    const bold = String(weight).toLowerCase() === 'bold' || +weight >= 700;
    const large = size >= 24 || (size >= 18.66 && bold);
    const need = large ? 3 : 4.5;
    if (r >= need) return;
    if (T_WHITELIST.some((w) => w.re.test(sel))) return;
    add('*', 0, 'contrast', r < 3 ? 'error' : 'warn', `${where}:${line}`,
      `WCAG ${r.toFixed(2)}:1 < ${need}:1 (size=${size}px bold=${bold ? 'y' : 'n'}) sel=${sel.slice(0, 60)} fg=${String(colorVal).trim().slice(0, 26)} bg=${String(bgVal).trim().slice(0, 26)}`);
  };
  // 词边界修正：(?:^|;) 前缀锚定，否则 color: 会先命中 border-color/accent-color/text-decoration-color
  //（旧写法曾把 .fm-btn.primary 的白字橙底算成橙字橙底 1.00:1 假 error）
  const decl = (body, prop) => (body.match(new RegExp('(?:^|;)\\s*' + prop + '\\s*:\\s*([^;]+)', 'i')) || [])[1];
  for (const f of cssList) {
    const src = readCss(f);
    for (const m of src.matchAll(/([^{}]+)\{([^{}]*)\}/g)) {
      const sel = m[1].replace(/\/\*[\s\S]*?\*\//g, '').trim();
      const body = m[2];
      const colorVal = decl(body, 'color');
      if (!colorVal) continue;
      if (/scrollbar|selection|placeholder|caret/i.test(sel)) continue; // 非正文着色
      const sizeM = body.match(/font-size\s*:\s*([\d.]+)px/i);
      const weightM = body.match(/font-weight\s*:\s*(\d+|bold)/i);
      const bgVal = decl(body, 'background-color') || decl(body, 'background') || (tokens['--bg'] || '#ffffff');
      judge(`css/${f}`, sel, colorVal, bgVal, sizeM ? parseFloat(sizeM[1]) : 14, weightM ? weightM[1] : 400, src.slice(0, m.index).split('\n').length);
    }
  }
  for (const f of views) {
    const src = readViews(f);
    // ejs 内联 style="..." 与 JS cssText='...'（热点 desc 旧病灶写法）：底色按卡片 #fff 近似
    for (const m of src.matchAll(/(?:style\s*=\s*"([^"]*)")|(?:cssText\s*=\s*['"]([^'"]*)['"])/g)) {
      const body = m[1] || m[2] || '';
      const colorVal = decl(body, 'color');
      if (!colorVal) continue;
      const sizeM = body.match(/font-size\s*:\s*([\d.]+)px/i);
      if (!sizeM) continue;
      const weightM = body.match(/font-weight\s*:\s*(\d+|bold)/i);
      judge(f, '(inline)', colorVal, decl(body, 'background') || '#ffffff', parseFloat(sizeM[1]), weightM ? weightM[1] : 400, lineOf(src, m.index));
    }
  }

  // --- U：溢出静态规则（suggestBox <pre> 长行撑破卡片、fm-topic-row 长标题/desc 病灶防复发）---
  const allCss = cssList.map((f) => readCss(f)).join('\n');
  const classBodies = (cls) => {
    const esc = cls.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
    return [...allCss.matchAll(new RegExp('\\.' + esc + '\\b[^{]*\\{([^}]*)\\}', 'g'))].map((m) => m[1]);
  };
  const BREAKER = /overflow-wrap\s*:\s*(anywhere|break-word)|word-break\s*:\s*(break-word|break-all)|overflow(-x)?\s*:\s*(auto|scroll|hidden|clip)/i;
  for (const f of views) {
    const src = readViews(f);
    for (const m of src.matchAll(/<pre\b([^>]*)>/gi)) {
      const attrs = m[1];
      const inline = (attrs.match(/style\s*=\s*"([^"]*)"/i) || [])[1] || '';
      const cls = ((attrs.match(/class\s*=\s*"([^"]*)"/i) || [])[1] || '').split(/\s+/).filter(Boolean);
      const hay = cls.flatMap((c) => classBodies(c)).join(';\n') + ';\n' + inline;
      const ws = /white-space\s*:\s*(pre-wrap|pre-line|break-spaces)/i.test(hay);
      const breaker = BREAKER.test(hay);
      const at = `${f}:${lineOf(src, m.index)}`;
      // 两级病：① 无任何换行/收容手段（默认 pre 不折行不裁剪）② 有 pre-wrap 但无长词断行
      //   （pre-wrap 只在空白处折行，长 URL/长 token 照样撑破卡片 —— suggestBox 原始病灶）
      if (!ws && !breaker)
        add('*', 0, 'pre-overflow', 'error', at, `<pre> has NO white-space control nor overflow containment (long lines blow out cards) class=${cls.join('.') || '-'} inline="${inline.slice(0, 60)}"`);
      else if (ws && !breaker)
        add('*', 0, 'pre-overflow', 'error', at, `<pre> pre-wrap but NO long-token breaker (overflow-wrap:anywhere / word-break / overflow-x) - long URLs still blow out class=${cls.join('.') || '-'}`);
      else tally.preOk++;
    }
    // fm-topic-row 长标题/desc：类名被视图使用但 css 缺防撑破规则 → error
    if (/fm-topic-row/.test(src)) {
      const join = (b) => b.join(';');
      const row = classBodies('fm-topic-row');
      const label = classBodies('fm-topic-label');
      const desc = classBodies('fm-topic-desc');
      const problems = [];
      if (!row.length) problems.push('.fm-topic-row has no css rule at all');
      else if (!/min-width\s*:\s*0|flex-wrap\s*:\s*wrap/i.test(join(row))) problems.push('.fm-topic-row lacks min-width:0 / flex-wrap:wrap');
      if (!label.length) problems.push('.fm-topic-label has no css rule');
      else if (!(/min-width\s*:\s*0/i.test(join(label)) && BREAKER.test(join(label)))) problems.push('.fm-topic-label lacks min-width:0 + word breaker');
      if (desc.length && !(/min-width\s*:\s*0/i.test(join(desc)) && BREAKER.test(join(desc)))) problems.push('.fm-topic-desc lacks min-width:0 + word breaker');
      if (problems.length)
        add('*', 0, 'topic-row-overflow', 'error', f, `flex topic rows blow out on long titles/urls: ${problems.join('; ')}`);
    }
  }
}
staticUI();

if (STATIC_ONLY) {
  const report = {
    base: BASE,
    widths: WIDTHS,
    checked_at: new Date().toISOString(),
    pages: PAGES,
    static_only: true,
    summary: {
      error: issues.filter((i) => i.severity === 'error').length,
      warn: issues.filter((i) => i.severity === 'warn').length,
      info: issues.filter((i) => i.severity === 'info').length,
    },
    issues,
  };
  fs.writeFileSync(OUT, JSON.stringify(report, null, 2), 'utf8');
  console.log(`static-only pages=${PAGES.length} error=${report.summary.error} warn=${report.summary.warn} info=${report.summary.info}`);
  for (const i of issues)
    console.log(`[${i.severity}] ${i.page} @${i.width} ${i.kind} ${i.where} :: ${i.detail.slice(0, 220)}`);
  console.log(`report → ${OUT}`);
  process.exit(0);
}

// 浏览器依赖延迟加载：--static 模式零依赖可跑；解析失败回退本机既有安装（零新依赖）
let chromium;
try {
  ({ chromium } = await import('playwright-core'));
} catch {
  const cands = [
    'C:~/fengyuwang_4/node_modules/playwright-core/index.mjs',
    'C~/.claude/skills/gstack/node_modules/playwright-core/index.mjs',
  ];
  for (const c of cands) {
    if (fs.existsSync(c)) { ({ chromium } = await import('file:///' + c.replace(/\\/g, '/'))); break; }
  }
  if (!chromium) {
    console.log('FATAL: playwright-core not resolvable (run with --static for static-only checks)');
    process.exit(2);
  }
}
const browser = await chromium.launch({
  executablePath: findEdge() || undefined,
  args: ['--no-sandbox'],
});

const page = await browser.newPage();

for (const route of PAGES) {
  const url = BASE + route;
  let status = 0;
  try {
    const resp = await page.goto(url, { waitUntil: 'networkidle', timeout: 30000 });
    status = resp?.status() || 0;
  } catch (e) {
    add(route, 0, 'load', 'error', url, `页面打不开: ${String(e).slice(0, 160)}`);
    continue;
  }
  if (status >= 400) {
    add(route, 0, 'load', 'error', url, `HTTP ${status}`);
    continue;
  }
  // 等首屏 JS 渲染（如项目墙/选题列表是 fetch 后填充）
  await page.waitForTimeout(2500);

  for (const width of WIDTHS) {
    await page.setViewportSize({ width, height: 900 });
    await page.waitForTimeout(600);
    const found = await page.evaluate(() => {
      const out = [];
      const vw = document.documentElement.clientWidth;
      const vwScroll = document.documentElement.scrollWidth;
      const hidden = (el) => {
        // display:none 祖先 / 无尺寸 / 刻意画外（收起的侧栏）的都不算病
        if (el.closest('.fm-lightbox')) return true;
        const r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) return true;
        const sb = el.closest('.fm-sidebar');
        if (sb) {
          const sbr = sb.getBoundingClientRect();
          if (sbr.right <= 4 || sbr.left >= vw - 4) return true; // 侧栏收起画外
        }
        return false;
      };
      // 1) 横向溢出：文档级（只统计可见元素，收起的侧栏/隐藏层不算）
      if (vwScroll > vw + 1) {
        const bad = [];
        document.querySelectorAll('body *').forEach((el) => {
          if (hidden(el)) return;
          const r = el.getBoundingClientRect();
          if (r.right > vw + 1 || r.left < -1) {
            const cls = el.className?.baseVal ?? el.className ?? '';
            bad.push(
              `${el.tagName.toLowerCase()}${cls && typeof cls === 'string' ? '.' + String(cls).split(/\s+/).slice(0, 2).join('.') : ''} right=${Math.round(r.right)}`,
            );
          }
        });
        out.push({
          kind: 'overflow-x',
          where: 'document',
          detail: `scrollWidth=${vwScroll} > clientWidth=${vw}；越界元素前8: ${[...new Set(bad)].slice(0, 8).join(' | ').slice(0, 500)}`,
        });
      }
      // 2) 子元素撑破父容器（按钮大过框框类问题；隐藏/画外元素除外）
      const seen = new Set();
      document.querySelectorAll('body *').forEach((el) => {
        if (!(el instanceof HTMLElement)) return;
        if (hidden(el)) return;
        const cs = getComputedStyle(el);
        if (cs.overflowX !== 'visible' && cs.overflowX !== 'clip') return;
        if (el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0) {
          const key = el.tagName + '|' + (el.className || '');
          if (seen.has(key)) return;
          seen.add(key);
          if (seen.size > 8) return;
          out.push({
            kind: 'overflow-child',
            where: `<${el.tagName.toLowerCase()} class="${String(el.className).slice(0, 60)}">`,
            detail: `scrollWidth=${el.scrollWidth} > clientWidth=${el.clientWidth}（内容撑破容器）`,
          });
        }
      });
      // 2b) 控件撑破父容器：button/select/input/textarea/a.fm-btn 右缘超出最近卡片/表单祖先
      document.querySelectorAll('button, select, input, textarea, a.fm-btn').forEach((el) => {
        if (!(el instanceof HTMLElement) || hidden(el)) return;
        const host = el.closest('.fm-card, .card, form, .fm-wrap, .pm-wrap, main');
        if (!host || host === el) return;
        const r = el.getBoundingClientRect();
        const h = host.getBoundingClientRect();
        if (r.right > h.right + 2 || r.left < h.left - 2) {
          const key = 'ctl|' + el.tagName + '|' + String(el.className).slice(0, 40);
          if (seen.has(key)) return;
          seen.add(key);
          if (seen.size > 16) return;
          out.push({
            kind: 'control-overflow',
            where: `<${el.tagName.toLowerCase()} class="${String(el.className).slice(0, 60)}"> in <${host.tagName.toLowerCase()} class="${String(host.className).slice(0, 40)}">`,
            detail: `控件${r.width.toFixed(0)}px vs 容器${h.width.toFixed(0)}px（按钮大过框框）`,
          });
        }
      });
      // 3) 小字不可读红线（正文 <12px 且非装饰）
      const tiny = [];
      document.querySelectorAll('body p, body li, body td, body .fm-topic-label, body .video-meta, body .muted').forEach((el) => {
        const fs = parseFloat(getComputedStyle(el).fontSize);
        if (fs > 0 && fs < 12) tiny.push(`${el.tagName.toLowerCase()}(${fs}px): ${el.textContent.trim().slice(0, 30)}`);
      });
      if (tiny.length)
        out.push({ kind: 'font-too-small', where: 'body text', detail: `正文<12px 共${tiny.length}处: ${[...new Set(tiny)].slice(0, 5).join(' | ').slice(0, 400)}` });
      // 4) 图片真越界：图右缘超出最近卡片/主区祖先才算病（CSS 约束的加载中图不算）
      const badImgs = [];
      [...document.images].forEach((img) => {
        if (!(img instanceof HTMLElement) || hidden(img)) return;
        if (img.naturalWidth === 0) return; // 未加载/占位图不算
        const host = img.closest('.fm-pcard, .fm-card, .cover, .pm-wrap, .fm-wrap, main');
        if (!host) return;
        const r = img.getBoundingClientRect();
        const h = host.getBoundingClientRect();
        if (r.right > h.right + 2 || r.left < h.left - 2) {
          badImgs.push(`${(img.src || '').slice(-30)} ${Math.round(r.width)}px vs 容器${Math.round(h.width)}px`);
          if (badImgs.length > 8) return;
        }
      });
      if (badImgs.length) out.push({ kind: 'img-overflow', where: `${badImgs.length} 张 <img>`, detail: `图撑破卡片: ${badImgs.slice(0, 5).join(' | ').slice(0, 400)}` });
      // 5) console 报错
      return out;
    });
    for (const f of found) {
      const sev = f.kind === 'overflow-x' ? 'error' : f.kind === 'overflow-child' ? 'warn' : 'info';
      add(route, width, f.kind, sev, f.where, f.detail);
    }
  }
}

// console 错误单独收一轮（1280 宽度重访）
const consoleErrors = [];
page.removeAllListeners?.('console');
page.on('console', (m) => {
  if (m.type() === 'error') consoleErrors.push(`${m.location()?.url || ''}: ${m.text().slice(0, 200)}`);
});
page.on('pageerror', (e) => consoleErrors.push(`pageerror: ${String(e).slice(0, 200)}`));
await page.setViewportSize({ width: 1280, height: 900 });
for (const route of PAGES) {
  try {
    await page.goto(BASE + route, { waitUntil: 'networkidle', timeout: 30000 });
    await page.waitForTimeout(1500);
  } catch {}
}
for (const c of [...new Set(consoleErrors)].slice(0, 20))
  issues.push({ page: '*', width: 1280, kind: 'console-error', severity: 'warn', where: 'console', detail: c });

await browser.close();
const report = {
  base: BASE,
  widths: WIDTHS,
  checked_at: new Date().toISOString(),
  pages: PAGES,
  summary: {
    error: issues.filter((i) => i.severity === 'error').length,
    warn: issues.filter((i) => i.severity === 'warn').length,
    info: issues.filter((i) => i.severity === 'info').length,
  },
  issues,
};
fs.writeFileSync(OUT, JSON.stringify(report, null, 2), 'utf8');
console.log(`pages=${PAGES.length} widths=${WIDTHS.join(',')} error=${report.summary.error} warn=${report.summary.warn} info=${report.summary.info}`);
for (const i of issues)
  console.log(`[${i.severity}] ${i.page} @${i.width} ${i.kind} ${i.where} :: ${i.detail.slice(0, 220)}`);
console.log(`report → ${OUT}`);

// FengMedia WebUI 全站回归验证（只读为主，写接口只测 4xx 守门、绝不落真数据）。
// 用法: node regress.mjs [--base http://127.0.0.1:23457] [--out report.json]
// 覆盖: 页面存活 / GET只读API形状 / 写接口4xx守门 / 目录穿越 / 静态资源 /
//       前端接线(404 API) / 数据文件健康 / 密钥外泄 / XSS拼装 / 溢出布局 / 移动端深审 / 性能 /
//       单入口合并(09计划P8): VAULT空配置形状 / A2批量400守门 / 代码侧零硬编码 / 旧8765端口已死
// playwright-core 延迟解析（见第 10 节前）：--static 场景外全量跑才需要浏览器
import { execSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';

const args = Object.fromEntries(
  process.argv.slice(2).flatMap((a, i, arr) =>
    a.startsWith('--') ? [[a.slice(2), arr[i + 1]?.startsWith('--') ? true : arr[i + 1]]] : [],
  ),
);
const BASE = args.base || 'http://127.0.0.1:23457';
const OUT = args.out || path.join(import.meta.dirname, 'report.json');
const WEBUI = path.resolve(import.meta.dirname, '../..');
const PROJECT = path.resolve(WEBUI, '..');

const PAGES = [
  '/hotspots', '/', '/draft', '/prompt', '/projects', '/pipeline', '/publish',
  '/calendar', '/topics', '/videos', '/checkin', '/aifeng', '/harness', '/leads',
];
const WIDTHS = [390, 768, 1280];
const results = [];
const R = (suite, check, level, detail = '') =>
  results.push({ suite, check, level, detail: String(detail).slice(0, 400) });
const pass = (s, c, d = '') => R(s, c, 'pass', d);
const warn = (s, c, d = '') => R(s, c, 'warn', d);
const fail = (s, c, d = '') => R(s, c, 'fail', d);

async function http(method, p, body) {
  const t0 = Date.now();
  const r = await fetch(BASE + p, {
    method,
    headers: { 'Content-Type': 'application/json' },
    body: body === undefined ? undefined : JSON.stringify(body),
  });
  const ms = Date.now() - t0;
  const ct = r.headers.get('content-type') || '';
  let data = null;
  try { data = ct.includes('json') ? await r.json() : await r.text(); }
  catch { data = null; }
  return { status: r.status, ct, data, ms };
}
const j = (m, p, b) => http(m, p, b);

// ============ 1) 页面存活 ============
const pageBodies = {};
for (const p of PAGES) {
  try {
    const r = await http('GET', p);
    const body = typeof r.data === 'string' ? r.data : '';
    if (r.status === 200 && /<\/html>/.test(body))
      pass('pages', `GET ${p}`, `${r.status} ${r.ms}ms`);
    else fail('pages', `GET ${p}`, `status=${r.status} ct=${r.ct}`);
    if (r.status === 200) pageBodies[p] = body;
    if (r.ms > 8000) warn('perf', `GET ${p} 慢`, `${r.ms}ms`);
  } catch (e) { fail('pages', `GET ${p}`, String(e).slice(0, 120)); }
}
// 1b) 关键内容标记（服务端渲染骨架）：侧栏分组/心跳全站必备；fm-guide 仅 选题/文案/驾驶舱/发布 四页
//     （layout.ejs 按 title 条件渲染，热点榜用 fm-steps-ind 步骤条代替）；热点榜四大容器 id 必须在骨架里
{
  const COMMON = [
    ['sidebar 4 group labels', (b) => (b.match(/fm-group-label/g) || []).length >= 4],
    ['heartbeat fmHealth', (b) => b.includes('fmHealth')],
  ];
  const PAGE_MARKERS = {
    '/hotspots': [['ratioBar', 'id="ratioBar"'], ['ratioText', 'id="ratioText"'], ['suggestBox', 'id="suggestBox"'], ['tabBar', 'id="tabBar"'], ['hotList', 'id="hotList"'], ['steps indicator', 'fm-steps-ind']],
    '/topics': [['guide bar fm-guide', 'fm-guide'], ['topicGroups', 'id="topicGroups"']],
    '/draft': [['guide bar fm-guide', 'fm-guide'], ['genBtn', 'id="genBtn"']],
    '/projects': [['guide bar fm-guide', 'fm-guide'], ['wall', 'id="wall"']],
    '/publish': [['guide bar fm-guide', 'fm-guide'], ['list', 'id="list"']],
    '/calendar': [['receipt form', 'receipt-form'], ['BV label', 'BV']],
    '/videos': [['video cards', 'video-card']],
    '/pipeline': [['stat tiles', 'stat-tile']],
  };
  for (const p of PAGES) {
    const body = pageBodies[p];
    if (body === undefined) continue; // 页面已在上面的存活检查 fail，不重复报
    for (const [label, fn] of COMMON)
      fn(body) ? pass('markers', `${p} ${label}`, '') : fail('markers', `${p} ${label}`, 'marker missing in server HTML');
    for (const [label, needle] of PAGE_MARKERS[p] || [])
      body.includes(needle) ? pass('markers', `${p} ${label}`, needle) : fail('markers', `${p} ${label}`, `"${needle}" missing in server HTML`);
  }
}
// 404 页与 API-404 形态
{
  const r = await http('GET', '/projects/__不存在的项目__');
  r.status === 404 ? pass('pages', '项目详情 404', '404 页正常') : fail('pages', '项目详情 404', `status=${r.status}`);
  const r2 = await http('GET', '/api/no-such-api');
  (r2.status === 404 && r2.data && typeof r2.data === 'object')
    ? pass('pages', 'API 404 走 JSON', JSON.stringify(r2.data).slice(0, 80))
    : fail('pages', 'API 404 走 JSON', `status=${r2.status}`);
}

// ============ 2) GET 只读 API 形状 ============
{
  const t = await j('GET', '/api/topics');
  (t.status === 200 && Array.isArray(t.data)) ? pass('api-read', 'GET /api/topics', `${t.data.length} 条`) : fail('api-read', 'GET /api/topics', `status=${t.status}`);
  const c = await j('GET', '/api/checkin');
  (c.status === 200 && c.data && Array.isArray(c.data.records)) ? pass('api-read', 'GET /api/checkin', `streak=${c.data.streak}`) : fail('api-read', 'GET /api/checkin', `status=${c.status}`);
  const pr = await j('GET', '/api/projects');
  (pr.status === 200 && Array.isArray(pr.data.projects)) ? pass('api-read', 'GET /api/projects', `${pr.data.projects.length} 个项目`) : fail('api-read', 'GET /api/projects', `status=${pr.status}`);
  var PROJ = (pr.data && pr.data.projects && pr.data.projects[0] && pr.data.projects[0].name) || null;
  const hs = await j('GET', '/api/harness/status');
  (hs.status === 200 && hs.data && hs.data.control) ? pass('api-read', 'GET /api/harness/status', 'control 存在') : fail('api-read', 'GET /api/harness/status', `status=${hs.status}`);
  const hot = await j('GET', '/api/hotspots');
  (hot.status === 200 && hot.data && hot.data.counts && hot.data.groups)
    ? pass('api-read', 'GET /api/hotspots', `counts=${JSON.stringify(hot.data.counts).slice(0, 60)}`)
    : fail('api-read', 'GET /api/hotspots', `status=${hot.status} shape=counts/groups`);
  const health = await j('GET', '/api/health');
  (health.status === 200 && health.data && health.data.ok === true)
    ? pass('api-read', 'GET /api/health', 'ok=true')
    : fail('api-read', 'GET /api/health', `status=${health.status}（侧栏心跳依赖此端点）`);
  const pt = await j('GET', '/api/prompt/tasks');
  var TASKS = (pt.data && pt.data.tasks) || [];
  (pt.status === 200 && Array.isArray(TASKS) && TASKS.length > 0) ? pass('api-read', 'GET /api/prompt/tasks', `${TASKS.length} 个任务`) : fail('api-read', 'GET /api/prompt/tasks', `status=${pt.status}`);
  const pv = await j('GET', '/api/prompt/vault');
  (pv.status === 200 && pv.data && 'exists' in pv.data && Array.isArray(pv.data.files))
    ? pass('api-read', 'GET /api/prompt/vault', `exists=${pv.data.exists} files=${pv.data.files.length}（未配变量时 dir 为空+hint，不内置盘符）`)
    : fail('api-read', 'GET /api/prompt/vault', `status=${pv.status}`);
  const jb = await j('GET', '/api/jobs');
  (jb.status === 200 && Array.isArray(jb.data.jobs)) ? pass('api-read', 'GET /api/jobs', `${jb.data.jobs.length} 个job`) : fail('api-read', 'GET /api/jobs', `status=${jb.status}`);
  const ld = await j('GET', '/api/leads');
  ((ld.status === 200 && ld.data && Array.isArray(ld.data.leads) && ld.data.counts) || ld.status === 503)
    ? pass('api-read', 'GET /api/leads', ld.status === 503 ? '503 空态合法（node:sqlite 不可用）' : `leads=${ld.data.leads.length} new=${ld.data.counts.new}`)
    : fail('api-read', 'GET /api/leads', `status=${ld.status}`);
  const sg = await j('GET', '/api/signals');
  ((sg.status === 200 && sg.data && (Array.isArray(sg.data) || Array.isArray(sg.data.signals))) || sg.status === 503)
    ? pass('api-read', 'GET /api/signals', sg.status === 503 ? '503 空态合法' : '形状可解析')
    : fail('api-read', 'GET /api/signals', `status=${sg.status}`);
  if (PROJ) {
    const d = await j('GET', '/api/projects/' + encodeURIComponent(PROJ));
    (d.status === 200 && d.data && 'script' in d.data) ? pass('api-read', '项目详情 JSON', PROJ.slice(0, 30)) : fail('api-read', '项目详情 JSON', `status=${d.status}`);
    const th = await http('GET', '/api/projects/' + encodeURIComponent(PROJ) + '/thumb');
    ([200, 404].includes(th.status)) ? pass('api-read', '缩略图端点', `status=${th.status} ${th.ct}`) : fail('api-read', '缩略图端点', `status=${th.status}`);
  }
}

// ============ 3) 写接口 4xx 守门（坏输入必须被拒、且不落盘） ============
async function expect4xx(suite, label, method, p, body, want = [400]) {
  try {
    const r = await j(method, p, body);
    want.includes(r.status)
      ? pass(suite, label, `${method} ${p} → ${r.status} ${(r.data && r.data.error) || ''}`.slice(0, 120))
      : fail(suite, label, `${method} ${p} → ${r.status}，期望 ${want}`);
  } catch (e) { fail(suite, label, String(e).slice(0, 120)); }
}
await expect4xx('api-guard', '选题缺字段', 'POST', '/api/topics', { title: 'x' });
await expect4xx('api-guard', '选题改不存在id', 'PATCH', '/api/topics/__nope__', { done: true }, [404]);
await expect4xx('api-guard', '选题立项不存在id', 'POST', '/api/topics/__nope__/scaffold', {}, [404]);
await expect4xx('api-guard', '打卡缺date', 'POST', '/api/checkin', { posted: true });
await expect4xx('api-guard', 'harness开关类型错', 'PATCH', '/api/harness/control', { auto_publish: 'yes' });
await expect4xx('api-guard', 'harness draft空事件', 'POST', '/api/harness/draft', { event: '' });
await expect4xx('api-guard', 'run非法action', 'POST', '/api/run', { action: 'rm_rf' });
await expect4xx('api-guard', '项目不存在读文案', 'GET', '/api/projects/__nope__/script', undefined, [404]);
await expect4xx('api-guard', '项目不存在写文案', 'PUT', '/api/projects/__nope__/script', { script: 'x' }, [404]);
await expect4xx('api-guard', 'job不存在', 'GET', '/api/jobs/__nope__', undefined, [404]);
await expect4xx('api-guard', 'prompt/build未知任务', 'POST', '/api/prompt/build', { task: '__nope__', inputs: {} });
await expect4xx('api-guard', 'prompt/build缺必填', 'POST', '/api/prompt/build', { task: 'B1', inputs: {} });
await expect4xx('api-guard', 'prompt/check空贴回', 'POST', '/api/prompt/check', { task: 'B1', text: '' });
await expect4xx('api-guard', 'prompt/save空贴回', 'POST', '/api/prompt/save', { task: 'B1', text: '' });
await expect4xx('api-guard', 'prompt/generate太短', 'POST', '/api/prompt/generate', { topic: '太短' });
await expect4xx('api-guard', 'prompt/submit空文案', 'POST', '/api/prompt/submit', { script: '' });
await expect4xx('api-guard', 'history非法slug', 'GET', '/api/prompt/history/../x', undefined, [400, 404]);
await expect4xx('api-guard', 'aifeng缺key', 'POST', '/api/aifeng/chat', { message: 'hi' });
await expect4xx('api-guard', 'aifeng空消息', 'POST', '/api/aifeng/chat', { key: 'sk-test', message: '' });
await expect4xx('api-guard', 'A2批量未选文件', 'POST', '/api/prompt/build', { task: 'A2', inputs: { files: [] } });
await expect4xx('api-guard', 'A2批量非法文件名', 'POST', '/api/prompt/build', { task: 'A2', inputs: { files: ['../x.md'] } });
if (PROJ) await expect4xx('api-guard', '管线stages非法', 'POST', '/api/projects/' + encodeURIComponent(PROJ) + '/run', { stages: ['rm_rf'] });
await expect4xx('api-guard', '回执缺字段', 'POST', '/api/publish-receipt', {}, [400]);
await expect4xx('api-guard', '回执坏bvid', 'POST', '/api/publish-receipt', { id: '__nope__', bvid: 'BV1xx', published_at: '2026-01-01' }, [400]);
await expect4xx('api-guard', '回执不存在id', 'POST', '/api/publish-receipt', { id: '__nope__', bvid: 'BV1xx411c7mD', published_at: '2026-01-01' }, [404]);

// ============ 3b) 红线锁（在线）：获客待发箱只起草、永不代发——send 端点必须永远 404 ============
await expect4xx('redline', 'leads send 端点必须 404', 'POST', '/api/leads/1/send', { text: 'x' }, [404]);
await expect4xx('redline', 'signals send 端点必须 404', 'POST', '/api/signals/1/send', {}, [404]);

// ============ 4) 目录穿越 ============
for (const p of [
  '/api/projects/..%2F..%2Fpackage.json',
  '/api/projects/x/file/..%2F..%2Fpackage.json',
  '/api/projects/x/file/poster/%2E%2E/%2E%2E/package.json',
]) {
  try {
    const r = await fetch(BASE + p);
    const t = await r.text();
    ([400, 403, 404].includes(r.status) && !t.includes('"dependencies"'))
      ? pass('traversal', p, `→ ${r.status}`)
      : fail('traversal', p, `→ ${r.status} ${t.slice(0, 80)}`);
  } catch (e) { fail('traversal', p, String(e).slice(0, 100)); }
}

// ============ 5) 静态资源 ============
for (const c of ['/css/style.css', '/css/ui.css', '/css/prompt.css']) {
  const r = await http('GET', c.split('?')[0]);
  (r.status === 200 && r.ct.includes('css')) ? pass('static', c, `${r.ms}ms`) : fail('static', c, `status=${r.status}`);
}
{
  const r = await http('GET', '/favicon.ico');
  r.status === 200
    ? pass('static', 'favicon', `status=${r.status} ${r.ct}`)
    : warn('static', 'favicon 缺失', '浏览器每页会多一次 404，建议加默认图标');
  // layout 引用的 css 是否都有文件
  const layout = fs.readFileSync(path.join(WEBUI, 'views/layout.ejs'), 'utf8');
  for (const m of layout.matchAll(/href="(\/css\/[^"?]+)/g)) {
    fs.existsSync(path.join(WEBUI, 'public', m[1]))
      ? pass('static', `layout引用存在 ${m[1]}`, '')
      : fail('static', `layout引用存在 ${m[1]}`, '文件缺失');
  }
  // public/css 下无 layout 未引用的死文件
  {
    const cssDir = path.join(WEBUI, 'public/css');
    const onDisk = fs.readdirSync(cssDir).filter(f => f.endsWith('.css'));
    const referenced = new Set([...layout.matchAll(/href="(\/css\/[^"?]+)/g)].map(m => path.basename(m[1])));
    const dead = onDisk.filter(f => !referenced.has(f));
    dead.length === 0
      ? pass('static', '无死CSS', onDisk.join(','))
      : warn('static', '疑似死CSS', dead.join(',') + '：磁盘有、layout未引用');
  }
}

// ============ 6) 密钥外泄面 ============
{
  const hs = await j('GET', '/api/harness/status');
  const s = JSON.stringify(hs.data || {});
  // 边界收紧：sk-后至少 16 位字母数字（256 bit），避免误报 placeholder 的 sk-…
  (/sk-[A-Za-z0-9_\-]{16,}|sk-ant-[A-Za-z0-9_\-]{16,}|xox[bap]-[A-Za-z0-9\-]{10,}/.test(s) && !/placeholder|API Key(?!只存在)|请先|sk-\.\.\./i.test(s))
    ? fail('secrets', '/api/harness/status 泄key', s.slice(0, 120))
    : pass('secrets', '/api/harness/status 无密钥', '');
  const notFound = await http('GET', '/api/no-such-api');
  const e = await j('POST', '/api/prompt/build', { task: '__nope__', inputs: {} });
  for (const [label, body] of [['404体', JSON.stringify(notFound.data)], ['400体', JSON.stringify(e.data)]]) {
    (/C:\\|D:\\|\.ts:\d+|node_modules/.test(body || ''))
      ? warn('secrets', `错误体泄路径 ${label}`, (body || '').slice(0, 120))
      : pass('secrets', `错误体无堆栈 ${label}`, '');
  }
}

// ============ 7) 数据文件健康 ============
for (const f of ['content/topics.json', 'content/checkin.json']) {
  const p = path.join(PROJECT, f);
  if (!fs.existsSync(p)) { warn('data', f, '文件不存在（空库/未打卡均正常）'); continue; }
  try {
    const d = JSON.parse(fs.readFileSync(p, 'utf8'));
    pass('data', f, Array.isArray(d) ? `${d.length} 条` : (d.topics ? `${d.topics.length} 条选题` : (d.records ? `${d.records.length} 条记录` : '可解析')));
  } catch (e) { fail('data', f, String(e).slice(0, 120)); }
}
{
  // checkin.md 是人工打卡手账（markdown），只查非空、不做 JSON 解析
  const p = path.join(PROJECT, 'content/checkin.md');
  if (!fs.existsSync(p)) warn('data', 'content/checkin.md', '文件不存在');
  else {
    const s = fs.readFileSync(p, 'utf8');
    s.trim().length > 0 ? pass('data', 'content/checkin.md', `${s.length} 字手账`) : warn('data', 'content/checkin.md', '空文件');
  }
}
for (const t of TASKS) {
  const p = path.join(WEBUI, 'src/prompt-templates', `${t.slug}.md`);
  fs.existsSync(p) ? pass('data', `模板 ${t.id}→${t.slug}.md`, '') : fail('data', `模板 ${t.id}→${t.slug}.md`, '模板缺失则 build 必 500');
}

// ============ 8) 前端接线：views 里 fetch 的 API 必须真实存在 ============
{
  const ROUTES = [
    /^\/api\/topics$/, /^\/api\/topics\/[^/]+$/, /^\/api\/topics\/[^/]+\/scaffold$/, /^\/api\/checkin$/, /^\/api\/run$/,
    /^\/api\/hotspots$/, /^\/api\/health$/, /^\/api\/publish-receipt$/,
    /^\/api\/projects$/, /^\/api\/projects\/[^/]+$/, /^\/api\/projects\/[^/]+\/file\/.+$/,
    /^\/api\/prompt\/tasks$/, /^\/api\/prompt\/vault$/, /^\/api\/prompt\/build$/,
    /^\/api\/prompt\/check$/, /^\/api\/prompt\/save$/, /^\/api\/prompt\/history\/[^/]+$/,
    /^\/api\/prompt\/history\/[^/]+\/[^/]+$/, /^\/api\/prompt\/generate$/, /^\/api\/prompt\/submit$/,
    /^\/api\/aifeng\/chat$/, /^\/api\/harness\/status$/, /^\/api\/harness\/control$/,
    /^\/api\/harness\/draft$/, /^\/api\/harness\/[^/]+\/process$/, /^\/api\/harness\/[^/]+\/release$/,
    /^\/api\/jobs$/, /^\/api\/jobs\/[^/]+$/,
  ];
  const viewsDir = path.join(WEBUI, 'views');
  const apis = new Set();
  for (const f of fs.readdirSync(viewsDir).filter(f => f.endsWith('.ejs'))) {
    const s = fs.readFileSync(path.join(viewsDir, f), 'utf8');
    // 捕获 fetch('URL' + 拼接...) 整段：字面部分 + 后续 +变量 段数
    for (const m of s.matchAll(/fetch\(\s*['"`](\/api\/[^'"`]+?)['"`]([^)]{0,200})\)/g)) {
      const base = m[1].replace(/\/$/, '');
      const suffix = m[2] || '';
      // 归一化：变量段→/x；引号字面段→保留原文（'/scaffold'）；纯 '/' 分隔符跳过（下段变量自带 /）
      let clean = base;
      for (const mm of suffix.matchAll(/\+\s*([^+,)]+)/g)) {
        const expr = mm[1].trim();
        const q = expr.match(/^['"`](.*)['"`]$/);
        if (q) {
          const lit = q[1];
          if (lit === '/') continue;
          clean += lit.startsWith('/') ? lit : '/' + lit;
        } else {
          clean += '/x';
        }
      }
      clean = clean.replace(/\/$/, '');
      apis.add(`${f} :: ${m[1].slice(0, 60)}`);
      // fileUrl()  helper 动态拼的 /api/projects/<名>/file/<路径> 走白名单路由，单独记
      ROUTES.some(rx => rx.test(clean))
        ? pass('wiring', `接线 ${m[1].slice(0, 50)}`, f)
        : fail('wiring', `接线 ${m[1].slice(0, 50)}`, `无匹配路由 (${f}，归一化=${clean})`);
    }
    // fileUrl helper：拼 /api/projects/<name>/file/<rel>，对应白名单文件路由
    if (/function fileUrl/.test(s) && /\/api\/projects\/.*\/file\//.test(s))
      pass('wiring', '接线 fileUrl helper', `${f} → /api/projects/:name/file/*`);
    // harness.ejs 用变量 url 拼 harness 接口：确认目标都在路由表
    if (/\/api\/harness\//.test(s) && /fetch\(url/.test(s)) {
      const targets = [...s.matchAll(/['"`](\/api\/harness\/[a-z]+)['"`]/g)].map(x => x[1]);
      const ok = targets.length > 0 && targets.every(t =>
        ['/api/harness/status', '/api/harness/control', '/api/harness/draft'].includes(t) ||
        /\/api\/harness\/[^/]+\/(process|release)/.test(t + '/x'));
      ok ? pass('wiring', '接线 harness变量url', `${f}: ${targets.join(',')}`.slice(0, 100))
         : warn('wiring', '接线 harness变量url', `${f} 未识别目标`);
    }
  }
  // 动态拼接的 history/:slug/:file 也要覆盖（prompt.ejs 用变量拼）
  const pejs = fs.readFileSync(path.join(viewsDir, 'prompt.ejs'), 'utf8');
  pejs.includes('/api/prompt/history/')
    ? pass('wiring', '接线 history文件下载', 'prompt.ejs 动态拼接，已在路由表')
    : warn('wiring', '接线 history文件下载', '未发现调用');
}

// ============ 9) XSS 拼装审计 ============
// 08 位置规范与 09 施工图 P8：innerHT ML 拼接分三级
//   pass = 服务端/页面常量硬编码、经 esc() / textContent / encodeURIComponent 转义
//   warn = 服务端返回字段未转义、文件名回显（低风险，建议 esc）
//   fail = 明显用户输入面的未转义 innerHTML
// 同时过滤行内注释和文档引用的假代码，减少误报。
{
  const viewsDir = path.join(WEBUI, 'views');
  // --- 安全常量白名单 ---
  const SAFE_OBJECTS = ['STAGES', 'DIRS', 'TASKS', 'GROUPS', 'LVCLASS', 'GROUP_LABEL'];
  const SAFE_CALLEES = ['pillFor'];
  for (const f of fs.readdirSync(viewsDir).filter(f => f.endsWith('.ejs'))) {
    const lines = fs.readFileSync(path.join(viewsDir, f), 'utf8').split('\n');
    lines.forEach((ln, i) => {
      if (!/\.innerHTML\s*=/.test(ln) || !/\+/.test(ln)) return;
      const trimmed = ln.replace(/^\s+/, '');
      // 跳过行内注释行
      if (trimmed.startsWith('//') || trimmed.startsWith('/*') || trimmed.startsWith('*')) return;

      // 向前找 forEach 常量定义（windowFrom 向前扩 10 行，捕获 TASKS.filter → items.forEach 等链条）
      const windowFrom = Math.max(0, i - 10);
      const window16 = lines.slice(windowFrom, i + 6).join('\n');
      const hasEsc = /esc\(|textContent|encodeURIComponent|\.replace\(/.test(window16);

      // --- pass 1：页面级常量赋值行 ---
      const assignsSafeObject = SAFE_OBJECTS.some(obj =>
        new RegExp(`^\\s*(var|let|const)\\s+${obj}\\s*=`, 'm').test(window16)
      );
      if (assignsSafeObject) {
        pass('xss', `${f}:${i + 1} innerHTML拼接`, '页面级常量赋值/拼接，无输入面');
        return;
      }

      // --- pass 2：引用 STAGES.forEach(function (s)) 之类的常量迭代行 ---
      const usesSafeCallee = SAFE_CALLEES.some(fn => new RegExp(`${fn}\\(`).test(ln));
      const forEachConst = SAFE_OBJECTS.some(obj =>
        new RegExp(`${obj}\\.(?:forEach|filter)\\s*\\(\\s*(?:function\\s*\\(\\s*([a-z_])|([a-z_])\\s*=>)`).test(window16) ||
        new RegExp(`${obj}\\[`).test(window16)
      );
      if (forEachConst || usesSafeCallee) {
        if (hasEsc) pass('xss', `${f}:${i + 1} innerHTML拼接`, '引用服务端常量 forEach + esc/转义，安全');
        else pass('xss', `${f}:${i + 1} innerHTML拼接`, '引用服务端常量 forEach（STAGES/TASKS/DIRS/LVCLASS），低风险');
        return;
      }

      // --- pass 3：经转义 ---
      if (hasEsc) {
        pass('xss', `${f}:${i + 1} innerHTML拼接`, '经 esc/转义，安全');
        return;
      }

      // --- warn 级：服务端字段未转义 / 文件名回显 ---
      const serverFields = /it\.(file|time|size)|s\.(name|status|log)|j\.(title|tags|desc)/.test(ln);
      const fileEcho = /it\.file/.test(ln);
      warn('xss', `${f}:${i + 1} innerHTML拼接`, (fileEcho ? '文件名回显建议 esc：' : serverFields ? '服务端字段建议转义：' : '未见常量源/转义：') + trimmed.slice(0, 140));
    });
  }
}

// ============ 9b) 代码侧红线锁（静态）：安全闸字符串防删 / 零send路由 / pipeline编译 / i18n用词 ============
{
  // B1 divergent 人设安全闸：step1 强制 ready_for_click、step4 命中即 HOLD——字符串被删即 fail
  const gates = [
    ['pipeline/step1_script.py', ['ready_for_click', 'divergent']],
    ['pipeline/step4_queue.py', ['ready_for_click', 'HOLD']],
  ];
  for (const [f, needles] of gates) {
    const p = path.join(PROJECT, f);
    if (!fs.existsSync(p)) { fail('codegate', `安全闸 ${f}`, '文件不存在'); continue; }
    const s = fs.readFileSync(p, 'utf8');
    const missing = needles.filter(n => !s.includes(n));
    missing.length ? fail('codegate', `安全闸 ${f}`, `缺字符串: ${missing.join(',')}`) : pass('codegate', `安全闸 ${f}`, needles.join('/'));
  }
  // leads-api 永不允许出现 send 路由（与 3b 在线锁双保险）
  {
    const s = fs.readFileSync(path.join(WEBUI, 'src/routes/leads-api.ts'), 'utf8');
    /router\.(post|get|put|patch|all)\([^)]*send/i.test(s)
      ? fail('codegate', 'leads-api 零 send 路由', '发现 send 路由定义')
      : pass('codegate', 'leads-api 零 send 路由', '无 send 端点');
  }
  // pipeline 全量 py_compile
  {
    const pys = fs.readdirSync(path.join(PROJECT, 'pipeline')).filter(f => f.endsWith('.py'));
    try {
      execSync(`python -m py_compile ${pys.map(f => `pipeline/${f}`).join(' ')}`,
        { cwd: PROJECT, encoding: 'utf8', timeout: 60000, stdio: ['ignore', 'pipe', 'pipe'] });
      pass('codegate', 'pipeline py_compile', `${pys.length} 个脚本 0 错`);
    } catch (e) {
      const out = String((e && (e.stdout || e.stderr)) || '');
      fail('codegate', 'pipeline py_compile', out.split('\n').filter(l => /Error/.test(l)).slice(0, 3).join(' ; ').slice(0, 300) || String(e).slice(0, 200));
    }
  }
  // i18n：views 用到的每个 t('key') 叶子必须能在 zh/en 词典里找到（叶子名匹配，形态保险）
  {
    const zhS = fs.readFileSync(path.join(WEBUI, 'src/i18n/zh.ts'), 'utf8');
    const enS = fs.readFileSync(path.join(WEBUI, 'src/i18n/en.ts'), 'utf8');
    const used = new Set();
    for (const f of fs.readdirSync(path.join(WEBUI, 'views')).filter(f => f.endsWith('.ejs'))) {
      const s = fs.readFileSync(path.join(WEBUI, 'views', f), 'utf8');
      for (const m of s.matchAll(/\bt\('([a-zA-Z0-9_.]+)'/g)) used.add(m[1]);
    }
    const missZh = [...used].filter(k => !new RegExp(`\\b${k.split('.').pop()}\\s*:`, 'm').test(zhS));
    const missEn = [...used].filter(k => !new RegExp(`\\b${k.split('.').pop()}\\s*:`, 'm').test(enS));
    missZh.length ? fail('i18n', 'views 用词 zh 全覆盖', missZh.slice(0, 5).join(',')) : pass('i18n', 'views 用词 zh 全覆盖', `${used.size} 个 key`);
    missEn.length ? fail('i18n', 'views 用词 en 全覆盖', missEn.slice(0, 5).join(',')) : pass('i18n', 'views 用词 en 全覆盖', `${used.size} 个 key`);
  }
}

// ============ 10) 浏览器：溢出 + console + 内层横滑 + 小字 + 图越界 + 控件越界 ============
// playwright-core 零依赖兜底：webui 无 node_modules 时从本机已有安装按 file:// 动态加载
async function loadPlaywright() {
  try { return await import('playwright-core'); } catch {}
  const FALLBACKS = [
    'file:///C:~/fengyuwang_4/node_modules/playwright-core/index.mjs',
    'file:///C~/.claude/skills/gstack/node_modules/playwright-core/index.mjs',
  ];
  for (const u of FALLBACKS) {
    try { return await import(u); } catch {}
  }
  console.error('FATAL: playwright-core not found (no webui node_modules, no fallback install)');
  process.exit(2);
}
const { chromium } = await loadPlaywright();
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
const browser = await chromium.launch({ executablePath: findEdge() || undefined, args: ['--no-sandbox'] });
const page = await browser.newPage();
const netBad = [];
page.on('response', (r) => {
  const u = r.url();
  if (u.startsWith(BASE) && r.status() >= 400 && !u.includes('/thumb') && !u.includes('favicon'))
    netBad.push(`${r.status()} ${u.replace(BASE, '')}`);
});
page.on('pageerror', (e) => netBad.push(`pageerror ${String(e).slice(0, 120)}`));
const cerr = [];
page.on('console', (m) => { if (m.type() === 'error') cerr.push(m.text().slice(0, 160)); });

for (const route of PAGES) {
  try {
    await page.goto(BASE + route, { waitUntil: 'networkidle', timeout: 30000 });
    await page.waitForTimeout(2200);
  } catch (e) { fail('browser', `${route} 加载`, String(e).slice(0, 120)); continue; }
  pass('browser', `${route} 加载`, 'networkidle 可达');
  for (const w of WIDTHS) {
    await page.setViewportSize({ width: w, height: 900 });
    await page.waitForTimeout(500);
    const f = await page.evaluate(() => {
      const out = { ox: null, child: [], ctl: [], img: [], tiny: 0, hscroll: [], tables: [], contrast: [] };
      const vw = document.documentElement.clientWidth;
      const hidden = (el) => {
        if (el.closest('.fm-lightbox')) return true;
        const r = el.getBoundingClientRect();
        if (r.width === 0 && r.height === 0) return true;
        const sb = el.closest('.fm-sidebar');
        if (sb) {
          const sbr = sb.getBoundingClientRect();
          if (sbr.right <= 4 || sbr.left >= vw - 4) return true;
        }
        return false;
      };
      // --- WCAG 对比度探测（热点榜 muted 灰字病：加严后 ratio<3 fail / <4.5 记录） ---
      const parseC = (s) => {
        const m = /rgba?\(([^)]+)\)/.exec(s || '');
        if (!m) return null;
        const p = m[1].split(',').map(Number);
        return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 };
      };
      const blend = (fg, bg) => ({ r: fg.r * fg.a + bg.r * (1 - fg.a), g: fg.g * fg.a + bg.g * (1 - fg.a), b: fg.b * fg.a + bg.b * (1 - fg.a) });
      const lum = (c) => {
        const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); };
        return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b);
      };
      const effBg = (el) => {
        let n = el; // 元素自身的不透明底优先（a.active 橙底白字这类，跳过自身会误算成白底）
        while (n && n !== document.documentElement) {
          const c = parseC(getComputedStyle(n).backgroundColor);
          if (c && c.a > 0.9) return c;
          n = n.parentElement;
        }
        return { r: 250, g: 249, b: 245 }; // --bg
      };
      const seenC = new Set();
      document.querySelectorAll('p,li,td,th,span,small,label,h1,h2,h3,h4,a,em,strong,button').forEach((el) => {
        if (!(el instanceof HTMLElement) || hidden(el)) return;
        if (el.closest('.fm-brand')) return; // 品牌标装饰字，与静态白名单一致
        const own = [...el.childNodes].filter(n => n.nodeType === 3).map(n => n.textContent).join('').trim();
        if (own.length < 2) return;
        const cs = getComputedStyle(el);
        const fg = parseC(cs.color);
        if (!fg) return;
        const bg = effBg(el);
        const fgc = fg.a < 1 ? blend(fg, bg) : fg;
        const L1 = lum(fgc), L2 = lum(bg);
        const ratio = (Math.max(L1, L2) + 0.05) / (Math.min(L1, L2) + 0.05);
        const size = parseFloat(cs.fontSize), bold = parseInt(cs.fontWeight, 10) >= 700;
        const need = (size >= 24 || (size >= 18.66 && bold)) ? 3 : 4.5;
        const sel = el.tagName.toLowerCase() + '.' + String(el.className).split(/\s+/).slice(0, 2).join('.');
        const txt = own.replace(/[^\x20-\x7e]/g, '?').slice(0, 30);
        if (ratio < 3) {
          // 硬伤：连大字号 3:1 都不过
          const key = sel + '|' + Math.round(ratio * 100);
          if (!seenC.has(key) && out.contrast.length < 6) {
            seenC.add(key);
            out.contrast.push(sel + ' ' + ratio.toFixed(2) + ':1 need ' + need + ' (' + size + 'px' + (bold ? ' b' : '') + ') ' + txt);
          }
        } else if (ratio < need && out.contrast.length < 6) {
          // warn 档：不到正文 4.5:1（归入 contrast 节但标 W，由 Node 侧降为 warn）
          const key = 'W' + sel + '|' + Math.round(ratio * 100);
          if (!seenC.has(key)) {
            seenC.add(key);
            out.contrast.push('W ' + sel + ' ' + ratio.toFixed(2) + ':1 need ' + need + ' (' + size + 'px' + (bold ? ' b' : '') + ') ' + txt);
          }
        }
      });
      if (document.documentElement.scrollWidth > vw + 1) {
        const bad = [];
        document.querySelectorAll('body *').forEach((el) => {
          if (hidden(el)) return;
          const r = el.getBoundingClientRect();
          if (r.right > vw + 1 || r.left < -1) bad.push(el.tagName.toLowerCase() + '.' + String(el.className).split(/\s+/).slice(0, 2).join('.'));
        });
        out.ox = [...new Set(bad)].slice(0, 6).join(' | ');
      }
      const seen = new Set();
      document.querySelectorAll('body *').forEach((el) => {
        if (!(el instanceof HTMLElement) || hidden(el)) return;
        const cs = getComputedStyle(el);
        if ((cs.overflowX === 'visible' || cs.overflowX === 'clip') && el.scrollWidth > el.clientWidth + 2 && el.clientWidth > 0) {
          const k = el.tagName + '|' + el.className;
          if (!seen.has(k) && seen.size < 8) {
            seen.add(k);
            const own = (el.textContent || '').trim();
            out.child.push({ k: k.slice(0, 70), t: own.length > 20 });
          }
        }
        if ((cs.overflowX === 'auto' || cs.overflowX === 'scroll') && el.scrollWidth > el.clientWidth + 2 && el.tagName !== 'PRE')
          out.hscroll.push(el.tagName.toLowerCase() + '.' + String(el.className).split(' ').slice(0, 2).join('.'));
      });
      document.querySelectorAll('button, select, input, textarea, a.fm-btn').forEach((el) => {
        if (!(el instanceof HTMLElement) || hidden(el)) return;
        const host = el.closest('.fm-card, .card, form, .fm-wrap, .pm-wrap, main');
        if (!host || host === el) return;
        const r = el.getBoundingClientRect(), h = host.getBoundingClientRect();
        if (r.right > h.right + 2 || r.left < h.left - 2) out.ctl.push(el.tagName + '.' + String(el.className).slice(0, 30));
      });
      document.querySelectorAll('body p, body li, body td').forEach((el) => {
        if (parseFloat(getComputedStyle(el).fontSize) < 12) out.tiny++;
      });
      [...document.images].forEach((img) => {
        if (hidden(img) || img.naturalWidth === 0) return;
        const host = img.closest('.fm-pcard, .fm-card, .cover, main');
        if (!host) return;
        const r = img.getBoundingClientRect(), h = host.getBoundingClientRect();
        if (r.right > h.right + 2 || r.left < h.left - 2) out.img.push((img.src || '').slice(-30));
      });
      document.querySelectorAll('table').forEach((t) => {
        const cells = t.rows[0] ? [...t.rows[0].cells].map(c => Math.round(c.getBoundingClientRect().width)) : [];
        let wrap = t.parentElement, wrapped = 'none';
        while (wrap && wrap !== document.body) {
          const cs = getComputedStyle(wrap);
          if (cs.overflowX === 'auto' || cs.overflowX === 'scroll') { wrapped = 'scroll'; break; }
          wrap = wrap.parentElement;
        }
        out.tables.push({ cols: cells.length, minCell: Math.min(...cells, 999), wrapped });
      });
      return out;
    });
    const tag = `${route} @${w}`;
    f.ox ? fail('overflow', tag, '横向溢出: ' + f.ox) : pass('overflow', tag, '无页面级溢出');
    {
      const txt = f.child.filter(c => c.t).map(c => c.k);
      const nt = f.child.filter(c => !c.t).map(c => c.k);
      // 加严：子撑里含真实文本（>20字符）说明是内容撑破卡片（suggestBox 长URL病）——fail；
      // 纯结构撑（空元素）降为 warn
      txt.length ? fail('overflow', tag + ' 子撑文本', txt.join(' ; ').slice(0, 200)) : pass('overflow', tag + ' 子撑文本', '无');
      nt.length ? warn('overflow', tag + ' 子撑非文本', nt.join(' ; ').slice(0, 200)) : pass('overflow', tag + ' 子撑非文本', '无');
    }
    {
      const hard = f.contrast.filter(s => !s.startsWith('W ')).map(s => s.slice(0, 120));
      const soft = f.contrast.filter(s => s.startsWith('W ')).map(s => s.slice(2, 122));
      // 硬伤（<3:1，连大字 3:1 都不过）= fail；3~4.5 的正文灰字 = warn
      hard.length ? fail('contrast', tag, hard.join(' ; ').slice(0, 400)) : pass('contrast', tag, '无 <3:1 硬伤');
      soft.length ? warn('contrast', tag + ' 4.5下', soft.join(' ; ').slice(0, 300)) : pass('contrast', tag + ' 4.5下', '无');
    }
    f.ctl.length ? fail('overflow', tag + ' 控件越界', f.ctl.join(',')) : pass('overflow', tag + ' 控件', '无越界');
    f.img.length ? fail('overflow', tag + ' 图越界', f.img.join(',')) : pass('overflow', tag + ' 图片', '无越界');
    f.tiny ? warn('design', tag + ' 小字', `${f.tiny} 处正文<12px`) : pass('design', tag + ' 字号', '正文≥12px');
    for (const t of f.tables) {
      if (t.minCell < 60 && t.wrapped !== 'scroll') fail('mobile', `${tag} 表格压瘪`, `${t.cols}列最小${t.minCell}px且无横滑容器`);
      else if (t.minCell < 60) pass('mobile', `${tag} 表格横滑`, `${t.cols}列容器内横滑`);
      else pass('mobile', `${tag} 表格`, `${t.cols}列可读`);
    }
  }
}
await browser.close();
netBad.length ? fail('browser', '网络失败', [...new Set(netBad)].slice(0, 10).join(' ; ')) : pass('browser', '网络失败', '无同源 4xx/5xx');
cerr.length ? warn('browser', 'console.error', [...new Set(cerr)].slice(0, 5).join(' ; ')) : pass('browser', 'console.error', '干净');

// ============ 11) 单入口合并：代码侧零硬编码 + 旧 8765 端口已死 ============
{
  // 08 位置规范 §6：一行定生死。注释说明与历史文档除外（只扫 py/ts/bat/ejs/json 代码侧）。
  // git grep 退出码：0=有命中，1=零命中（即通过），2=出错。execSync 走系统 shell，
  // 不用 || true（cmd 不认），直接按 status + stdout 判定。
  let hitOut = '';
  let hitErr = false;
  try {
    hitOut = execSync(
      `git -C "${PROJECT}" grep -n -E "D:/|D:\\\\|C:/|C:\\\\|8765" -- ai-feng/src ai-feng/scripts ai-feng/config/settings.example.yaml webui/src webui/views pipeline/step1_script.py start-webui.bat config/harness.example.json`,
      { encoding: 'utf8' },
    ).trim();
  } catch (e) {
    if (e && e.status === 1) hitOut = String((e.stdout || '')).trim(); // exit 1 = 零命中
    else { hitErr = true; warn('hardcode', '代码侧零硬编码', '扫描未执行：' + String((e && e.message) || e).slice(0, 120)); }
  }
  if (!hitErr) {
    // 合规残留白名单：绑定缺省 host、LM Studio 本机默认回落、提示语里的回环地址
    const bad = hitOut.split('\n').filter(Boolean).filter((ln) =>
      !/FENGMEDIA_HOST|process\.env\.PORT|LMSTUDIO_BASE|127\.0\.0\.1:23457|localhost:23457/.test(ln) &&
      !/^[^:]+:\d+:\s*(\/\/|#|\*|REM)/.test(ln));
    bad.length === 0
      ? pass('hardcode', '代码侧零硬编码', hitOut ? '仅合规残留（绑定缺省/LM Studio 默认/注释说明）' : '零命中')
      : fail('hardcode', '代码侧零硬编码', bad.slice(0, 5).join(' ; ').slice(0, 400));
  }
  // 旧 8765 独立端口必须已死（单入口后只有一个 23457）
  try {
    const ctl = new AbortController();
    const t = setTimeout(() => ctl.abort(), 3000);
    await fetch('http://127.0.0.1:8765/health', { signal: ctl.signal }).then(
      () => fail('hardcode', '旧 8765 端口已死', '8765 仍有响应，独立后端未下线'),
      () => pass('hardcode', '旧 8765 端口已死', '连接被拒，单入口唯一'),
    ).finally(() => clearTimeout(t));
  } catch { pass('hardcode', '旧 8765 端口已死', '连接被拒，单入口唯一'); }
}

// ============ 11b) webui TS 类型检查（tsc --noEmit） ============
{
  try {
    execSync('npx tsc --noEmit', { cwd: WEBUI, encoding: 'utf8', timeout: 120000, stdio: ['ignore', 'pipe', 'pipe'] });
    pass('tsc', 'webui tsc --noEmit', '0 errors');
  } catch (e) {
    const out = String((e && (e.stdout || e.stderr)) || '');
    const errs = out.split('\n').filter(l => l.includes('error TS'));
    fail('tsc', 'webui tsc --noEmit', `${errs.length} errors; first: ${(errs[0] || out).trim().slice(0, 160)}`);
  }
}

// ============ 报告 ============
const summary = {
  pass: results.filter(r => r.level === 'pass').length,
  warn: results.filter(r => r.level === 'warn').length,
  fail: results.filter(r => r.level === 'fail').length,
};
fs.writeFileSync(OUT, JSON.stringify({ base: BASE, checked_at: new Date().toISOString(), summary, results }, null, 2), 'utf8');
console.log(`SUITES pass=${summary.pass} warn=${summary.warn} fail=${summary.fail}`);
for (const r of results.filter(r => r.level !== 'pass'))
  console.log(`[${r.level}] ${r.suite} :: ${r.check} :: ${r.detail}`);
console.log(`report → ${OUT}`);
process.exit(summary.fail ? 1 : 0);

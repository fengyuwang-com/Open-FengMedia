// MediaCrawler 产物 → signals 待裁决池 导入脚本（获客路线第一段）。
// 用法: node leads-import.mjs <MediaCrawler产物目录或文件> [--platform xxx] [--dry-run] [--db <路径>]
//   --platform  覆盖平台名（默认从路径推断，如 data/bili/... → bili）；
//               推断与覆盖都做常用名归一：bili→bilibili / dy→douyin / wb→weibo / ks→kuaishou
//   --dry-run   只解析与汇报，不写库（验证真实产物格式用，零风险）
//   --db        覆盖库路径（默认 <项目根>/content/leads/leads.db；仅测试夹具时用）
// 支持格式：.json（JSON 数组，实测产物形态）/ .jsonl（逐行 JSON）/ .csv（首行表头）；
//           目录入参时递归收集这三类文件，逐文件解析后一次性入库。
//
// ⛔ 红线（内建，永不放开）：
//   1. 本脚本只写 content/leads 的 signals 表，review_status 一律 pending，等人工裁决；
//   2. 绝不写 leads 意向池表——accepted 裁决是 webui /leads 页人的动作（leads-store.acceptSignal）；
//   3. 无任何触达/发送/回复逻辑，不联网、不读不写任何 key；
//   4. content/leads/leads.db 已在 .gitignore（本脚本不改这一事实，也绝不把 db 提交入库）。
//
// 去重：INSERT OR IGNORE 借 schema 的 UNIQUE(platform, source_type, source_ref) WHERE source_ref != ''；
//       无 source_ref（无任何 ID 字段）的条目不入库，只计入 skipped-no-ref 警告，避免每次导入翻倍。
// 格式不支持/解析失败：整批先解析再入库（事务），失败即报错退出，不半写。
// 中文/编码：所有文件读取显式 utf8。node:sqlite 内置模块（Node>=22.5），零新依赖。
import fs from 'node:fs';
import path from 'node:path';

const PROJECT_ROOT = path.resolve(import.meta.dirname, '../..');
const DEFAULT_DB = path.join(PROJECT_ROOT, 'content', 'leads', 'leads.db');
const SCHEMA_SQL = path.join(PROJECT_ROOT, 'content', 'leads', 'schema.sql');

// ---- 入参 ----
const argv = process.argv.slice(2);
const flags = {};
const pos = [];
for (let i = 0; i < argv.length; i++) {
  if (argv[i] === '--dry-run') flags.dryRun = true;
  else if (argv[i] === '--platform') flags.platform = argv[++i];
  else if (argv[i] === '--db') flags.db = argv[++i];
  else if (argv[i].startsWith('--')) { console.error(`未知参数: ${argv[i]}`); process.exit(1); }
  else pos.push(argv[i]);
}
const target = pos[0];
if (!target) {
  console.error('用法: node leads-import.mjs <MediaCrawler产物目录或文件> [--platform xxx] [--dry-run] [--db <路径>]');
  process.exit(1);
}
const dbFile = flags.db ? path.resolve(flags.db) : DEFAULT_DB;

// ---- 平台名归一（对齐 content/leads/schema.sql 的 platform 词汇：bilibili / xhs / douyin ...）----
const PLATFORM_ALIAS = { bili: 'bilibili', dy: 'douyin', wb: 'weibo', ks: 'kuaishou' };
const normalizePlatform = (p) => PLATFORM_ALIAS[p] || p;

// ---- 字段候选表：MediaCrawler 各平台字段名不一（bili=video_id/desc，xhs=note_id，dy=aweme_id...）----
// 见 tools/mediacrawler/data/<平台>/json/ 实测样本，多候选兜底。
const K = {
  id:       ['comment_id', 'note_id', 'video_id', 'aweme_id', 'content_id', 'post_id', 'id'],
  url:      ['note_url', 'video_url', 'content_url', 'aweme_url', 'post_url', 'source_url', 'url'], // 不收 comment_id：是ID不是URL，落进 source_url 会变成纯数字
  title:    ['title'],
  text:     ['desc', 'content', 'text', 'description', 'summary'],
  author:   ['nickname', 'nickname_str', 'author', 'user_name', 'username', 'creator_name'],
  keyword:  ['source_keyword', 'search_keyword', 'keyword', 'query'],
  timeSec:  ['create_time', 'publish_time', 'time'],           // 秒级
  timeMs:   ['last_modify_ts', 'last_update_time', 'add_ts'], // 毫秒级
};
const pick = (o, keys) => { for (const k of keys) if (o[k] !== undefined && o[k] !== null && String(o[k]).trim() !== '') return o[k]; return undefined; };

// 逐条映射成 signals 行；返回 null 表示无法入库（无 ID）
function mapSignal(obj, platform, file) {
  const id = pick(obj, K.id);
  if (id === undefined) return null;
  const isComment = obj.comment_id !== undefined || obj.sub_comment_id !== undefined
    || (obj.content !== undefined && obj.video_url === undefined && obj.note_url === undefined && obj.aweme_id === undefined);
  const title = pick(obj, K.title);
  const text = pick(obj, K.text);
  const raw = [title, text].filter((v) => v !== undefined && v !== null).map(String).join('\n').slice(0, 5000);
  const tsSec = pick(obj, K.timeSec);
  const tsMs = pick(obj, K.timeMs);
  const epoch = Number(tsMs) > 1e12 ? Number(tsMs) / 1000 : Number(tsSec) || null;
  const crawledAt = epoch
    ? new Date(epoch * 1000).toISOString().slice(0, 19).replace('T', ' ')
    : null; // 缺失则落库默认 datetime('now')
  return {
    platform,
    source_type: isComment ? 'comment' : 'post',
    source_url: String(pick(obj, K.url) ?? ''),
    source_ref: String(id),
    author_handle: String(pick(obj, K.author) ?? ''),
    raw_text: raw,
    keyword_hit: String(pick(obj, K.keyword) ?? ''),
    crawled_at: crawledAt,
    _file: file,
  };
}

// ---- 文件解析（.json 数组 / .jsonl / .csv），失败抛错 → 整批不写 ----
function parseCsv(text) {
  const rows = [];
  let row = [], cell = '', inQ = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (inQ) {
      if (c === '"') { if (text[i + 1] === '"') { cell += '"'; i++; } else inQ = false; }
      else cell += c;
    } else if (c === '"') inQ = true;
    else if (c === ',') { row.push(cell); cell = ''; }
    else if (c === '\n' || c === '\r') {
      if (c === '\r' && text[i + 1] === '\n') i++;
      row.push(cell); rows.push(row); row = []; cell = '';
    } else cell += c;
  }
  if (cell !== '' || row.length) { row.push(cell); rows.push(row); }
  if (!rows.length) return [];
  const head = rows[0];
  return rows.slice(1).filter((r) => r.length > 1 || r[0] !== '').map((r) => Object.fromEntries(head.map((h, i) => [h.trim(), r[i] ?? ''])));
}

function parseFile(file) {
  const text = fs.readFileSync(file, 'utf8'); // 中文一律 utf8
  const ext = path.extname(file).toLowerCase();
  if (ext === '.json' || ext === '.jsonl') {
    if (ext === '.json') {
      try {
        const data = JSON.parse(text);
        if (Array.isArray(data)) return data;
        throw new Error('顶层不是 JSON 数组');
      } catch { /* 可能是逐行 JSONL 误存成 .json，落到 jsonl 分支重试 */ }
    }
    const items = [];
    for (const line of text.split(/\r?\n/)) {
      const s = line.trim();
      if (!s) continue;
      try { items.push(JSON.parse(s)); } catch { throw new Error(`${file}: 非 JSONL 行 → ${s.slice(0, 80)}`); }
    }
    if (!items.length) throw new Error(`${file}: 空文件或既非 JSON 数组也非 JSONL`);
    return items;
  }
  if (ext === '.csv') return parseCsv(text);
  throw new Error(`不支持的文件类型: ${file}（只认 .json / .jsonl / .csv）`);
}
// 顶层兜底：解析/读文件类错误给出清晰一行错误即退出（此时必然未开库，无半写）
process.on('uncaughtException', (e) => {
  console.error('导入失败:', e.message);
  process.exit(1);
});

// 收集目标（目录递归 / 单文件）
function collectFiles(t) {
  const st = fs.statSync(t);
  if (st.isFile()) return [t];
  const out = [];
  for (const e of fs.readdirSync(t, { withFileTypes: true, recursive: true })) {
    if (e.isFile() && ['.json', '.jsonl', '.csv'].includes(path.extname(e.name).toLowerCase())) {
      out.push(path.join(e.parentPath ?? e.path, e.name));
    }
  }
  if (!out.length) throw new Error(`目录下没有 .json / .jsonl / .csv 产物: ${t}`);
  return out;
}

// ---- 主流程：先整批解析成行，再一次性事务入库 ----
const files = collectFiles(target);
const rows = [];
const noRef = [];
for (const file of files) {
  // 平台：--platform 优先；否则从路径里找 MediaCrawler 的平台目录名
  let plat = flags.platform;
  if (!plat) {
    const m = file.replaceAll('\\', '/').match(/\/data\/([^/]+)\//);
    plat = m ? m[1] : 'unknown';
  }
  plat = normalizePlatform(plat);
  const items = parseFile(file);
  for (const obj of items) {
    if (typeof obj !== 'object' || obj === null) { noRef.push({ file, why: '非对象条目' }); continue; }
    const row = mapSignal(obj, plat, file);
    if (row) rows.push(row); else noRef.push({ file, why: '无可识别 ID 字段' });
  }
}
if (!rows.length) {
  console.error(`未解析到任何可导入条目（读 ${files.length} 个文件，${noRef.length} 条无 ID/非对象）。\n请确认这是 MediaCrawler 产物（data/<平台>/json/*.json / *.jsonl / *.csv）。`);
  process.exit(1);
}
console.log(`解析完成：${files.length} 个文件，${rows.length} 条可入库（另有 ${noRef.length} 条无 ID 跳过），平台=${[...new Set(rows.map((r) => r.platform))].join(',')}${flags.dryRun ? '，--dry-run 不写库' : `，库=${dbFile}`}`);

if (flags.dryRun) {
  const byType = rows.reduce((m, r) => ((m[r.source_type] = (m[r.source_type] || 0) + 1), m), {});
  console.log(`dry-run 汇总：post=${byType.post || 0} comment=${byType.comment || 0}；将全部以 review_status=pending 入 signals（人工裁决后才进意向池）。`);
  process.exit(0);
}

// 开库（缺库按 schema.sql 建表，与 leads-store.ts 同口径；SQLite 文件必须由引擎创建，
// 不能把 SQL 文本直接写进文件），事务批量 INSERT OR IGNORE
const { DatabaseSync } = await import('node:sqlite');
if (!fs.existsSync(dbFile)) fs.mkdirSync(path.dirname(dbFile), { recursive: true });
const db = new DatabaseSync(dbFile);
if (!fs.existsSync(dbFile) || db.prepare("SELECT COUNT(*) AS n FROM sqlite_master WHERE type='table' AND name='signals'").get().n === 0) {
  db.exec(fs.readFileSync(SCHEMA_SQL, 'utf-8'));
}
let inserted = 0, skipped = 0;
try {
  db.exec('BEGIN');
  // crawled_at 有无按行分流：混合批次里缺时间戳的行走无列语句，落 schema 默认 datetime('now')，不静默丢字段
  const BASE_COLS = 'platform, source_type, source_url, source_ref, author_handle, raw_text, keyword_hit';
  const stmtWith = db.prepare(
    `INSERT OR IGNORE INTO signals (${BASE_COLS}, crawled_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)`,
  );
  const stmtNo = db.prepare(
    `INSERT OR IGNORE INTO signals (${BASE_COLS}) VALUES (?, ?, ?, ?, ?, ?, ?)`,
  );
  for (const r of rows) {
    const base = [r.platform, r.source_type, r.source_url, r.source_ref, r.author_handle, r.raw_text, r.keyword_hit];
    const stmt = r.crawled_at ? stmtWith : stmtNo;
    if (stmt.run(...base, ...(r.crawled_at ? [r.crawled_at] : [])).changes === 1) inserted++; else skipped++;
  }
  db.exec('COMMIT');
} catch (e) {
  try { db.exec('ROLLBACK'); } catch { /* 回滚失败即整批未提交 */ }
  console.error('入库失败，已回滚（无半写）:', e.message);
  db.close();
  process.exit(1);
}
db.close();
console.log(`导入汇总：读到 ${rows.length} 条 → 新插 ${inserted} 条，去重跳过 ${skipped} 条${noRef.length ? `，无 ID 跳过 ${noRef.length} 条` : ''}。`);
console.log('全部以 review_status=pending 等人工裁决；红线：本脚本不入 leads 意向池、无触达逻辑。');

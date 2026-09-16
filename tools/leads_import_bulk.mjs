#!/usr/bin/env node
// leads.db 批量导入（W1 第一增量）——读 cleaned jsonl，批量插 leads 表。
// 用法：node tools/leads_import_bulk.mjs [--file content/leads/cleaned/<日期>.jsonl] [--commit]
//       node tools/leads_import_bulk.mjs --export-emails   （导出可发送邮箱列表到 stdout）
// 默认 dry-run：只校验和统计，不写库；--commit 才真写。
// 红线1：名单数据不进 git（raw/cleaned 已 gitignore）；去重靠 idx_leads_dedupe（platform+source_type+source_ref）。
// 红线2（PDPO 35G，不可关闭）：DNC（拒绝者永不再发）——content/leads/dnc.jsonl 若存在，
//        其中的邮箱在导入与导出全流程硬过滤，命中即丢弃并计数。无开关参数。

import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const projectDir = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const commit = args.includes('--commit');
const exportMode = args.includes('--export-emails');
const fileIdx = args.indexOf('--file');
const file = fileIdx >= 0 ? path.resolve(args[fileIdx + 1])
  : path.join(projectDir, 'content', 'leads', 'cleaned', new Date().toISOString().slice(0, 10) + '.jsonl');

// ---- DNC 硬过滤集合（无开关，存在即生效） ----
const dncFile = path.join(projectDir, 'content', 'leads', 'dnc.jsonl');
const dncSet = new Set();
let dncRows = 0;
if (fs.existsSync(dncFile)) {
  for (const line of fs.readFileSync(dncFile, 'utf-8').split('\n')) {
    if (!line.trim()) continue;
    dncRows++;
    try {
      const rec = JSON.parse(line);
      const emails = [rec.email, rec.author_contact].filter(Boolean);
      for (const e of emails) {
        const addr = String(e).toLowerCase().trim();
        if (addr.includes('@')) dncSet.add(addr);
      }
    } catch { /* 坏行忽略 */ }
  }
}
const isDnc = (email) => !!email && dncSet.has(String(email).toLowerCase().trim());
if (dncRows > 0) console.log(`[dnc] loaded ${dncRows} rows, ${dncSet.size} unique emails (hard filter, no override)`);

if (!exportMode && !fs.existsSync(file)) {
  console.error('[import] file not found:', file);
  process.exit(1);
}

// 延迟加载 node:sqlite（Node>=22.5），不可用则只 dry-run 结构校验
let DatabaseSync = null;
try { DatabaseSync = require('node:sqlite').DatabaseSync; } catch {
  try { DatabaseSync = (await import('node:sqlite')).DatabaseSync; } catch {}
}

// ---- --export-emails 模式：导出 status != 'dropped' 且未命中 DNC 的邮箱到 stdout ----
if (exportMode) {
  if (!DatabaseSync) { console.error('[export] node:sqlite unavailable'); process.exit(1); }
  const db = new DatabaseSync(path.join(projectDir, 'content', 'leads', 'leads.db'));
  const rowsQ = db.prepare(`SELECT author_contact FROM leads WHERE status != 'dropped' AND author_contact != ''`);
  let dncFiltered = 0;
  const out = new Set();
  for (const row of rowsQ.all()) {
    const email = String(row.author_contact || '').toLowerCase().trim();
    if (!email.includes('@')) continue;
    if (isDnc(email)) { dncFiltered++; continue; }
    out.add(email);
  }
  for (const e of out) console.log(e);
  console.error(`[export] exported=${out.size} dnc_filtered=${dncFiltered}`);
  process.exit(0);
}

const PLATFORM = 'mingluji';                 // 来源平台（= leads.source）
const SOURCE_TYPE = 'directory_listing';     // 名单目录页（扩展枚举，schema 注释外新增）
const TAG = 'cold-email-w1';
const INTENT_SCORE = 70;                     // 有官网可做个性化素材的 HKTDC 系出口企业
const FIT_SCORE = 65;

const rows = fs.readFileSync(file, 'utf-8').split('\n').filter(Boolean).map(JSON.parse);
console.log(`[import] ${rows.length} rows from ${file} | mode=${commit ? 'COMMIT' : 'DRY-RUN'}`);

let valid = 0, invalid = 0, seenRef = new Set(), dupInFile = 0, dncDropped = 0;
for (const r of rows) {
  if (!r.company || (!r.email && !r.website)) { invalid++; continue; }
  if (isDnc(r.email)) { dncDropped++; continue; }   // PDPO 35G：拒绝者永不再发，硬过滤
  if (seenRef.has(r.source_url)) { dupInFile++; continue; }
  seenRef.add(r.source_url);
  valid++;
}
console.log(`[import] valid=${valid} invalid=${invalid} dupInFile=${dupInFile} dncDropped=${dncDropped}`);

if (!commit) {
  for (const r of rows.slice(0, 5)) {
    console.log(`  sample: ${r.company} | ${r.email || '-'} | ${r.website || '-'}`);
  }
  console.log('[import] dry-run OK（加 --commit 才真写库）');
  process.exit(0);
}

if (!DatabaseSync) {
  console.error('[import] node:sqlite unavailable, cannot commit');
  process.exit(1);
}

const db = new DatabaseSync(path.join(projectDir, 'content', 'leads', 'leads.db'));
const insert = db.prepare(
  `INSERT INTO leads (platform, source_type, source_url, source_ref, author_handle, author_contact, summary, tag, intent_score, fit_score, score_method)
   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'rule')`
);
const exists = db.prepare('SELECT id FROM leads WHERE platform = ? AND source_type = ? AND source_ref = ?');

let inserted = 0, skipped = 0;
db.exec('BEGIN');
for (const r of rows) {
  if (!r.company || (!r.email && !r.website)) continue;
  if (isDnc(r.email)) { dncDropped++; continue; }   // PDPO 35G：硬过滤，双保险
  const ref = r.source_url || 'name:' + r.company;
  if (exists.get(PLATFORM, SOURCE_TYPE, ref)) { skipped++; continue; }
  insert.run(
    PLATFORM, SOURCE_TYPE, r.source_url || '', ref,
    r.company,                       // author_handle = 公司名称
    r.email || '',                   // author_contact = 公司名义邮箱（已过清洗）
    `${r.category || ''} | ${r.website || ''} | ${r.personalization_note || ''}`.slice(0, 300),
    TAG, INTENT_SCORE, FIT_SCORE,
  );
  inserted++;
}
db.exec('COMMIT');
console.log(`[import] committed: inserted=${inserted} skipped(existing)=${skipped} dncDropped=${dncDropped}`);

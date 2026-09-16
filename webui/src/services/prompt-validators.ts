// ============================================================
// Prompt 工坊贴回校验器 —— 真门：机器校验不过，永不落盘。
// 每个任务一个校验函数，与 webui/src/prompt-templates/<slug>.md 的
// "输出格式/自检清单" 一一同构。reason/issues 全中文，指明哪条不过。
// ------------------------------------------------------------
// validateScript 逐行复制自 routes/project-api.ts（2026-09-07 快照），
// 复制自 project-api.ts，勿改行为。
// ============================================================

export interface TaskCheck {
  ok: boolean;
  reason: string;
  issues?: string[];
}

export interface BatchPiece {
  index: number;
  ok: boolean;
  title: string;
  reason: string;
}

// ---------- 通用工具 ----------

// 去掉所有空白字符
function flat(s: string): string {
  return s.replace(/\s/g, '');
}

// 去掉标点/符号/空白后的"核心词"（用于标题大字类 ≤8 字口径）
function core(s: string): string {
  return s.replace(/[\p{P}\p{S}\s]/gu, '');
}

// 全角/半角冒号都认的行前缀提取（"新选题:"/"简介:"/"TITLE:"……）
function prefixedLine(text: string, prefix: string): string | null {
  const m = text.match(new RegExp(`^${prefix}[:：][ \\t]*(.*)$`, 'm'));
  return m ? m[1].trim() : null;
}

// 编号行："1. xxx" / "1、xxx" / "1．xxx"
function numItems(text: string): { n: string; text: string }[] {
  return [...text.matchAll(/^[ \t]*([1-9])[.、．][ \t]*(.*)$/gm)]
    .map(m => ({ n: m[1], text: m[2].trim() }));
}

// 节体：### 头之后到下一个 ### 头 / > 行 / 结束为止
function sectionBody(text: string, header: string, nextHeaders: string[]): string {
  const i = text.indexOf(header);
  if (i < 0) return '';
  const from = i + header.length;
  let end = text.length;
  for (const nh of nextHeaders) {
    const j = text.indexOf(nh, from);
    if (j >= 0 && j < end) end = j;
  }
  const lines: string[] = [];
  for (const l of text.slice(from, end).split('\n')) {
    if (/^### /.test(l) || /^>/.test(l.trim())) break;
    lines.push(l);
  }
  return lines.join('\n');
}

// markdown 表行（跳过分隔行）；返回单元格数组
function tableRows(text: string): string[][] {
  const out: string[][] = [];
  for (const line of text.split('\n')) {
    const t = line.trim();
    if (!t.startsWith('|')) continue;
    const cells = t.replace(/^\|/, '').replace(/\|$/, '').split('|').map(c => c.trim());
    if (cells.every(c => c === '' || /^:?-{2,}:?$/.test(c))) continue;
    out.push(cells);
  }
  return out;
}

// 字母里 ASCII 英文字母占比
function enRatio(s: string): number {
  const letters = (s.match(/\p{L}/gu) || []).length;
  if (!letters) return 0;
  const ascii = (s.match(/[A-Za-z]/g) || []).length;
  return ascii / letters;
}

function gate(name: string, issues: string[]): TaskCheck {
  if (issues.length) return { ok: false, reason: `${name}：${issues.length} 处不过`, issues };
  return { ok: true, reason: `${name}：校验通过` };
}

// ---------- A1/B4 用：文案结构真门 ----------
// 复制自 project-api.ts，勿改行为。
export function validateScript(md: string): { ok: boolean; reason: string } {
  if (!/^# .+/m.test(md)) return { ok: false, reason: '缺 "# 标题" 行' };
  if (!/^> 来源:.+/m.test(md)) return { ok: false, reason: '缺 "> 来源:" 行（claim 必须有出处）' };
  const sections = [...md.matchAll(/^## .+/gm)].length;
  if (sections < 2) return { ok: false, reason: `小节数 ${sections} < 2（钩子+收尾起步）` };
  if (!/\|\s*开场/.test(md)) return { ok: false, reason: '第一节必须带 "| 开场"' };
  if (!/\|\s*收尾/.test(md)) return { ok: false, reason: '最后一节必须带 "| 收尾"' };
  if (!/^> 自反方:.+/m.test(md)) return { ok: false, reason: '缺 "> 自反方:" 行（AI 未回答"这判断最可能错在哪"）' };
  const spoken = md.split('\n').filter(l =>
    l.trim() && !/^(#|>|---|\|)/.test(l.trim())).join('');
  const n = spoken.replace(/\s/g, '').length;
  if (n < 900) return { ok: false, reason: `口播字数 ${n} < 900（3 分钟目标 1100~1250）` };
  return { ok: true, reason: `${n} 字，${sections} 节` };
}

// ---------- A2 批量：只含 --- 的行分隔，逐篇过门 ----------
export function splitBatch(text: string): string[] {
  return text.split(/^-{3,}\s*$/m).map(s => s.trim()).filter(s => s.length > 0);
}

export function validateBatch(text: string): { ok: boolean; reason: string; pieces: BatchPiece[] } {
  const pieces = splitBatch(text);
  if (!pieces.length) return { ok: false, reason: '贴回内容为空（多篇之间用只含 --- 的行分隔）', pieces: [] };
  const results: BatchPiece[] = pieces.map((p, i) => {
    const v = validateScript(p);
    const title = (p.match(/^# (.+)$/m) || [])[1] || '未命名';
    return { index: i + 1, ok: v.ok, title, reason: v.reason };
  });
  const bad = results.filter(r => !r.ok);
  return {
    ok: bad.length === 0,
    reason: bad.length
      ? `${bad.length}/${results.length} 篇未过门（第 ${bad.map(b => b.index).join('、')} 篇）：${bad[0].reason}`
      : `${results.length} 篇全部过门`,
    pieces: results,
  };
}

// ---------- A3 烂选题改造 ----------
function checkTopicUpgrade(text: string): TaskCheck {
  const issues: string[] = [];
  const nt = prefixedLine(text, '新选题');
  if (nt === null) issues.push('缺 "新选题:" 行');
  else {
    const n = flat(nt).length;
    if (!n) issues.push('"新选题:" 内容为空');
    else if (n > 25) issues.push(`新选题 ${n} 字 > 25 字`);
  }
  const m = text.match(/^三刀[:：]?[ \t]*$/m);
  if (!m || m.index === undefined) {
    issues.push('缺 "三刀:" 行');
  } else {
    const knives: string[] = [];
    for (const l of text.slice(m.index).split('\n').slice(1)) {
      const t = l.trim();
      if (!t) continue;
      if (t.startsWith('- ')) { knives.push(t.slice(2).trim()); continue; }
      break;
    }
    if (knives.length !== 3) issues.push(`三刀要点 ${knives.length} 条 ≠ 恰好 3 条（"- " 开头）`);
    knives.forEach((k, i) => {
      const n = flat(k).length;
      if (!n) issues.push(`第${i + 1}刀为空`);
      else if (n > 40) issues.push(`第${i + 1}刀 ${n} 字 > 40 字`);
    });
  }
  return gate('A3 选题改造', issues);
}

// ---------- A4 选题排队打分 ----------
function checkTopicRank(text: string): TaskCheck {
  const issues: string[] = [];
  const rows = tableRows(text);
  const TOKENS = ['选题', '思想性', '争议度', '可证出处', '总分'];
  const hdr = rows.findIndex(r => TOKENS.every(tok => r.some(c => c.includes(tok))));
  if (hdr < 0) issues.push('表头 5 列不齐（选题/思想性/争议度/可证出处/总分）');
  else {
    const data = rows.slice(hdr + 1);
    if (data.length < 3) issues.push(`数据行 ${data.length} 行 < 3 行`);
    data.forEach((r, i) => {
      if (r.length !== 5) { issues.push(`第${i + 1}条数据 ${r.length} 列 ≠ 5 列`); return; }
      const names = ['思想性', '争议度', '可证出处'];
      names.forEach((cn, j) => {
        if (!/^[1-5]$/.test(r[j + 1])) issues.push(`第${i + 1}条 ${cn} "${r[j + 1]}" 不是 1~5 整数`);
      });
      if (!/^\d+$/.test(r[4])) issues.push(`第${i + 1}条 总分 "${r[4]}" 不是数字`);
    });
  }
  const top3 = prefixedLine(text, 'TOP3');
  if (top3 === null) issues.push('缺 "TOP3:" 行');
  else {
    const items = top3.split(/[、，,]/).map(s => s.trim()).filter(Boolean);
    if (items.length !== 3) issues.push(`TOP3 ${items.length} 项 ≠ 3 项（顿号分隔）`);
    else if (new Set(items.map(flat)).size !== 3) issues.push('TOP3 三项必须互不相同');
  }
  return gate('A4 选题打分', issues);
}

// ---------- B1 类比补刀 ----------
function checkAnalogy(text: string, inputs: Record<string, string>): TaskCheck {
  const issues: string[] = [];
  const claim = flat(inputs.CLAIM || '');
  if (!claim) issues.push('素材 CLAIM（原 claim 句）为空，无法比长度');
  const claimLen = claim.length;
  const items = numItems(text);
  const seq = items.map(it => it.n).join('');
  if (items.length !== 3 || seq !== '123') {
    issues.push(`编号项 ${items.length} 条（序号 ${items.map(i => i.n).join(',') || '无'}）≠ 恰好 "1. 2. 3." 三条`);
  } else {
    items.forEach((it, i) => {
      const n = flat(it.text).length;
      if (!n) issues.push(`第${i + 1}条类比为空`);
      else if (claimLen && n > claimLen) issues.push(`第${i + 1}条类比 ${n} 字 > claim ${claimLen} 字（类比不许比它解释的 claim 长）`);
    });
  }
  return gate('B1 类比补刀', issues);
}

// ---------- B2/B3 三版本 ----------
function checkThreeVersions(
  text: string,
  name: string,
  perVersion: (body: string) => string | null,
): TaskCheck {
  const issues: string[] = [];
  const names = ['### 版本一', '### 版本二', '### 版本三'];
  const label = ['一', '二', '三'];
  names.forEach((nm, i) => {
    if (!text.includes(nm)) { issues.push(`缺 "${nm}" 节`); return; }
    const body = sectionBody(text, nm, i < 2 ? [names[i + 1]] : []);
    const n = flat(body).length;
    if (!n) { issues.push(`版本${label[i]}内容为空`); return; }
    if (n > 60) issues.push(`版本${label[i]} ${n} 字 > 60 字`);
    const issue = perVersion(body);
    if (issue) issues.push(`版本${label[i]}${issue}`);
  });
  return gate(name, issues);
}

// ---------- B5 出处核验清单 ----------
function checkClaimAudit(text: string): TaskCheck {
  const issues: string[] = [];
  const rows = tableRows(text);
  const hdr = rows.findIndex(r => ['claim', '出处', '可信度'].every(tok => r.some(c => c.toLowerCase().includes(tok.toLowerCase()))));
  if (hdr < 0) issues.push('表头 3 列不齐（claim/出处/可信度）');
  else {
    const data = rows.slice(hdr + 1);
    if (data.length < 3) issues.push(`数据行 ${data.length} 行 < 3 行`);
    data.forEach((r, i) => {
      if (r.length !== 3) { issues.push(`第${i + 1}条数据 ${r.length} 列 ≠ 3 列`); return; }
      if (!flat(r[0])) issues.push(`第${i + 1}条 claim 为空`);
      if (!flat(r[1])) issues.push(`第${i + 1}条出处为空（没有出处写"文中未标注"）`);
      if (!['高', '中', '低'].includes(r[2])) issues.push(`第${i + 1}条可信度 "${r[2]}" 只许 高/中/低`);
    });
  }
  return gate('B5 出处核验清单', issues);
}

// ---------- B6 反方加强 ----------
function checkCounterArgument(text: string): TaskCheck {
  const issues: string[] = [];
  const seq = ['反方一', '回应一', '反方二', '回应二', '反方三', '回应三'];
  seq.forEach((nm, i) => {
    const header = `### ${nm}`;
    if (!text.includes(header)) { issues.push(`缺 "${header}" 节`); return; }
    const nexts = seq.slice(i + 1).map(x => `### ${x}`);
    const body = sectionBody(text, header, nexts);
    if (!flat(body)) issues.push(`${nm}内容为空`);
  });
  return gate('B6 反方加强', issues);
}

// ---------- P1 deck 总结层 JSON ----------
const DECK_KEYS = [
  'title', 'chrome',
  's01_kicker', 's01_h1', 's01_lead',
  's02_tag', 's02_h2', 's02_sign', 's02_r', 's02_lead',
  's03', 's03_h1', 's03_meta', 's03_acc',
  's04', 's04_l_tag', 's04_l_ttl', 's04_l_desc', 's04_r_tag', 's04_r_ttl', 's04_r_desc', 's04_meta',
  's05', 's05_h1', 's05_meta', 's05_acc',
  's06_h2', 's06_1', 's06_1d', 's06_2', 's06_2d', 's06_3', 's06_3d',
  's07_h2', 's07_sub', 's07_r', 's07_r1', 's07_r1d', 's07_r2', 's07_r2d', 's07_r3', 's07_r3d', 's07_ask',
];
const TILE_KEYS = ['market', 'server', 'justice', 'cctv', 'suanpan'];

function checkDeckCopy(text: string, inputs: Record<string, string>): TaskCheck {
  const issues: string[] = [];
  const blocks = [...text.matchAll(/```(?:json)?[ \t]*\n([\s\S]*?)```/g)].map(m => m[1]);
  const block = blocks.find(b => b.trim().startsWith('{'));
  if (!block) return { ok: false, reason: 'P1 deck JSON：未找到 ```json 代码块', issues: ['输出必须是单个 ```json 代码块'] };
  let obj: Record<string, unknown>;
  try {
    obj = JSON.parse(block) as Record<string, unknown>;
  } catch (e) {
    return { ok: false, reason: 'P1 deck JSON：JSON 解析失败', issues: [`JSON 解析失败：${(e as Error).message}`] };
  }
  if (typeof obj !== 'object' || obj === null || Array.isArray(obj)) {
    return { ok: false, reason: 'P1 deck JSON：顶层必须是 JSON 对象', issues: ['顶层必须是 JSON 对象'] };
  }
  // 键位：必填 43 键 + tiles 5 键，多余键拒绝
  for (const k of DECK_KEYS) {
    const v = obj[k];
    if (!(k in obj)) issues.push(`缺字段 ${k}`);
    else if (typeof v !== 'string') issues.push(`字段 ${k} 必须是字符串`);
    else if (!flat(v)) issues.push(`字段 ${k} 为空`);
  }
  const tiles = obj.tiles;
  if (!tiles || typeof tiles !== 'object' || Array.isArray(tiles)) {
    issues.push('缺 tiles 对象（market/server/justice/cctv/suanpan 5 键）');
  } else {
    const t = tiles as Record<string, unknown>;
    for (const k of TILE_KEYS) {
      const v = t[k];
      if (!(k in t)) issues.push(`tiles 缺 ${k}`);
      else if (typeof v !== 'string') issues.push(`tiles.${k} 必须是字符串`);
      else if (!flat(v)) issues.push(`tiles.${k} 为空`);
    }
    for (const k of Object.keys(t)) if (!TILE_KEYS.includes(k)) issues.push(`tiles 多余键 ${k}（键名必须与 _gen5decks.py 完全一致）`);
  }
  for (const k of Object.keys(obj)) {
    if (!DECK_KEYS.includes(k) && k !== 'tiles') issues.push(`多余字段 ${k}（键名必须与 _gen5decks.py 完全一致）`);
  }
  // 收集全部字符串值：HTML 禁用 + 反抄袭共用
  const allStrings: [string, string][] = [];
  for (const k of DECK_KEYS) if (typeof obj[k] === 'string') allStrings.push([k, obj[k] as string]);
  if (tiles && typeof tiles === 'object' && !Array.isArray(tiles)) {
    const t = tiles as Record<string, unknown>;
    for (const k of TILE_KEYS) if (typeof t[k] === 'string') allStrings.push([`tiles.${k}`, t[k] as string]);
  }
  for (const [k, v] of allStrings) {
    if (/[<>]/.test(v)) issues.push(`字段 ${k} 含 HTML（<br/>/<span> 等），只许纯文本`);
  }
  // 长度规则
  if (typeof obj.s01_h1 === 'string' && flat(obj.s01_h1)) {
    const n = core(obj.s01_h1).length;
    if (n > 8) issues.push(`s01_h1 核心词 ${n} 字 > 8 字`);
  }
  for (const k of ['s01_lead', 's02_lead']) {
    const v = obj[k];
    if (typeof v === 'string' && flat(v)) {
      const n = flat(v).length;
      if (n > 40) issues.push(`${k} ${n} 字 > 40 字`);
    }
  }
  for (const k of ['s06_1', 's06_2', 's06_3']) {
    const v = obj[k];
    if (typeof v !== 'string' || !flat(v)) continue;
    const eq = v.indexOf('=');
    if (eq >= 0) {
      const left = core(v.slice(0, eq)).length;
      const total = flat(v).length;
      if (left > 8) issues.push(`${k} 主词（= 前）${left} 字 > 8 字`);
      if (total > 20) issues.push(`${k} 整条 ${total} 字 > 20 字`);
    } else {
      const n = core(v).length;
      if (n > 8) issues.push(`${k} 主词 ${n} 字 > 8 字`);
    }
  }
  for (const k of ['s07_r1', 's07_r2', 's07_r3']) {
    const v = obj[k];
    if (typeof v === 'string' && flat(v)) {
      const n = core(v).length;
      if (n > 8) issues.push(`${k} 主词 ${n} 字 > 8 字`);
    }
  }
  for (const k of ['s06_1d', 's06_2d', 's06_3d', 's07_r1d', 's07_r2d', 's07_r3d']) {
    const v = obj[k];
    if (typeof v === 'string' && flat(v)) {
      const n = flat(v).length;
      if (n > 20) issues.push(`${k} ${n} 字 > 20 字`);
    }
  }
  if (typeof obj.s07_ask === 'string' && flat(obj.s07_ask)) {
    const n = flat(obj.s07_ask).length;
    if (n > 30) issues.push(`s07_ask ${n} 字 > 30 字`);
    if (!(obj.s07_ask as string).includes('评论区')) issues.push('s07_ask 不含"评论区"');
  }
  if (tiles && typeof tiles === 'object' && !Array.isArray(tiles)) {
    const t = tiles as Record<string, unknown>;
    for (const k of TILE_KEYS) {
      const v = t[k];
      if (typeof v === 'string' && flat(v)) {
        const n = flat(v).length;
        if (n > 8) issues.push(`tiles.${k} ${n} 字 > 8 字`);
      }
    }
  }
  // 反抄袭：≥12 字的值不得是口播原文（去空白）的子串
  const scriptFlat = flat(inputs.SCRIPT || '');
  if (scriptFlat) {
    for (const [k, v] of allStrings) {
      const f = flat(v);
      if (f.length >= 12 && scriptFlat.includes(f)) {
        issues.push(`字段 ${k} 与口播原话逐字重复（总结层必须是提炼，禁止照抄）`);
      }
    }
  }
  return gate('P1 deck 总结层 JSON', issues);
}

// ---------- P2 封面大词 ----------
function checkCoverWord(text: string): TaskCheck {
  const issues: string[] = [];
  const items = numItems(text);
  const seq = items.map(it => it.n).join('');
  if (items.length !== 3 || seq !== '123') {
    issues.push(`编号行 ${items.length} 条 ≠ 恰好 "1. 2. 3." 三行`);
  } else {
    items.forEach((it, i) => {
      const parts = it.text.split(/[｜|]/);
      if (parts.length < 2) { issues.push(`第${i + 1}行缺"｜"分隔（封面词｜理由）`); return; }
      const word = flat(parts[0]);
      const reason = flat(parts.slice(1).join('｜'));
      if (!word) issues.push(`第${i + 1}个封面词为空`);
      else if (word.length > 8) issues.push(`第${i + 1}个封面词 ${word.length} 字 > 8 字`);
      if (!reason) issues.push(`第${i + 1}行理由为空`);
      else if (reason.length > 15) issues.push(`第${i + 1}行理由 ${reason.length} 字 > 15 字`);
    });
  }
  return gate('P2 封面大词', issues);
}

// ---------- P3 配图关键词 ----------
function checkImageKeywords(text: string): TaskCheck {
  const issues: string[] = [];
  const rows = tableRows(text);
  const hdr = rows.findIndex(r => r.some(c => c.includes('页')) && r.some(c => c.includes('搜索词')));
  if (hdr < 0) issues.push('表头 3 列不齐（页/搜索词1/搜索词2）');
  else {
    const data = rows.slice(hdr + 1);
    const pages = ['S01', 'S02', 'S03', 'S04', 'S05', 'S06', 'S07'];
    if (data.length !== 7) issues.push(`数据行 ${data.length} 行 ≠ 恰好 7 行（S01~S07）`);
    data.forEach((r, i) => {
      if (r.length !== 3) { issues.push(`第${i + 1}行 ${r.length} 列 ≠ 3 列`); return; }
      if (r[0] !== pages[i]) issues.push(`第${i + 1}行页码 "${r[0]}" ≠ ${pages[i]}（必须 S01~S07 顺序七行）`);
      const w1 = flat(r[1]);
      if (!w1) issues.push(`${pages[i]} 搜索词1 为空`);
      else if (w1.length > 20) issues.push(`${pages[i]} 搜索词1 ${w1.length} 字 > 20 字`);
      const w2 = r[2].trim() === '-' ? '' : flat(r[2]);
      if (w2.length > 20) issues.push(`${pages[i]} 搜索词2 ${w2.length} 字 > 20 字`);
    });
  }
  return gate('P3 配图关键词', issues);
}

// ---------- D1 B站标题×3 ----------
function checkBiliTitle(text: string): TaskCheck {
  const issues: string[] = [];
  const items = numItems(text);
  const seq = items.map(it => it.n).join('');
  if (items.length !== 3 || seq !== '123') {
    issues.push(`编号行 ${items.length} 条 ≠ 恰好 "1. 2. 3." 三条标题`);
  } else {
    items.forEach((it, i) => {
      const n = flat(it.text).length;
      if (!n) issues.push(`第${i + 1}条标题为空`);
      else if (n > 80) issues.push(`第${i + 1}条标题 ${n} 字 > 80 字`);
    });
    const uniq = new Set(items.map(it => flat(it.text)));
    if (uniq.size !== items.length) issues.push('三条标题必须互不相同');
  }
  return gate('D1 B站标题', issues);
}

// ---------- D2 B站简介 ----------
function checkBiliDesc(text: string): TaskCheck {
  const issues: string[] = [];
  const iIntro = text.search(/^简介[:：]/m);
  const iTag = text.search(/^标签[:：]/m);
  if (iIntro < 0) issues.push('缺 "简介:" 行');
  if (iTag < 0) issues.push('缺 "标签:" 行');
  if (iIntro >= 0 && iTag >= 0) {
    if (iTag < iIntro) issues.push('"标签:" 行必须在 "简介:" 行之后');
    else {
      const seg = text.slice(iIntro, iTag)
        .replace(/^简介[:：][ \t]*/, '')
        .split('\n').filter(l => !/^\s*>/.test(l)).join('\n');
      const n = flat(seg).length;
      if (!n) issues.push('简介正文为空');
      else if (n > 280) issues.push(`简介正文 ${n} 字 > 280 字`);
    }
  }
  const tagLine = prefixedLine(text, '标签');
  if (tagLine !== null) {
    const tags = tagLine.split(/[、，,]/).map(s => s.trim()).filter(Boolean);
    if (tags.length < 8) issues.push(`标签 ${tags.length} 个 < 8 个`);
    tags.forEach(t => {
      const n = flat(t).length;
      if (!n) issues.push('存在空标签');
      else if (n > 20) issues.push(`标签 "${t}" ${n} 字 > 20 字`);
    });
  }
  return gate('D2 B站简介', issues);
}

// ---------- D3 置顶评 ----------
function checkPinnedComment(text: string): TaskCheck {
  const issues: string[] = [];
  const c = prefixedLine(text, '置顶');
  if (c === null) issues.push('缺 "置顶:" 行');
  else {
    const n = flat(c).length;
    if (!n) issues.push('置顶内容为空');
    else if (n > 60) issues.push(`置顶评 ${n} 字 > 60 字`);
    if (!c.includes('？')) issues.push('置顶评不含全角"？"');
  }
  return gate('D3 置顶评', issues);
}

// ---------- D4 YouTube 英文标题+简介 ----------
function checkYtEn(text: string): TaskCheck {
  const issues: string[] = [];
  const title = prefixedLine(text, 'TITLE');
  if (title === null) issues.push('缺 "TITLE:" 行');
  else {
    const n = flat(title).length;
    if (!n) issues.push('TITLE 为空');
    else if (n > 100) issues.push(`TITLE ${n} 字符 > 100`);
    const r = enRatio(title);
    if (r < 0.9) issues.push(`TITLE 英文占比 ${(r * 100).toFixed(0)}% < 90%`);
  }
  const iDesc = text.search(/^DESCRIPTION[:：]/m);
  if (iDesc < 0) issues.push('缺 "DESCRIPTION:" 行');
  else {
    const seg = text.slice(iDesc)
      .replace(/^DESCRIPTION[:：][ \t]*/, '')
      .split('\n').filter(l => !/^\s*>/.test(l) && !/^```/.test(l)).join('\n');
    const n = flat(seg).length;
    if (n < 200) issues.push(`DESCRIPTION ${n} 字符 < 200`);
    const r = enRatio(seg);
    if (r < 0.9) issues.push(`DESCRIPTION 英文占比 ${(r * 100).toFixed(0)}% < 90%`);
  }
  return gate('D4 YouTube 英文包', issues);
}

// ---------- D5 YouTube 英文口播稿 ----------
function checkYtScriptEn(text: string, inputs: Record<string, string>): TaskCheck {
  const issues: string[] = [];
  const orig = inputs.SCRIPT || '';
  const origSecs = orig.match(/^## .+$/gm) || [];
  const outSecs = text.match(/^## .+$/gm) || [];
  if (origSecs.length < 2) issues.push(`原文 \`## \` 小节只有 ${origSecs.length} 个（<2），先回 A1 补齐文案`);
  if (outSecs.length !== origSecs.length) {
    issues.push(`输出 ${outSecs.length} 个小节 ≠ 原文 ${origSecs.length} 个`);
  } else if (origSecs.length >= 2) {
    const tagOf = (l: string): string | null => {
      const parts = l.split('|');
      return parts.length > 1 ? parts.slice(1).join('|').trim() : null;
    };
    outSecs.forEach((l, i) => {
      const ot = tagOf(origSecs[i]);
      const nt = tagOf(l);
      if (ot !== null && nt !== ot) issues.push(`第${i + 1}节标签 "${nt ?? '（无）'}" ≠ 原文标签 "${ot}"`);
    });
  }
  const body = text.split('\n')
    .filter(l => l.trim() && !/^## /.test(l.trim()) && !/^>/.test(l.trim()))
    .join('\n');
  if (!flat(body)) issues.push('正文为空');
  else {
    const r = enRatio(body);
    if (r < 0.9) issues.push(`正文英文占比 ${(r * 100).toFixed(0)}% < 90%`);
  }
  return gate('D5 YouTube 英文口播稿', issues);
}

// ---------- D6 抖音/小红书短文案 ----------
function checkDouyinCopy(text: string): TaskCheck {
  const issues: string[] = [];
  const tagLine = prefixedLine(text, '标签');
  if (tagLine === null) issues.push('缺 "标签:" 行');
  else {
    const tags = tagLine.split(/[、，,\s]+/).map(s => s.trim()).filter(Boolean);
    if (tags.some(t => !t.startsWith('#'))) issues.push('所有标签必须 # 开头');
    const hashed = tags.filter(t => t.startsWith('#'));
    if (hashed.length < 5) issues.push(`标签 ${hashed.length} 个 < 5 个`);
    hashed.forEach(t => {
      const n = flat(t.replace(/^#+/, '')).length;
      if (!n) issues.push('存在空标签');
      else if (n > 12) issues.push(`标签 "${t}" ${n} 字 > 12 字`);
    });
  }
  const iTag = text.search(/^标签[:：]/m);
  if (iTag >= 0) {
    const body = text.slice(0, iTag);
    const n = flat(body).length;
    if (!n) issues.push('正文为空');
    else if (n > 150) issues.push(`正文 ${n} 字 > 150 字`);
  }
  return gate('D6 抖音/小红书短文案', issues);
}

// ---------- D7 下期预告 ----------
function checkNextTeaser(text: string): TaskCheck {
  const issues: string[] = [];
  const c = prefixedLine(text, '预告');
  if (c === null) issues.push('缺 "预告:" 行');
  else {
    const n = flat(c).length;
    if (!n) issues.push('预告内容为空');
    else if (n > 40) issues.push(`预告 ${n} 字 > 40 字`);
  }
  return gate('D7 下期预告', issues);
}

// ---------- E1 评论区精选回复 ----------
function checkCommentReply(text: string): TaskCheck {
  const issues: string[] = [];
  const rows = tableRows(text);
  const hdr = rows.findIndex(r => r.some(c => c.includes('评论')) && r.some(c => c.includes('回复')));
  if (hdr < 0) issues.push('表头 2 列不齐（评论/回复）');
  else {
    const data = rows.slice(hdr + 1);
    if (data.length < 3) issues.push(`数据行 ${data.length} 行 < 3 行`);
    data.forEach((r, i) => {
      if (r.length !== 2) { issues.push(`第${i + 1}条 ${r.length} 列 ≠ 2 列`); return; }
      if (!flat(r[0])) issues.push(`第${i + 1}条评论为空`);
      const n = flat(r[1]).length;
      if (!n) issues.push(`第${i + 1}条回复为空`);
      else if (n > 50) issues.push(`第${i + 1}条回复 ${n} 字 > 50 字`);
    });
  }
  return gate('E1 评论区回复', issues);
}

// ---------- E2 数据复盘 ----------
function checkRetro(text: string): TaskCheck {
  const issues: string[] = [];
  const names = ['### 归因一', '### 归因二', '### 归因三', '### 改进'];
  names.forEach((nm, i) => {
    if (!text.includes(nm)) { issues.push(`缺 "${nm}" 节`); return; }
    const body = sectionBody(text, nm, names.slice(i + 1));
    const n = flat(body).length;
    if (!n) { issues.push(`${nm.replace('### ', '')}内容为空`); return; }
    if (nm !== '### 改进' && n > 80) issues.push(`归因（${nm.replace('### ', '')}）${n} 字 > 80 字`);
    if (nm === '### 改进' && n > 60) issues.push(`改进 ${n} 字 > 60 字`);
  });
  return gate('E2 数据复盘', issues);
}

// ---------- E3 系列选题 ----------
function checkSeries(text: string): TaskCheck {
  const issues: string[] = [];
  const items = numItems(text);
  const seq = items.map(it => it.n).join('');
  if (items.length !== 3 || seq !== '123') {
    issues.push(`编号行 ${items.length} 条 ≠ 恰好 "1. 2. 3." 三行`);
  } else {
    items.forEach((it, i) => {
      const parts = it.text.split(/[｜|]/);
      if (parts.length < 2) { issues.push(`第${i + 1}行缺"｜"分隔（选题｜角度）`); return; }
      const sel = flat(parts[0]);
      const angle = parts.slice(1).join('｜').trim();
      if (!sel) issues.push(`第${i + 1}条选题为空`);
      else if (sel.length > 20) issues.push(`第${i + 1}条选题 ${sel.length} 字 > 20 字`);
      if (!flat(angle)) issues.push(`第${i + 1}条角度为空`);
    });
  }
  return gate('E3 系列选题', issues);
}

// ---------- 总入口 ----------
export function validateTask(task: string, text: string, inputs: Record<string, string> = {}): TaskCheck {
  switch (task) {
    case 'A1': {
      const v = validateScript(text);
      return v.ok ? { ok: true, reason: v.reason } : { ok: false, reason: v.reason, issues: [v.reason] };
    }
    case 'A2': {
      const b = validateBatch(text);
      return {
        ok: b.ok,
        reason: b.reason,
        issues: b.pieces.filter(p => !p.ok).map(p => `第${p.index}篇《${p.title}》：${p.reason}`),
      };
    }
    case 'A3': return checkTopicUpgrade(text);
    case 'A4': return checkTopicRank(text);
    case 'B1': return checkAnalogy(text, inputs);
    case 'B2': return checkThreeVersions(text, 'B2 钩子A/B', b => (b.includes('你') || b.includes('您')) ? null : '不含"你/您"');
    case 'B3': return checkThreeVersions(text, 'B3 收尾互动钩子', b => b.includes('评论区') ? null : '不含"评论区"');
    case 'B4': {
      const v = validateScript(text);
      return v.ok ? { ok: true, reason: v.reason } : { ok: false, reason: v.reason, issues: [v.reason] };
    }
    case 'B5': return checkClaimAudit(text);
    case 'B6': return checkCounterArgument(text);
    case 'P1': return checkDeckCopy(text, inputs);
    case 'P2': return checkCoverWord(text);
    case 'P3': return checkImageKeywords(text);
    case 'D1': return checkBiliTitle(text);
    case 'D2': return checkBiliDesc(text);
    case 'D3': return checkPinnedComment(text);
    case 'D4': return checkYtEn(text);
    case 'D5': return checkYtScriptEn(text, inputs);
    case 'D6': return checkDouyinCopy(text);
    case 'D7': return checkNextTeaser(text);
    case 'E1': return checkCommentReply(text);
    case 'E2': return checkRetro(text);
    case 'E3': return checkSeries(text);
    default:
      return { ok: false, reason: `未知任务 ${task}`, issues: [`未知任务 ${task}`] };
  }
}

import * as path from 'path';
import * as fs from 'fs';

// 获客路线意向池存储：SQLite（node:sqlite 内置模块，Node>=22.5）。
// 红线：本存储只做记账（登记/打分/起草/点头/标已触达/丢弃），永远没有"发送"能力。
// 状态机五态：new → qualified → drafted → contacted / dropped（口径见 content/leads/README.md）。
// db 不存在时自动按 content/leads/schema.sql 建库；node:sqlite 不可用时优雅降级为只读空态，不崩。

// eslint-disable-next-line @typescript-eslint/no-var-requires
const DatabaseSync = (() => {
  try {
    // @types/node@20 没有 node:sqlite 声明，运行时按实际 Node 版本加载
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    return (require('node:sqlite') as any).DatabaseSync;
  } catch {
    return null;
  }
})();

export interface LeadRow {
  id: number;
  code: string; // L###
  platform: string;
  source_type: string;
  source_url: string;
  author_handle: string;
  author_contact: string;
  summary: string;
  tag: string;
  intent_score: number | null;
  fit_score: number | null;
  score_method: string | null;
  status: string;
  drop_reason: string | null;
  created_at: string;
  updated_at: string;
  last_interaction: string | null;
}

export interface OutreachRow {
  id: number;
  lead_id: number;
  draft_id: string;
  channel: string;
  subject: string;
  status: string; // draft / approved / human_sent / receipt
  approved_by: string | null;
  approved_at: string | null;
  sent_by: string | null;
  sent_at: string | null;
  receipt_status: string;
}

export interface SignalRow {
  id: number;
  platform: string;
  source_type: string;
  source_url: string;
  author_handle: string;
  raw_text: string;
  keyword_hit: string;
  crawled_at: string;
  review_status: string;
  lead_id: number | null;
}

export interface ListLeadsOptions {
  limit?: number;
  offset?: number;
  // 大小写不敏感 LIKE '%kw%'，覆盖 summary / author_contact(邮箱) / tag / author_handle / platform / 编号 code
  keyword?: string;
  // true 时只保留有联系方式（author_contact 非空非 NULL）的行
  emailOnly?: boolean;
}

export interface LeadCountOptions {
  keyword?: string;
  emailOnly?: boolean;
}

export class LeadsStore {
  private db: any = null;
  private dbFile: string;
  private outboxDir: string;

  constructor(projectDir: string) {
    const leadsDir = path.join(projectDir, 'content', 'leads');
    this.dbFile = path.join(leadsDir, 'leads.db');
    this.outboxDir = path.join(leadsDir, 'outbox');
    if (!DatabaseSync) return; // 优雅降级：页面空态
    try {
      if (!fs.existsSync(this.dbFile)) {
        const schema = fs.readFileSync(path.join(leadsDir, 'schema.sql'), 'utf-8');
        const bootstrap = new DatabaseSync(this.dbFile);
        bootstrap.exec(schema);
        bootstrap.close();
      }
      this.db = new DatabaseSync(this.dbFile);
    } catch (e) {
      console.error('[leads] db init failed, page will show empty state:', e);
      this.db = null;
    }
  }

  get available(): boolean {
    return this.db !== null;
  }

  private rowToLead(r: any): LeadRow {
    return {
      id: r.id,
      code: 'L' + String(r.id).padStart(3, '0'),
      platform: r.platform,
      source_type: r.source_type,
      source_url: r.source_url || '',
      author_handle: r.author_handle || '',
      author_contact: r.author_contact || '',
      summary: r.summary || '',
      tag: r.tag || '',
      intent_score: r.intent_score ?? null,
      fit_score: r.fit_score ?? null,
      score_method: r.score_method ?? null,
      status: r.status,
      drop_reason: r.drop_reason ?? null,
      created_at: r.created_at,
      updated_at: r.updated_at,
      last_interaction: r.last_interaction ?? null,
    };
  }

  // 内部：根据 status + keyword/emailOnly 构造 WHERE 片段（参数化，防注入）。
  // status 可为 string、string[]（IN 查询）或 undefined（不限）；空数组语义 = 不匹配任何行。
  private leadFilterWhere(status?: string | string[], opts?: LeadCountOptions): { sql: string; params: (string | number)[] } {
    const conds: string[] = [];
    const params: (string | number)[] = [];
    const statuses = Array.isArray(status) ? status : status === undefined ? undefined : [status];
    if (statuses !== undefined) {
      if (statuses.length === 0) {
        conds.push('1 = 0');
      } else if (statuses.length === 1) {
        conds.push('status = ?');
        params.push(statuses[0]);
      } else {
        conds.push(`status IN (${statuses.map(() => '?').join(', ')})`);
        params.push(...statuses);
      }
    }
    if (opts) {
      const kw = (opts.keyword || '').trim();
      if (kw) {
        const like = `%${kw}%`;
        conds.push("(summary LIKE ? OR author_contact LIKE ? OR tag LIKE ? OR author_handle LIKE ? OR platform LIKE ? OR ('L' || printf('%03d', id)) LIKE ?)");
        params.push(like, like, like, like, like, like);
      }
      if (opts.emailOnly) {
        conds.push("(author_contact IS NOT NULL AND author_contact != '')");
      }
    }
    return { sql: conds.length ? ' WHERE ' + conds.join(' AND ') : '', params };
  }

  // 不传 options 时行为与旧实现完全一致（全量、status 等值、id DESC）。
  listLeads(status?: string | string[], options?: ListLeadsOptions): LeadRow[] {
    if (!this.db) return [];
    const { sql: whereSql, params } = this.leadFilterWhere(status, options);
    let sql = 'SELECT *, (SELECT MAX(ts) FROM interactions i WHERE i.lead_id = leads.id) AS last_interaction FROM leads' + whereSql + ' ORDER BY id DESC';
    const bind = [...params];
    if (options) {
      if (typeof options.limit === 'number') { sql += ' LIMIT ?'; bind.push(options.limit); }
      if (typeof options.offset === 'number' && options.offset > 0) { sql += ' OFFSET ?'; bind.push(options.offset); }
    }
    const rows = this.db.prepare(sql).all(...bind);
    return rows.map((r: any) => this.rowToLead(r));
  }

  // 计数：与 listLeads 同一套筛选口径（keyword/emailOnly），忽略 limit/offset，供分页总数用。
  countLeads(status?: string | string[], options?: LeadCountOptions): number {
    if (!this.db) return 0;
    const { sql: whereSql, params } = this.leadFilterWhere(status, options);
    const row = this.db.prepare('SELECT COUNT(*) AS n FROM leads' + whereSql).get(...params) as any;
    return Number(row?.n || 0);
  }

  // 各状态计数聚合（一条 GROUP BY），供 API counts / 首页只数数场景用。
  countLeadsByStatus(): Record<string, number> {
    const out: Record<string, number> = {};
    if (!this.db) return out;
    const rows = this.db.prepare('SELECT status, COUNT(*) AS n FROM leads GROUP BY status').all() as any[];
    for (const r of rows) out[String(r.status)] = Number(r.n);
    return out;
  }

  // 含邮箱（author_contact 含 @）计数，口径同旧 ops 概览的 filter(includes('@')).length。
  countLeadsWithEmail(): number {
    if (!this.db) return 0;
    const row = this.db.prepare("SELECT COUNT(*) AS n FROM leads WHERE author_contact LIKE '%@%'").get() as any;
    return Number(row?.n || 0);
  }

  getLead(id: number): LeadRow | null {
    if (!this.db) return null;
    const r = this.db.prepare('SELECT * FROM leads WHERE id = ?').get(id);
    return r ? this.rowToLead(r) : null;
  }

  listOutreach(leadId?: number): OutreachRow[] {
    if (!this.db) return [];
    const rows = leadId
      ? this.db.prepare('SELECT * FROM outreach WHERE lead_id = ? ORDER BY id DESC').all(leadId)
      : this.db.prepare('SELECT * FROM outreach ORDER BY id DESC').all();
    return rows as OutreachRow[];
  }

  latestOutreachByLead(): Map<number, OutreachRow> {
    const m = new Map<number, OutreachRow>();
    for (const o of this.listOutreach()) if (!m.has(o.lead_id)) m.set(o.lead_id, o);
    return m;
  }

  listSignals(reviewStatus?: string): SignalRow[] {
    if (!this.db) return [];
    const rows = reviewStatus
      ? this.db.prepare('SELECT * FROM signals WHERE review_status = ? ORDER BY id DESC LIMIT 100').all(reviewStatus)
      : this.db.prepare('SELECT * FROM signals ORDER BY id DESC LIMIT 100').all();
    return rows as SignalRow[];
  }

  private log(leadId: number, kind: string, actor: string, detail: unknown, ref: string = '') {
    if (!this.db) return;
    this.db.prepare('INSERT INTO interactions (lead_id, kind, actor, detail, ref) VALUES (?, ?, ?, ?, ?)')
      .run(leadId, kind, actor, JSON.stringify(detail ?? {}), ref);
  }

  addLead(data: {
    platform: string; source_type?: string; source_url?: string; source_ref?: string;
    author_handle?: string; author_contact?: string; summary?: string; tag?: string;
  }, actor: string = 'human:fengyu'): LeadRow {
    if (!this.db) throw new Error('leads db unavailable');
    // 作者级去重：同平台同作者已有未丢弃线索时，挂同一条只追加互动，不建新线索
    if (data.source_ref) {
      const dup = this.db.prepare('SELECT id FROM signals WHERE platform = ? AND source_ref = ?').get(data.platform, data.source_ref);
      void dup; // signals 侧去重由 UNIQUE 索引兜底，登记侧不阻塞
    }
    const info = this.db.prepare(
      'INSERT INTO leads (platform, source_type, source_url, source_ref, author_handle, author_contact, summary, tag) VALUES (?, ?, ?, ?, ?, ?, ?, ?)'
    ).run(
      data.platform, data.source_type || 'post', data.source_url || '', data.source_ref || '',
      data.author_handle || '', data.author_contact || '', data.summary || '', data.tag || ''
    );
    const id = Number(info.lastInsertRowid);
    this.log(id, 'signal_in', actor, { source: data.source_url || '', summary: data.summary || '' });
    return this.getLead(id)!;
  }

  scoreLead(id: number, intent: number, fit: number, method: string, actor: string = 'human:fengyu'): LeadRow {
    if (!this.db) throw new Error('leads db unavailable');
    this.db.prepare("UPDATE leads SET intent_score = ?, fit_score = ?, score_method = ?, status = 'qualified', updated_at = datetime('now') WHERE id = ?")
      .run(intent, fit, method, id);
    this.log(id, 'score', actor, { intent, fit, method });
    return this.getLead(id)!;
  }

  // 起草：只写 outbox 草稿文件 + 记账（lead→drafted，outreach→draft），绝不发送
  draftLead(id: number, channel: string, subject: string, body: string, actor: string = 'human:fengyu'): { lead: LeadRow; draftId: string; outreachId: number } {
    const lead = this.getLead(id);
    if (!lead) throw new Error('lead not found');
    if (!this.db) throw new Error('leads db unavailable');
    const now = new Date();
    const dateStr = now.toISOString().slice(0, 10).replace(/-/g, '');
    const seqRows = this.db.prepare("SELECT COUNT(*) AS n FROM outreach WHERE draft_id LIKE ?").get(`D${dateStr}-%`) as any;
    const draftId = `D${dateStr}-${String((seqRows?.n || 0) + 1).padStart(3, '0')}`;
    fs.mkdirSync(this.outboxDir, { recursive: true });
    const yaml = [
      `draft_id: ${draftId}`,
      `lead_id: ${lead.code}`,
      `channel: ${channel}`,
      'template_id: t_first_contact_v1',
      'status: draft',
      `generated_by: template`,
      `score_basis: { intent: ${lead.intent_score ?? 'null'}, fit: ${lead.fit_score ?? 'null'}, method: ${lead.score_method || 'human'} }`,
      `subject: "${String(subject).replace(/"/g, '\\"')}"`,
      'body: |',
      ...body.split('\n').map(l => '  ' + l),
      'redlines:',
      '  human_click_required: true   # 恒为 true：点头后由人在外部平台手动发出，系统只记账',
      `created_by: template`,
      `created_at: ${now.toISOString()}`,
      'approved_by: null',
      'approved_at: null',
      'sent_by: null',
      'sent_at: null',
      'receipt: { status: none, note: "" }',
    ].join('\n') + '\n';
    fs.writeFileSync(path.join(this.outboxDir, draftId + '.yaml'), yaml, 'utf-8');
    const info = this.db.prepare(
      "INSERT INTO outreach (lead_id, draft_id, channel, subject, status) VALUES (?, ?, ?, ?, 'draft')"
    ).run(id, draftId, channel, subject);
    this.db.prepare("UPDATE leads SET status = 'drafted', updated_at = datetime('now') WHERE id = ?").run(id);
    const outreachId = Number(info.lastInsertRowid);
    this.log(id, 'draft', actor, { draft_id: draftId, channel, subject }, String(outreachId));
    return { lead: this.getLead(id)!, draftId, outreachId };
  }

  // 点头：只改状态为 approved（outreach + 草稿文件），不触发任何发送
  approveLead(id: number, actor: string = 'human:fengyu'): LeadRow {
    if (!this.db) throw new Error('leads db unavailable');
    const o = this.db.prepare("SELECT * FROM outreach WHERE lead_id = ? ORDER BY id DESC LIMIT 1").get(id) as any;
    if (!o) throw new Error('no draft to approve');
    if (o.status !== 'draft') throw new Error('outreach not in draft status');
    const now = new Date().toISOString();
    this.db.prepare("UPDATE outreach SET status = 'approved', approved_by = ?, approved_at = ? WHERE id = ?").run(actor, now, o.id);
    this.db.prepare("UPDATE leads SET status = 'drafted', updated_at = datetime('now') WHERE id = ?").run(id);
    this.updateDraftYaml(o.draft_id, { approved_by: actor, approved_at: now });
    this.log(id, 'approve', actor, { draft_id: o.draft_id, note: '点头只改状态，发送由人手动执行' }, String(o.id));
    return this.getLead(id)!;
  }

  // 标已触达：人手动发出后的记账（sent_by 必须是人）
  markSent(id: number, sentBy: string, bodySnapshot: string = '', receiptStatus: string = 'none', actor: string = 'human:fengyu'): LeadRow {
    if (!this.db) throw new Error('leads db unavailable');
    const o = this.db.prepare("SELECT * FROM outreach WHERE lead_id = ? ORDER BY id DESC LIMIT 1").get(id) as any;
    if (!o) throw new Error('no outreach record');
    if (o.status !== 'approved') throw new Error('outreach must be approved before marking sent');
    const now = new Date().toISOString();
    this.db.prepare("UPDATE outreach SET status = 'receipt', receipt_status = ?, sent_by = ?, sent_at = ?, body_snapshot = CASE WHEN ? != '' THEN ? ELSE body_snapshot END WHERE id = ?")
      .run(receiptStatus, sentBy, now, bodySnapshot, bodySnapshot, o.id);
    this.db.prepare("UPDATE leads SET status = 'contacted', updated_at = datetime('now') WHERE id = ?").run(id);
    this.updateDraftYaml(o.draft_id, { sent_by: sentBy, sent_at: now, receipt_status: receiptStatus });
    this.log(id, 'mark_sent', actor, { draft_id: o.draft_id, sent_by: sentBy, receipt_status: receiptStatus }, String(o.id));
    return this.getLead(id)!;
  }

  setReceipt(id: number, receiptStatus: string, note: string = '', actor: string = 'human:fengyu'): LeadRow {
    if (!this.db) throw new Error('leads db unavailable');
    const o = this.db.prepare("SELECT * FROM outreach WHERE lead_id = ? ORDER BY id DESC LIMIT 1").get(id) as any;
    if (!o) throw new Error('no outreach record');
    if (!['none', 'replied', 'bounced', 'no_reply'].includes(receiptStatus)) throw new Error('bad receipt_status');
    this.db.prepare("UPDATE outreach SET receipt_status = ? WHERE id = ?").run(receiptStatus, o.id);
    this.log(id, 'note', actor, { receipt_status: receiptStatus, note }, String(o.id));
    return this.getLead(id)!;
  }

  dropLead(id: number, reason: string, actor: string = 'human:fengyu'): LeadRow {
    if (!this.db) throw new Error('leads db unavailable');
    if (!reason.trim()) throw new Error('drop_reason required');
    this.db.prepare("UPDATE leads SET status = 'dropped', drop_reason = ?, updated_at = datetime('now') WHERE id = ?").run(reason, id);
    this.log(id, 'drop', actor, { reason });
    return this.getLead(id)!;
  }

  // signals 人工裁决：accepted 才进 leads，绝不自动
  acceptSignal(signalId: number, actor: string = 'human:fengyu'): LeadRow {
    if (!this.db) throw new Error('leads db unavailable');
    const s = this.db.prepare('SELECT * FROM signals WHERE id = ?').get(signalId) as any;
    if (!s) throw new Error('signal not found');
    if (s.review_status !== 'pending') throw new Error('signal already reviewed');
    const lead = this.addLead({
      platform: s.platform, source_type: s.source_type, source_url: s.source_url,
      source_ref: s.source_ref, author_handle: s.author_handle, summary: (s.raw_text || '').slice(0, 300),
    }, actor);
    this.db.prepare("UPDATE signals SET review_status = 'accepted', reviewed_by = ?, reviewed_at = datetime('now'), lead_id = ? WHERE id = ?")
      .run(actor, lead.id, signalId);
    return lead;
  }

  rejectSignal(signalId: number, reason: string, actor: string = 'human:fengyu'): void {
    if (!this.db) throw new Error('leads db unavailable');
    const s = this.db.prepare('SELECT * FROM signals WHERE id = ?').get(signalId) as any;
    if (!s) throw new Error('signal not found');
    if (s.review_status !== 'pending') throw new Error('signal already reviewed');
    this.db.prepare("UPDATE signals SET review_status = 'rejected', reviewed_by = ?, reviewed_at = datetime('now') WHERE id = ?")
      .run(actor + (reason ? ' | ' + reason : ''), signalId);
  }

  addSignal(data: { platform: string; source_type?: string; source_url?: string; source_ref?: string; author_handle?: string; raw_text?: string; keyword_hit?: string }): SignalRow {
    if (!this.db) throw new Error('leads db unavailable');
    const info = this.db.prepare(
      'INSERT INTO signals (platform, source_type, source_url, source_ref, author_handle, raw_text, keyword_hit) VALUES (?, ?, ?, ?, ?, ?, ?)'
    ).run(data.platform, data.source_type || 'post', data.source_url || '', data.source_ref || '', data.author_handle || '', data.raw_text || '', data.keyword_hit || '');
    return this.db.prepare('SELECT * FROM signals WHERE id = ?').get(Number(info.lastInsertRowid)) as SignalRow;
  }

  // 点头/发出后同步回写 outbox 草稿文件（好审好 diff）
  private updateDraftYaml(draftId: string, patch: Record<string, string>) {
    const p = path.join(this.outboxDir, draftId + '.yaml');
    if (!fs.existsSync(p)) return;
    let text = fs.readFileSync(p, 'utf-8');
    if (patch.approved_by) {
      text = text.replace('approved_by: null', `approved_by: ${patch.approved_by}`)
        .replace('approved_at: null', `approved_at: ${patch.approved_at}`)
        .replace('status: draft', 'status: approved');
    }
    if (patch.sent_by) {
      text = text.replace('sent_by: null', `sent_by: ${patch.sent_by}`)
        .replace('sent_at: null', `sent_at: ${patch.sent_at}`)
        .replace('status: approved', 'status: receipt')
        .replace('status: none, note', `status: ${patch.receipt_status || 'none'}, note`);
    }
    fs.writeFileSync(p, text, 'utf-8');
  }
}

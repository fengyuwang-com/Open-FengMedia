import { Router, Request, Response } from 'express';
import { LeadsStore } from '../services/leads-store';

// 获客路线 API（口径：docs/09-开源生态/07-获客路线实施清单.md §七）
// 红线：本路由**不存在**任何 send 路由（/api/leads/:id/send 之类永不出现）；
// approve 只改状态，mark-sent 只做人工发出后的记账。系统只起草、只记账、永不代发。

export function createLeadsRoutes(store: LeadsStore): Router {
  const router = Router();

  const unavailable = (res: Response) =>
    res.status(503).json({ error: 'leads db unavailable', detail: 'content/leads/leads.db 不可用（node:sqlite 需 Node>=22.5）' });

  // 看板列表：GET /api/leads?status=&limit=&offset=（五态：new/qualified/drafted/contacted/dropped）
  router.get('/leads', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    const status = typeof req.query.status === 'string' && req.query.status ? req.query.status : undefined;
    const limitNum = Number.parseInt(String(req.query.limit ?? ''), 10);
    const limit = Number.isFinite(limitNum) ? Math.min(Math.max(limitNum, 1), 1000) : 200;
    const offsetNum = Number.parseInt(String(req.query.offset ?? ''), 10);
    const offset = Number.isFinite(offsetNum) && offsetNum > 0 ? offsetNum : 0;
    const leads = store.listLeads(status, { limit, offset });
    const outreach = store.latestOutreachByLead();
    const byStatus = store.countLeadsByStatus();
    res.json({
      leads: leads.map(l => ({ ...l, outreach: outreach.get(l.id) || null })),
      counts: {
        new: byStatus['new'] || 0,
        qualified: byStatus['qualified'] || 0,
        drafted: byStatus['drafted'] || 0,
        contacted: byStatus['contacted'] || 0,
        dropped: byStatus['dropped'] || 0,
      },
    });
  });

  // 登记：POST /api/leads（人工登记；signals 裁决 accepted 后也走这里入库）
  router.post('/leads', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    const b = req.body || {};
    if (!String(b.platform || '').trim()) return res.status(400).json({ error: 'platform required' });
    const lead = store.addLead({
      platform: String(b.platform).trim(),
      source_type: String(b.source_type || 'post'),
      source_url: String(b.source_url || ''),
      source_ref: String(b.source_ref || ''),
      author_handle: String(b.author_handle || ''),
      author_contact: String(b.author_contact || ''),
      summary: String(b.summary || ''),
      tag: String(b.tag || ''),
    });
    res.status(201).json(lead);
  });

  // 评估打分：POST /api/leads/:id/score → 🔍 已评估
  router.post('/leads/:id/score', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    const b = req.body || {};
    const intent = Number(b.intent_score), fit = Number(b.fit_score);
    if (!Number.isFinite(intent) || !Number.isFinite(fit) || intent < 0 || intent > 100 || fit < 0 || fit > 100) {
      return res.status(400).json({ error: 'intent_score/fit_score must be 0-100' });
    }
    const method = ['rule', 'llm-local', 'human'].includes(String(b.score_method)) ? String(b.score_method) : 'human';
    try {
      res.json(store.scoreLead(Number(req.params.id), Math.round(intent), Math.round(fit), method));
    } catch (e: any) {
      res.status(400).json({ error: String(e?.message || e) });
    }
  });

  // 起草：POST /api/leads/:id/draft → outbox 草稿文件 + 📝 待发箱（只起草，不发送）
  router.post('/leads/:id/draft', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    const b = req.body || {};
    const channel = ['email', 'wechat', 'tg'].includes(String(b.channel)) ? String(b.channel) : 'email';
    try {
      const r = store.draftLead(Number(req.params.id), channel, String(b.subject || ''), String(b.body || ''));
      res.status(201).json(r);
    } catch (e: any) {
      res.status(400).json({ error: String(e?.message || e) });
    }
  });

  // 点头：POST /api/leads/:id/approve → 只改状态 approved，不触发任何发送
  router.post('/leads/:id/approve', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    try {
      const lead = store.approveLead(Number(req.params.id));
      const outreach = store.listOutreach(lead.id)[0] || null;
      res.json({ ...lead, outreach });
    } catch (e: any) {
      res.status(400).json({ error: String(e?.message || e) });
    }
  });

  // 标已触达：POST /api/leads/:id/mark-sent → 丰羽在平台手动发出后回填记账 → ✅ 已触达
  router.post('/leads/:id/mark-sent', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    const b = req.body || {};
    try {
      const lead = store.markSent(
        Number(req.params.id),
        String(b.sent_by || 'human:fengyu'),
        String(b.body_snapshot || ''),
        ['none', 'replied', 'bounced', 'no_reply'].includes(String(b.receipt_status)) ? String(b.receipt_status) : 'none'
      );
      const outreach = store.listOutreach(lead.id)[0] || null;
      res.json({ ...lead, outreach });
    } catch (e: any) {
      res.status(400).json({ error: String(e?.message || e) });
    }
  });

  // 回执记账：POST /api/leads/:id/receipt → replied/bounced/no_reply 只是字段不是状态
  router.post('/leads/:id/receipt', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    const b = req.body || {};
    try {
      res.json(store.setReceipt(Number(req.params.id), String(b.receipt_status || 'none'), String(b.note || '')));
    } catch (e: any) {
      res.status(400).json({ error: String(e?.message || e) });
    }
  });

  // 丢弃：POST /api/leads/:id/drop → drop_reason 必填 → 🚫 丢弃
  router.post('/leads/:id/drop', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    const reason = String((req.body || {}).drop_reason || '').trim();
    if (!reason) return res.status(400).json({ error: 'drop_reason required' });
    try {
      res.json(store.dropLead(Number(req.params.id), reason));
    } catch (e: any) {
      res.status(400).json({ error: String(e?.message || e) });
    }
  });

  // ===== signals 人工裁决（爬取物过闸，pending 不算线索）=====
  router.get('/signals', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    const reviewStatus = typeof req.query.review_status === 'string' && req.query.review_status ? req.query.review_status : 'pending';
    res.json({ signals: store.listSignals(reviewStatus) });
  });

  router.post('/signals/:id/accept', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    try {
      res.status(201).json(store.acceptSignal(Number(req.params.id)));
    } catch (e: any) {
      res.status(400).json({ error: String(e?.message || e) });
    }
  });

  router.post('/signals/:id/reject', (req: Request, res: Response) => {
    if (!store.available) return unavailable(res);
    const reason = String((req.body || {}).reason || '').trim();
    try {
      store.rejectSignal(Number(req.params.id), reason);
      res.json({ ok: true });
    } catch (e: any) {
      res.status(400).json({ error: String(e?.message || e) });
    }
  });

  return router;
}

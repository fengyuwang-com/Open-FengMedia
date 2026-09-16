import { Router, Request, Response } from 'express';
import fs from 'fs';
import path from 'path';
import { LeadsStore } from '../services/leads-store';

// 北极星战役漏斗看板 API —— GET /api/leads/board 一次性聚合：
// ① outreach.csv 五级漏斗（发送→送达→打开→回复→深聊）② 北极星进度（回复数/目标 100）
// ③ 变体分组（A/B/C 实验判停）④ leads.db 名单概览（只读）⑤ 最近 outreach 记录 ≤20 行。
// 红线：outreach.csv 与 leads.db **只读**，本路由没有任何写入端点、任何发送动作。

const OUTCOME_ORDER = ['sent', 'delivered', 'opened', 'replied', 'deep'] as const;

interface OutreachRow {
  sent_at: string;
  lead_id: string;
  company: string;
  variant: string;
  batch: string;
  outcome: string;
  reply_class: string;
  note: string;
}

// 极简 CSV 行解析：支持双引号包裹（内含逗号/转义引号），足够覆盖 outreach.csv 口径
function parseCsvLine(line: string): string[] {
  const out: string[] = [];
  let cur = '';
  let inQ = false;
  for (let i = 0; i < line.length; i++) {
    const ch = line[i];
    if (inQ) {
      if (ch === '"') {
        if (line[i + 1] === '"') { cur += '"'; i++; }
        else inQ = false;
      } else cur += ch;
    } else if (ch === '"') inQ = true;
    else if (ch === ',') { out.push(cur); cur = ''; }
    else cur += ch;
  }
  out.push(cur);
  return out.map(s => s.trim());
}

function loadOutreachCsv(file: string): { rows: OutreachRow[]; ready: boolean } {
  let raw: string;
  try {
    raw = fs.readFileSync(file, 'utf-8');
  } catch {
    return { rows: [], ready: false };
  }
  const lines = raw.split(/\r?\n/).filter(l => l.trim());
  if (!lines.length) return { rows: [], ready: true };
  const header = parseCsvLine(lines[0]);
  const idx = (name: string) => header.indexOf(name);
  const rows: OutreachRow[] = [];
  for (let i = 1; i < lines.length; i++) {
    const c = parseCsvLine(lines[i]);
    rows.push({
      sent_at: idx('sent_at') >= 0 ? c[idx('sent_at')] || '' : '',
      lead_id: idx('lead_id') >= 0 ? c[idx('lead_id')] || '' : '',
      company: idx('company') >= 0 ? c[idx('company')] || '' : '',
      variant: idx('variant') >= 0 ? c[idx('variant')] || '' : '',
      batch: idx('batch') >= 0 ? c[idx('batch')] || '' : '',
      outcome: idx('outcome') >= 0 ? c[idx('outcome')] || '' : '',
      reply_class: idx('reply_class') >= 0 ? c[idx('reply_class')] || '' : '',
      note: idx('note') >= 0 ? c[idx('note')] || '' : '',
    });
  }
  return { rows, ready: true };
}

export function createLeadsBoardRoutes(projectDir: string, leads: LeadsStore): Router {
  const router = Router();
  const csvFile = path.join(projectDir, 'content', 'leads', 'outreach.csv');
  const GOAL = 100;

  router.get('/leads/board', (_req: Request, res: Response) => {
    const { rows, ready } = loadOutreachCsv(csvFile);

    // ① 五级漏斗：按 outcome 档位累计（≥ 该档位即计入，exhausted/bounced 只记 sent 段）
    const rankOf = (o: string): number => {
      const i = (OUTCOME_ORDER as readonly string[]).indexOf(o);
      return i >= 0 ? i : 0; // exhausted/bounced/空值/未知口径只计入已发送段
    };
    const funnel = OUTCOME_ORDER.map((key, stage) => {
      const count = rows.filter(r => rankOf(r.outcome) >= stage).length;
      return { key, count };
    });
    const conv = funnel.map((f, i) => ({
      ...f,
      rate: i === 0 ? null : (funnel[i - 1].count ? Math.round((f.count / funnel[i - 1].count) * 1000) / 10 : null),
    }));

    // ② 北极星大数字：回复 = replied + deep
    const replies = rows.filter(r => r.outcome === 'replied' || r.outcome === 'deep').length;

    // ③ 变体分组（W5 实验判停口径）
    const byVariant = new Map<string, { sent: number; replied: number }>();
    for (const r of rows) {
      const v = r.variant || 'unknown';
      if (!byVariant.has(v)) byVariant.set(v, { sent: 0, replied: 0 });
      const g = byVariant.get(v)!;
      g.sent++;
      if (r.outcome === 'replied' || r.outcome === 'deep') g.replied++;
    }
    const variants = [...byVariant.entries()]
      .map(([variant, g]) => ({
        variant,
        sent: g.sent,
        replied: g.replied,
        rate: g.sent ? Math.round((g.replied / g.sent) * 1000) / 10 : null,
      }))
      .sort((a, b) => a.variant.localeCompare(b.variant));

    // ⑤ 最近记录 ≤20 行（按 sent_at 倒序，空 sent_at 沉底）
    const recent = [...rows]
      .sort((a, b) => (b.sent_at || '').localeCompare(a.sent_at || ''))
      .slice(0, 20);

    // ④ leads.db 名单概览（只读统计；db 不可用时空态）
    let leadsOverview: {
      dbReady: boolean;
      total: number;
      withEmail: number;
      byCategory: { category: string; count: number }[];
    };
    if (leads.available) {
      const all = leads.listLeads();
      const catMap = new Map<string, number>();
      for (const l of all) {
        // 批量导入口径：summary = "category | website | note"，取第一段为 category
        const cat = (l.summary.split('|')[0] || '').trim() || 'unknown';
        catMap.set(cat, (catMap.get(cat) || 0) + 1);
      }
      leadsOverview = {
        dbReady: true,
        total: all.length,
        withEmail: all.filter(l => (l.author_contact || '').includes('@')).length,
        byCategory: [...catMap.entries()]
          .map(([category, count]) => ({ category, count }))
          .sort((a, b) => b.count - a.count)
          .slice(0, 12),
      };
    } else {
      leadsOverview = { dbReady: false, total: 0, withEmail: 0, byCategory: [] };
    }

    res.json({
      csv: {
        ready,
        rowCount: rows.length,
        funnel: conv,
        northStar: { replies, goal: GOAL, pct: Math.min(Math.round((replies / GOAL) * 100), 100) },
        variants,
        recent,
      },
      leads: leadsOverview,
    });
  });

  return router;
}

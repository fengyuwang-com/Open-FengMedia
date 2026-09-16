import { Router, Request, Response } from 'express';
import fs from 'fs';
import path from 'path';
import { LeadsStore } from '../services/leads-store';

// 作战室 /ops —— 把 GUI 上看不到的自主进化/战役状态显出来（纯只读，零写操作、零发送按钮）：
// ① MISSION.md DoD 勾选清单 ② todo.md 未做项（含缩进层级）③ FENGMEM.md 最近 20 轮台账
// ④ 北极星名单统计（leads.db 只读计数，不显示邮箱/公司名）+ STATS-2.md（存在才渲染）
// ⑤ 工具产出指针：domain-finder available.csv 行数 + skills/gingiris-* 目录清单。
// 红线：所有文件读取 try/catch 守卫，缺失显示空态不崩；任何数据只计数不外泄内容。

interface CheckItem { done: boolean; text: string; }
interface TodoItem { depth: number; text: string; }
interface MemEntry { title: string; body: string; }

function readSafe(file: string): string | null {
  try {
    return fs.readFileSync(file, 'utf-8');
  } catch {
    return null;
  }
}

// 解析 MISSION.md：提取 "- [ ]" / "- [x]"（兼容 * 与缩进），保留文字
function parseChecklist(raw: string): CheckItem[] {
  const items: CheckItem[] = [];
  for (const line of raw.split(/\r?\n/)) {
    const m = line.match(/^\s*[-*]\s+\[( |x|X)\]\s+(.*)$/);
    if (m) items.push({ done: m[1].toLowerCase() === 'x', text: m[2].trim() });
  }
  return items;
}

// 解析 todo.md：只取未勾选 "[ ]" 项，按缩进算层级（2 空格一层）
function parseTodoOpen(raw: string): TodoItem[] {
  const items: TodoItem[] = [];
  for (const line of raw.split(/\r?\n/)) {
    const m = line.match(/^(\s*)[-*]\s+\[ \]\s+(.*)$/);
    if (m) items.push({ depth: Math.floor(m[1].replace(/\t/g, '  ').length / 2), text: m[2].trim() });
  }
  return items;
}

// 解析 FENGMEM.md："## " 开头的轮次标题 + 正文；倒序取最近 20 轮，正文截 200 字
function parseFengmem(raw: string, limit = 20, bodyMax = 200): MemEntry[] {
  const entries: MemEntry[] = [];
  const lines = raw.split(/\r?\n/);
  let cur: MemEntry | null = null;
  for (const line of lines) {
    if (/^##\s+/.test(line)) {
      if (cur) entries.push(cur);
      cur = { title: line.replace(/^##\s+/, '').trim(), body: '' };
    } else if (cur && line.trim()) {
      cur.body += (cur.body ? '\n' : '') + line.trim();
    }
  }
  if (cur) entries.push(cur);
  return entries
    .reverse()
    .slice(0, limit)
    .map(e => ({ title: e.title, body: e.body.length > bodyMax ? e.body.slice(0, bodyMax) + '…' : e.body }));
}

export function createOpsRoutes(projectDir: string, leads: LeadsStore): Router {
  const router = Router();

  router.get('/ops', (_req: Request, res: Response) => {
    // ① MISSION DoD
    const missionRaw = readSafe(path.join(projectDir, 'MISSION.md'));
    const mission = { ready: missionRaw !== null, items: missionRaw ? parseChecklist(missionRaw) : [] };

    // ② todo 未做项
    const todoRaw = readSafe(path.join(projectDir, 'todo.md'));
    const todo = { ready: todoRaw !== null, items: todoRaw ? parseTodoOpen(todoRaw) : [] };

    // ③ FENGMEM 最近台账
    const memRaw = readSafe(path.join(projectDir, 'FENGMEM.md'));
    const fengmem = { ready: memRaw !== null, entries: memRaw ? parseFengmem(memRaw) : [] };

    // ④ 北极星名单统计（只读计数，不显示邮箱/公司名）
    let leadsStats: { dbReady: boolean; total: number; withEmail: number };
    if (leads.available) {
      try {
        leadsStats = {
          dbReady: true,
          total: leads.countLeads(),
          withEmail: leads.countLeadsWithEmail(),
        };
      } catch {
        leadsStats = { dbReady: false, total: 0, withEmail: 0 };
      }
    } else {
      leadsStats = { dbReady: false, total: 0, withEmail: 0 };
    }
    const stats2Raw = readSafe(path.join(projectDir, 'content', 'leads', 'STATS-2.md'));
    const stats2 = { ready: stats2Raw !== null, content: stats2Raw || '' };

    // ⑤ 工具产出指针（存在才显示，守卫）
    let domainCsv: { ready: boolean; rows: number } = { ready: false, rows: 0 };
    const csvRaw = readSafe(path.join(projectDir, 'tools', 'domain-finder', 'result', 'available.csv'));
    if (csvRaw !== null) {
      const rows = csvRaw.split(/\r?\n/).filter(l => l.trim()).length;
      domainCsv = { ready: true, rows: Math.max(rows - 1, 0) }; // 减表头
    }
    let gingiris: string[] = [];
    try {
      gingiris = fs.readdirSync(path.join(projectDir, 'skills'))
        .filter((d: string) => d.startsWith('gingiris-') &&
          fs.statSync(path.join(projectDir, 'skills', d)).isDirectory());
    } catch {}

    res.render('ops', {
      pageKey: '',
      title: res.locals.t('ops.title'),
      mission, todo, fengmem, leadsStats, stats2, domainCsv, gingiris,
    });
  });

  return router;
}

import { Router, Request, Response } from 'express';
import fs from 'fs';
import path from 'path';
import { LlmStore } from '../services/llm-store';

// SoHigh D6 路线看板 API —— GET /api/routes/board 一次性聚合：
// 六 Route 卡（含热点匹配数 / 已产数）+ 域×Route 24 格热力图。
// 只读聚合，不碰 leads/signals、不碰发布推送端点。

const DOMAINS = ['tech', 'finance', 'marketing', 'society'] as const;

interface TopicEntry {
  title: string;
  domain?: string;
  route?: string;
}

function loadTopics(baseDir: string): TopicEntry[] {
  try {
    const raw = JSON.parse(fs.readFileSync(path.join(baseDir, 'content', 'topics.json'), 'utf-8'));
    const arr = Array.isArray(raw) ? raw : raw.topics;
    return Array.isArray(arr) ? arr : [];
  } catch {
    return [];
  }
}

// 已产数：pipeline/output/ 下 lineage 含该 route_id 的 d4_* 项目数（lineage 或 meta 均可，双读兜底）
function countProduced(outputDir: string, routeId: string): number {
  let dirs: string[] = [];
  try { dirs = fs.readdirSync(outputDir); } catch { return 0; }
  let n = 0;
  for (const d of dirs) {
    if (!d.startsWith('d4_')) continue;
    let hit = false;
    for (const f of ['lineage.json', 'meta.json']) {
      try {
        const j = JSON.parse(fs.readFileSync(path.join(outputDir, d, f), 'utf-8'));
        if (j.route_id === routeId) { hit = true; break; }
      } catch { /* 缺文件跳过 */ }
    }
    if (hit) n++;
  }
  return n;
}

// D7 per-Route 回流统计（step6_feedback.py 落盘）：{route_id: {videos, views, tier1/tier2/tier3}}
interface RouteStatEntry { videos: number; views: number; tier1: number; tier2: number; tier3: number; }

function loadRouteStats(baseDir: string): Record<string, RouteStatEntry> | null {
  try {
    const j = JSON.parse(fs.readFileSync(path.join(baseDir, 'content', 'feedback', 'route_stats.json'), 'utf-8'));
    if (j && typeof j === 'object' && Object.keys(j).length) return j;
  } catch { /* 缺文件/空文件 → 空态 */ }
  return null;
}

export function createBoardRoutes(projectDir: string): Router {
  const router = Router();
  const llm = new LlmStore(projectDir);

  router.get('/routes/board', (_req: Request, res: Response) => {
    const cards = llm.getRouteCards();
    const topics = loadTopics(projectDir);

    // 热力图：域 × Route 计数
    const heatmap: Record<string, Record<string, number>> = {};
    for (const dom of DOMAINS) {
      heatmap[dom] = {};
      for (const c of cards) heatmap[dom][c.id] = 0;
    }

    const routes = cards.map(c => {
      const matched = topics.filter(t => t.route === c.id);
      for (const t of matched) {
        const dom = t.domain && (DOMAINS as readonly string[]).includes(t.domain) ? t.domain : null;
        if (dom) heatmap[dom][c.id]++;
      }
      return {
        id: c.id,
        name: c.name,
        psychology: c.psychology,
        pain: c.pain,
        hooks: c.hooks,
        phrases: c.phrases,
        banned: c.banned,
        topicCount: matched.length,
        producedCount: countProduced(path.join(projectDir, 'pipeline', 'output'), c.id),
        topics: matched.map(t => t.title).slice(0, 50),
      };
    });

    // D7: per-Route 播放分档——有 route_stats.json 数据才 ready，否则保持空态
    const stats = loadRouteStats(projectDir);
    const backflow = stats
      ? {
          ready: true,
          routes: cards.map(c => ({
            id: c.id,
            ...(stats[c.id] || { videos: 0, views: 0, tier1: 0, tier2: 0, tier3: 0 }),
          })),
        }
      : { ready: false as const };

    res.json({
      domains: DOMAINS,
      routes,
      heatmap,
      backflow,
    });
  });

  return router;
}

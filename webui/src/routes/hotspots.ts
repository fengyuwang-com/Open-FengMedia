import { Router, Request, Response } from 'express';
import fs from 'fs';
import path from 'path';

// 热点榜只读路由：读 content/topics.json + content/suggest.md，不写任何文件。
// 立项复用 POST /api/topics/:id/scaffold（routes/api.ts），这里不另起写入口。
// 四域口径见 docs/02-主题/03-热点追踪.md §定向口径：科技/金融/市场广告/社会（社会只收钱相关），other 丢弃。

export type HotDomain = 'tech' | 'finance' | 'ads' | 'society';

export const HOT_DOMAINS: { key: HotDomain; name: string }[] = [
  { key: 'tech', name: '科技' },
  { key: 'finance', name: '金融' },
  { key: 'ads', name: '市场广告' },
  { key: 'society', name: '社会' },
];

// 目标配比：四域均分 25/25/25/25
export const HOT_RATIO_TARGET = 25;

const WORDS: Record<HotDomain, string[]> = {
  tech: ['AI', 'ai', '大模型', '模型', '芯片', '英伟达', '华为', '小米', '苹果', 'iPhone', '新能源', '机器人', '开源', '算力', 'DeepSeek', '折叠屏', '半导体', '手机', '电脑', '软件', '互联网', '自动驾驶', '电动车', '电池', '光伏', '发布', '国产', '科技', '智能', '5G', '激光', '卫星', '系统'],
  finance: ['股票', '基金', '保险', '房价', '利率', '银行', '分期', '贷款', '割韭菜', '韭菜', '理财', '投资', '赚钱', '养老', '社保', '公积金', '存钱', '债务', '信用卡', '券商', '牛市', '熊市', '涨停', '跌停', 'IPO', 'ipo', '分红', '黄金', '外汇', '期货'],
  ads: ['广告', '带货', '直播间', '直播', '主播', '流量', '算法', '投放', '转化', '品牌', '网红', '电商', '拼多多', '淘宝', '京东', '抖音', '快手', '小红书', '种草', '营销', '涨粉', '门店', '出海'],
  // 社会只收与钱/生意/消费相关的条，命案/灾难/绯闻直接丢（other 丢弃）
  society: ['钱', '生意', '消费', '工资', '就业', '裁员', '失业', '物价', '房租', '生育', '生娃', '补贴', '医疗', '教育', '老板', '打工', '店铺', '免费', '不花钱'],
};

export function classifyHot(title: string, desc: string): HotDomain | null {
  const text = `${title || ''} ${desc || ''}`;
  if (!text.trim()) return null;
  const hit = (ws: string[]) => ws.some(w => text.includes(w));
  if (hit(WORDS.tech)) return 'tech';
  if (hit(WORDS.finance)) return 'finance';
  if (hit(WORDS.ads)) return 'ads';
  if (hit(WORDS.society)) return 'society';
  return null; // other 直接丢
}

export interface HotItem {
  idx: number;
  id: string | null;
  title: string;
  source: string;
  score: number;
  url: string;
  desc: string;
  scaffoldable: boolean;
}

function toScore(t: any): number {
  if (typeof t.score === 'number') return t.score;
  if (typeof t.heat === 'number') return t.heat;
  if (typeof t.weight === 'number') return t.weight;
  return 0;
}

export function createHotspotRoutes(projectDir: string): Router {
  const router = Router();

  router.get('/hotspots', (_req: Request, res: Response) => {
    let raw: any = { topics: [] };
    try {
      const f = path.join(projectDir, 'content', 'topics.json');
      if (fs.existsSync(f)) raw = JSON.parse(fs.readFileSync(f, 'utf-8'));
    } catch { raw = { topics: [] }; }

    let suggest = '';
    try {
      const sf = path.join(projectDir, 'content', 'suggest.md');
      if (fs.existsSync(sf)) suggest = fs.readFileSync(sf, 'utf-8');
    } catch { suggest = ''; }

    const groups: Record<HotDomain, HotItem[]> = { tech: [], finance: [], ads: [], society: [] };
    let dropped = 0;
    const list: any[] = Array.isArray(raw.topics) ? raw.topics : [];
    list.forEach((t: any, idx: number) => {
      const title = String(t.title || '').slice(0, 60);
      if (title.length < 5) { dropped++; return; }
      const d = classifyHot(title, String(t.desc || ''));
      if (!d) { dropped++; return; }
      const id = typeof t.id === 'string' && t.id ? t.id : null;
      groups[d].push({
        idx,
        id,
        title,
        source: String(t.source || t.keyword || ''),
        score: toScore(t),
        url: String(t.url || t.source_url || ''),
        desc: String(t.desc || '').slice(0, 120),
        scaffoldable: !!id,
      });
    });
    // 每域按分排序，只取前 50，防 530 条一次灌爆页面
    (Object.keys(groups) as HotDomain[]).forEach(k => {
      groups[k].sort((a, b) => b.score - a.score);
      groups[k] = groups[k].slice(0, 50);
    });

    const counts = {
      tech: groups.tech.length,
      finance: groups.finance.length,
      ads: groups.ads.length,
      society: groups.society.length,
    };
    const kept = counts.tech + counts.finance + counts.ads + counts.society;

    res.json({
      updated_at: raw.updated_at || '',
      target: { tech: HOT_RATIO_TARGET, finance: HOT_RATIO_TARGET, ads: HOT_RATIO_TARGET, society: HOT_RATIO_TARGET },
      counts,
      kept,
      dropped,
      suggest,
      groups,
    });
  });

  return router;
}

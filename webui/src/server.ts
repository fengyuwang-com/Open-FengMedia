import express, { Request, Response, NextFunction } from 'express';
import fs from 'fs';
import path from 'path';
import layouts from 'express-ejs-layouts';
import { FileStore } from './services/file-store';
import { HarnessStore } from './services/harness-store';
import { createApiRoutes } from './routes/api';
import { createProjectRoutes } from './routes/project-api';
import { createPromptRoutes } from './routes/prompt-api';
import { createAifengRoutes } from './routes/aifeng-api';
import { createHotspotRoutes } from './routes/hotspots';
import { createLeadsRoutes } from './routes/leads-api';
import { createLlmRoutes } from './routes/llm-api';
import { createBoardRoutes } from './routes/board-api';
import { createLeadsBoardRoutes } from './routes/leads-board-api';
import { createOpsRoutes } from './routes/ops-api';
import { LeadsStore, LeadRow } from './services/leads-store';
import { LlmStore } from './services/llm-store';
import { JobQueue } from './services/job-queue';
import { i18nMiddleware, getDict, makeT, Lang } from './i18n';

const APP_DIR = path.resolve(__dirname, '..');
const PROJECT_DIR = path.resolve(APP_DIR, '..');

export function createServer(port: number = 23457, host: string = process.env.FENGMEDIA_HOST || '127.0.0.1') {
  const app = express();
  const store = new FileStore(PROJECT_DIR);
  const harness = new HarnessStore(PROJECT_DIR);
  const leads = new LeadsStore(PROJECT_DIR);
  const queue = new JobQueue(PROJECT_DIR);
  const llmStore = new LlmStore(PROJECT_DIR);

  app.use(express.json());
  app.use(express.static(path.join(APP_DIR, 'public')));

  app.set('view engine', 'ejs');
  app.set('views', path.join(APP_DIR, 'views'));
  app.use(layouts);
  app.set('layout', 'layout');

  // locale：cookie fm_lang（默认 zh）+ ?lang=en 切换写 cookie；模板里用 t('nav.hotspots')
  app.use(i18nMiddleware);

  // 页面导航一律 no-store：防止改版后浏览器停留在旧 HTML（fetch/API 不受影响）
  app.use((req: Request, res: Response, next: NextFunction) => {
    if (req.method === 'GET' && typeof req.headers.accept === 'string' && req.headers.accept.includes('text/html')) {
      res.setHeader('Cache-Control', 'no-store');
    }
    next();
  });

  app.use('/api', createApiRoutes(store, harness, PROJECT_DIR));
  app.use('/api', createProjectRoutes(queue, PROJECT_DIR));
  app.use('/api', createPromptRoutes(PROJECT_DIR));
  app.use('/api', createAifengRoutes(PROJECT_DIR));
  app.use('/api', createHotspotRoutes(PROJECT_DIR));
  app.use('/api', createLeadsRoutes(leads));
  app.use('/api', createLlmRoutes(PROJECT_DIR));
  app.use('/api', createBoardRoutes(PROJECT_DIR));
  app.use('/api', createLeadsBoardRoutes(PROJECT_DIR, leads));

  // 作战室 /ops：自主进化/战役状态一览（纯只读，零写操作）
  app.use('/', createOpsRoutes(PROJECT_DIR, leads));

  // URI/参数解码错误等 → API 走 JSON，页面走 error.ejs，不崩进程
  app.use((err: any, req: express.Request, res: express.Response, _next: express.NextFunction) => {
    if (res.headersSent) return;
    const lang = (res.locals.lang || 'zh') as Lang;
    const t = makeT(getDict(lang));
    const code = err?.status || 400;
    const msg = String(err?.message || err);
    if (req.path.startsWith('/api') || !req.accepts('html')) {
      return res.status(code).json({ error: t('api.badRequest'), detail: msg });
    }
    res.status(code).render('error', { title: t('error.title'), message: msg });
  });

  // ===== 页面 =====
  // title 从词典取（跟随语言），pageKey 供 layout 引导条判断激活步骤
  const page = (res: express.Response, view: string, pageKey: string, titleKey: string, extra: Record<string, unknown> = {}) => {
    const t = res.locals.t;
    res.render(view, { ...extra, pageKey, title: t(titleKey) });
  };

  // ===== v9 项目驾驶舱 / 发布台 =====
  // 发布台（必须先于 /projects/:name 注册，避免被吞）
  app.get('/publish', (_req, res) => {
    page(res, 'publish', 'publish', 'publish.title');
  });

  // 驾驶舱：项目卡片墙
  app.get('/projects', (_req, res) => {
    page(res, 'projects', 'projects', 'projects.title');
  });

  // 项目详情页（项目不存在时回 404 页提示）
  app.get('/projects/:name', (req, res) => {
    const p = path.join(PROJECT_DIR, 'projects', req.params.name);
    if (!fs.existsSync(p)) {
      const t = res.locals.t;
      return res.status(404).render('404', { pageKey: '', title: t('notfound.title'), name: req.params.name });
    }
    page(res, 'project-detail', '', 'projectDetail.title');
  });

  // 首页：今日仪表盘（4 个数字卡）+ 单页三按钮 + videos/ 画廊（v0.3；旧作战地图进 /pipeline 页的高级区）
  app.get('/', (_req, res) => {
    const items = store.getSillyFolders();
    const topics = store.getTopics().filter(t => !t.done);
    const scripts: string[] = [];
    try {
      scripts.push(...fs.readdirSync(path.join(PROJECT_DIR, 'scripts')).filter((f: string) => f.endsWith('.md')));
    } catch {}
    // 仪表盘四卡：待点发视频 / 已发布视频 / 名单库 / 待选热点
    const pendingVideos = items.filter((v: any) => !v.published).length;
    const publishedVideos = items.length - pendingVideos;
    let leadsTotal: number | null = null;
    try {
      if (leads.available) leadsTotal = leads.countLeads();
    } catch { leadsTotal = null; }
    page(res, 'index', '', 'home.title', { items, topics, scripts, stats: { pendingVideos, publishedVideos, leadsTotal, topicsOpen: topics.length } });
  });

  // AI 文案闸门：prompt 生成 → 人审 → 真门立项
  app.get('/draft', (_req, res) => {
    page(res, 'draft', 'draft', 'draft.title');
  });

  // Prompt 工坊：零 key 全环节——出 Prompt → 人贴在线免费模型 → 贴回真门校验 → 落盘
  app.get('/prompt', (_req, res) => {
    page(res, 'prompt', '', 'prompt.title');
  });

  // 设置页：BYOK LLM 连接（config/llm.local.json，密钥只写不读）
  app.get('/settings', (_req, res) => {
    const status = llmStore.getStatus();
    page(res, 'settings', '', 'settings.title', { llm: status });
  });

  // SoHigh D6 路线看板：六 Route 卡 + 域×Route 热力图 + 生成入口（数据由 /api/routes/board 聚合）
  app.get('/routes', (_req, res) => {
    page(res, 'routes', '', 'routes.title');
  });

  // 选题库
  app.get('/topics', (_req, res) => {
    const topics = store.getTopics();
    page(res, 'topics', 'topics', 'topics.title', { topics });
  });

  // 热点榜：四域 Tab + 配比条 + suggest 预览 + 过四问进文案闸门
  // 新手顺序：热点榜 → 选题库 → 文案闸门 → 项目驾驶舱 → 发布台
  app.get('/hotspots', (_req, res) => {
    page(res, 'hotspots', 'hotspots', 'hotspots.title');
  });

  // 打卡
  app.get('/checkin', (_req, res) => {
    const data = store.getCheckin();
    const streak = store.getStreak(data.records);
    page(res, 'checkin', '', 'checkin.title', { records: data.records, streak });
  });

  // 流水线状态
  app.get('/pipeline', (_req, res) => {
    const pipeline = store.getPipelineStatus();
    const videos = store.getVideos();
    const videoCount = videos.length;
    const totalSizeMB = `${(videos.reduce((sum, v) => sum + parseFloat(v.size), 0)).toFixed(1)} MB`;
    // 口径与 getCalendar 一致：待发布=未发合计（之前只数 queued 会漏 rendered/待点发）
    const pendingCount = videos.filter(v => v.stage !== 'published').length;
    page(res, 'pipeline', '', 'pipeline.title', { pipeline, videoCount, totalSizeMB, pendingCount });
  });

  // 死神永生 · 与丰羽对话（访客 BYOK，纯前端聊天，哑管道转发）
  app.get('/aifeng', (_req, res) => {
    page(res, 'aifeng', '', 'aifeng.title');
  });

  // 丰羽 AI Harness：控制总开关、排程、观点溯源与本机执行器。
  app.get('/harness', (_req, res) => {
    const status = harness.getStatus();
    page(res, 'harness', '', 'harness.title', status);
  });

  // 视频产出
  app.get('/videos', (_req, res) => {
    const videos = store.getVideos();
    page(res, 'videos', '', 'videos.title', { videos });
  });

  // 北极星战役漏斗看板（/leads 主页）：五级漏斗 + 北极星进度 + 变体分组 + 名单概览。
  // 红线：纯看板，无发送按钮、无写入，outreach.csv / leads.db 只读。
  app.get('/leads', (_req, res) => {
    page(res, 'leads-funnel', '', 'leadsFunnel.title');
  });

  // 获客路线（原意向池三态看板）挪至 /leads/pool。红线同前：只起草只记账，永不代发。
  // 性能：pool 服务端分页（默认每页 100），outbox/touched 各限 100 条 + 服务端计数，筛选走 SQL，不再全量 4135 条渲染。
  app.get('/leads/pool', (req, res) => {
    const dbReady = leads.available;
    const pageSize = 100;
    const colLimit = 100;

    const q = typeof req.query.q === 'string' ? req.query.q.trim() : '';
    const keyword = q || undefined;
    const emailOnly = String(req.query.email) === '1';
    const allowedStatus = ['new', 'qualified', 'drafted', 'contacted'];
    const statusParam = typeof req.query.status === 'string' ? req.query.status.trim() : '';
    const status = allowedStatus.includes(statusParam) ? statusParam : '';

    // 状态下拉语义：留空=三列全显；选某态=只在对应列显示该态（与其它列互斥，等价旧的按态过滤）。
    const poolStatuses: string[] = !status ? ['new', 'qualified'] : status === 'new' || status === 'qualified' ? [status] : [];
    const outboxStatuses: string[] = !status || status === 'drafted' ? ['drafted'] : [];
    const touchedStatuses: string[] = !status || status === 'contacted' ? ['contacted'] : [];

    const rawPage = Number.parseInt(String(req.query.page ?? ''), 10);

    const board: { pool: LeadRow[]; outbox: LeadRow[]; touched: LeadRow[] } = { pool: [], outbox: [], touched: [] };
    let poolTotal = 0;
    let curPage = 1;
    let totalPages = 1;

    if (dbReady) {
      poolTotal = leads.countLeads(poolStatuses, { keyword, emailOnly });
      totalPages = Math.max(1, Math.ceil(poolTotal / pageSize));
      curPage = Number.isFinite(rawPage) && rawPage > 0 ? Math.min(rawPage, totalPages) : 1;
      board.pool = leads.listLeads(poolStatuses, { keyword, emailOnly, limit: pageSize, offset: (curPage - 1) * pageSize });
      board.outbox = leads.listLeads(outboxStatuses, { keyword, emailOnly, limit: colLimit });
      board.touched = leads.listLeads(touchedStatuses, { keyword, emailOnly, limit: colLimit });
    }

    const outreachByLead = leads.latestOutreachByLead();
    const pendingSignals = leads.listSignals('pending');
    const counts = {
      pool: dbReady ? poolTotal : 0,
      outbox: dbReady ? leads.countLeads(outboxStatuses, { keyword, emailOnly }) : 0,
      touched: dbReady ? leads.countLeads(touchedStatuses, { keyword, emailOnly }) : 0,
      signals: pendingSignals.length,
    };

    // 分页链接：保留当前 q/status/email 参数，只改 page。
    const baseParams: Record<string, string> = {};
    if (q) baseParams.q = q;
    if (status) baseParams.status = status;
    if (emailOnly) baseParams.email = '1';
    const pageUrl = (p: number) => '/leads/pool?' + new URLSearchParams({ ...baseParams, page: String(p) }).toString();
    const pager = {
      page: curPage,
      pageSize,
      poolTotal,
      totalPages,
      prevUrl: pageUrl(Math.max(1, curPage - 1)),
      nextUrl: pageUrl(Math.min(totalPages, curPage + 1)),
    };
    const filter = { q, status, email: emailOnly };
    page(res, 'leads', '', 'leads.title', { dbReady, board, outreachByLead, pendingSignals, counts, pager, filter });
  });

  // 内容日历
  app.get('/calendar', (_req, res) => {
    const { items, stats } = store.getCalendar();
    page(res, 'calendar', '', 'calendar.title', { items, stats });
  });

  // 封面图 API（封面 fallback：projects 真源优先，旧轨 pipeline/output 回落；都没有才 404 走前端占位）
  app.get('/api/video-cover/:id', (req, res) => {
    const safe = String(req.params.id).replace(/[/\\]/g, '');
    const roots = [
      path.join(PROJECT_DIR, 'projects'),
      path.join(PROJECT_DIR, 'pipeline', 'output'),
    ];
    for (const root of roots) {
      let dirs: string[] = [];
      try { dirs = fs.readdirSync(root); } catch { continue; }
      for (const d of dirs) {
        const canon = d.replace(/_final$/i, '');
        const key = (() => {
          const m = canon.match(/^(\d{4}-\d{2}-\d{2})_(.+)$/);
          const rest = m ? m[2] : canon;
          const t = rest.match(/^(t\d+)[_：:\s-]/) || canon.match(/^(t\d+)$/);
          return t ? t[1] : canon;
        })();
        const want = (() => {
          const m = safe.match(/^(\d{4}-\d{2}-\d{2})_(.+)$/);
          const rest = m ? m[2] : safe;
          const t = rest.match(/^(t\d+)[_：:\s-]/) || safe.match(/^(t\d+)$/);
          return t ? t[1] : safe;
        })();
        if (canon !== safe && key !== want) continue;
        for (const rel of ['cards/cover.jpg', 'cover.jpg']) {
          const p = path.join(root, d, rel);
          if (fs.existsSync(p)) return res.sendFile(p);
        }
      }
    }
    // 兼容旧直链 id（pipeline/output/<id>/cover.jpg）
    const legacy = path.join(PROJECT_DIR, 'pipeline', 'output', safe, 'cover.jpg');
    if (fs.existsSync(legacy)) return res.sendFile(legacy);
    res.status(404).end();
  });

  // 傻瓜文件夹直链（演示播放/看图；只读）
  app.get('/v/:name', (req, res) => {
    const p = path.join(PROJECT_DIR, 'videos', path.basename(req.params.name));
    if (p.endsWith('.mp4') && fs.existsSync(p)) res.sendFile(p);
    else res.status(404).end();
  });
  app.get('/img/:name', (req, res) => {
    const p = path.join(PROJECT_DIR, 'images', path.basename(req.params.name));
    if (/\.(jpg|jpeg|png)$/i.test(p) && fs.existsSync(p)) res.sendFile(p);
    else res.status(404).end();
  });

  // favicon：svg 主图标；/favicon.ico 兼容老客户端（同文件，避免每页一次 404）
  app.get('/favicon.ico', (_req, res) => {
    res.sendFile(path.join(APP_DIR, 'public', 'favicon.svg'));
  });

  // 404：API 走 JSON，页面走 404.ejs
  app.use((req: express.Request, res: express.Response) => {
    if (req.path.startsWith('/api')) return res.status(404).json({ error: res.locals.t('api.notFound'), detail: req.path });
    const t = res.locals.t;
    res.status(404).render('404', { pageKey: '', title: t('notfound.title'), name: '' });
  });

  // 错误：API 走 JSON，接受 HTML 的请求渲染 error.ejs
  app.use((err: any, req: express.Request, res: express.Response, _next: express.NextFunction) => {
    if (res.headersSent) return;
    const lang = (res.locals.lang || 'zh') as Lang;
    const t = makeT(getDict(lang));
    const code = err?.status || 500;
    const msg = String(err?.message || err);
    if (req.path.startsWith('/api') || !req.accepts('html')) {
      return res.status(code).json({ error: t('api.badRequest'), detail: msg });
    }
    res.status(code).render('error', { pageKey: '', title: t('error.title'), message: msg });
  });

  app.listen(port, host, () => {
    console.log(`FengMedia Web UI → http://${host}:${port}`);
  });

  return app;
}

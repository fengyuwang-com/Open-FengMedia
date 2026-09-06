import express from 'express';
import fs from 'fs';
import path from 'path';
import layouts from 'express-ejs-layouts';
import { FileStore } from './services/file-store';
import { HarnessStore } from './services/harness-store';
import { createApiRoutes } from './routes/api';
import { createProjectRoutes } from './routes/project-api';
import { createPromptRoutes } from './routes/prompt-api';
import { JobQueue } from './services/job-queue';

const APP_DIR = path.resolve(__dirname, '..');
const PROJECT_DIR = path.resolve(APP_DIR, '..');

export function createServer(port: number = 23457) {
  const app = express();
  const store = new FileStore(PROJECT_DIR);
  const harness = new HarnessStore(PROJECT_DIR);
  const queue = new JobQueue(PROJECT_DIR);

  app.use(express.json());
  app.use(express.static(path.join(APP_DIR, 'public')));

  app.set('view engine', 'ejs');
  app.set('views', path.join(APP_DIR, 'views'));
  app.use(layouts);
  app.set('layout', 'layout');

  app.use('/api', createApiRoutes(store, harness, PROJECT_DIR));
  app.use('/api', createProjectRoutes(queue, PROJECT_DIR));
  app.use('/api', createPromptRoutes(PROJECT_DIR));

  // URI/参数解码错误等 → 统一 JSON 400，不崩进程
  app.use((err: any, _req: express.Request, res: express.Response, _next: express.NextFunction) => {
    if (res.headersSent) return;
    res.status(err?.status || 400).json({ error: '请求错误', detail: String(err?.message || err) });
  });

  // ===== 页面 =====

  // ===== v9 项目驾驶舱 / 发布台 =====
  // 发布台（必须先于 /projects/:name 注册，避免被吞）
  app.get('/publish', (_req, res) => {
    res.render('publish', { title: '发布台' });
  });

  // 驾驶舱：项目卡片墙
  app.get('/projects', (_req, res) => {
    res.render('projects', { title: '项目驾驶舱' });
  });

  // 项目详情页（项目不存在时回 404 页提示）
  app.get('/projects/:name', (req, res) => {
    const p = path.join(PROJECT_DIR, 'projects', req.params.name);
    if (!fs.existsSync(p)) {
      return res.status(404).render('projects', { title: '项目驾驶舱', notFound: req.params.name });
    }
    res.render('project-detail', { title: `项目 ${req.params.name}` });
  });

  // 首页：单页三按钮 + videos/ 画廊（v0.2；旧作战地图进 /pipeline 页的高级区）
  app.get('/', (_req, res) => {
    const items = store.getSillyFolders();
    const topics = store.getTopics().filter(t => !t.done);
    const scripts: string[] = [];
    try {
      scripts.push(...fs.readdirSync(path.join(PROJECT_DIR, 'scripts')).filter((f: string) => f.endsWith('.md')));
    } catch {}
    res.render('index', { items, topics, scripts, title: 'FengMedia' });
  });

  // AI 文案闸门：prompt 生成 → 人审 → 真门立项
  app.get('/draft', (_req, res) => {
    res.render('draft', { title: 'AI 文案闸门' });
  });

  // Prompt 工坊：零 key 全环节——出 Prompt → 人贴在线免费模型 → 贴回真门校验 → 落盘
  app.get('/prompt', (_req, res) => {
    res.render('prompt', { title: 'Prompt 工坊' });
  });

  // 选题库
  app.get('/topics', (_req, res) => {
    const topics = store.getTopics();
    res.render('topics', { topics, title: '选题库' });
  });

  // 打卡
  app.get('/checkin', (_req, res) => {
    const data = store.getCheckin();
    const streak = store.getStreak(data.records);
    res.render('checkin', { records: data.records, streak, title: '每日打卡' });
  });

  // 流水线状态
  app.get('/pipeline', (_req, res) => {
    const pipeline = store.getPipelineStatus();
    const videos = store.getVideos();
    const videoCount = videos.length;
    const totalSizeMB = `${(videos.reduce((sum, v) => sum + parseFloat(v.size), 0)).toFixed(1)} MB`;
    const pendingCount = videos.filter(v => v.stage === 'queued').length;
    res.render('pipeline', { pipeline, videoCount, totalSizeMB, pendingCount, title: '流水线状态' });
  });

  // 丰林 AI Harness：控制总开关、排程、观点溯源与本机执行器。
  app.get('/harness', (_req, res) => {
    const status = harness.getStatus();
    res.render('harness', { ...status, title: '丰林 AI Harness' });
  });

  // 视频产出
  app.get('/videos', (_req, res) => {
    const videos = store.getVideos();
    res.render('videos', { videos, title: '视频产出' });
  });

  // 内容日历
  app.get('/calendar', (_req, res) => {
    const { items, stats } = store.getCalendar();
    res.render('calendar', { items, stats, title: '内容日历' });
  });

  // 封面图 API
  app.get('/api/video-cover/:id', (req, res) => {
    const coverPath = path.join(PROJECT_DIR, 'pipeline', 'output', req.params.id, 'cover.jpg');
    if (fs.existsSync(coverPath)) {
      res.sendFile(coverPath);
    } else {
      res.status(404).end();
    }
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

  app.listen(port, '127.0.0.1', () => {
    console.log(`FengMedia Web UI → http://127.0.0.1:${port}`);
  });

  return app;
}

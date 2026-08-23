import express from 'express';
import path from 'path';
import layouts from 'express-ejs-layouts';
import { FileStore } from './services/file-store';
import { createApiRoutes } from './routes/api';

const APP_DIR = path.resolve(__dirname, '..');
const PROJECT_DIR = path.resolve(APP_DIR, '..');

export function createServer(port: number = 23457) {
  const app = express();
  const store = new FileStore(PROJECT_DIR);

  app.use(express.json());
  app.use(express.static(path.join(APP_DIR, 'public')));

  app.set('view engine', 'ejs');
  app.set('views', path.join(APP_DIR, 'views'));
  app.use(layouts);
  app.set('layout', 'layout');

  app.use('/api', createApiRoutes(store));

  // ===== 页面 =====

  // 作战地图（首页）
  app.get('/', (_req, res) => {
    const mermaid = store.getArchitectureMermaid();
    const tools = store.getToolStatuses();
    const todo = store.getTodoSummary();
    res.render('index', { mermaid, tools, todo, title: 'FengMedia 作战地图' });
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

  app.listen(port, () => {
    console.log(`FengMedia Web UI → http://localhost:${port}`);
  });

  return app;
}

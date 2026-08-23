import { Router, Request, Response } from 'express';
import { FileStore, Topic, CheckinRecord } from '../services/file-store';

export function createApiRoutes(store: FileStore): Router {
  const router = Router();

  // ----- 选题库 -----
  router.get('/topics', (_req: Request, res: Response) => {
    res.json(store.getTopics());
  });

  router.post('/topics', (req: Request, res: Response) => {
    const { title, dir } = req.body || {};
    if (!title || !dir) return res.status(400).json({ error: 'title, dir required' });
    const topics = store.getTopics();
    const topic: Topic = {
      id: 't' + Date.now().toString(36),
      title,
      dir,
      done: false,
      postedAt: null,
    };
    topics.push(topic);
    store.saveTopics(topics);
    res.json({ success: true, topic });
  });

  router.patch('/topics/:id', (req: Request, res: Response) => {
    const { done } = req.body || {};
    const topics = store.getTopics();
    const t = topics.find(x => x.id === req.params.id);
    if (!t) return res.status(404).json({ error: 'not found' });
    t.done = done;
    t.postedAt = done ? (t.postedAt || new Date().toISOString().slice(0, 10)) : null;
    store.saveTopics(topics);
    res.json({ success: true, topic: t });
  });

  // ----- 打卡 -----
  router.get('/checkin', (_req: Request, res: Response) => {
    const data = store.getCheckin();
    res.json({ ...data, streak: store.getStreak(data.records) });
  });

  router.post('/checkin', (req: Request, res: Response) => {
    const { date, posted, note } = req.body || {};
    if (!date) return res.status(400).json({ error: 'date required' });
    const record: CheckinRecord = {
      date,
      posted: !!posted,
      note: note || '',
    };
    store.appendCheckin(record);
    const data = store.getCheckin();
    res.json({ success: true, streak: store.getStreak(data.records) });
  });

  return router;
}

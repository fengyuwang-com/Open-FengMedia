import { Router, Request, Response } from 'express';
import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';
import { FileStore, Topic, CheckinRecord } from '../services/file-store';
import { HarnessStore } from '../services/harness-store';

function runHarness(projectDir: string, args: string[]): Promise<{ stdout: string; stderr: string }> {
  const python = process.platform === 'win32' ? 'python' : 'python3';
  const script = path.join(projectDir, 'pipeline', 'fengyu_harness.py');
  return new Promise((resolve, reject) => {
    const child = spawn(python, [script, ...args], { cwd: projectDir, windowsHide: false });
    let stdout = '';
    let stderr = '';
    child.stdout.on('data', (chunk: Buffer) => { stdout += chunk.toString(); });
    child.stderr.on('data', (chunk: Buffer) => { stderr += chunk.toString(); });
    child.on('error', reject);
    child.on('close', (code) => {
      if (code === 0) resolve({ stdout, stderr });
      else reject(new Error(stderr.trim() || stdout.trim() || `本机执行器退出码：${code}`));
    });
  });
}

export function createApiRoutes(store: FileStore, harness: HarnessStore, projectDir: string): Router {
  const router = Router();

  // ----- 心跳（任务D：服务存活探针，给侧栏心跳灯用）-----
  router.get('/health', (_req: Request, res: Response) => {
    res.json({ ok: true, time: new Date().toISOString() });
  });

  // ----- 发布回执补录（任务D：丰羽从创作中心抄回 BV 号 → 写 publish_state.json 硬证据）-----
  // POST /api/publish-receipt { id, bvid, published_at }；校验失败 400，项目不存在 404
  router.post('/publish-receipt', (req: Request, res: Response) => {
    const { id, bvid, published_at } = req.body || {};
    if (typeof id !== 'string' || typeof bvid !== 'string' || typeof published_at !== 'string') {
      return res.status(400).json({ error: 'id, bvid, published_at 均为必填字符串' });
    }
    const r = store.savePublishReceipt(id.trim(), bvid.trim(), published_at.trim());
    if (!r.ok) return res.status(r.error === '项目不存在' ? 404 : 400).json({ error: r.error });
    res.json({ ok: true });
  });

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

  // 选题一键立项：vault 话题 → 建 projects/<日期_主题>/ 骨架（文案.md 模板 + 目录）
  // 与 /prompt/submit 同名规则；已存在则 409，不覆盖
  router.post('/topics/:id/scaffold', (req: Request, res: Response) => {
    const topics = store.getTopics();
    const t = topics.find(x => x.id === req.params.id);
    if (!t) return res.status(404).json({ error: 'not found' });
    const projectsRoot = path.join(projectDir, 'projects');
    const clean = t.title.replace(/[\\/:*?"<>|\s]/g, '').slice(0, 40) || '未命名';
    const name = `${new Date().toISOString().slice(0, 10).replace(/-/g, '')}_${clean}`;
    const p = path.join(projectsRoot, name);
    if (fs.existsSync(p)) return res.status(409).json({ error: '项目已存在', project: name });
    for (const d of ['', 'ppt/assets', 'audio', 'bgm', 'qa']) {
      fs.mkdirSync(path.join(p, d), { recursive: true });
    }
    const draft = [
      `# ${t.title}`,
      `> 来源: 选题库（${t.dir}）`,
      '',
      '## 钩子 | 开场',
      '',
      '（待写：30 字内抓住人）',
      '',
      '## 正文',
      '',
      '（待写）',
      '',
      '## 收尾 | 收尾',
      '',
      '（待写：一句话观点）',
      '',
      `> 自反方: （待写：这判断最可能错在哪？）`,
      '',
    ].join('\n');
    fs.writeFileSync(path.join(p, '文案.md'), draft, 'utf-8');
    res.status(201).json({ ok: true, project: name });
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

  // ----- 丰羽 AI Harness -----
  router.get('/harness/status', (_req: Request, res: Response) => {
    res.json(harness.getStatus());
  });

  router.patch('/harness/control', (req: Request, res: Response) => {
    const { auto_publish, schedule_enabled, timezone } = req.body || {};
    if (typeof auto_publish !== 'undefined' && typeof auto_publish !== 'boolean') {
      return res.status(400).json({ error: 'auto_publish 必须是布尔值' });
    }
    const control = harness.updateControl({ auto_publish, schedule_enabled, timezone });
    res.json({ success: true, control });
  });

  router.post('/harness/draft', async (req: Request, res: Response) => {
    const event = typeof req.body?.event === 'string' ? req.body.event.trim() : '';
    const schedule = typeof req.body?.schedule === 'string' ? req.body.schedule.trim() : '';
    if (!event) return res.status(400).json({ error: '请输入要评价的事件或选题' });
    try {
      const result = await runHarness(projectDir, ['draft', '--event', event, ...(schedule ? ['--schedule', schedule] : [])]);
      res.json({ success: true, result: JSON.parse(result.stdout) });
    } catch (error) {
      res.status(500).json({ error: error instanceof Error ? error.message : '草稿生成失败' });
    }
  });

  router.post('/harness/:id/process', async (req: Request, res: Response) => {
    try {
      const result = await runHarness(projectDir, ['process', '--id', req.params.id]);
      res.json({ success: true, result: JSON.parse(result.stdout) });
    } catch (error) {
      res.status(500).json({ error: error instanceof Error ? error.message : '内容加工失败' });
    }
  });

  router.post('/harness/:id/release', async (req: Request, res: Response) => {
    try {
      const result = await runHarness(projectDir, ['release', '--id', req.params.id]);
      res.json({ success: true, result: JSON.parse(result.stdout) });
    } catch (error) {
      res.status(500).json({ error: error instanceof Error ? error.message : '发布器启动失败' });
    }
  });

  // ----- 单页三按钮：触发本机 pipeline（v0.2）-----
  // POST /api/run { action: 'script' | 'video' | 'publish', target }
  //   script:  target=选题id → step1_script.py（不管 tid，全自动取第一条）→ step8_flatten
  //   video:   target=scripts/文件名 → 按 tid 跑 step1b→step2→step3→step8
  //   publish: target=videos/文件名 → step4_queue → 提示跑 fengmedia-publish
  router.post('/run', async (req: Request, res: Response) => {
    const { action, target } = req.body || {};
    const python = process.platform === 'win32' ? 'python' : 'python3';
    const jobs: { [k: string]: string[] } = {
      script: ['pipeline/run_all.py'],
      video: ['pipeline/step1b_images.py', 'pipeline/step2_tts.py', 'pipeline/step3c_mpt.py', 'pipeline/step8_flatten.py'],
      publish: ['pipeline/step4_queue.py'],
    };
    const steps = jobs[action as string];
    if (!steps) return res.status(400).json({ error: 'action 须为 script|video|publish' });
    const tid = typeof target === 'string' ? target.split('_')[0] : '';
    const log: string[] = [];
    try {
      for (const s of steps) {
        const needsTid = /step1b|step2|step3|step4|step8/.test(s);
        const args = needsTid && tid ? [s, tid] : [s];
        const out = await new Promise<{ stdout: string; stderr: string }>((resolve, reject) => {
          const child = spawn(python, args, { cwd: projectDir });
          let stdout = '', stderr = '';
          child.stdout.on('data', (c: Buffer) => { stdout += c.toString(); });
          child.stderr.on('data', (c: Buffer) => { stderr += c.toString(); });
          child.on('error', reject);
          child.on('close', (code) => code === 0 ? resolve({ stdout, stderr }) : reject(new Error((stderr || stdout).trim() || `${s} 退出码 ${code}`)));
        });
        const tail = (out.stdout + out.stderr).trim().split('\n').slice(-3).join('\n');
        log.push(`--- ${s} ---\n${tail}`);
      }
      res.json({ success: true, log: log.join('\n') });
    } catch (e) {
      res.status(500).json({ error: e instanceof Error ? e.message : '执行失败', log: log.join('\n') });
    }
  });

  return router;
}

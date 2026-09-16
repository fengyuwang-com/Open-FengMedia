import { Router, Request, Response } from 'express';
import fs from 'fs';
import path from 'path';
import { execSync } from 'child_process';
import { JobQueue } from '../services/job-queue';

// 项目 API — v9 策划④：所有项目可查、项目夹全部家当可见、长任务 202+轮询

const STAGES = ['tts', 'cards', 'slides', 'render', 'poster', 'package', 'review'];

function fail(res: Response, error: string, detail = '', code = 400) {
  res.status(code).json({ error, detail });
}

function readIfExists(p: string): string | null {
  try { return fs.readFileSync(p, 'utf-8'); } catch { return null; }
}

function listDir(p: string): string[] {
  try { return fs.readdirSync(p).filter(f => !f.startsWith('.')); } catch { return []; }
}

function ffprobeDuration(p: string): number | null {
  try {
    const out = execSync(`ffprobe -v error -show_entries format=duration -of csv=p=0 "${p}"`,
      { encoding: 'utf-8' }).trim();
    const n = parseFloat(out);
    return isFinite(n) ? n : null;
  } catch { return null; }
}

export function createProjectRoutes(queue: JobQueue, projectDir: string): Router {
  const router = Router();
  const projectsRoot = path.join(projectDir, 'projects');

  const projPath = (name: string): string | null => {
    // 防目录穿越：只禁路径分隔符与 ..，其余（含全角冒号等）放行——项目夹命名五花八门
    if (!name || name.includes('..') || name.includes('/') || name.includes('\\')) return null;
    const p = path.join(projectsRoot, name);
    return fs.existsSync(p) ? p : null;
  };

  // ----- 总览：扫 projects/*/ -----
  router.get('/projects', (_req: Request, res: Response) => {
    let names: string[] = [];
    try { names = fs.readdirSync(projectsRoot); } catch { /* 无 projects 目录 */ }
    const items = names.filter(n =>
      fs.existsSync(path.join(projectsRoot, n, '文案.md'))).map(name => {
      const p = path.join(projectsRoot, name);
      const final = path.join(p, 'final.mp4');
      const has = {
        '文案': true,
        'final.mp4': fs.existsSync(final),
        'poster': fs.existsSync(path.join(p, 'poster')),
        'upload': fs.existsSync(path.join(p, 'upload')),
        'voice': fs.existsSync(path.join(p, 'audio', 'voice.mp3')),
        'cards': fs.existsSync(path.join(p, 'cards')),
        'review': fs.existsSync(path.join(p, 'qa', 'review.md')),
      };
      let last_modified: string | null = null;
      try {
        last_modified = fs.statSync(path.join(p, '文案.md')).mtime.toISOString();
      } catch { /* ignore */ }
      return { name, has, duration: has['final.mp4'] ? ffprobeDuration(final) : null, last_modified };
    });
    res.json({ projects: items });
  });

  // ----- 详情：项目夹全部家当 -----
  router.get('/projects/:name', (req: Request, res: Response) => {
    const p = projPath(req.params.name);
    if (!p) return fail(res, '项目不存在', req.params.name, 404);
    const rel = (sub: string) => listDir(path.join(p, sub)).map(f => `${sub}/${f}`);
    const segsRaw = readIfExists(path.join(p, 'audio', 'segments.json'));
    let duration: number | null = null, sentences = 0;
    if (segsRaw) {
      try {
        const d = JSON.parse(segsRaw);
        duration = d.duration ?? null;
        sentences = (d.segments || []).length;
      } catch { /* ignore */ }
    }
    res.json({
      name: req.params.name,
      script: readIfExists(path.join(p, '文案.md')),
      review: readIfExists(path.join(p, 'qa', 'review.md')),
      subs: readIfExists(path.join(p, 'audio', 'subs.srt')),
      files: {
        qa: listDir(path.join(p, 'qa')),
        poster: rel('poster'),
        upload: rel('upload'),
        cards: rel('cards'),
        audio: rel('audio'),
      },
      has_final: fs.existsSync(path.join(p, 'final.mp4')),
      duration,
      sentences,
    });
  });

  // ----- 文案读写（写前自动备份）-----
  router.get('/projects/:name/script', (req: Request, res: Response) => {
    const p = projPath(req.params.name);
    if (!p) return fail(res, '项目不存在', req.params.name, 404);
    res.json({ script: readIfExists(path.join(p, '文案.md')) });
  });

  router.put('/projects/:name/script', (req: Request, res: Response) => {
    const p = projPath(req.params.name);
    if (!p) return fail(res, '项目不存在', req.params.name, 404);
    const body = typeof req.body === 'string' ? req.body : (req.body || {}).script;
    if (typeof body !== 'string' || !body.trim()) {
      return fail(res, '文案不能为空', 'body.script 必须是非空字符串');
    }
    // W4 人审闸门：保存允许（草稿可改），但随手返回真门状态，前端亮灯
    const gate = validateScript(body);
    const target = path.join(p, '文案.md');
    if (fs.existsSync(target)) {
      const bak = path.join(p, 'qa');
      fs.mkdirSync(bak, { recursive: true });
      const stamp = new Date().toISOString().replace(/[:.]/g, '-');
      fs.copyFileSync(target, path.join(bak, `文案.backup-${stamp}.md`));
    }
    fs.writeFileSync(target, body, 'utf-8');
    res.json({ ok: true, gate });
  });

  // ----- 封面缩略图：poster → cards/cover.jpg → final.mp4 抽帧（缓存 qa/thumb.jpg）→ 404 走前端占位 -----
  router.get('/projects/:name/thumb', (req: Request, res: Response) => {
    const p = projPath(req.params.name);
    if (!p) return fail(res, '项目不存在', req.params.name, 404);
    const poster = path.join(p, 'poster', 'cover_16x9.jpg');
    if (fs.existsSync(poster)) return res.sendFile(poster);
    const cardCover = path.join(p, 'cards', 'cover.jpg');
    if (fs.existsSync(cardCover)) return res.sendFile(cardCover);
    const final = path.join(p, 'final.mp4');
    if (fs.existsSync(final)) {
      const thumb = path.join(p, 'qa', 'thumb.jpg');
      if (!fs.existsSync(thumb)) {
        try {
          fs.mkdirSync(path.join(p, 'qa'), { recursive: true });
          execSync(`ffmpeg -y -v error -ss 3 -i "${final}" -frames:v 1 -vf "scale=640:-2" "${thumb}"`,
            { encoding: 'utf-8', timeout: 20000 });
        } catch { return fail(res, '抽帧失败', final, 404); }
      }
      if (fs.existsSync(thumb)) return res.sendFile(thumb);
    }
    return fail(res, '无可用封面', req.params.name, 404);
  });

  // ----- 白名单式文件直链（禁 .. 穿越）-----
  router.get('/projects/:name/file/*', (req: Request, res: Response) => {
    const p = projPath(req.params.name);
    if (!p) return fail(res, '项目不存在', req.params.name, 404);
    const rel = (req.params as any)[0] as string;
    if (!rel || rel.includes('..') || rel.startsWith('/')) {
      return fail(res, '非法路径', rel);
    }
    const ALLOWED = ['poster/', 'qa/', 'upload/', 'cards/', 'audio/', 'final.mp4'];
    if (!ALLOWED.some(a => rel === a.replace(/\/$/, '') || rel.startsWith(a))) {
      return fail(res, '路径不在白名单', rel, 403);
    }
    const full = path.join(p, rel);
    if (!fs.existsSync(full) || !fs.statSync(full).isFile()) {
      return fail(res, '文件不存在', rel, 404);
    }
    res.sendFile(full);
  });

  // ----- 触发管线（202 + job_id 轮询；进 tts/cards/slides/render 前先过真门） -----
  router.post('/projects/:name/run', (req: Request, res: Response) => {
    const name = req.params.name;
    const p = projPath(name);
    if (!p) return fail(res, '项目不存在', name, 404);
    const stages: string[] = (req.body || {}).stages || STAGES;
    if (!Array.isArray(stages) || !stages.length ||
        stages.some(s => !STAGES.includes(s))) {
      return fail(res, 'stages 非法', `允许: ${STAGES.join(',')}`);
    }
    if (stages.some(s => ['tts', 'cards', 'slides', 'render'].includes(s))) {
      const gate = validateScript(readIfExists(path.join(p, '文案.md')) || '');
      if (!gate.ok && !isGrandfathered(p)) return fail(res, `真门未过，管线拒绝启动: ${gate.reason}`, '先去 /draft 或文案页把结构补齐');
    }
    const job_id = queue.runPipeline(name, stages);
    const legacy = isGrandfathered(p);
    res.status(202).json(legacy ? { job_id, stages, grandfathered: true } : { job_id, stages });
  });

  // ----- job 轮询 -----
  router.get('/jobs', (_req: Request, res: Response) => {
    res.json({ jobs: queue.list() });
  });
  router.get('/jobs/:id', (req: Request, res: Response) => {
    const job = queue.get(req.params.id);
    if (!job) return fail(res, 'job 不存在', req.params.id, 404);
    res.json(job);
  });

  // ----- AI 人审闸门（fengweb 模式 A：prompt 出去 → 人跑 AI → 结果贴回 → 真门校验 → 立项）-----
  const TEMPLATE = path.join(projectDir, 'webui', 'src', 'prompt-templates', 'script.md');

  // 结构真门：不过校验的文案永远进不了管线（返回 exit 语义）
  // grandfather 豁免：projects/<名>/.grandfather 存在 → 老规范产物，run 放行
  // （放项目根而非 qa/ 下：qa/ 整目录 gitignored，哨兵放里面会被忽略规则吞掉；
  //  新门禁 2026-09-09 上线前已存在的 14 个存量项目无"> 自反方:"行；豁免只放行 run，
  //  PUT 保存仍返回 gate 状态催补，补上自反方行后删豁免文件即回正轨）
  function isGrandfathered(p: string): boolean {
    try { return fs.existsSync(path.join(p, '.grandfather')); } catch { return false; }
  }
  function validateScript(md: string): { ok: boolean; reason: string } {
    if (!/^# .+/m.test(md)) return { ok: false, reason: '缺 "# 标题" 行' };
    if (!/^> 来源:.+/m.test(md)) return { ok: false, reason: '缺 "> 来源:" 行（claim 必须有出处）' };
    const sections = [...md.matchAll(/^## .+/gm)].length;
    if (sections < 2) return { ok: false, reason: `小节数 ${sections} < 2（钩子+收尾起步）` };
    if (!/\|\s*开场/.test(md)) return { ok: false, reason: '第一节必须带 "| 开场"' };
    if (!/\|\s*收尾/.test(md)) return { ok: false, reason: '最后一节必须带 "| 收尾"' };
    if (!/^> 自反方:.+/m.test(md)) return { ok: false, reason: '缺 "> 自反方:" 行（AI 未回答"这判断最可能错在哪"）' };
    const spoken = md.split('\n').filter(l =>
      l.trim() && !/^(#|>|---|\|)/.test(l.trim())).join('');
    const n = spoken.replace(/\s/g, '').length;
    if (n < 900) return { ok: false, reason: `口播字数 ${n} < 900（3 分钟目标 1100~1250）` };
    return { ok: true, reason: `${n} 字，${sections} 节` };
  }

  // 生成 prompt 文本（人复制去外部 AI；网页不持有任何 LLM key）
  router.post('/prompt/generate', (req: Request, res: Response) => {
    const topic = (req.body || {}).topic;
    if (typeof topic !== 'string' || topic.trim().length < 20) {
      return fail(res, 'topic 太短', '请粘贴选题原文（≥20 字）');
    }
    const tpl = readIfExists(TEMPLATE);
    if (!tpl) return fail(res, '模板缺失', TEMPLATE, 500);
    res.json({ prompt: tpl.replace('{{TOPIC}}', topic.trim()) });
  });

  // 贴回：过真门 → 建 projects/<日期_主题>/ 立项
  router.post('/prompt/submit', (req: Request, res: Response) => {
    const body = req.body || {};
    const md = typeof body.script === 'string' ? body.script : '';
    if (!md.trim()) return fail(res, 'script 为空', '请粘贴 AI 产出的 Markdown');
    const v = validateScript(md);
    if (!v.ok) return fail(res, `真门校验不过: ${v.reason}`, '退回修改后再提交');
    const title = (md.match(/^# (.+)$/m) || [])[1] || '未命名';
    let name = body.project_name;
    if (typeof name !== 'string' || !name.trim()) {
      name = `${new Date().toISOString().slice(0, 10).replace(/-/g, '')}_${title.replace(/[\\/:*?"<>|\s]/g, '')}`.slice(0, 60);
    }
    if (!/^[\w\u4e00-\u9fff-]+$/.test(name)) return fail(res, '项目名非法', name);
    const p = path.join(projectsRoot, name);
    if (fs.existsSync(p)) return fail(res, '项目已存在', name);
    for (const d of ['', 'ppt/assets', 'audio', 'bgm', 'qa']) {
      fs.mkdirSync(path.join(p, d), { recursive: true });
    }
    fs.writeFileSync(path.join(p, '文案.md'), md, 'utf-8');
    res.status(201).json({ ok: true, project: name, check: v.reason });
  });

  return router;
}

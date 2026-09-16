import { Router, Request, Response } from 'express';
import fs from 'fs';
import path from 'path';
import { validateTask, validateBatch, splitBatch, TaskCheck, BatchPiece } from '../services/prompt-validators';

// Prompt 工坊 API —— 零 key 纯 GUI：出 Prompt → 人贴在线免费模型 → 贴回 → 真门校验 → 落盘。
// 模板热加载：每次请求现读 webui/src/prompt-templates/<slug>.md。
// 密钥零持有：这里没有任何 LLM 调用、任何 key 输入。

interface TaskInput {
  key: string;
  label: string;
  placeholder: string;
  required: boolean;
  big: boolean;
}

type OutputMode = 'external' | 'history' | 'project' | 'batch';

interface TaskDef {
  id: string;
  slug: string;          // 模板文件名 = content/prompts/<slug>/ 留痕目录名
  name: string;
  group: '选题' | '文案打磨' | 'PPT总结层' | '发布' | '运营';
  level: 'P0' | 'P1' | 'P2' | '已上线';
  desc: string;
  output: OutputMode;    // external=A1 去草稿页；history=仅留痕；project=可写入项目；batch=A2 批量立项
  savePath?: string;     // output=project 时项目内目标文件
  inputs: TaskInput[];
}

const TASKS: TaskDef[] = [
  // ---- A. 选题层 ----
  {
    id: 'A1', slug: 'script', name: '选题→3分钟口播文案', group: '选题', level: '已上线',
    desc: '已上线：vault 选题笔记 → 七段骨架口播文案，去 /draft 完成',
    output: 'external',
    inputs: [{ key: 'TOPIC', label: '选题原文', placeholder: '粘贴 vault 选题 / 观点笔记（≥20 字）', required: true, big: true }],
  },
  {
    id: 'A2', slug: 'script', name: '选题批处理（多篇一次出）', group: '选题', level: 'P1',
    desc: '素材库多选文件 → 一次出 N 篇 Prompt；贴回用只含 --- 的行分隔，逐篇过门逐篇立项',
    output: 'batch',
    inputs: [],
  },
  {
    id: 'A3', slug: 'topic_upgrade', name: '烂选题改造', group: '选题', level: 'P2',
    desc: '给平淡选题加"刀"：新选题（≤25字）+ 恰好三刀提纲',
    output: 'history',
    inputs: [{ key: 'TOPIC', label: '原始选题', placeholder: '粘贴平淡的原始选题', required: true, big: true }],
  },
  {
    id: 'A4', slug: 'topic_rank', name: '选题排队打分', group: '选题', level: 'P2',
    desc: '≤10 条选题打分表（思想性/争议度/可证出处），挑 TOP3',
    output: 'history',
    inputs: [{ key: 'TOPICS', label: '候选选题列表', placeholder: '每行一条候选选题（≤10 条）', required: true, big: true }],
  },
  // ---- B. 文案打磨层 ----
  {
    id: 'B1', slug: 'analogy', name: '类比补刀', group: '文案打磨', level: 'P0',
    desc: '为指定 claim 生成 3 个候选类比，每个都不许比 claim 长（直接修"类比≤claim"WARN）',
    output: 'history',
    inputs: [
      { key: 'CLAIM', label: '原 claim 句', placeholder: '粘贴要被解释的那句硬核结论', required: true, big: false },
      { key: 'SOURCE', label: '出处', placeholder: '人名/年份/法条/研究', required: true, big: false },
      { key: 'CONTEXT', label: '所在小节上下文', placeholder: 'claim 前后的段落，帮助对齐口径', required: false, big: true },
    ],
  },
  {
    id: 'B2', slug: 'hook_ab', name: '钩子A/B', group: '文案打磨', level: 'P1',
    desc: '开场磨 3 版备选钩子（疑问/场景/反差），每版 ≤60 字含"你"',
    output: 'history',
    inputs: [{ key: 'OPENING', label: '开场段原文', placeholder: '粘贴"| 开场"小节原文', required: true, big: true }],
  },
  {
    id: 'B3', slug: 'outro_hook', name: '收尾互动钩子', group: '文案打磨', level: 'P1',
    desc: '收尾磨 3 版互动钩子，每版 ≤60 字含"评论区"',
    output: 'history',
    inputs: [{ key: 'OUTRO', label: '收尾段原文', placeholder: '粘贴"| 收尾"小节原文', required: true, big: true }],
  },
  {
    id: 'B4', slug: 'review_fix', name: '全文体检改稿', group: '文案打磨', level: 'P0',
    desc: '贴 review.md 的 WARN 清单 → 只改点名问题 → 修订版全文（同 A1 全量校验）',
    output: 'project', savePath: '文案.md',
    inputs: [
      { key: 'SCRIPT', label: '文案全文（文案.md）', placeholder: '粘贴整份文案.md', required: true, big: true },
      { key: 'REVIEW', label: '评审报告（review.md 或 WARN 清单）', placeholder: '粘贴 qa/review.md 全文或 WARN 条目', required: true, big: true },
    ],
  },
  {
    id: 'B5', slug: 'claim_audit', name: '出处核验清单', group: '文案打磨', level: 'P1',
    desc: '全文 claim×出处×可信度（高/中/低）对照表，≥3 行',
    output: 'history',
    inputs: [{ key: 'SCRIPT', label: '文案全文', placeholder: '粘贴整份文案.md', required: true, big: true }],
  },
  {
    id: 'B6', slug: 'counter_argument', name: '反方加强', group: '文案打磨', level: 'P2',
    desc: '3 组最强反方论点+回应（steel man，不立稻草人）',
    output: 'history',
    inputs: [{ key: 'SCRIPT', label: '文案全文', placeholder: '粘贴整份文案.md', required: true, big: true }],
  },
  // ---- C. PPT 总结层 ----
  {
    id: 'P1', slug: 'deck_copy', name: 'deck 总结层 JSON', group: 'PPT总结层', level: 'P0',
    desc: '文案 → 7 页 deck 总结层 JSON（43 键 + tiles 5 键，对齐 _gen5decks.py；总结层禁止照抄口播）',
    output: 'project', savePath: 'ppt/deck_copy.json',
    inputs: [
      { key: 'TITLE', label: '视频标题', placeholder: '如：平台杀熟，为什么没人管得住', required: true, big: false },
      { key: 'SCRIPT', label: '文案全文（口播原话层）', placeholder: '粘贴整份文案.md', required: true, big: true },
    ],
  },
  {
    id: 'P2', slug: 'cover_word', name: '封面大词候选', group: 'PPT总结层', level: 'P1',
    desc: '3 个 ≤8 字封面大词 + ≤15 字理由',
    output: 'history',
    inputs: [
      { key: 'TITLE', label: '视频标题', placeholder: '粘贴视频标题', required: true, big: false },
      { key: 'OPENING', label: '开场段', placeholder: '粘贴开场段原文', required: true, big: true },
    ],
  },
  {
    id: 'P3', slug: 'image_keywords', name: '配图关键词', group: 'PPT总结层', level: 'P1',
    desc: 'S01~S07 每页 1~2 个 Wikimedia Commons 搜索词（具体名词优先）',
    output: 'history',
    inputs: [{ key: 'SCRIPT', label: '文案全文', placeholder: '粘贴整份文案.md', required: true, big: true }],
  },
  // ---- D. 发布层 ----
  {
    id: 'D1', slug: 'bili_title', name: 'B站标题×3', group: '发布', level: 'P0',
    desc: '3 个标题三种钩型（疑问/数字/反差），每条 ≤80 字互不相同',
    output: 'project', savePath: 'upload/bili_titles.md',
    inputs: [
      { key: 'TITLE', label: '视频标题', placeholder: '粘贴视频标题', required: true, big: false },
      { key: 'COVER_WORD', label: '封面大词', placeholder: '如：越熟越贵', required: true, big: false },
      { key: 'HOOK', label: '开场段', placeholder: '粘贴开场段原文', required: true, big: true },
    ],
  },
  {
    id: 'D2', slug: 'bili_desc', name: 'B站简介', group: '发布', level: 'P0',
    desc: '简介正文 ≤280 字（首句是钩子）+ ≥8 个标签',
    output: 'project', savePath: 'upload/bili_desc.md',
    inputs: [
      { key: 'TITLE', label: '视频标题', placeholder: '粘贴视频标题', required: true, big: false },
      { key: 'SCRIPT', label: '文案全文', placeholder: '粘贴整份文案.md', required: true, big: true },
    ],
  },
  {
    id: 'D3', slug: 'pinned_comment', name: '置顶评', group: '发布', level: 'P1',
    desc: '一句带"？"的争议提问，≤60 字，定评论区风向',
    output: 'project', savePath: 'upload/pinned_comment.md',
    inputs: [
      { key: 'TITLE', label: '视频标题', placeholder: '粘贴视频标题', required: true, big: false },
      { key: 'SCRIPT', label: '文案全文', placeholder: '粘贴整份文案.md', required: true, big: true },
    ],
  },
  {
    id: 'D4', slug: 'yt_en', name: 'YouTube 英文标题+简介', group: '发布', level: 'P1',
    desc: '英文 title（≤100 字符）+ description（≥200 字符），重写语境不逐字翻梗',
    output: 'project', savePath: 'upload/yt_en.md',
    inputs: [
      { key: 'TITLE', label: '视频标题', placeholder: '粘贴视频标题', required: true, big: false },
      { key: 'SCRIPT', label: '文案全文', placeholder: '粘贴整份文案.md', required: true, big: true },
    ],
  },
  {
    id: 'D5', slug: 'yt_script_en', name: 'YouTube 英文口播稿', group: '发布', level: 'P2',
    desc: '英文口播稿：`## ` 小节数与标签和原文完全对齐，正文英文占比 ≥90%',
    output: 'project', savePath: 'upload/yt_script_en.md',
    inputs: [{ key: 'SCRIPT', label: '中文口播稿全文', placeholder: '粘贴整份文案.md', required: true, big: true }],
  },
  {
    id: 'D6', slug: 'douyin_copy', name: '抖音/小红书短文案', group: '发布', level: 'P2',
    desc: '正文 ≤150 字（第一行即钩子）+ ≥5 个 # 话题标签',
    output: 'project', savePath: 'upload/douyin_copy.md',
    inputs: [
      { key: 'TITLE', label: '视频标题', placeholder: '粘贴视频标题', required: true, big: false },
      { key: 'SCRIPT', label: '文案全文', placeholder: '粘贴整份文案.md', required: true, big: true },
    ],
  },
  {
    id: 'D7', slug: 'next_teaser', name: '下期预告', group: '发布', level: 'P2',
    desc: '片尾一句勾下期，≤40 字，有具体看点不许画饼',
    output: 'project', savePath: 'upload/next_teaser.md',
    inputs: [
      { key: 'TITLE', label: '本期视频标题', placeholder: '粘贴本期标题', required: true, big: false },
      { key: 'NEXT', label: '下期选题', placeholder: '粘贴下期选题原文', required: true, big: true },
    ],
  },
  // ---- E. 运营层 ----
  {
    id: 'E1', slug: 'comment_reply', name: '评论区精选回复', group: '运营', level: 'P2',
    desc: '丰羽口吻回复 ≥3 条，每条 ≤50 字：直接、不讨好、怼事不怼人',
    output: 'history',
    inputs: [{ key: 'COMMENTS', label: '评论列表（每行一条）', placeholder: '逐行粘贴要回的评论', required: true, big: true }],
  },
  {
    id: 'E2', slug: 'retro', name: '数据复盘', group: '运营', level: 'P2',
    desc: '贴播放/完播数据 → 3 条归因（≤80字挂数）+ 1 条改进（≤60字可执行）',
    output: 'history',
    inputs: [
      { key: 'TITLE', label: '视频标题', placeholder: '粘贴视频标题', required: true, big: false },
      { key: 'DATA', label: '数据（原样贴）', placeholder: '播放/完播率/点赞/评论数据', required: true, big: true },
    ],
  },
  {
    id: 'E3', slug: 'series', name: '系列选题', group: '运营', level: 'P2',
    desc: '爆款反推 3 条续集选题（≤20字｜一句话角度），共享火因各开新战场',
    output: 'history',
    inputs: [
      { key: 'TITLE', label: '爆款文案全文', placeholder: '粘贴爆款视频的整份文案.md', required: true, big: true },
      { key: 'VAULT_NOTES', label: '素材库相关笔记', placeholder: '相关选题笔记，没有就留空', required: false, big: true },
    ],
  },
];

// VAULT 批量素材根目录：只读 FENG_VAULT_TOPICS 环境变量（与 pipeline/step1_script.py 同源，同配一个变量）。
// 未配则置空，/prompt/vault 提示去配，不再内置个人盘符。
const VAULT_TOPICS = (process.env.FENG_VAULT_TOPICS || '').trim();

// A2 批量追加规则（拼在 script.md 之后）
const A2_ADDENDUM = (n: number) => `

# 批处理追加规则（本次一次处理 ${n} 篇选题）

1. 上面素材里有 ${n} 篇选题笔记（各自带【文件名】标记），对每一篇各自按【输出格式】独立产出一份完整文案。
2. 每份文案都要完整：各自有 # 标题、> 来源:、## 小节（首节"| 开场"、末节"| 收尾"）、> 自反方:。
3. 多篇之间用只含三个连字符的分隔行隔开：单独一行写 ---
4. 共输出 ${n} 份，一篇都不能少；顺序与素材顺序一致。
只输出这些 Markdown，不要任何解释。
`;

function fail(res: Response, error: string, detail = '', code = 400) {
  res.status(code).json({ error, detail });
}

function readIfExists(p: string): string | null {
  try { return fs.readFileSync(p, 'utf-8'); } catch { return null; }
}

function readTpl(projectDir: string, slug: string): string | null {
  const t = readIfExists(path.join(projectDir, 'webui', 'src', 'prompt-templates', `${slug}.md`));
  return t === null ? null : t.replace(/^\uFEFF/, '');
}

// 本地时间戳：YYYYMMDD-HHmmss
function stamp(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
}

function nowStr(): string {
  const d = new Date();
  const p = (n: number) => String(n).padStart(2, '0');
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())} ${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

// F3 留痕：content/prompts/<slug>/<YYYYMMDD-HHmmss>_<slug>.md，HTML 注释头回显输入
function writeHistory(promptsRoot: string, t: TaskDef, text: string, inputs: Record<string, string>, project?: string): string {
  const dir = path.join(promptsRoot, t.slug);
  fs.mkdirSync(dir, { recursive: true });
  const file = `${stamp()}_${t.slug}.md`;
  const lines = [
    '<!--',
    `任务: ${t.id} ${t.name}`,
    `时间: ${nowStr()}`,
    `项目: ${project && project.trim() ? project.trim() : '-'}`,
    '输入:',
    ...Object.entries(inputs || {}).map(([k, v]) => `  ${k}: ${String(v ?? '').replace(/\s+/g, ' ').trim().slice(0, 100)}`),
    '-->',
    '',
    text,
    '',
  ];
  fs.writeFileSync(path.join(dir, file), lines.join('\n'), 'utf-8');
  return path.join('content', 'prompts', t.slug, file);
}

export function createPromptRoutes(projectDir: string): Router {
  const router = Router();
  const promptsRoot = path.join(projectDir, 'content', 'prompts');
  const projectsRoot = path.join(projectDir, 'projects');

  const findTask = (id: unknown): TaskDef | null =>
    typeof id === 'string' ? TASKS.find(t => t.id === id) || null : null;

  // 项目名防穿越（与 project-api.ts projPath 同口径）
  const safeProjectPath = (name: string): string | null => {
    if (!name || name.includes('..') || name.includes('/') || name.includes('\\')) return null;
    return path.join(projectsRoot, name);
  };

  // ----- 任务注册表 -----
  router.get('/prompt/tasks', (_req: Request, res: Response) => {
    res.json({ tasks: TASKS });
  });

  // ----- VAULT 批量素材目录 -----
  router.get('/prompt/vault', (_req: Request, res: Response) => {
    if (!VAULT_TOPICS) {
      return res.json({ dir: '', exists: false, files: [], hint: '请配 FENG_VAULT_TOPICS 环境变量（VAULT 素材根目录）' });
    }
    let files: { name: string; size: number }[] = [];
    let exists = false;
    try {
      exists = fs.existsSync(VAULT_TOPICS) && fs.statSync(VAULT_TOPICS).isDirectory();
      if (exists) {
        files = fs.readdirSync(VAULT_TOPICS)
          .filter(f => !f.startsWith('.') && f.endsWith('.md'))
          .map(f => {
            let size = 0;
            try { size = fs.statSync(path.join(VAULT_TOPICS, f)).size; } catch { /* ignore */ }
            return { name: f, size };
          });
      }
    } catch { exists = false; }
    res.json({ dir: VAULT_TOPICS, exists, files });
  });

  // ----- 出 Prompt（热加载模板，替换全部 {{KEY}}）-----
  router.post('/prompt/build', (req: Request, res: Response) => {
    const t = findTask((req.body || {}).task);
    if (!t) return fail(res, '未知任务', String((req.body || {}).task ?? ''));
    if (t.output === 'external') return fail(res, 'A1 在 /draft 页完成', '任务 A1 已上线：请打开 /draft（AI 文案闸门）');
    const inputs = (req.body || {}).inputs || {};

    // A2 批量：{dir?, files:[文件名...]} → 服务端读 VAULT 拼素材
    if (t.output === 'batch') {
      if (!VAULT_TOPICS) return fail(res, '素材库未配置', '请配 FENG_VAULT_TOPICS 环境变量（VAULT 素材根目录）');
      const files = Array.isArray(inputs.files) ? inputs.files : [];
      const names = files.filter((f: unknown): f is string => typeof f === 'string' && f.length > 0);
      if (!names.length) return fail(res, '未选择素材文件', '请在素材库文件列表里勾选要批处理的 .md 文件');
      for (const n of names) {
        // 白名单：禁路径分隔符、禁 ..、禁隐藏文件
        if (/[\\/]/.test(n) || n.includes('..') || n.startsWith('.')) {
          return fail(res, '文件名非法', n);
        }
      }
      const parts: string[] = [];
      const missing: string[] = [];
      for (const n of names) {
        const full = path.join(VAULT_TOPICS, n);
        const c = readIfExists(full);
        if (c === null) { missing.push(n); continue; }
        parts.push(`【${n}】\n${c.trim()}`);
      }
      if (missing.length) return fail(res, '素材文件读取失败', `VAULT 里找不到：${missing.join('、')}`);
      const tpl = readTpl(projectDir, t.slug);
      if (!tpl) return fail(res, '模板缺失', t.slug, 500);
      const prompt = tpl.replace(/\{\{TOPIC\}\}/g, parts.join('\n\n')) + A2_ADDENDUM(parts.length);
      return res.json({ prompt });
    }

    // 常规任务：必填校验 → 全量替换 {{KEY}}
    const missing = t.inputs
      .filter(i => i.required && !String(inputs[i.key] ?? '').trim())
      .map(i => `${i.label}（{{${i.key}}}）`);
    if (missing.length) return fail(res, `必填素材缺失：${missing.join('、')}`, `缺 ${t.inputs.filter(i => i.required && !String(inputs[i.key] ?? '').trim()).map(i => i.key).join('、')}`);
    const tpl = readTpl(projectDir, t.slug);
    if (!tpl) return fail(res, '模板缺失', t.slug, 500);
    const prompt = tpl.replace(/\{\{([A-Z][A-Z0-9_]*)\}\}/g, (_all, key: string) =>
      typeof inputs[key] === 'string' ? (inputs[key] as string) : '');
    res.json({ prompt });
  });

  // ----- 贴回校验（只校验不落盘）-----
  router.post('/prompt/check', (req: Request, res: Response) => {
    const t = findTask((req.body || {}).task);
    if (!t) return fail(res, '未知任务', String((req.body || {}).task ?? ''));
    const text = typeof (req.body || {}).text === 'string' ? (req.body as { text: string }).text : '';
    const inputs = ((req.body || {}).inputs || {}) as Record<string, string>;
    if (!text.trim()) return fail(res, '贴回内容为空', '请先粘贴 AI 产出的结果');
    if (t.output === 'batch') {
      const b = validateBatch(text);
      const r: TaskCheck & { pieces?: BatchPiece[] } = { ok: b.ok, reason: b.reason };
      if (b.pieces.some(p => !p.ok)) r.issues = b.pieces.filter(p => !p.ok).map(p => `第${p.index}篇《${p.title}》：${p.reason}`);
      r.pieces = b.pieces;
      return res.json(r);
    }
    res.json(validateTask(t.id, text, inputs));
  });

  // ----- 落盘（真门不过即 400；过门先留痕再按 output mode 写入）-----
  router.post('/prompt/save', (req: Request, res: Response) => {
    const body = req.body || {};
    const t = findTask(body.task);
    if (!t) return fail(res, '未知任务', String(body.task ?? ''));
    if (t.output === 'external') return fail(res, 'A1 在 /draft 页完成', '任务 A1 已上线：请打开 /draft（AI 文案闸门）');
    const text = typeof body.text === 'string' ? body.text : '';
    const inputs = (body.inputs || {}) as Record<string, string>;
    const project = typeof body.project === 'string' ? body.project.trim() : '';
    if (!text.trim()) return fail(res, '贴回内容为空', '请先粘贴 AI 产出的结果');

    // A2 批量立项：逐篇校验，全过才动手
    if (t.output === 'batch') {
      const b = validateBatch(text);
      if (!b.ok) {
        return fail(res, `真门校验不过：${b.reason}`, b.pieces.filter(p => !p.ok).map(p => `第${p.index}篇《${p.title}》：${p.reason}`).join('；'));
      }
      const results: { ok: boolean; title: string; project: string; reason: string }[] = [];
      const pieces = splitBatch(text);
      try {
        for (let idx = 0; idx < b.pieces.length; idx++) {
          const piece = b.pieces[idx];
          const pieceText = pieces[idx] || '';
          const title = piece.title;
          let name = `${new Date().toISOString().slice(0, 10).replace(/-/g, '')}_${title.replace(/[\\/:*?"<>|\s]/g, '')}`.slice(0, 60);
          if (!/^[\w\u4e00-\u9fff-]+$/.test(name)) name = (name.replace(/[^\w\u4e00-\u9fff-]/g, '') || '未命名项目').slice(0, 60);
          let final = name;
          let i = 2;
          while (fs.existsSync(path.join(projectsRoot, final))) { final = `${name}-${i}`; i++; if (i > 99) { final = `${name}-${Date.now()}`; break; } }
          const p = path.join(projectsRoot, final);
          for (const d of ['', 'ppt/assets', 'audio', 'bgm', 'qa']) {
            fs.mkdirSync(path.join(p, d), { recursive: true });
          }
          fs.writeFileSync(path.join(p, '文案.md'), pieceText, 'utf-8');
          results.push({ ok: true, title, project: final, reason: piece.reason });
        }
      } catch (e) {
        return fail(res, '批量立项失败', String((e as Error).message || e), 500);
      }
      let history = '';
      try {
        const fileList = Array.isArray(inputs.files) ? (inputs.files as unknown[]).map(String).join('、') : String(inputs.files ?? '');
        history = writeHistory(promptsRoot, t, text, { files: fileList }, project);
      } catch { /* 留痕失败不阻断 */ }
      res.status(201).json({ ok: true, results, history });
      return;
    }

    // 常规任务：真门
    const v = validateTask(t.id, text, inputs);
    if (!v.ok) {
      return fail(res, `真门校验不过：${v.reason}`, (v.issues || [v.reason]).join('\n'));
    }

    // F3 留痕（一律写）
    let history = '';
    try { history = writeHistory(promptsRoot, t, text, inputs, project); } catch { /* 留痕失败不阻断 */ }

    // project-file 类任务：带 project 名才写入项目
    if (t.output === 'project') {
      if (!project) {
        return res.json({ ok: true, history, saved: null, note: '仅留痕，未写入项目（未选项目）' });
      }
      const pp = safeProjectPath(project);
      if (!pp) return fail(res, '项目名非法', project);
      if (!fs.existsSync(pp)) return fail(res, '项目不存在', project);
      const target = path.join(pp, t.savePath || 'upload/misc.md');
      if (t.savePath === '文案.md' && fs.existsSync(target)) {
        // 与 project-api.ts PUT 同行为：写前备份到 qa/
        const qa = path.join(pp, 'qa');
        fs.mkdirSync(qa, { recursive: true });
        const bakStamp = new Date().toISOString().replace(/[:.]/g, '-');
        fs.copyFileSync(target, path.join(qa, `文案.backup-${bakStamp}.md`));
      }
      fs.mkdirSync(path.dirname(target), { recursive: true });
      // P1 落盘的是纯 JSON 文件：从贴回文本里抽 ```json 代码块本体
      let out = text;
      if (t.id === 'P1') {
        const m = text.match(/```(?:json)?[ \t]*\n([\s\S]*?)```/);
        if (m) out = m[1].trim();
      }
      fs.writeFileSync(target, out, 'utf-8');
      return res.status(201).json({ ok: true, history, saved: `projects/${project}/${t.savePath}` });
    }

    res.status(201).json({ ok: true, history });
  });

  // ----- 留痕列表（最新 50 条）-----
  router.get('/prompt/history/:slug', (req: Request, res: Response) => {
    const slug = req.params.slug;
    if (!/^[a-z0-9_]+$/.test(slug)) return fail(res, 'slug 非法', slug);
    const dir = path.join(promptsRoot, slug);
    let files: string[] = [];
    try { files = fs.readdirSync(dir).filter(f => f.endsWith('.md')); } catch { /* 无留痕 */ }
    const items = files
      .map(f => {
        const st = fs.statSync(path.join(dir, f));
        return { file: f, time: st.mtime.toISOString(), size: st.size };
      })
      .sort((a, b) => (a.time < b.time ? 1 : -1))
      .slice(0, 50);
    res.json({ slug, items });
  });

  // ----- 留痕内容 -----
  router.get('/prompt/history/:slug/:file', (req: Request, res: Response) => {
    const slug = req.params.slug;
    const file = req.params.file;
    if (!/^[a-z0-9_]+$/.test(slug)) return fail(res, 'slug 非法', slug);
    if (!/^[A-Za-z0-9_\-\u4e00-\u9fff.]+$/.test(file) || file.includes('..')) {
      return fail(res, '文件名非法', file);
    }
    const full = path.join(promptsRoot, slug, file);
    if (!fs.existsSync(full) || !fs.statSync(full).isFile()) return fail(res, '留痕不存在', file, 404);
    res.type('text/plain; charset=utf-8').send(readIfExists(full) || '');
  });

  return router;
}

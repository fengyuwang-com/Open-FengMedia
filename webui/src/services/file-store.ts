import * as fs from 'fs';
import * as path from 'path';
import { execFileSync } from 'child_process';

// ===== Types =====

export interface Topic {
  id: string;
  title: string;
  dir: string;        // 财经吐槽 / 程序员金融 / 戳破大V / 生活花絮
  done: boolean;
  postedAt: string | null;
}

export interface CheckinRecord {
  date: string;
  posted: boolean;
  note: string;
}

export interface VideoItem {
  id: string;
  title: string;
  duration: string;
  size: string;
  style: string;
  images: number;
  stage: string;         // 英文原值保留（发布语义判断只认它）
  stageName: string;     // 中文阶段名（展示用）
  bvid: string;          // B站 BV 号，无则 ''
  hasCover: boolean;
  publishedAt: string;   // 真实日期，无则 '—'
  generatedAt: string;   // 生成日期，无则 '—'
}

// ===== File Store =====

export class FileStore {
  private baseDir: string;       // FengMedia 项目根
  private contentDir: string;    // content/

  constructor(baseDir: string) {
    this.baseDir = baseDir;
    this.contentDir = path.join(baseDir, 'content');
  }

  // --- 架构图 mermaid 块（单一真理源：docs/06-编程/00-系统架构图.md）---

  getArchitectureMermaid(): string {
    const mmdPath = path.join(this.baseDir, 'docs', '06-编程', '00-系统架构图.md');
    if (!fs.existsSync(mmdPath)) return '';
    const text = fs.readFileSync(mmdPath, 'utf-8');
    const m = text.match(/```mermaid\s*\n([\s\S]*?)\n```/);
    return m ? m[1].trim() : '';
  }

  // --- 工具 / 部署状态（解析 docs/05-工具链/01-工具清单.md 的状态列）---

  getToolStatuses(): { name: string; status: string }[] {
    const file = path.join(this.baseDir, 'docs', '05-工具链', '01-工具清单.md');
    if (!fs.existsSync(file)) return [];
    const text = fs.readFileSync(file, 'utf-8');
    const out: { name: string; status: string }[] = [];
    for (const line of text.split('\n')) {
      if (!line.startsWith('|') || line.startsWith('|------') || /^\|\s*工具\s*\|/.test(line)) continue;
      const cells = line.split('|').map(c => c.trim());
      // 结构: ["", "**name**", "类型", "用途", "地位", ""]
      if (cells.length < 6) continue;
      const name = cells[1].replace(/\*\*/g, '');
      const status = cells[5] || cells[4];
      if (name) out.push({ name, status });
    }
    return out;
  }

  // --- 今日待办（解析 todo.md 队列中未勾选条目）---

  getTodoSummary(): string[] {
    const file = path.join(this.baseDir, 'todo.md');
    if (!fs.existsSync(file)) return [];
    const lines = fs.readFileSync(file, 'utf-8').split('\n');
    const out: string[] = [];
    let inQueue = false;
    for (const line of lines) {
      if (line.startsWith('## 待办')) inQueue = true;
      else if (line.startsWith('## ')) inQueue = false;
      if (!inQueue) continue;
      const m = line.match(/^- \[ \] (.+)$/);
      if (m) out.push(m[1].trim());
    }
    return out;
  }

  // --- 选题库（content/topics.json）---

  private topicsFile(): string {
    return path.join(this.contentDir, 'topics.json');
  }

  getTopics(): Topic[] {
    const f = this.topicsFile();
    if (!fs.existsSync(f)) return [];
    try {
      const data = JSON.parse(fs.readFileSync(f, 'utf-8'));
      return data.topics || [];
    } catch {
      return [];
    }
  }

  saveTopics(topics: Topic[]): void {
    if (!fs.existsSync(this.contentDir)) fs.mkdirSync(this.contentDir, { recursive: true });
    fs.writeFileSync(this.topicsFile(), JSON.stringify({ topics }, null, 2), 'utf-8');
  }

  // --- 打卡（content/checkin.json）---

  private checkinFile(): string {
    return path.join(this.contentDir, 'checkin.json');
  }

  getCheckin(): { records: CheckinRecord[] } {
    const f = this.checkinFile();
    if (!fs.existsSync(f)) return { records: [] };
    try {
      return JSON.parse(fs.readFileSync(f, 'utf-8'));
    } catch {
      return { records: [] };
    }
  }

  appendCheckin(record: CheckinRecord): void {
    if (!fs.existsSync(this.contentDir)) fs.mkdirSync(this.contentDir, { recursive: true });
    const data = this.getCheckin();
    // 同日覆盖
    data.records = data.records.filter(r => r.date !== record.date);
    data.records.push(record);
    fs.writeFileSync(this.checkinFile(), JSON.stringify(data, null, 2), 'utf-8');
  }

  // 连续打卡天数（从今天往前数，遇未打卡或空则停）
  getStreak(records: CheckinRecord[]): number {
    if (records.length === 0) return 0;
    const set = new Set(records.filter(r => r.posted).map(r => r.date));
    let streak = 0;
    const d = new Date();
    // 若今天还没发，从昨天起算（不破功）
    if (!set.has(this._dateStr(d))) d.setDate(d.getDate() - 1);
    while (set.has(this._dateStr(d))) {
      streak++;
      d.setDate(d.getDate() - 1);
    }
    return streak;
  }

  private _dateStr(d: Date): string {
    return d.toISOString().slice(0, 10);
  }

  // --- 流水线状态（A线 + B线）---

  getPipelineStatus(): { line: string; stages: { name: string; script: string; status: string; note: string }[] }[] {
    const pipelineDir = path.join(this.baseDir, 'pipeline');
    const outputDir = path.join(pipelineDir, 'output');

    // 检查各脚本是否存在
    const check = (script: string): { exists: boolean; size: number } => {
      const p = path.join(pipelineDir, script);
      try { const s = fs.statSync(p); return { exists: true, size: s.size }; } catch { return { exists: false, size: 0 }; }
    };

    // 统计产出
    let videoCount = 0;
    let totalSize = 0;
    try {
      for (const d of fs.readdirSync(outputDir)) {
        const mp4 = path.join(outputDir, d, 'final.mp4');
        if (fs.existsSync(mp4)) { videoCount++; totalSize += fs.statSync(mp4).size; }
      }
    } catch {}

    // 检查依赖
    const depCheck = (pkg: string): string => {
      try { require.resolve(pkg); return '✅'; } catch { return '❌'; }
    };

    const aLine = {
      line: 'A线 · AI自动出片',
      stages: [
        { name: '选题爬取', script: 'step0_crawl.py', status: check('step0_crawl.py').exists ? '✅' : '❌', note: 'MediaCrawler → topics.json' },
        { name: '脚本生成', script: 'step1_script.py', status: check('step1_script.py').exists ? '✅' : '❌', note: 'LLM 生成 800-1500 字口播稿' },
        { name: '配图生成', script: 'step1b_images.py', status: check('step1b_images.py').exists ? '✅' : '❌', note: 'Pillow 6 种信息卡' },
        { name: '语音合成', script: 'step2_tts.py', status: check('step2_tts.py').exists ? '✅' : '❌', note: 'Edge-TTS 晓晓语音' },
        { name: '成片渲染', script: 'step3_render.py', status: check('step3_render.py').exists ? '✅' : '❌', note: 'ffmpeg 图片+标题+字幕' },
        { name: '发布登记', script: 'step4_queue.py', status: check('step4_queue.py').exists ? '✅' : '❌', note: '封面+upload_data' },
      ],
    };

    const bLine = {
      line: 'B线 · 人主AI辅',
      stages: [
        { name: '语音转文字', script: 'stepB1_transcribe.py', status: check('stepB1_transcribe.py').exists ? '✅' : '❌', note: 'faster-whisper large-v3' },
        { name: '高光剪辑', script: 'stepB2_clip.py', status: check('stepB2_clip.py').exists ? '✅' : '❌', note: '关键词打分+滑窗+字幕' },
        { name: '虚拟形象', script: 'step2c_avatar.py', status: check('step2c_avatar.py').exists ? '⏳' : '❌', note: 'three-vrm 口型驱动（待VRoid）' },
      ],
    };

    return [aLine, bLine];
  }

  // --- 视频产出（三源统一：projects/<id>/final.mp4 为唯一真源；
  // pipeline/output 旧轨只读回落（新轨缺失时补位）；
  // videos/*.mp4 与 published/*.txt 为派生镜像/回执，不当独立源头）---

  // id 规则：projects 目录名原样为 id（2026-09-06_价值转换 保持全名，便于定位文件夹）；
  // 去重键另算归一键：projects/t003_xxx 与 pipeline/output/t003 视为同一去重键，
  // 老轨只在新轨缺失时回落补位。
  private _canonId(raw: string): string {
    return (raw || '').trim().replace(/_final$/i, '');
  }

  private _dedupeKey(id: string): string {
    const m = id.match(/^(\d{4}-\d{2}-\d{2})_(.+)$/);
    const rest = m ? m[2] : id;
    const t = rest.match(/^(t\d+)[_：:\s-]/) || id.match(/^(t\d+)$/);
    if (t) return t[1];
    return id;
  }

  private _fmtDur(sec: number): string {
    if (!sec || sec <= 0) return '—';
    return `${Math.floor(sec / 60)}:${String(Math.round(sec % 60)).padStart(2, '0')}`;
  }

  private _fmtDate(v: any): string {
    if (!v) return '—';
    const s = String(v);
    const m = s.match(/^(\d{4}-\d{2}-\d{2})/);
    return m ? m[1] : s;
  }

  private _readTxtReceipt(file: string): Record<string, string> {
    const out: Record<string, string> = {};
    try {
      for (const line of fs.readFileSync(file, 'utf-8').split('\n')) {
        const i = line.indexOf(':');
        if (i < 0) continue;
        out[line.slice(0, i).trim()] = line.slice(i + 1).trim();
      }
    } catch {}
    return out;
  }

  // 全局 upload_data.json（tools/social-auto-upload）：按文件名/标题匹配条目
  private _globalUploadEntries(): any[] {
    const f = path.join(this.baseDir, 'tools', 'social-auto-upload', 'upload_data.json');
    const j = this._readJson<any>(f);
    if (!j) return [];
    if (Array.isArray(j)) return j;
    if (Array.isArray((j as any).videos)) return (j as any).videos;
    return [];
  }

  private _matchGlobalUpload(entries: any[], tid: string, titleHint: string): any | null {
    const norm = (s: string) => (s || '').replace(/\s+/g, '');
    for (const e of entries) {
      const file = String(e.file || '');
      const title = String(e.title || '');
      if (file.includes(`/${tid}/`) || file.includes(`/${tid}_`) || norm(title).includes(norm(tid))) return e;
      if (titleHint && (norm(title).includes(norm(titleHint.slice(0, 8))) || norm(titleHint).includes(norm(title.slice(0, 8))))) return e;
    }
    return null;
  }

  // 已发布只认硬证据：upload_data 对应条 published===true，
  // 或 publish_state.json / published 回执 bvid 非空且 published_at 非空。
  // 否则 stage 只能是 rendered/ready_for_click/queued/scripted，绝不标 published。
  // 中文阶段名只管展示，语义判断一律认英文 stage。
  private _stageName(stage: string): string {
    const m: Record<string, string> = {
      published: '已发布',
      ready_for_click: '待点发',
      queued: '排队中',
      rendered: '已成片',
      scripted: '有文案',
      scheduled: '已排期',
    };
    return m[stage] || stage;
  }

  private _publishedBvid(opts: { uploadEntry: any; publishState: any; receipt: Record<string, string> }): string {
    if (opts.uploadEntry && typeof opts.uploadEntry.bvid === 'string' && opts.uploadEntry.bvid.trim()) {
      return opts.uploadEntry.bvid.trim();
    }
    const ps = opts.publishState || {};
    if (typeof ps.bvid === 'string' && ps.bvid.trim()) return ps.bvid.trim();
    if (opts.receipt.bvid && opts.receipt.bvid.trim()) return opts.receipt.bvid.trim();
    return '';
  }
  private _isPublishedEvidence(opts: { uploadEntry: any; publishState: any; receipt: Record<string, string> }): { yes: boolean; publishedAt: string } {
    if (opts.uploadEntry && opts.uploadEntry.published === true) {
      const at = opts.uploadEntry.published_at || opts.uploadEntry.published_note || '';
      return { yes: true, publishedAt: this._fmtDate(at) !== '—' ? this._fmtDate(at) : '—' };
    }
    const ps = opts.publishState || {};
    if (ps.bvid && ps.published_at) return { yes: true, publishedAt: this._fmtDate(ps.published_at) };
    if (opts.receipt.bvid && opts.receipt.published_at) return { yes: true, publishedAt: this._fmtDate(opts.receipt.published_at) };
    return { yes: false, publishedAt: '—' };
  }

  private _stageRank(stage: string): number {
    if (stage === 'published') return 2;
    if (stage === 'queued') return 1;
    return 0; // rendered / ready_for_click / 其他未发状态最优先
  }

  getVideos(): VideoItem[] {
    const projectsDir = path.join(this.baseDir, 'projects');
    const outputDir = path.join(this.baseDir, 'pipeline', 'output');
    const publishedDir = path.join(this.baseDir, 'published');
    const globalEntries = this._globalUploadEntries();
    const byId = new Map<string, VideoItem & { sortKey: string; srcRank: number }>();

    const put = (canon: string, v: VideoItem, sortKey: string, rank: number) => {
      const key = this._dedupeKey(canon);
      const cur = byId.get(key);
      if (!cur || rank < cur.srcRank) byId.set(key, { ...v, id: canon, sortKey, srcRank: rank });
    };

    // ① 真源：projects/*/final.mp4（rank 0）
    try {
      for (const d of fs.readdirSync(projectsDir)) {
        if (d.startsWith('_') || d === 'FENGMEM.md') continue;
        const dir = path.join(projectsDir, d);
        try { if (!fs.statSync(dir).isDirectory()) continue; } catch { continue; }
        const mp4 = path.join(dir, 'final.mp4');
        if (!fs.existsSync(mp4)) continue;
        const canon = this._canonId(d);

        // 解析优先级：projects 内 meta.json/publish_state.json/upload_data.json/文案.md
        //              > pipeline/output/<tid>/meta.json > upload_data.json 全局 > published/*.txt 回执
        const projMeta = this._readJson<any>(path.join(dir, 'meta.json')) || {};
        const publishState = this._readJson<any>(path.join(dir, 'publish_state.json'));
        const projUpload = this._readJson<any>(path.join(dir, 'upload_data.json'))
          || this._readJson<any>(path.join(dir, 'upload', 'upload_data.json'));
        let wenTitle = '';
        try {
          const wt = fs.readFileSync(path.join(dir, '文案.md'), 'utf-8');
          const mh = wt.match(/^#\s+(.+)$/m);
          if (mh) wenTitle = mh[1].trim();
        } catch {}
        const pipeTid = this._dedupeKey(canon);
        const pipeMeta = this._readJson<any>(path.join(outputDir, pipeTid, 'meta.json')) || {};
        const gEntry = this._matchGlobalUpload(globalEntries, canon, wenTitle || projMeta.title || pipeMeta.title || '');
        let receipt: Record<string, string> = {};
        try {
          for (const f of fs.readdirSync(publishedDir)) {
            if (!f.endsWith('.txt')) continue;
            const r = this._readTxtReceipt(path.join(publishedDir, f));
            if (r.project === d || this._canonId(r.project || '') === canon || this._canonId(f.replace(/\.txt$/, '')) === canon) { receipt = r; break; }
          }
        } catch {}
        const ev = this._isPublishedEvidence({ uploadEntry: projUpload || gEntry, publishState, receipt });

        const durSec = projMeta.duration_s || pipeMeta.duration_s || 0;
        const size = fs.statSync(mp4).size;
        const hasCover = fs.existsSync(path.join(dir, 'cards', 'cover.jpg'))
          || fs.existsSync(path.join(dir, 'cover.jpg'));
        let images = 0;
        try {
          images = fs.readdirSync(path.join(dir, 'images')).filter(x => /\.jpg$/i.test(x)).length;
          if (images === 0) images = fs.readdirSync(path.join(dir, 'cards')).filter(x => /\.jpg$/i.test(x)).length;
        } catch {}
        const rawStage = String(projMeta.stage || pipeMeta.stage || (ev.yes ? 'published' : 'rendered'));
        const stage = ev.yes ? 'published' : (rawStage === 'published' ? 'rendered' : rawStage);
        put(canon, {
          id: canon,
          title: wenTitle || projMeta.title || pipeMeta.title || (receipt.title || d),
          duration: this._fmtDur(durSec),
          size: `${(size / 1024 / 1024).toFixed(1)} MB`,
          style: projMeta.style || pipeMeta.style || '?',
          images: projMeta.images_count || pipeMeta.images_count || images,
          stage,
          stageName: this._stageName(stage),
          bvid: this._publishedBvid({ uploadEntry: projUpload || gEntry, publishState, receipt }),
          hasCover,
          publishedAt: ev.yes ? ev.publishedAt : '—',
          generatedAt: this._fmtDate(projMeta.generated_at || pipeMeta.generated_at),
        }, d, 0);
      }
    } catch {}

    // ② 旧轨回落：pipeline/output/<tid>/meta.json+final.mp4（rank 1，仅新轨缺失时补位）
    try {
      for (const d of fs.readdirSync(outputDir)) {
        const dir = path.join(outputDir, d);
        try { if (!fs.statSync(dir).isDirectory()) continue; } catch { continue; }
        const canon = this._canonId(d);
        if (byId.has(this._dedupeKey(canon))) continue;
        const metaF = path.join(dir, 'meta.json');
        if (!fs.existsSync(metaF)) continue;
        try {
          const meta = JSON.parse(fs.readFileSync(metaF, 'utf-8'));
          if (!meta.video) continue;
          const mp4 = path.join(dir, 'final.mp4');
          if (!fs.existsSync(mp4)) continue;
          const size = fs.statSync(mp4).size;
          const hasCover = fs.existsSync(path.join(dir, 'cover.jpg'));
          const ev = this._isPublishedEvidence({ uploadEntry: this._matchGlobalUpload(globalEntries, canon, meta.title || ''), publishState: null, receipt: {} });
          const rawStage = String(meta.stage || (ev.yes ? 'published' : 'rendered'));
          put(canon, {
            id: canon,
            title: meta.title || d,
            duration: this._fmtDur(meta.duration_s),
            size: `${(size / 1024 / 1024).toFixed(1)} MB`,
            style: meta.style || '?',
            images: meta.images_count || 0,
            stage: ev.yes ? 'published' : (rawStage === 'published' ? 'rendered' : rawStage),
            stageName: this._stageName(ev.yes ? 'published' : (rawStage === 'published' ? 'rendered' : rawStage)),
            bvid: this._publishedBvid({ uploadEntry: this._matchGlobalUpload(globalEntries, canon, meta.title || ''), publishState: null, receipt: {} }),
            hasCover,
            publishedAt: ev.yes ? ev.publishedAt : '—',
            generatedAt: this._fmtDate(meta.generated_at),
          }, d, 1);
        } catch {}
      }
    } catch {}

    // 注：videos/*.mp4 与 published/*.txt 视为派生镜像/回执，不再当独立源头。
    // getSillyFolders()/videos 页可继续读 videos/ 镜像，但日历/统计不以它为源。

    return [...byId.values()]
      .sort((a, b) => (a.sortKey < b.sortKey ? 1 : -1))
      .map(({ sortKey: _s, srcRank: _r, ...v }) => ({ ...v, title: v.title.replace(/[\\"'`]+/g, '').trim() || v.id }))
      // 待点发优先：rendered/ready 在前，queued 次之，published 殿后
      .sort((a, b) => this._stageRank(a.stage) - this._stageRank(b.stage));
  }

  // --- 内容日历（合并所有 video 信息 + 时间线）---

  getCalendar(): { items: any[]; stats: { published: number; queued: number; pending: number; rendered: number; total: number; daysSpan: number } } {
    const videos = this.getVideos();
    const published = videos.filter(v => v.stage === 'published');
    // 待发布=所有未发合计（之前只数 stage==queued 会漏掉 rendered/ready_for_click，在库未发全被漏掉）
    const pending = videos.filter(v => v.stage !== 'published');
    const rendered = videos.filter(v => v.stage === 'rendered');
    // daysSpan 简单 fallback：已发数量（真实日期跨度待回执补 bvid/published_at 后再算）
    const daysSpan = published.length;
    return {
      items: videos.map(v => ({
        id: v.id,
        title: v.title,
        stage: v.stage,
        stageName: v.stageName,
        bvid: v.bvid,
        duration: v.duration,
        images: v.images,
        generatedAt: v.generatedAt,
        publishedAt: v.publishedAt,
      })),
      stats: {
        published: published.length,
        queued: pending.length,
        pending: pending.length,
        rendered: rendered.length,
        total: videos.length,
        daysSpan,
      },
    };
  }

  // 发布回执补录：写 projects/<id>/publish_state.json（bvid+published_at 硬证据）。
  // 校验：项目目录存在；bvid 形如 BV…（B站 BV 号）；published_at 形如 YYYY-MM-DD。
  // 已发布判断（_isPublishedEvidence）不动：补录后 publish_state 即生效。
  savePublishReceipt(id: string, bvid: string, publishedAt: string): { ok: boolean; error?: string } {
    const canon = this._canonId(id);
    if (!canon) return { ok: false, error: '项目 id 为空' };
    if (!/^BV[0-9A-Za-z]{8,}$/.test(bvid)) return { ok: false, error: 'bvid 非法（应形如 BV1xx…）' };
    if (!/^\d{4}-\d{2}-\d{2}$/.test(publishedAt)) return { ok: false, error: 'published_at 非法（应形如 YYYY-MM-DD）' };
    const projectsDir = path.join(this.baseDir, 'projects');
    let dir = '';
    try {
      for (const d of fs.readdirSync(projectsDir)) {
        try { if (!fs.statSync(path.join(projectsDir, d)).isDirectory()) continue; } catch { continue; }
        if (this._canonId(d) === canon || this._dedupeKey(this._canonId(d)) === this._dedupeKey(canon)) {
          dir = path.join(projectsDir, d);
          break;
        }
      }
    } catch {}
    if (!dir) return { ok: false, error: '项目不存在' };
    try {
      const f = path.join(dir, 'publish_state.json');
      const prev = this._readJson<any>(f) || {};
      fs.writeFileSync(f, JSON.stringify({ ...prev, bvid, published_at: publishedAt }, null, 2), 'utf-8');
      return { ok: true };
    } catch {
      return { ok: false, error: '写入 publish_state.json 失败' };
    }
  }

  // --- 傻瓜文件夹（根目录 videos/images/scripts/audio/published，只读镜像）---

  getSillyFolders(): { tid: string; title: string; video: string; hasScript: boolean; hasAudio: boolean; images: number; published: boolean }[] {
    const out: ReturnType<FileStore['getSillyFolders']> = [];
    const videosDir = path.join(this.baseDir, 'videos');
    try {
      const files = fs.readdirSync(videosDir).filter(f => f.endsWith('.mp4')).sort().reverse();
      for (const f of files) {
        const m = f.match(/^(t[^_]+)_(.+)_final\.mp4$/);
        const tid = m ? m[1] : f.replace(/\.mp4$/, '');
        const title = m ? m[2] : tid;
        const has = (dir: string, pred: (x: string) => boolean): boolean => {
          try { return fs.readdirSync(path.join(this.baseDir, dir)).some(pred); } catch { return false; }
        };
        let images = 0;
        try {
          images = fs.readdirSync(path.join(this.baseDir, 'images'))
            .filter(x => x.startsWith(`${tid}_`) && x.endsWith('.jpg')).length;
        } catch {}
        out.push({
          tid, title, video: f,
          hasScript: has('scripts', x => x.startsWith(`${tid}_`) && x.endsWith('.md')),
          hasAudio: has('audio', x => x.startsWith(`${tid}_`) && x.endsWith('.mp3')),
          images,
          published: has('published', x => x.startsWith(`${tid}_`) && x.endsWith('.txt')),
        });
      }
    } catch {}
    return out;
  }

  // --- 私有读取工具 ---

  private _readJson<T>(filePath: string): T | null {
    try {
      if (!fs.existsSync(filePath)) return null;
      return JSON.parse(fs.readFileSync(filePath, 'utf-8')) as T;
    } catch {
      return null;
    }
  }
}

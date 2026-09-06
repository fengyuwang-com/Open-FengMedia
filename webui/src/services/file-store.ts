import * as fs from 'fs';
import * as path from 'path';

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

  // --- 视频产出（扫描 pipeline/output/*/final.mp4）---

  getVideos(): { id: string; title: string; duration: string; size: string; style: string; images: number; stage: string; hasCover: boolean }[] {
    const outputDir = path.join(this.baseDir, 'pipeline', 'output');
    const videos: ReturnType<FileStore['getVideos']> = [];
    try {
      for (const d of fs.readdirSync(outputDir).sort().reverse()) {
        const dir = path.join(outputDir, d);
        if (!fs.statSync(dir).isDirectory()) continue;
        const metaF = path.join(dir, 'meta.json');
        if (!fs.existsSync(metaF)) continue;
        try {
          const meta = JSON.parse(fs.readFileSync(metaF, 'utf-8'));
          if (!meta.video) continue;
          const mp4 = path.join(dir, 'final.mp4');
          if (!fs.existsSync(mp4)) continue;
          const size = fs.statSync(mp4).size;
          const hasCover = fs.existsSync(path.join(dir, 'cover.jpg'));
          videos.push({
            id: meta.id || d,
            title: meta.title || d,
            duration: meta.duration_s ? `${Math.floor(meta.duration_s / 60)}:${String(Math.round(meta.duration_s % 60)).padStart(2, '0')}` : '?',
            size: `${(size / 1024 / 1024).toFixed(1)} MB`,
            style: meta.style || '?',
            images: meta.images_count || 0,
            stage: meta.stage || '?',
            hasCover,
          });
        } catch {}
      }
    } catch {}
    return videos;
  }

  // --- 内容日历（合并所有 video 信息 + 时间线）---

  getCalendar(): { items: any[]; stats: { published: number; queued: number; rendered: number; total: number; daysSpan: number } } {
    const videos = this.getVideos();
    const published = videos.filter(v => v.stage === 'published');
    const queued = videos.filter(v => v.stage === 'queued');
    const rendered = videos.filter(v => v.stage === 'rendered');
    let daysSpan = 0;
    if (published.length >= 2) {
      const dates = published.map(v => v.id.replace(/^t/, '')).sort();
      // 简化：用 id 后缀估算
      daysSpan = published.length; // fallback
    }
    return {
      items: videos.map(v => ({
        id: v.id,
        title: v.title,
        stage: v.stage,
        duration: v.duration,
        images: v.images,
        generatedAt: v.id.startsWith('t') ? '—' : '—',
        publishedAt: v.stage === 'published' ? '✅' : '—',
      })),
      stats: {
        published: published.length,
        queued: queued.length,
        rendered: rendered.length,
        total: videos.length,
        daysSpan,
      },
    };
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

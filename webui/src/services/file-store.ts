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

import { spawn } from 'child_process';
import fs from 'fs';
import path from 'path';

// JobQueue — v9 策划④-1：长任务 202 {job_id} + 轮询，抄 fengweb job-queue 机制
// job 状态内存 + 落盘 webui/data/jobs.json（重启不丢历史）

export type StepStatus = 'pending' | 'running' | 'done' | 'failed';

export interface JobStep {
  name: string;
  status: StepStatus;
  exit: number | null;
  log: string;   // stdout/stderr 尾部 500 字
}

export interface Job {
  id: string;
  type: string;          // 如 'project_pipeline'
  target: string;        // 如项目名
  steps: JobStep[];
  status: 'running' | 'done' | 'failed';
  started_at: string;
  finished_at: string | null;
  error: string | null;
}

const TAIL = 500;

function tail(s: string): string {
  const t = s.trim();
  return t.length > TAIL ? t.slice(-TAIL) : t;
}

export class JobQueue {
  private jobs: Job[] = [];
  private dataFile: string;
  private projectDir: string;

  constructor(projectDir: string) {
    this.projectDir = projectDir;
    this.dataFile = path.join(projectDir, 'webui', 'data', 'jobs.json');
    this.load();
  }

  private load(): void {
    try {
      const raw = fs.readFileSync(this.dataFile, 'utf-8');
      this.jobs = JSON.parse(raw);
    } catch {
      this.jobs = [];
    }
  }

  private save(): void {
    try {
      fs.mkdirSync(path.dirname(this.dataFile), { recursive: true });
      fs.writeFileSync(this.dataFile, JSON.stringify(this.jobs, null, 1), 'utf-8');
    } catch { /* 落盘失败不阻断执行 */ }
  }

  list(limit = 50): Job[] {
    return this.jobs.slice(-limit).reverse();
  }

  get(id: string): Job | null {
    return this.jobs.find(j => j.id === id) || null;
  }

  /**
   * 顺序执行多个阶段，每步 = python pipeline/make_project.py <target> <stage>
   * steps: [{name:'tts'},...]；立即返回 job_id，进度轮询 GET /api/jobs/:id
   */
  runPipeline(target: string, stageNames: string[], type = 'project_pipeline'): string {
    const id = `job_${Date.now()}_${Math.random().toString(36).slice(2, 6)}`;
    const job: Job = {
      id, type, target,
      steps: stageNames.map(n => ({ name: n, status: 'pending', exit: null, log: '' })),
      status: 'running',
      started_at: new Date().toISOString(),
      finished_at: null,
      error: null,
    };
    this.jobs.push(job);
    this.save();
    this.execSequential(job);
    return id;
  }

  private execSequential(job: Job): void {
    const next = job.steps.find(s => s.status === 'pending');
    if (!next) {
      job.status = 'done';
      job.finished_at = new Date().toISOString();
      this.save();
      return;
    }
    next.status = 'running';
    this.save();
    const python = process.platform === 'win32' ? 'python' : 'python3';
    const child = spawn(python,
      [path.join(this.projectDir, 'pipeline', 'make_project.py'), job.target, next.name],
      { cwd: this.projectDir, windowsHide: true });
    let out = '';
    child.stdout.on('data', (c: Buffer) => { out += c.toString(); });
    child.stderr.on('data', (c: Buffer) => { out += c.toString(); });
    child.on('error', (err) => {
      next.status = 'failed';
      next.exit = -1;
      next.log = tail(String(err));
      job.status = 'failed';
      job.error = `阶段 ${next.name} 启动失败: ${String(err)}`;
      job.finished_at = new Date().toISOString();
      this.save();
    });
    child.on('close', (code) => {
      next.exit = code;
      next.log = tail(out);
      if (code === 0) {
        next.status = 'done';
        this.save();
        this.execSequential(job);
      } else {
        next.status = 'failed';
        job.status = 'failed';
        job.error = `阶段 ${next.name} 失败(exit=${code})，后续中止`;
        job.finished_at = new Date().toISOString();
        this.save();
      }
    });
  }
}

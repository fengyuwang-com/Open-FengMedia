import fs from 'fs';
import path from 'path';

export interface HarnessControl {
  auto_publish: boolean;
  schedule_enabled: boolean;
  timezone: string;
}

export interface HarnessJob {
  id: string;
  line: 'A' | 'B';
  event: string;
  title?: string;
  status: string;
  scheduled_at?: string;
  created_at: string;
  updated_at?: string;
  evidence_count?: number;
  task_dir?: string;
  reason?: string;
  last_error?: string;
  publish_mode?: string;
}

const DEFAULT_CONTROL: HarnessControl = {
  auto_publish: false,
  schedule_enabled: true,
  timezone: 'Asia/Shanghai',
};

export class HarnessStore {
  private readonly harnessDir: string;
  private readonly controlFile: string;
  private readonly jobsFile: string;
  private readonly localConfigFile: string;

  constructor(private readonly baseDir: string) {
    this.harnessDir = path.join(baseDir, 'content', 'harness');
    this.controlFile = path.join(this.harnessDir, 'control.json');
    this.jobsFile = path.join(this.harnessDir, 'jobs.json');
    this.localConfigFile = path.join(baseDir, 'config', 'harness.local.json');
  }

  private readJson<T>(file: string, fallback: T): T {
    try { return JSON.parse(fs.readFileSync(file, 'utf-8')) as T; } catch { return fallback; }
  }

  private writeJson(file: string, value: unknown): void {
    fs.mkdirSync(path.dirname(file), { recursive: true });
    fs.writeFileSync(file, JSON.stringify(value, null, 2), 'utf-8');
  }

  getControl(): HarnessControl {
    return { ...DEFAULT_CONTROL, ...this.readJson<Partial<HarnessControl>>(this.controlFile, {}) };
  }

  updateControl(patch: Partial<HarnessControl>): HarnessControl {
    const current = this.getControl();
    const next: HarnessControl = {
      auto_publish: typeof patch.auto_publish === 'boolean' ? patch.auto_publish : current.auto_publish,
      schedule_enabled: typeof patch.schedule_enabled === 'boolean' ? patch.schedule_enabled : current.schedule_enabled,
      timezone: typeof patch.timezone === 'string' && patch.timezone.trim() ? patch.timezone.trim() : current.timezone,
    };
    this.writeJson(this.controlFile, next);
    return next;
  }

  getJobs(): HarnessJob[] {
    const data = this.readJson<{ jobs?: HarnessJob[] }>(this.jobsFile, {});
    return (data.jobs || []).slice().sort((a, b) => (b.updated_at || b.created_at).localeCompare(a.updated_at || a.created_at));
  }

  getStatus() {
    const control = this.getControl();
    const jobs = this.getJobs();
    const localConfig = this.readJson<{ api_key?: string }>(this.localConfigFile, {});
    // 兼容旧名：本机若仍存着 FENGLIN_LLM_API_KEY 也认，新名优先
    const modelConfigured = Boolean(process.env.FENGYU_LLM_API_KEY || process.env.FENGLIN_LLM_API_KEY || localConfig.api_key);
    return {
      control,
      modelConfigured,
      jobs,
      pendingCount: jobs.filter(job => ['drafted', 'processing', 'ready_for_click', 'scheduled'].includes(job.status)).length,
      needsInputCount: jobs.filter(job => job.status === 'needs_fengyu_input').length,
    };
  }
}

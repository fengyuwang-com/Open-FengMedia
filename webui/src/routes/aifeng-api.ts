import { Router, Request, Response } from 'express';
import { ChildProcess, spawn } from 'child_process';
import fs from 'fs';
import path from 'path';

/**
 * 死神永生 · 访客聊天哑管道（单入口：直调常驻桥）。
 *
 * 只转发，不存任何东西：访客的 API key 存在访客浏览器 localStorage，
 * 每次请求随 body 带来，写进本机管道给常驻 Python 桥（检索→人格 prompt→闸门→上游 API），
 * 只把回答文字返回给访客——出处/检索痕迹一律不外露。
 * 桥进程随 WebUI 启动按需拉起（bge-m3 常驻，首问慢一次属正常）；退出自动重拉。
 */

type Pending = { resolve: (v: any) => void; reject: (e: Error) => void };

class Bridge {
  private proc: ChildProcess | null = null;
  private queue: Pending[] = [];
  private buf = '';

  constructor(private projectDir: string) {}

  private pythonBin(): string {
    // fallback 链：ai-feng/.venv → python3 → python（无 venv 的机器也能起桥）
    const venv = path.join(this.projectDir, 'ai-feng', '.venv');
    const winVenv = path.join(venv, 'Scripts', 'python.exe');
    const nixVenv = path.join(venv, 'bin', 'python');
    for (const p of process.platform === 'win32' ? [winVenv, nixVenv] : [nixVenv, winVenv]) {
      try { if (fs.existsSync(p)) return p; } catch { /* 继续 fallback */ }
    }
    return process.platform === 'win32' ? 'python' : 'python3';
  }

  private script(): string {
    return path.join(this.projectDir, 'ai-feng', 'scripts', 'aifeng_bridge.py');
  }

  private ensure(): ChildProcess {
    if (this.proc && !this.proc.killed && this.proc.exitCode === null) return this.proc;
    const proc = spawn(this.pythonBin(), [this.script()], {
      cwd: path.join(this.projectDir, 'ai-feng'),
      windowsHide: true,
      stdio: ['pipe', 'pipe', 'pipe'],
    });
    this.proc = proc;
    this.buf = '';
    proc.stdout?.on('data', (chunk: Buffer) => this.onData(chunk.toString()));
    proc.stderr?.on('data', (chunk: Buffer) => {
      const s = chunk.toString().trim();
      if (s) console.error(`[aifeng-bridge] ${s.slice(0, 2000)}`);
    });
    proc.on('exit', () => {
      const q = this.queue.splice(0);
      for (const p of q) p.reject(new Error('桥进程已退出，请重试（首问加载模型慢属正常）'));
      if (this.proc === proc) this.proc = null;
    });
    proc.on('error', (e) => {
      const q = this.queue.splice(0);
      for (const p of q) p.reject(e instanceof Error ? e : new Error(String(e)));
      if (this.proc === proc) this.proc = null;
    });
    return proc;
  }

  private onData(s: string) {
    this.buf += s;
    let idx: number;
    while ((idx = this.buf.indexOf('\n')) >= 0) {
      const line = this.buf.slice(0, idx).trim();
      this.buf = this.buf.slice(idx + 1);
      if (!line) continue;
      const p = this.queue.shift();
      if (!p) continue;
      try {
        p.resolve(JSON.parse(line));
      } catch (e) {
        p.reject(e instanceof Error ? e : new Error(String(e)));
      }
    }
  }

  ask(payload: object, timeoutMs = 300000): Promise<any> {
    return new Promise((resolve, reject) => {
      let proc: ChildProcess;
      try {
        proc = this.ensure();
      } catch (e) {
        reject(e instanceof Error ? e : new Error(String(e)));
        return;
      }
      const timer = setTimeout(() => {
        const i = this.queue.indexOf(pending);
        if (i >= 0) this.queue.splice(i, 1);
        reject(new Error('桥响应超时（模型加载中或上游 API 卡住）'));
      }, timeoutMs);
      const pending: Pending = {
        resolve: (v) => { clearTimeout(timer); resolve(v); },
        reject: (e) => { clearTimeout(timer); reject(e); },
      };
      this.queue.push(pending);
      try {
        proc.stdin?.write(JSON.stringify(payload) + '\n');
      } catch (e) {
        clearTimeout(timer);
        const i = this.queue.indexOf(pending);
        if (i >= 0) this.queue.splice(i, 1);
        reject(e instanceof Error ? e : new Error(String(e)));
      }
    });
  }
}

export function createAifengRoutes(projectDir: string) {
  const r = Router();
  const bridge = new Bridge(projectDir || path.resolve(__dirname, '..', '..'));

  r.post('/aifeng/chat', async (req: Request, res: Response) => {
    const { key, model, base_url, api_type, message, history } = req.body || {};
    if (!key || typeof key !== 'string') return res.status(400).json({ error: '请先在页面上填入你自己的 API Key' });
    if (!message || typeof message !== 'string') return res.status(400).json({ error: '消息为空' });
    try {
      const data: any = await bridge.ask({
        message,
        history: Array.isArray(history) ? history.slice(-16) : [],
        key,
        model: typeof model === 'string' && model.trim() ? model.trim() : undefined,
        base_url: typeof base_url === 'string' && base_url.trim() ? base_url.trim() : undefined,
        api_type: typeof api_type === 'string' && api_type.trim() ? api_type.trim() : undefined,
      });
      if (data?.error) {
        // 桥的真实原因透给前端：{error, stage, detail}（detail 不含 key 与 traceback 全文）
        const out: any = { error: data.error };
        if (data.stage) out.stage = data.stage;
        if (data.index_degraded) out.index_degraded = data.index_degraded;
        return res.status(502).json(out);
      }
      // 只回答案；citations/privacy_findings 留在服务端，绝不下发
      res.json({ answer: data.answer });
    } catch (e: any) {
      // spawn 失败（python 缺失/桥崩溃）返回可读原因，不再只有一句“桥没起来”
      const msg = String(e?.message || e);
      const stage = /ENOENT/.test(msg) ? 'bridge_start' : 'bridge';
      res.status(502).json({ error: `丰羽后台没醒——桥没起来（${stage}：${msg}）`, stage });
    }
  });

  return r;
}

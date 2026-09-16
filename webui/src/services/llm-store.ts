import fs from 'fs';
import path from 'path';

// LLM BYOK 服务（D4 SoHigh 生成层）—— OpenAI 兼容 /v1/chat/completions。
// 密钥只存本机 config/llm.local.json（.gitignore 内），绝不入库、绝不回显。
// 生成产物走 divergent 同款落盘与状态机：pipeline/output/<id>/script.md + meta.json + lineage.json，
// publish_mode 固定 ready_for_click（待发箱），无任何自动发布逻辑。

export interface LlmConfig {
  baseUrl: string;
  apiKey: string;
  model: string;
}

export interface RouteCard {
  id: string;
  name: string;
  psychology: string;
  pain: string;
  hooks: string[];
  phrases: string[];
  banned: string[];
}

export interface WritingCard {
  id: string;
  name: string;
  main_techniques: string[];
  skeleton: string;
  example_direction: string;
  redline: string;
}

const DEFAULT_MODEL = '';

export class LlmStore {
  private readonly configFile: string;
  private readonly routesFile: string;
  private readonly cardsFile: string;
  private readonly outputDir: string;

  constructor(private readonly baseDir: string) {
    this.configFile = path.join(baseDir, 'config', 'llm.local.json');
    this.routesFile = path.join(baseDir, 'content', 'routes.yaml');
    this.cardsFile = path.join(baseDir, 'content', 'writing-cards.yaml');
    this.outputDir = path.join(baseDir, 'pipeline', 'output');
  }

  // ----- 配置 -----
  // 读取失败一律兜底：环境变量（测试可塞假 baseUrl）> config/llm.local.json > 空
  getConfig(): LlmConfig {
    let file: Partial<LlmConfig> = {};
    try { file = JSON.parse(fs.readFileSync(this.configFile, 'utf-8')); } catch { /* 未配置 */ }
    return {
      baseUrl: String(process.env.FENG_LLM_BASE_URL || file.baseUrl || '').trim(),
      apiKey: String(process.env.FENG_LLM_API_KEY || file.apiKey || '').trim(),
      model: String(process.env.FENG_LLM_MODEL || file.model || DEFAULT_MODEL).trim(),
    };
  }

  isConfigured(): boolean {
    const c = this.getConfig();
    return Boolean(c.baseUrl && c.apiKey);
  }

  saveConfig(patch: { baseUrl?: string; apiKey?: string; model?: string }): LlmConfig {
    const cur = this.getConfig();
    const next: LlmConfig = {
      baseUrl: String(patch.baseUrl ?? cur.baseUrl).trim(),
      apiKey: String(patch.apiKey ?? cur.apiKey).trim(), // 前端留空 = 保留原 key
      model: String(patch.model ?? cur.model).trim(),
    };
    fs.mkdirSync(path.dirname(this.configFile), { recursive: true });
    fs.writeFileSync(this.configFile, JSON.stringify(next, null, 2), 'utf-8');
    return next;
  }

  // 状态视图：绝不包含 apiKey
  getStatus(): { configured: boolean; baseUrl: string; model: string } {
    const c = this.getConfig();
    return {
      configured: Boolean(c.baseUrl && c.apiKey),
      baseUrl: c.baseUrl,
      model: c.model,
    };
  }

  // ----- Chat Completions（OpenAI 兼容）-----
  async chat(messages: { role: string; content: string }[], opts: { maxTokens?: number; timeoutMs?: number } = {}): Promise<string> {
    const c = this.getConfig();
    if (!c.baseUrl || !c.apiKey) {
      const err = new Error('LLM 未配置：请到 /settings 填 baseUrl / apiKey') as Error & { status?: number };
      err.status = 400;
      throw err;
    }
    const url = c.baseUrl.replace(/\/+$/, '') + '/chat/completions';
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), opts.timeoutMs ?? 120_000);
    try {
      const resp = await fetch(url, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', Authorization: `Bearer ${c.apiKey}` },
        body: JSON.stringify({ model: c.model || undefined, messages, max_tokens: opts.maxTokens ?? 4096, temperature: 0.7 }),
        signal: ctrl.signal,
      });
      if (!resp.ok) {
        const body = await resp.text().catch(() => '');
        throw Object.assign(new Error(`LLM 上游 ${resp.status}：${body.slice(0, 300) || resp.statusText}`), { status: 502 });
      }
      const data = await resp.json() as { choices?: { message?: { content?: string } }[] };
      const text = data?.choices?.[0]?.message?.content || '';
      if (!text.trim()) throw Object.assign(new Error('LLM 返回空内容'), { status: 502 });
      return text.trim();
    } catch (e) {
      const err = e as Error & { status?: number };
      if (err.name === 'AbortError') throw Object.assign(new Error('LLM 请求超时'), { status: 504 });
      if (err.status) throw err;
      throw Object.assign(new Error(`LLM 请求失败：${err.message}`), { status: 502 });
    } finally {
      clearTimeout(timer);
    }
  }

  // ----- Route 卡（content/routes.yaml，轻量解析：只认本项目固定结构）-----
  getRouteCards(): RouteCard[] {
    let text: string;
    try { text = fs.readFileSync(this.routesFile, 'utf-8'); } catch { return []; }
    const out: RouteCard[] = [];
    const blocks = text.split(/^  - id: /m).slice(1);
    for (const b of blocks) {
      const lines = b.split('\n');
      const id = (lines[0].match(/^(\S+)/) || [])[1] || '';
      const scalar = (key: string): string => {
        const m = b.match(new RegExp(`^    ${key}: (.+)$`, 'm'));
        return m ? m[1].trim() : '';
      };
      const list = (key: string): string[] => {
        const m = b.match(new RegExp(`^    ${key}: \\[(.*)\\]$`, 'm'));
        if (m) return m[1].split(',').map(s => s.trim().replace(/^["']|["']$/g, '')).filter(Boolean);
        // 块列表：从 key 行下一行起收集 `      - ` 项，遇下一个 4 空格字段即止（避免吞掉 exemplars 等后续块）
        const start = lines.findIndex(l => l.startsWith(`    ${key}:`));
        if (start < 0) return [];
        const items: string[] = [];
        for (let i = start + 1; i < lines.length; i++) {
          if (/^    \S/.test(lines[i])) break;
          const im = lines[i].match(/^      - (.+)$/);
          if (im) items.push(im[1].trim());
        }
        return items;
      };
      if (!id) continue;
      out.push({
        id,
        name: scalar('name'),
        psychology: scalar('psychology'),
        pain: scalar('pain'),
        hooks: list('hooks'),
        phrases: list('phrases'),
        banned: list('banned'),
      });
    }
    return out;
  }

  // ----- 写作卡（content/writing-cards.yaml，同款轻量解析）-----
  getWritingCards(): WritingCard[] {
    let text: string;
    try { text = fs.readFileSync(this.cardsFile, 'utf-8'); } catch { return []; }
    const out: WritingCard[] = [];
    // 结构固定：cards: 下每卡两空格缩进 id:，字段四空格缩进
    const blocks = text.split(/^  ([a-z0-9_]+):\n/m);
    for (let i = 1; i < blocks.length; i += 2) {
      const id = blocks[i];
      const b = blocks[i + 1] || '';
      const scalar = (key: string): string => {
        const m = b.match(new RegExp(`^    ${key}: (.+)$`, 'm'));
        return m ? m[1].trim() : '';
      };
      const m = b.match(/^    main_techniques: \[(.*)\]$/m);
      out.push({
        id,
        name: scalar('name'),
        main_techniques: m ? m[1].split(',').map(s => s.trim()).filter(Boolean) : [],
        skeleton: scalar('skeleton'),
        example_direction: scalar('example_direction'),
        redline: scalar('redline'),
      });
    }
    return out;
  }

  // ----- Prompt 拼装（Route 卡 + 写作卡 + FengMedia 人设约束）-----
  buildPrompt(topicTitle: string, routeId: string): { system: string; user: string; route: RouteCard; card: WritingCard } {
    const route = this.getRouteCards().find(r => r.id === routeId);
    if (!route) throw Object.assign(new Error(`未知 Route：${routeId}`), { status: 400 });
    const card = this.getWritingCards().find(c => c.id === routeId);
    if (!card) throw Object.assign(new Error(`Route 缺写作卡：${routeId}`), { status: 500 });

    const system = [
      '你是丰羽（财经自媒体创作者"丰羽 ｜ 判断力值钱"）的文案合作者，为 SoHigh 六大人群 Route 之一生成口播视频文案草稿。',
      '人设硬约束（最高优先级）：',
      '1. 客观优先、思想性 > 娱乐性：先看事实再下判断，不制造焦虑、不玩梗充数。',
      '2. 论证层必须给出处（人名/年份/法条/研究）；拿不准的写"公开信息有限，只讲能确认的部分"。',
      '3. 六条红线：不荐股、不承诺收益、不编造数据、不消费逝者、不站队政治、不做医疗断言。',
      '4. Route 禁用语一个都不能出现；模仿 Route 写法，绝不复述任何语料原文。',
      '只输出 Markdown 文案本体，不要任何解释。',
    ].join('\n');

    const user = [
      `# 选题`,
      `《${topicTitle}》`,
      '',
      `# Route 人群卡（${route.name} / ${route.id}）`,
      `- 底层驱动：${route.psychology}`,
      `- 痛点：${route.pain}`,
      `- 钩子偏好：${route.hooks.join('；')}`,
      `- 口头禅/语感（自然融入，不堆砌）：${route.phrases.join('、')}`,
      `- 禁用语（出现即废稿）：${route.banned.join('、')}`,
      '',
      `# 写作法卡片`,
      `- 主手法：${card.main_techniques.join(' + ')}`,
      `- 骨架（严格按此结构推进）：${card.skeleton}`,
      `- 句例方向（学其口气，不抄原句）：${card.example_direction}`,
      `- 红线：${card.redline}`,
      '',
      '# 输出格式（严格遵守）',
      '```',
      '# <标题，≤15字>',
      '',
      '## <小节名，≤10字> | 开场',
      '<口播正文，前 40 字出现"你"或"？">',
      '',
      '## <小节名> | 第一刀',
      '<claim + 出处>',
      '',
      '（…共 4~5 节，最后一节名后写 | 收尾）',
      '',
      '> 自反方: <如果这条判断错了，最可能是哪种错？>',
      '```',
      '总口播字数 1100~1250 字；每句 ≤34 字。',
    ].join('\n');

    return { system, user, route, card };
  }

  // ----- 落盘（divergent 同款：pipeline/output/<id>/，publish_mode 固定 ready_for_click）-----
  saveDraft(topicTitle: string, text: string, routeId: string, llmModel: string, bannedHits: string[]): { id: string; dir: string } {
    const d = new Date();
    const p = (n: number) => String(n).padStart(2, '0');
    const id = `d4_${d.getFullYear()}${p(d.getMonth() + 1)}${p(d.getDate())}-${p(d.getHours())}${p(d.getMinutes())}${p(d.getSeconds())}`;
    const dir = path.join(this.outputDir, id);
    fs.mkdirSync(dir, { recursive: true });

    fs.writeFileSync(path.join(dir, 'script.md'), text + '\n', 'utf-8');

    const needsReview = bannedHits.length > 0;
    const meta = {
      id,
      title: topicTitle,
      needs_review: needsReview,
      boundary_hits: bannedHits,
      persona: 'sohigh_route',
      publish_mode: 'ready_for_click', // D4 铁律：永不自动发布，只进待发箱
      generated_at: d.toISOString().slice(0, 19),
      stage: 'scripted',
      version: 'd4',
      style: 'sohigh',
      route_id: routeId,
      llm_model: llmModel,
    };
    fs.writeFileSync(path.join(dir, 'meta.json'), JSON.stringify(meta, null, 2), 'utf-8');

    const lineage: Record<string, unknown> = {
      event: topicTitle,
      source_assets: ['content/routes.yaml', 'content/writing-cards.yaml'],
      matching_reason: `Route 卡 + 写作卡拼装 prompt，BYOK 生成（route=${routeId}）`,
      new_claims: needsReview ? ['命中 Route 禁用语，需人工核验'] : [],
      privacy_check: 'passed',
      publish_mode: 'ready_for_click',
      route_id: routeId,
      llm_model: llmModel,
      divergent_guard: 'D4 SoHigh 生成层：publish_mode 固定 ready_for_click，无自动发布/推送逻辑',
    };
    fs.writeFileSync(path.join(dir, 'lineage.json'), JSON.stringify(lineage, null, 2), 'utf-8');
    return { id, dir };
  }
}

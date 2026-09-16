import { Router, Request, Response } from 'express';
import path from 'path';
import { LlmStore } from '../services/llm-store';

// LLM BYOK API（D4 SoHigh 生成层）—— 设置读写 / 连通测试 / 按 Route 生成。
// 红线：apiKey 只写不读（任何响应不回显）；生成稿一律停在 ready_for_click，无自动发布。

function fail(res: Response, error: string, detail = '', code = 400) {
  res.status(code).json({ error, detail });
}

// 从生成稿里查 Route 禁用语命中（用于 needs_review 标记；不阻断落盘）
function findBannedHits(text: string, banned: string[]): string[] {
  return banned.filter(w => w && text.includes(w));
}

export function createLlmRoutes(projectDir: string): Router {
  const router = Router();
  const llm = new LlmStore(projectDir);

  // ----- 状态（绝不回显 apiKey）-----
  router.get('/llm/config', (_req: Request, res: Response) => {
    res.json(llm.getStatus());
  });

  // ----- 保存设置（apiKey 留空 = 保留原值）-----
  router.post('/llm/config', (req: Request, res: Response) => {
    const b = req.body || {};
    const baseUrl = String(b.baseUrl ?? '').trim();
    const apiKey = String(b.apiKey ?? '').trim();
    const model = String(b.model ?? '').trim();
    if (!baseUrl) return fail(res, 'baseUrl 不能为空', 'OpenAI 兼容接口根地址，如 https://api.example.com/v1');
    if (!/^https?:\/\//i.test(baseUrl)) return fail(res, 'baseUrl 非法', '必须以 http(s):// 开头');
    const saved = llm.saveConfig({ baseUrl, apiKey: apiKey || undefined, model });
    res.json({ ok: true, ...llm.getStatus(), apiKeySaved: Boolean(saved.apiKey) });
  });

  // ----- 连通测试（一条 1 token 请求）-----
  router.post('/llm/test', async (req: Request, res: Response) => {
    if (!llm.isConfigured()) {
      return fail(res, 'LLM 未配置', '请先打开页面左上角 ⚙️ 设置，填写 baseUrl 与 apiKey 并保存，再测试连通');
    }
    try {
      await llm.chat([{ role: 'user', content: 'ping' }], { maxTokens: 1, timeoutMs: 20_000 });
      res.json({ ok: true, model: llm.getStatus().model });
    } catch (e) {
      fail(res, 'LLM 连通失败', String((e as Error).message || e), (e as Error & { status?: number }).status || 502);
    }
  });

  // ----- Route 卡列表（给 /settings 或生成页做下拉）-----
  router.get('/llm/routes', (_req: Request, res: Response) => {
    res.json({
      routes: llm.getRouteCards().map(r => ({ id: r.id, name: r.name, psychology: r.psychology, banned: r.banned })),
    });
  });

  // ----- 按 Route 生成草稿（落盘进 divergent 同款审稿流，停在 ready_for_click）-----
  router.post('/llm/generate', async (req: Request, res: Response) => {
    const b = req.body || {};
    const topicTitle = String(b.topicTitle ?? '').trim();
    const routeId = String(b.routeId ?? '').trim();
    if (!topicTitle) return fail(res, 'topicTitle 不能为空', '请给一个选题标题');
    if (!routeId) return fail(res, 'routeId 不能为空', '请选择一个 Route（如 r1_money）');
    if (!llm.isConfigured()) {
      return fail(res, 'LLM 未配置', '请打开页面左上角 ⚙️ 设置填写 baseUrl 与 apiKey（OpenAI 兼容接口），再回来生成');
    }
    let prompt: ReturnType<LlmStore['buildPrompt']>;
    try {
      prompt = llm.buildPrompt(topicTitle, routeId);
    } catch (e) {
      return fail(res, String((e as Error).message || e), routeId);
    }
    let text: string;
    try {
      text = await llm.chat([
        { role: 'system', content: prompt.system },
        { role: 'user', content: prompt.user },
      ]);
    } catch (e) {
      return fail(res, 'LLM 生成失败', String((e as Error).message || e), (e as Error & { status?: number }).status || 502);
    }
    try {
      const bannedHits = findBannedHits(text, prompt.route.banned);
      const { id, dir } = llm.saveDraft(topicTitle, text, routeId, llm.getStatus().model, bannedHits);
      res.status(201).json({
        ok: true,
        id,
        dir: path.relative(projectDir, dir).replace(/\\/g, '/'),
        script: 'script.md',
        text, // 生成全文：工坊第③步贴回框直接入 check/save 链路（additive，红线字段不变）
        route_id: routeId,
        llm_model: llm.getStatus().model,
        publish_mode: 'ready_for_click',
        needs_review: bannedHits.length > 0,
        banned_hits: bannedHits,
      });
    } catch (e) {
      fail(res, '草稿落盘失败', String((e as Error).message || e), 500);
    }
  });

  return router;
}

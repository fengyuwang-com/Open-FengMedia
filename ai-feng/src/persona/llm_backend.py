"""LLM 适配层：远程 OpenAI 兼容 API（Token Plan）/ Response API / Claude Messages / LM Studio → 不可达时自动降级 stub。

后端选择读 config/settings.yaml（本地文件，已 gitignore，密钥不入库）：
  llm:
    backend: openai        # openai（远程 API）| llamacpp（LM Studio）
    api_type: chat_completions  # chat_completions | responses | claude_messages
    base_url: https://...
    model: mimo-v2.5
    api_key: sk-...        # 也可写 env:FENGYU_LLM_API_KEY 从环境变量取
    extra_headers: {}      # 可选：透传网关所需的自定义头（如 x-opencode-session 由代码自动加）

访客 BYOK 只经本次请求覆盖 base_url/model/api_key/api_type，不落盘；
密钥只在本机服务端内存与访客浏览器 localStorage，绝不入库、不下发出处。
"""
import json
import os
import urllib.request
from pathlib import Path

LMSTUDIO_BASE = "http://127.0.0.1:1234/v1"  # 本机默认（回环不是业务地址）；配了 llm.base_url 则跟配置走
ANTHROPIC_VERSION = "2023-06-01"

_SETTINGS = Path(__file__).resolve().parents[2] / "config" / "settings.yaml"


def _load_llm_cfg() -> dict:
    """读取 settings.yaml 的 llm 段（供 server 做 BYOK 覆盖后再传 get_backend）。"""
    if not _SETTINGS.exists():
        return {}
    import yaml
    with open(_SETTINGS, encoding="utf-8") as f:
        return (yaml.safe_load(f) or {}).get("llm") or {}


def _resolve_key(raw: str) -> str:
    if raw.startswith("env:"):
        return os.environ.get(raw[4:], "")
    return raw


class OpenAICompatBackend:
    """Chat Completions 与 Responses 双协议（同为 Bearer 头，仅路径与解析不同）。"""

    def __init__(self, base: str, model: str, api_key: str = "",
                 name: str = "openai", api_type: str = "chat_completions",
                 extra_headers: dict | None = None):
        self.base = (base or "").rstrip("/")
        self.model = model
        self.api_key = api_key
        self.name = name
        self.api_type = (api_type or "chat_completions").lower()
        self.extra_headers = extra_headers or {}

    def available(self) -> bool:
        if not self.base or not self.model:
            return False
        # Responses 协议没有统一 /models 探针：有 base+model+key 即视为可试，失败时上层降级 stub
        if self.api_type == "responses":
            return bool(self.api_key)
        try:
            req = urllib.request.Request(f"{self.base}/models", headers=self._headers())
            with urllib.request.urlopen(req, timeout=5) as r:
                return bool(json.load(r).get("data"))
        except Exception:
            # 远端网关（如 opencode zen go）可能禁 /models 探针但聊天可用：放行让 generate 定夺
            return bool(self.base and self.model and self.api_key)

    def _headers(self) -> dict:
        h = {"Content-Type": "application/json", "User-Agent": "ai-feng/0.1"}
        if self.api_key:
            h["Authorization"] = f"Bearer {self.api_key}"
        if "opencode.ai" in self.base:  # OpenCode Zen Go 路由必需
            h["x-opencode-session"] = "ai-feng"
        h.update(self.extra_headers)
        return h

    def generate(self, system: str, history: list[dict], max_tokens: int = 1024) -> str:
        if self.api_type == "responses":
            return self._generate_responses(system, history, max_tokens)
        return self._generate_chat_completions(system, history, max_tokens)

    def _generate_chat_completions(self, system: str, history: list[dict], max_tokens: int) -> str:
        payload = {
            "model": self.model,
            "messages": [{"role": "system", "content": system}, *history],
            "max_tokens": max_tokens,
            "temperature": 0.7,
        }
        req = urllib.request.Request(
            f"{self.base}/chat/completions",
            data=json.dumps(payload).encode(),
            headers=self._headers())
        with urllib.request.urlopen(req, timeout=300) as r:
            return json.load(r)["choices"][0]["message"]["content"]

    def _generate_responses(self, system: str, history: list[dict], max_tokens: int) -> str:
        # OpenAI Response API：input 为消息数组，输出在 output_text 或 output[].content[].text
        payload = {
            "model": self.model,
            "input": [{"role": "system", "content": system}, *history],
            "max_output_tokens": max_tokens,
            "temperature": 0.7,
        }
        req = urllib.request.Request(
            f"{self.base}/responses",
            data=json.dumps(payload).encode(),
            headers=self._headers())
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.load(r)
        if isinstance(data.get("output_text"), str) and data["output_text"].strip():
            return data["output_text"]
        chunks: list[str] = []
        for item in data.get("output", []) or []:
            for part in (item.get("content") or []) if isinstance(item, dict) else []:
                if isinstance(part, dict) and part.get("type") in ("output_text", "text") and part.get("text"):
                    chunks.append(part["text"])
        if chunks:
            return "".join(chunks)
        # 兼容个别网关把 Responses 包在 choices 里
        if data.get("choices"):
            return data["choices"][0]["message"]["content"]
        raise RuntimeError("Response API 没有返回可用文本。")


class ClaudeMessagesBackend:
    """Claude Messages API（x-api-key + anthropic-version 头）。"""

    name = "claude"

    def __init__(self, base: str, model: str, api_key: str = ""):
        self.base = (base or "").rstrip("/")
        self.model = model
        self.api_key = api_key

    def _url(self) -> str:
        if self.base.endswith("/v1/messages") or self.base.endswith("/messages"):
            return self.base
        if self.base.endswith("/v1"):
            return f"{self.base}/messages"
        return f"{self.base}/v1/messages"

    def available(self) -> bool:
        return bool(self.base and self.model and self.api_key)

    def generate(self, system: str, history: list[dict], max_tokens: int = 1024) -> str:
        msgs = [{"role": m.get("role", "user"), "content": m.get("content", "")}
                for m in history if m.get("role") in ("user", "assistant")]
        payload = {
            "model": self.model,
            "max_tokens": max_tokens,
            "system": system,
            "messages": msgs,
            "temperature": 0.7,
        }
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "ai-feng/0.1",
            "x-api-key": self.api_key,
            "anthropic-version": ANTHROPIC_VERSION,
        }
        req = urllib.request.Request(
            self._url(), data=json.dumps(payload).encode(), headers=headers)
        with urllib.request.urlopen(req, timeout=300) as r:
            data = json.load(r)
        chunks = [b.get("text", "") for b in data.get("content", [])
                  if isinstance(b, dict) and b.get("type") == "text"]
        text = "".join(chunks).strip()
        if not text:
            raise RuntimeError("Claude API 没有返回可用文本。")
        return text


class LlamaCppBackend(OpenAICompatBackend):
    """LM Studio 本机 OpenAI 兼容 API。model 留空则取 /models 第一个。"""

    def __init__(self, base: str = LMSTUDIO_BASE, model: str = ""):
        super().__init__(base, model, name="lmstudio")

    def available(self) -> bool:
        try:
            self._resolve_model()
            return True
        except Exception:
            return False

    def _resolve_model(self) -> str:
        if not self.model:
            with urllib.request.urlopen(f"{self.base}/models", timeout=3) as r:
                self.model = json.load(r)["data"][0]["id"]
        return self.model

    def generate(self, system: str, history: list[dict], max_tokens: int = 1024) -> str:
        self._resolve_model()
        return super().generate(system, history, max_tokens)


class StubBackend:
    """配置的后端不可达时的占位：检索与闸门链路照常，返回占位语。"""

    name = "stub"

    def available(self) -> bool:
        return False

    def generate(self, system: str, history: list[dict], max_tokens: int = 1024) -> str:
        return ("【StubBackend】LLM 未接入：请在 ai-feng/config/settings.yaml 配置 llm.backend"
                "（openai 远程 API 或 llamacpp）。当前检索→人格 prompt→闸门链路已通。")


def get_backend(cfg: dict | None = None):
    llm_cfg = cfg or _load_llm_cfg()
    kind = (llm_cfg.get("backend") or "").lower()
    api_type = (llm_cfg.get("api_type") or "chat_completions").lower()
    api_key = _resolve_key(llm_cfg.get("api_key") or "")
    if kind == "openai":
        if api_type == "claude_messages":
            backend = ClaudeMessagesBackend(
                base=llm_cfg.get("base_url", ""),
                model=llm_cfg.get("model", ""),
                api_key=api_key)
        else:
            backend = OpenAICompatBackend(
                base=llm_cfg.get("base_url", ""),
                model=llm_cfg.get("model", ""),
                api_key=api_key,
                api_type=api_type,
                extra_headers=llm_cfg.get("extra_headers") or {})
        if backend.available():
            return backend
    elif kind == "llamacpp":
        backend = LlamaCppBackend(
            base=llm_cfg.get("base_url") or LMSTUDIO_BASE,
            model=llm_cfg.get("model", ""))
        if backend.available():
            return backend
    return StubBackend()

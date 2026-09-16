"""单入口合并 · 常驻 JSON 桥（09 计划 P0-1-2，07 方案 §5 步骤 1）。

23457 的 aifeng-api.ts spawn 本脚本为常驻子进程：
  stdin 一行 JSON 请求 → 完整 chat 链 → stdout 一行 JSON 回答。
请求: {"message": str, "history": [...], "top_k": 8,
       "key": ?, "model": ?, "base_url": ?, "api_type": ?}
回答: {"answer": str, "llm": str} 或 {"error": str}
异常一律包成 {"error": …}，不抛 traceback 不 break 常驻循环。

chat 链与原 src/server/app.py 留存版逐行一致：
BYOK 覆盖 → search → gate_a 打点 → prompt → generate → gate_b 打码 → 四道剥离 → 留存落盘。
citations / privacy_findings 不出桥（23457 只回 {answer} 给访客）。

路径全走 src.paths，不新增任何硬编码。密钥只在本次请求内存，不落盘。
"""
import datetime
import json
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.paths import AIFENG_ROOT
from src.persona.llm_backend import get_backend, _load_llm_cfg
from src.persona.prompt import (
    build_system_prompt, gate_a, gate_b,
    strip_identity, strip_meta, strip_rhetorical, strip_third_person,
)

_gate_log = logging.getLogger("aifeng.gates")
if not _gate_log.handlers:
    _gate_log.setLevel(logging.INFO)
    _gate_log_path = AIFENG_ROOT / "data" / "gate.log"
    _gate_log_path.parent.mkdir(parents=True, exist_ok=True)
    _gate_log.addHandler(logging.FileHandler(_gate_log_path, encoding="utf-8"))

_CHAT_LOG_DIR = AIFENG_ROOT / "data" / "chat-logs"


def _save_chat_log(message: str, history: list, answer: str, llm_name: str) -> None:
    try:
        _CHAT_LOG_DIR.mkdir(parents=True, exist_ok=True)
        day = datetime.date.today().isoformat()
        row = {
            "ts": datetime.datetime.now().isoformat(timespec="seconds"),
            "message": message,
            "history": history[-16:] if isinstance(history, list) else [],
            "answer": answer,
            "llm": llm_name,
        }
        with open(_CHAT_LOG_DIR / f"chat-{day}.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception:
        pass


def handle(req: dict) -> dict:
    message = req.get("message", "")
    history = req.get("history", [])
    top_k = req.get("top_k", 8)
    llm_cfg = _load_llm_cfg()
    if req.get("key"):
        llm_cfg["api_key"] = req["key"]
        llm_cfg["backend"] = llm_cfg.get("backend") or "openai"
    for k in ("model", "base_url", "api_type"):
        if req.get(k):
            llm_cfg[k] = req[k]
    llm = get_backend(llm_cfg)
    # 检索为可选项：索引缺失/重依赖缺失时降级为无检索直答，不崩常驻循环
    index_degraded: str | None = None
    try:
        from src.indexing import search, available_domains
        hits = search(message, top_k=top_k)
        if not hits and not available_domains():
            index_degraded = "索引缺失，已降级为无检索直答（LLM索引先不搞，按预期降级）"
    except Exception as e:
        hits = []
        index_degraded = f"索引不可用，已降级为无检索直答（{type(e).__name__}）"
    top_score = max((h.score for h in hits), default=0.0)
    blocked_a = gate_a(hits)
    system = build_system_prompt(hits)
    try:
        answer = llm.generate(system, [*history, {"role": "user", "content": message}])
    except Exception as e:
        return {"error": f"上游 LLM 调用失败（{llm.name}）：{e}",
                "stage": "upstream",
                "index_degraded": index_degraded or False}
    answer, priv = gate_b(answer)
    answer = strip_meta(answer)
    answer = strip_identity(answer)
    answer = strip_rhetorical(answer)
    answer = strip_third_person(answer)
    _gate_log.info("q=%r top=%.3f blocked_a=%s priv=%s llm=%s degraded=%s",
                   message[:60], round(top_score, 3), blocked_a, priv, llm.name,
                   index_degraded or "-")
    _save_chat_log(message, history, answer, llm.name)
    out: dict = {"answer": answer, "llm": llm.name}
    if index_degraded:
        out["index_degraded"] = index_degraded
    return out


def main() -> None:
    for line in sys.stdin:
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line)
            if not isinstance(req.get("message"), str) or not req["message"].strip():
                print(json.dumps({"error": "消息为空"}, ensure_ascii=False), flush=True)
                continue
            print(json.dumps(handle(req), ensure_ascii=False), flush=True)
        except Exception as e:
            print(json.dumps({"error": f"桥内出错：{type(e).__name__}：{e}",
                              "stage": "bridge"},
                             ensure_ascii=False), flush=True)


if __name__ == "__main__":
    main()

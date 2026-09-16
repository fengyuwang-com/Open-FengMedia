"""环境自检：路径存在性、宪法文件、过滤器正则自测、链路冒烟。"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

CHECKS = []


def check(name, fn):
    try:
        ok, detail = fn()
    except Exception as e:
        ok, detail = False, repr(e)
    CHECKS.append((name, ok, detail))
    print(f"[{'OK' if ok else 'FAIL'}] {name}: {detail}")


def corpus_paths():
    from src.paths import corpus_root, resolve_domain
    p1 = (corpus_root() / "INDEX.md").exists()
    p2 = resolve_domain("essay").is_dir()
    return (p1 and p2), f"INDEX.md={p1}, site_essays={p2}"


def constitution():
    from src.persona.prompt import CONSTITUTION_PATH
    n = len(CONSTITUTION_PATH.read_text(encoding="utf-8"))
    return n > 1000, f"{CONSTITUTION_PATH.name} {n} 字符"


def privacy_filter():
    from src.privacy.filter import mask
    out, f = mask("我的身份证是110101199003078515，花了¥50,000")
    return "[REDACTED:id_card]" in out and len(f) >= 2, out


def chat_pipeline():
    from src.persona.prompt import gate_b
    from src.persona.llm_backend import StubBackend
    ans, _ = gate_b(StubBackend().generate("s", []))
    return "StubBackend" in ans, ans[:50]


if __name__ == "__main__":
    check("语料路径", corpus_paths)
    check("人格宪法", constitution)
    check("私密过滤器", privacy_filter)
    check("对话链路(stub)", chat_pipeline)
    sys.exit(0 if all(ok for _, ok, _ in CHECKS) else 1)

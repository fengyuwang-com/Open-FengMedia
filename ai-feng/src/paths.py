"""统一路径入口（08 位置规范 §2，09 计划 P0-1）。

全仓 Python 定位只走这里，不各写盘符绝对路径：
- REPO_ROOT / AIFENG_ROOT 由本文件位置反推，换盘符、换电脑自动对。
- load_paths_cfg() 读 settings.yaml 的 paths 段（已 gitignore，真地址只进那里）。
- resolve_path(key, default_rel)：配了按配置解（绝对原样、相对按仓根拼），没配按仓根相对拼。
- resolve_domain(domain)：语料七域根目录（essay 在仓内，其余默认 corpus_root 下）。
"""
from pathlib import Path

AIFENG_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = Path(__file__).resolve().parents[2]

_SETTINGS = AIFENG_ROOT / "config" / "settings.yaml"

_paths_cache: dict | None = None


def load_paths_cfg() -> dict:
    """settings.yaml 的 paths 段；文件缺失或无 pyyaml 时回 {}（调用方走相对回落）。"""
    global _paths_cache
    if _paths_cache is not None:
        return _paths_cache
    cfg: dict = {}
    try:
        if _SETTINGS.exists():
            import yaml
            cfg = (yaml.safe_load(_SETTINGS.read_text(encoding="utf-8")) or {}).get("paths") or {}
    except Exception:
        cfg = {}
    _paths_cache = cfg
    return cfg


def resolve_path(key: str, default_rel: str) -> Path:
    """key 在 paths 段有值且地址有效则按值解，否则按仓根拼 default_rel。

    配置地址不存在时回落默认（不抛错）：换机后配置可能是旧路径，
    回落保证跟着文件夹走，调用方按 exists() 自检即可发现配置过期。
    """
    raw = load_paths_cfg().get(key)
    if isinstance(raw, str) and raw.strip():
        p = Path(raw.strip())
        cfg_path = p if p.is_absolute() else REPO_ROOT / p
        if cfg_path.exists():
            return cfg_path
    return REPO_ROOT / default_rel


def corpus_root() -> Path:
    """语料根：默认仓外兄弟目录 ../Private-AIExport（跟着文件夹走，不写盘符）。"""
    return resolve_path("corpus_root", "../Private-AIExport")


def resolve_domain(domain: str) -> Path:
    """七域语料根：essay 在仓内，其余默认 corpus_root/<domain>；各域可在 paths 段用 <domain>_dir 单独覆盖。"""
    cfg = load_paths_cfg()
    override = cfg.get(f"{domain}_dir")
    if isinstance(override, str) and override.strip():
        p = Path(override.strip())
        return p if p.is_absolute() else REPO_ROOT / p
    if domain == "essay":
        return resolve_path("essay_dir", "assets/authorized/site_essays")
    if domain == "persona":
        # 人格域在元宝导出子目录下：Private-AIExport/yuanbao/persona
        base = corpus_root()
        nested = base / "yuanbao" / "persona"
        return nested if nested.exists() else base / "persona"
    return corpus_root() / domain


def constitution_path() -> Path:
    return resolve_path("persona_constitution", "assets/authorized/丰羽人格.md")


def index_dir() -> Path:
    raw = load_paths_cfg().get("index_dir")
    if isinstance(raw, str) and raw.strip():
        p = Path(raw.strip())
        return p if p.is_absolute() else AIFENG_ROOT / p
    return AIFENG_ROOT / "data" / "index"

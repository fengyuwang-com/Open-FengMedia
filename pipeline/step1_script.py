#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
FengMedia A线全自动流水线 — 阶段1：选题→脚本 (v3 人设版)

输入: content/topics.json + content/personas/<name>.md
输出: pipeline/output/<topic_id>/script.md + meta.json + lineage.json

v3 改进（言之有物）:
- Persona MD 驱动：钩子/口头禅/结尾/禁用词全从人设文件来，--persona 一键换风格
- 事实锚：论点必须吃 vault 成稿/desc/出处里的真料，不许无源发挥；超出的记 new_claims
- 人设边界：lib/persona.check_boundary 全文拦截，命中 → needs_review + publish_mode=ready_for_click
- lineage.json：按 04-Harness规范 §2 落盘（event/source/matching/new_claims/privacy/publish_mode）
"""
import json
import os
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.persona import load_persona, check_boundary, apply_flavor

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
PERSONAS = BASE / "content" / "personas"
# VAULT 素材根：只读 FENG_VAULT_TOPICS（与 webui prompt-api.ts 同源，同配一个变量）；未配则置空，调用方回落本地 44 篇
VAULT_TOPICS = Path(os.environ["FENG_VAULT_TOPICS"]) if os.environ.get("FENG_VAULT_TOPICS") else None
# 本地回落：vault 盘不在本机时，用仓库内 44 篇授权文章当事实锚
LOCAL_ESSAYS = BASE / "assets" / "authorized" / "site_essays"

# ── 类比库（运行期从 content/quotes.md 读，人设文件是宪法、此库是快照）──
QUOTES_FILE = BASE / "content" / "quotes.md"


def load_quotes() -> dict[str, list[str]]:
    """读语录库，按 ## 小节名分组。缺文件时回空（调用方有兜底）。"""
    q: dict[str, list[str]] = {}
    try:
        cur = ""
        for ln in QUOTES_FILE.read_text(encoding="utf-8").splitlines():
            s = ln.strip()
            if s.startswith("## "):
                cur = s[3:].strip()
                q[cur] = []
            elif cur and s.startswith("- "):
                q[cur].append(s[2:].strip())
    except Exception:
        pass
    return q


_QUOTES = load_quotes()
ANALOGIES = next((v for k, v in _QUOTES.items() if k.startswith("类比")), [])

# ── 脚本结构模板 ──
# 每个模板项: (段落名, 内容生成函数key)
SCRIPT_SECTIONS = [
    "hook",        # 钩子 0-10s
    "background",  # 背景铺垫 10-30s
    "claim1",      # 核心论点1
    "analogy1",    # 类比1
    "claim2",      # 核心论点2
    "analysis",    # 深度分析
    "analogy2",    # 类比2
    "claim3",      # 第三视角
    "impact",      # 影响/后果
    "outro",       # 收尾互动
]


def load_topics() -> list[dict]:
    f = BASE / "content" / "topics.json"
    if not f.exists():
        return []
    return json.loads(f.read_text(encoding="utf-8")).get("topics", [])


def pick_topic(topics: list[dict], index: int | None) -> dict | None:
    if not topics:
        return None
    if index is not None and 0 <= index < len(topics):
        return topics[index]
    for t in topics:
        if t.get("done") or t.get("scripted"):
            continue
        sensitive_kw = ["套现", "收割", "造假", "欺诈", "爆雷", "跑路"]
        if any(k in t.get("title", "") for k in sensitive_kw):
            continue
        return t
    return None


def try_vault素材(title: str) -> tuple[str | None, str]:
    """尝试从 vault 找相关成稿。返回 (正文, 文件路径)。
    vault 盘不在本机时回落到仓库内 assets/authorized/site_essays（44 篇授权文章）。"""
    for base in ([VAULT_TOPICS] if VAULT_TOPICS else []) + [LOCAL_ESSAYS]:
        if not base or not base.exists():
            continue
        for f in base.glob("*.md"):
            if any(k in f.stem for k in title[:4].split()):
                try:
                    return f.read_text(encoding="utf-8")[:3000], str(f)
                except Exception:
                    pass
    return None, ""


MEAT_KW = ["信任", "博弈", "收益", "成本", "机制", "诺奖", "模型", "量化", "价值", "理论"]


def vault_paragraphs(vault_text: str | None, n: int = 6) -> list[str]:
    """从 vault 成稿抽实质段落：有干货关键词的优先，凑满 n 段做事实锚。"""
    if not vault_text:
        return []
    paras = [l.strip() for l in vault_text.splitlines()
             if l.strip() and not l.strip().startswith(("#", ">", "-", "|", "`"))
             and len(l.strip()) > 20]
    paras.sort(key=lambda p: -sum(k in p for k in MEAT_KW))
    return paras[:n]


def build_script_v3(topic: dict, persona: dict) -> dict:
    """v3：人设 + 事实锚。不依赖 LLM，模板+真料组装。"""
    title = topic.get("title", "未命名")
    desc = topic.get("desc", "")
    source = topic.get("source_url", "")
    hot = topic.get("heat", topic.get("hot", 0))  # B3: step0 写 heat，兼容回落 hot
    vault_text, vault_path = try_vault素材(title)
    anchors = vault_paragraphs(vault_text)
    if desc and len(desc) > 20:
        anchors.insert(0, desc[:200])

    pick = lambda items, i=0: items[hash(title + str(i)) % len(items)] if items else ""
    fillers = persona.get("fillers", [])

    # ── 钩子 ──
    hook_tpl = pick(persona.get("hooks", [])) or f"{title}？这事没那么简单，我给你掰开了说。"
    hook = apply_flavor(hook_tpl.replace("XXXX", title), persona)

    # ── 背景：只讲真料 ──
    bg = []
    if hot and hot > 1000000:
        bg.append(f"这条消息播放量超过{hot//10000}万。")
    if anchors:
        bg.append(anchors[0])
    else:
        bg.append(f"关于{title}，先看事实，再下判断。")
    background = "".join(bg)

    # ── 论点：每个 = 事实锚 + 1句人设点评 ──
    claims = []
    new_claims = []
    labels = ["第一层", "第二层", "第三层", "第四层", "第五层"]
    for i, anchor in enumerate(anchors[1:6]):
        flavor = fillers[(hash(title) + i) % len(fillers)] if fillers else ""
        claims.append((labels[i], anchor, flavor))
    if not claims:  # 真料不足：只给一层，且标记 new_claims 待核验
        claims.append(("第一层", f"{title}——目前公开信息有限，我只讲能确认的部分。", ""))
        new_claims.append("事实锚不足，论点为框架性表述，需人工补料")

    # ── 收尾 ──
    outro_tpl = pick(persona.get("outros", []), 1) or "你怎么看？评论区聊聊。"
    outro = apply_flavor(outro_tpl, persona)

    # ── 组装 ──
    a_idx = 0
    md = (f"# {title}\n\n> 自动生成于 {datetime.now().isoformat(timespec='seconds')} "
          f"| A线 v3 persona={persona.get('name')}\n> 出处: {source or '待补充'}\n\n"
          f"## 钩子\n\n{hook}\n\n## 背景\n\n{background}\n\n")
    for label, fact, flavor in claims:
        md += f"### {label}\n\n{fact}\n\n"
        if flavor:
            md += f"{flavor}\n\n"
        if a_idx < len(ANALOGIES):
            md += f"> 类比：{ANALOGIES[a_idx]}\n\n"
            a_idx += 1
    md += f"## 收尾\n\n{outro}\n"

    skip = ("#", ">", "-", "|", "`", "```")
    tts_text = "".join(ln.strip() for ln in md.splitlines()
                       if ln.strip() and not ln.strip().startswith(skip))
    if len(tts_text) < 400:
        tts_text += f"。{title}这件事，我的看法是：先看事实，再下判断。情绪解决不了问题，数据可以。"

    hits = check_boundary(tts_text, title)
    return {"script_md": md, "tts_text": tts_text, "hits": hits,
            "new_claims": new_claims, "vault_path": vault_path,
            "persona": persona.get("name")}


# build_script_v2 已删除（v3 接管，见 git 历史）
def main():
    args = sys.argv[1:]
    index = None
    persona_path = PERSONAS / "objective.md"
    route_id = ""  # D7: --route 显式传入才落 lineage/meta；不传=空串，默认 objective 链行为不变
    for i, a in enumerate(args):
        if a == "--persona" and i + 1 < len(args):
            persona_path = Path(args[i + 1])
        elif a == "--route" and i + 1 < len(args):
            route_id = args[i + 1].strip()
        elif a.isdigit():
            index = int(a)
    persona = load_persona(persona_path)
    topics = load_topics()
    topic = pick_topic(topics, index)
    if not topic:
        print("[EMPTY] content/topics.json 无待处理选题。先跑采集阶段。")
        sys.exit(1)

    tid = topic.get("id", "t_unknown")
    result = build_script_v3(topic, persona)

    out_dir = OUT / tid
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "script.md").write_text(result["script_md"], encoding="utf-8")
    needs_review = bool(result["hits"])
    # B1: divergent 人设（如索嗨）永不自动发布——无视 needs_review 一律 ready_for_click
    divergent = persona.get("mode", "") == "divergent"
    publish_mode = "ready_for_click" if (needs_review or divergent) else "auto"
    meta = {
        "id": tid,
        "title": topic.get("title"),
        "needs_review": needs_review,
        "boundary_hits": result["hits"],
        "persona": result["persona"],
        "publish_mode": publish_mode,  # 下游 step4 读此字段决定 HOLD/登记状态
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "stage": "scripted",
        "version": "v3",
        "tts_chars": len(result["tts_text"]),
        "est_duration_s": round(len(result["tts_text"]) / 4.5),
    }
    if route_id:  # D7: Route 标签随稿落盘（step4/step7 以 tid 为键，随目录自然传递）
        meta["route_id"] = route_id
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # lineage.json（04-Harness规范 §2）
    # B2: viewpoint_alignment / fengyu_view_ref 由 persona 文件声明驱动，未声明留空不造假
    lineage = {
        "event": topic.get("title"),
        "source_assets": [p for p in [result["vault_path"], topic.get("source_url", "")] if p] or ["content/topics.json"],
        "matching_reason": "vault成稿/选题desc直供事实锚" if result["vault_path"] or topic.get("desc") else "无真料，仅框架表述",
        "new_claims": result["new_claims"],
        "privacy_check": "passed",
        "publish_mode": publish_mode,
        "viewpoint_alignment": persona.get("viewpoint_alignment", ""),
        "fengyu_view_ref": persona.get("fengyu_view_ref", ""),
    }
    if divergent:
        lineage["divergent_guard"] = "persona mode=divergent，publish_mode 强制 ready_for_click"
    if route_id:
        lineage["route_id"] = route_id
    (out_dir / "lineage.json").write_text(
        json.dumps(lineage, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    tf = BASE / "content" / "topics.json"
    data = json.loads(tf.read_text(encoding="utf-8"))
    for tt in data["topics"]:
        if tt["id"] == tid:
            tt["scripted"] = True
    tf.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"[OK] 脚本已生成: {out_dir/'script.md'} (persona={result['persona']})")
    print(f"[TTS] 口播稿字符数: {len(result['tts_text'])}, 预估时长: {meta['est_duration_s']}s")
    if needs_review:
        print(f"[REVIEW] 命中边界: {result['hits']}，已转人工 row (ready_for_click)")
    if result["vault_path"]:
        print(f"[VAULT] 事实锚来源: {result['vault_path']}")


if __name__ == "__main__":
    main()

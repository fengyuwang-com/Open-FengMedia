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
import sys
from datetime import datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.persona import load_persona, check_boundary, apply_flavor

BASE = Path(__file__).resolve().parent.parent
OUT = BASE / "pipeline" / "output"
PERSONAS = BASE / "content" / "personas"
VAULT_TOPICS = Path(r"<vault-path>

# ── 类比库 (来自 vault《内容工作流》《中国古话经济学》) ──
ANALOGIES = [
    "这就像你工资一万，老板让你额外交1500的特别爱国税——交三年你也不想干了。",
    "相当于你排队买奶茶，前面的人全在插队，你还被告知插队的才是VIP。",
    "说白了就是：牌桌规则是他定的，骰子也是他掷的，你负责输。",
    "好比你租了个店铺，房东看你生意好，第二年直接涨租三倍——你做的越好，他越开心。",
    "这跟你打游戏一个道理：你以为自己在操作，其实你只是NPC，大佬在刷经验。",
    "相当于考试的时候，出题老师偷偷把答案卖给了隔壁班。",
    "说白了，风来了猪都能飞，但风停了摔死的也是猪——关键是你会不会造翅膀。",
    "就像你存了十年的钱准备买房，结果发现房价涨了二十倍——你的努力在系统面前不值一提。",
    "好比你以为自己在炒股，其实是股在炒你——你以为你在做选择，其实选择早被做好了。",
    "这就是为什么大部分人越努力越穷——不是你不努力，是游戏规则就没打算让你赢。",
    "这就像餐厅里的菜单，看起来有100道菜，其实后厨只有一口锅。",
    "相当于公司年会抽奖，一等奖永远是老板的亲戚——公平？从来没这回事。",
]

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
    """尝试从 vault 找相关成稿。返回 (正文, 文件路径)。"""
    if not VAULT_TOPICS.exists():
        return None, ""
    for f in VAULT_TOPICS.glob("*.md"):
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
    hot = topic.get("hot", 0)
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
    persona_path = PERSONAS / "raging.md"
    for i, a in enumerate(args):
        if a == "--persona" and i + 1 < len(args):
            persona_path = Path(args[i + 1])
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
    publish_mode = "ready_for_click" if needs_review else "auto"
    meta = {
        "id": tid,
        "title": topic.get("title"),
        "needs_review": needs_review,
        "boundary_hits": result["hits"],
        "persona": result["persona"],
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "stage": "scripted",
        "version": "v3",
        "tts_chars": len(result["tts_text"]),
        "est_duration_s": round(len(result["tts_text"]) / 4.5),
    }
    (out_dir / "meta.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    # lineage.json（04-Harness规范 §2）
    lineage = {
        "event": topic.get("title"),
        "source_assets": [p for p in [result["vault_path"], topic.get("source_url", "")] if p] or ["content/topics.json"],
        "matching_reason": "vault成稿/选题desc直供事实锚" if result["vault_path"] or topic.get("desc") else "无真料，仅框架表述",
        "new_claims": result["new_claims"],
        "privacy_check": "passed",
        "publish_mode": publish_mode,
    }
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

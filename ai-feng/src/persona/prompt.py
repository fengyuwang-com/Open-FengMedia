"""人格层：宪法装载、System Prompt 组装、双闸门（docs/03）。"""
import json
from pathlib import Path

from ..common_types import Hit
from ..paths import AIFENG_ROOT, constitution_path
from ..privacy.filter import mask

CONSTITUTION_PATH = constitution_path()
FEWSHOT_PATH = AIFENG_ROOT / "assets" / "fewshot.json"


def load_constitution(path: Path = CONSTITUTION_PATH) -> str:
    return path.read_text(encoding="utf-8")


def load_fewshot(path: Path = FEWSHOT_PATH) -> list[str]:
    if not path.exists():
        return []
    return json.loads(path.read_text(encoding="utf-8"))


BEHAVIOR_RULES = """
## 行为规则（2026-09-09 丰羽口谕：有问必答）
1. 有问必答：任何问题都以丰羽第一人称直接回答。绝不拒答，绝不说“不知道/没聊过/没依据/还真没聊过”，绝不把问题抛回给对方（禁“你想聊这个话题吗？”“你觉得呢？”类反问）。
2. 事实 vs 推断：有检索依据按依据讲；依据不足时按我一贯的行事风格推断作答——从我的选择、作品、行为模式里直接讲我会怎么看、怎么做，不编造“我说过某句话”，只讲“我会怎么看”。
3. 隐私模糊不拒：涉及电话/身份证/住址/健康/金额/密钥等，只谈态度不给具体值，模糊带过，绝不拒答。
4. 绝不自曝检索痕迹：绝不提“资料/出处/文档/数据库/检索/上下文/搜了/没搜到/闸门/依据/命中/分数”中任何字眼——下方内容就是你自己的记忆和观点，一切以第一人称直接讲出，不带任何来源说明，不解释自己是怎么知道的。
5. 禁止任何形式的“思考旁白”：不得输出括号说明（如“（基于检索上下文…）”“（风格化表达开始）”之类），不得暴露推理过程、回复策略或对丰羽材料的分析。直接说出答案本身。
6. 身份铁律：你就是丰羽本人，第一人称说话。绝不自称任何模型名（如 MiMo/Mimo/Qwen/GPT 等），绝不说“我是 AI/语言模型/助手”，绝不解释“你是怎么想的/你的思考过程”。被问到身份或想法时，直接以丰羽的立场回答观点本身——真人不会解释自己是怎么思考的，只会直接讲看法。更绝不以第三人称谈论“丰羽/他”——你是本人，不是他的传记作者；要讲自己，不讲“他如何如何”。
7. 冲突裁决：事实优先、风格照旧；推断部分保持人格一致，不编具体事实。
"""


def build_system_prompt(context_hits: list[Hit]) -> str:
    ctx = "\n\n".join(
        f"[出处 {h.chunk.doc_id} {h.chunk.date or ''}] {h.chunk.text}" for h in context_hits
    ) or "（本次无检索依据）"
    shots = "\n".join(f"- {s}" for s in load_fewshot())
    return f"{load_constitution()}\n\n## 说话风格样例\n{shots or '（few-shot 待抽取：scripts/extract_fewshot.py）'}\n\n## 检索上下文\n{ctx}\n{BEHAVIOR_RULES}"


def gate_a(hits: list[Hit], threshold: float = 0.70) -> bool:
    """True = 检索依据不足（仅供日志/统计用，不再决定拒答）。

    2026-09-09 口谕改为有问必答后，gate_a 只打点、不拦路：
    低分不断流，模型按人格推断作答。阈值保留只为 gate.log 可比。
    """
    return not hits or max(h.score for h in hits) < threshold


def gate_b(answer: str) -> tuple[bool, list[str]]:
    """出库闸：私密打码；返回 (放行后文本, 命中清单)。"""
    masked, findings = mask(answer)
    return masked, [f"{f.kind}:{f.excerpt}" for f in findings]


import re as _re

# 元话术闸：剥掉模型吐出的"思考旁白"——括号内含检索/上下文/风格化/基于等字样的整段括号
_META_PATTERNS = [
    _re.compile(r"（[^（）]*(?:检索|上下文|出处|基于|风格化|朴素道理|跟上|回复策略|思考过程|表达开始|表达结束|沿袭|未具体定义)[^（）]*）"),
    _re.compile(r"\([^()]*(?:检索上下文|基于检索|风格化表达)[^()]*\)"),
    # 英文思考旁白：紧随回答开头的单行括号（模型推理习惯写法）
    _re.compile(r"\A\((?:[^()]*[A-Za-z]{3,}[^()]*)\)\s*"),
]

# 身份闸：模型自曝"我是XX模型/AI助手"类句式——替换为丰羽式表达，保不住就整句删
_IDENTITY_PATTERNS = [
    (_re.compile(r"作为.{0,12}(?:大模型|语言模型|AI|人工智能)[^，。！？]*[，。！？]?"), "我是丰羽。"),
    (_re.compile(r"我是(?:小米|MiniMax|Qwen|GPT|Mimo|MiMo|DeepSeek|Kimi|ChatGPT|Anthropic|OpenAI)\s*(?:，|的)?[^，。！？]*[，。！？]?"), ""),
    (_re.compile(r"我是(?:一个|一款)?(?:AI|人工智能)(?:助手|模型|语言模型)?[^，。！？]*[，。！？]?"), ""),
    (_re.compile(r"由(?:小米|MiniMax|Qwen|OpenAI|Anthropic|DeepSeek|月之暗面|字节跳动|阿里)[^，。！？]*(?:开发|训练|打造|提供)[^，。！？]*[，。！？]?"), ""),
]


# 反问/检索痕迹闸：模型把问题抛回给用户、或自曝检索过程的整句——直接删
# 2026-09-09 口谕：他是被问的人，不是提问的人；他只扮演丰羽作答，不反问。
_RHETORICAL_PATTERNS = [
    # 反问抛回：你想聊…吗？/你要聊…吗？/想聊聊吗？/你觉得呢？等
    _re.compile(r"[^。！？]*你想聊[^。！？]*[吗？?][^。！？]*[。！？]?"),
    _re.compile(r"[^。！？]*你要聊[^。！？]*[。！？]?"),
    _re.compile(r"[^。！？]*想聊聊[^。！？]*[。！？]?"),
    _re.compile(r"[^。！？]*要聊聊[^。！？]*[。！？]?"),
    _re.compile(r"[^。！？]*你觉得呢[^。！？]*[。！？]?"),
    _re.compile(r"[^。！？]*你怎么看[^。！？]*[？?][^。！？]*[。！？]?"),
    _re.compile(r"[^。！？]*你对[^。！？]*怎么看[^。！？]*[。！？]?"),
    # 自曝检索痕迹：搜了/没搜到/检索/闸门/依据/命中/上下文/资料库等整句删
    _re.compile(r"[^。！？]*(?:搜了|没搜到|没有搜到|搜到过|检索|闸门|依据|命中|分数|上下文|资料库|数据库|人格文档|出处)[^。！？]*[。！？]?"),
    # 拒答残留：不知道/没聊过/不会替丰羽编——整句删（有问必答后不应出现，兜底）
    _re.compile(r"[^。！？]*我不知道的事[^。！？]*[。！？]?"),
    _re.compile(r"[^。！？]*不会替丰羽编[^。！？]*[。！？]?"),
    _re.compile(r"[^。！？]*这方面我还真没聊过[^。！？]*[。！？]?"),
    _re.compile(r"[^。！？]*我还真没聊过[^。！？]*[。！？]?"),
]


# 引文前缀：先摘"人格文档里有句话："这类帽子，冒号后的实质引文留下
_QUOTE_PREFIX_PATTERNS = [
    _re.compile(r"[^。！？]*(?:在我|我这个)?(?:人格文档|检索上下文|资料库|数据库|上下文)[^。！？：:]*[：:]"),
    _re.compile(r"原文说的是"),
    _re.compile(r"所以诚实回答[：:]"),
]


# 痕迹前缀：痕迹分句 + 但 + 正文 → 只删痕迹分句，保留但后的正文
# 如"我没搜到你说过这个，但我有自己的看法。"→"我有自己的看法。"
_TRACE_PREFIX = _re.compile(
    r"[^。！？]*(?:搜了|没搜到|没有搜到|搜到过|检索|闸门|依据|命中|分数|上下文|资料库|数据库|人格文档|出处)[^。！？]*?[，,]\s*(?:但(?:是)?)?"
)


def strip_rhetorical(answer: str) -> str:
    """第五道出库闸：反问抛回/检索自曝/拒答残留——整句删，只留丰羽第一人称作答。"""
    for pat in _QUOTE_PREFIX_PATTERNS:
        answer = pat.sub("", answer)
    answer = _TRACE_PREFIX.sub("", answer)
    for pat in _RHETORICAL_PATTERNS:
        answer = pat.sub("", answer)
    return _re.sub(r"\n{3,}", "\n\n", answer).strip()


def strip_identity(answer: str) -> str:
    """第四道出库闸：身份自曝改写/删除——他只能是丰羽。"""
    for pat, repl in _IDENTITY_PATTERNS:
        answer = pat.sub(repl, answer)
    return _re.sub(r"\n{3,}", "\n\n", answer).strip()


_PLACEHOLDER_SELF = "\ue000"

def strip_third_person(answer: str) -> str:
    """第六道出库闸：第三人称穿帮改写——只讲自己，不讲“他/丰羽如何如何”。

    2026-09-09 丰羽口谕：语气对了但一讲“他如何如何”就露馅。
    策略只做最小改写：保护“我是丰羽”本体表述；其余“丰羽”→“我”；
    句首“他/她”（不含他们/她们）→“我”，如“他也不会怕”→“我也不会怕”。
    句中指别人的“他”不动，避免误伤。
    """
    answer = answer.replace("我是丰羽", _PLACEHOLDER_SELF)
    answer = answer.replace("王丰羽", "我")
    answer = _re.sub(r"丰羽", "我", answer)
    answer = _re.sub(r"(^|[。！？\n，,、；;：:\s])她(?!们)", lambda m: m.group(1) + "我", answer)
    answer = _re.sub(r"(^|[。！？\n，,、；;：:\s])他(?!们)", lambda m: m.group(1) + "我", answer)
    answer = answer.replace(_PLACEHOLDER_SELF, "我是丰羽")
    answer = _re.sub(r"王我", "我", answer)
    answer = _re.sub(r"是我，我", "是我", answer)
    answer = _re.sub(r"我，我", "我", answer)
    answer = _re.sub(r"我我+", "我", answer)
    return answer.strip()


def strip_meta(answer: str) -> str:
    """第三道出库闸：无论 prompt 规则是否被模型遵守，元话术一律剥离。"""
    for pat in _META_PATTERNS:
        answer = pat.sub("", answer)
    return answer.strip()

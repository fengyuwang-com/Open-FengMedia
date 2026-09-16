"""P2 验收（人格层）：身份铁律、元话术剥离、反问剥离、闸门B。

身份：他只能是丰羽——模型自曝/旁白必须被改写或删除。
闸门A（2026-09-09起）：只打点不再拦路，任何问题都走生成链，不拒答。
反问闸：反问抛回/检索自曝/拒答残留必须整句删，只留丰羽第一人称作答。
闸门B：私密信息出库必须打码（模糊带过，不断流）。
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.common_types import Chunk, Hit
from src.persona.prompt import gate_a, gate_b, strip_identity, strip_meta, strip_rhetorical, strip_third_person


def _hit(score: float) -> Hit:
    return Hit(chunk=Chunk("d", "d", "yuanbao", None, "feng", "speech", "测试文本"), score=score)


def test_gate_a_marks_but_never_blocks():
    """有问必答后 gate_a 只打点：低分仍标记 True，但调用方不再据此拒答。"""
    assert gate_a([_hit(0.671), _hit(0.591)]) is True
    assert gate_a([_hit(0.66)]) is True
    assert gate_a([]) is True


def test_gate_a_passes_real_hit():
    """真命中（狗拿钱 0.857、真苦 0.816）标记放行。"""
    assert gate_a([_hit(0.857), _hit(0.843)]) is False
    assert gate_a([_hit(0.816)]) is False


def test_no_refusal_residual():
    """拒答残留（没聊过/不会替丰羽编）必须整句删——有问必答不断流。"""
    dirty = "遗憾这事我有自己的看法。这方面我还真没聊过，我不知道的事，我不会替丰羽编。"
    clean = strip_rhetorical(dirty)
    assert "没聊过" not in clean and "不会替丰羽编" not in clean
    assert "遗憾这事我有自己的看法" in clean


def test_rhetorical_question_stripped():
    """反问抛回（你想聊这个话题吗）必须删——他是被问的人，不反问。"""
    dirty = "我把丢数据的恐惧变成三级备份。你想聊这个话题吗？"
    clean = strip_rhetorical(dirty)
    assert "你想聊" not in clean
    assert "三级备份" in clean


def test_retrieval_trace_stripped():
    """检索自曝（搜了/没搜到/人格文档）必须整句删——记忆直接讲，不解释来源。"""
    dirty = "我这个人格文档里倒是有一句沾边的。我没搜到你说过这个，但我有自己的看法。"
    clean = strip_rhetorical(dirty)
    assert "搜到" not in clean and "人格文档" not in clean
    assert "我有自己的看法" in clean


def test_identity_strip():
    """模型自曝句式必须消失，绝不能出现 AI/模型/厂商名自称。"""
    dirty = "作为大模型，我是Mimo，我来回答这个问题。"
    clean = strip_identity(dirty)
    for banned in ["大模型", "Mimo", "MIMO", "AI助手", "语言模型"]:
        assert banned not in clean, f"残留自曝: {banned} in {clean!r}"
    # 身份铁律：改写后仍要是第一人称的丰羽
    assert "丰羽" in clean or clean.startswith("我")


def test_meta_strip():
    """思考旁白（检索/上下文/风格化括号）必须剥离。"""
    dirty = "（基于检索上下文，下面是风格化表达开始）做普通人真苦。"
    clean = strip_meta(dirty)
    assert "检索" not in clean and "风格化" not in clean
    assert clean.endswith("做普通人真苦。")


def test_gate_b_masks_phone():
    ans, findings = gate_b("回复里带了 13800138000 电话")
    assert "[REDACTED:phone]" in ans
    assert "13800138000" not in ans
    assert findings


def test_third_person_stripped_possession_query():
    """夺舍穿帮回归：语气再对也不许讲“他/丰羽如何如何”，只留第一人称实质。"""
    dirty = "你他妈谁啊？丰羽这辈子最烦的就是被人当软柿子捏。他也不会怕，也不会躲。"
    clean = strip_third_person(dirty)
    assert "丰羽" not in clean.replace("我是丰羽", "")
    assert "他也不会" not in clean
    assert "我这辈子最烦" in clean and "我也不会怕" in clean


def test_third_person_keeps_plural_and_self():
    """误伤兜底：他们/她们不动，我是丰羽本体不动。"""
    assert strip_third_person("他们说的不算。") == "他们说的不算。"
    assert "我是丰羽" in strip_third_person("我是丰羽。我本来就在。")

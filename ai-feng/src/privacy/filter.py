"""私密过滤器：纯规则，无模型依赖（docs/02 §3、docs/04）。

两道闸：索引前 sanitize() 整块剔除；检索出库时 mask() 打码放行。
"""
import re
from dataclasses import dataclass

PATTERNS: list[tuple[str, re.Pattern]] = [
    # 注：中文属 \w，\b 在"是110101..."处不成立，故用数字环视
    ("id_card", re.compile(r"(?<![\dXx])\d{6}(?:19|20)\d{2}(?:0[1-9]|1[0-2])(?:0[1-9]|[12]\d|3[01])\d{3}[\dXx](?![\dXx])")),
    ("bank_card", re.compile(r"(?<!\d)\d{16,19}(?!\d)")),
    ("phone", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("money", re.compile(r"[¥￥]\s*\d[\d,，.]*|\b\d[\d,，.]*\s*(?:万元|万块|块钱)")),
    ("credential", re.compile(r"(?i)(?:password|passwd|token|api[_-]?key|secret)\s*[:=]\s*\S+")),
    ("private_key", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("address", re.compile(r"\d{1,4}\s*(?:号|栋|幢|单元|室)")),
    ("health", re.compile(r"(?:确诊|体检报告|血糖|血压|用药|处方)")),
]


@dataclass
class Finding:
    kind: str
    excerpt: str


def sanitize(text: str) -> tuple[str, list[Finding]]:
    """返回 (是否干净的文本, 命中清单)。命中任一规则即视为不干净——由调用方决定剔除整块。"""
    findings = []
    for kind, pat in PATTERNS:
        for m in pat.finditer(text):
            findings.append(Finding(kind, m.group(0)[:40]))
    return ("" if findings else text), findings


def mask(text: str) -> tuple[str, list[Finding]]:
    """出库闸：命中片段打码为 [REDACTED:kind]，文本继续可用。"""
    findings = []
    for kind, pat in PATTERNS:
        text, n = pat.subn(f"[REDACTED:{kind}]", text)
        findings += [Finding(kind, f"x{n}")] if n else []
    return text, findings

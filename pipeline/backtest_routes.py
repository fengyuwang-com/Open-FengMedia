# -*- coding: utf-8 -*-
"""SoHigh D5 回测：用 10-ROUTES精读标注.md 的 A/B 级篇目验证 route_checker。

流程：
  1. 解析 docs/09-开源生态/10-ROUTES精读标注.md 的表格行（| 优先级 | 相对路径 | ...），
     取 A/B 级篇目及其 Route（按小节标题 r1..r6）；
  2. 每篇取 article.md 开头 200 字（去元数据行）跑 route_checker.check；
  3. 统计钩子特征命中率（hook_pass，>=1 特征）与禁用语误报情况，总体 >=60% 达标；
  4. 输出 markdown 报告 docs/09-开源生态/11-Route检查器回测报告.md。

CLI: python pipeline/backtest_routes.py
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from route_checker import check, clean_text, load_routes

PROJECT_ROOT = Path(__file__).resolve().parent.parent
ANNOTATION_MD = PROJECT_ROOT / "docs" / "09-开源生态" / "10-ROUTES精读标注.md"
ARTICLES_ROOT = PROJECT_ROOT / "docs" / "09-开源生态" / "05-awesome-x-articles"
REPORT_MD = PROJECT_ROOT / "docs" / "09-开源生态" / "11-Route检查器回测报告.md"
LEAD_CHARS = 200          # 回测取开头字数
PASS_LINE = 60.0          # 总体达标线（%）


def parse_annotation():
    """返回 [(route_id, relpath, priority), ...]，只含 A/B 级。"""
    entries = []
    current_route = None
    for line in ANNOTATION_MD.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^##\s+r([1-6])\s", line.strip())
        if m:
            current_route = f"r{m.group(1)}"
            continue
        if current_route and line.strip().startswith("|"):
            cells = [c.strip() for c in line.strip().strip("|").split("|")]
            if len(cells) >= 3 and cells[0] in ("A", "B"):
                entries.append((current_route, cells[1], cells[0]))
    return entries


def article_text(relpath):
    p = ARTICLES_ROOT / relpath / "article.md"
    if not p.exists():
        # 引号等标点在标注表与实际目录间可能不一致，用尾部 --<id> 兜底匹配
        m = re.match(r"^(.*)--(\d+)$", relpath.replace("\\", "/"))
        if m:
            full, aid = m.group(1), m.group(2)
            parent = ARTICLES_ROOT / full.rsplit("/", 1)[0]
            if parent.is_dir():
                cand = [d for d in parent.iterdir() if d.name.endswith("--" + aid)]
                if len(cand) == 1:
                    p = cand[0] / "article.md"
    if not p.exists():
        return None, p
    text = p.read_text(encoding="utf-8")
    return clean_text(text)[:LEAD_CHARS], p


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    entries = parse_annotation()
    routes = load_routes()
    route_map = {rid.split("_")[0]: rid for rid in routes}  # r1 -> r1_money
    print(f"解析到 A/B 级篇目 {len(entries)} 篇")

    per_route_total = defaultdict(int)
    per_route_hit = defaultdict(int)
    failures = []
    banned_flags = []
    missing = []

    for route_id, relpath, prio in entries:
        lead, p = article_text(relpath)
        if lead is None:
            missing.append((route_id, relpath))
            continue
        result = check(lead, route_map.get(route_id, route_id), routes=routes)
        sig = result["signals"]
        per_route_total[route_id] += 1
        if sig["hook_pass"]:
            per_route_hit[route_id] += 1
        else:
            failures.append({
                "route": route_id, "path": relpath, "priority": prio,
                "hook_zone": sig["hook_zone"],
                "generic": sig["generic_hits"], "markers": sig["hook_marker_hits"],
            })
        if sig["banned_hits"]:
            banned_flags.append({"route": route_id, "path": relpath, "banned": sig["banned_hits"]})

    total = sum(per_route_total.values())
    hits = sum(per_route_hit.values())
    overall = hits / total * 100 if total else 0.0
    passed = overall >= PASS_LINE

    lines = [
        "# Route 检查器回测报告（SoHigh D5）",
        "",
        "> 生成：`python pipeline/backtest_routes.py`；语料：`10-ROUTES精读标注.md` A/B 级篇目开头 200 字。",
        f"> 达标线：总体钩子特征命中率 ≥ {PASS_LINE:.0f}%。",
        "",
        "## 总体结果",
        "",
        f"- 篇目总数：{total}（缺 article.md：{len(missing)}）",
        f"- 钩子特征命中：{hits}/{total} = **{overall:.1f}%** → {'✅ 达标' if passed else '❌ 未达标'}",
        f"- 禁用语误报（banned 命中）：{len(banned_flags)} 篇",
        "",
        "## 分 Route 命中率",
        "",
        "| Route | 命中/总数 | 命中率 |",
        "| --- | --- | --- |",
    ]
    for rid in sorted(per_route_total):
        t, h = per_route_total[rid], per_route_hit[rid]
        lines.append(f"| {rid} | {h}/{t} | {h / t * 100:.0f}% |")

    lines += ["", "## 失败案例清单（钩子未命中）", ""]
    if failures:
        lines.append("| Route | 优先级 | 路径 | 钩子区前 60 字 | 原因 |")
        lines.append("| --- | --- | --- | --- | --- |")
        for f in failures:
            reason_bits = [k for k, v in f["generic"].items() if v]
            reason = "命中通用类: " + ",".join(reason_bits) if reason_bits else "四类通用信号全未命中，marker 也未命中"
            snippet = f["hook_zone"][:40].replace("|", "，")
            lines.append(f"| {f['route']} | {f['priority']} | {f['path'][:60]}… | {snippet}… | {reason} |")
    else:
        lines.append("无。")

    if banned_flags:
        lines += ["", "## 禁用语命中明细", ""]
        for b in banned_flags:
            lines.append(f"- {b['route']} `{b['path'][:70]}`：命中 {b['banned']}")

    lines += ["", "## 调参建议", ""]
    if not passed:
        lines.append("- 总体未达标：优先给失败案例补 hook_markers 特征词（写入 routes.yaml 后重跑本脚本）。")
    lines.append("- 失败案例集中在哪类信号缺失，就往对应 Route 的 hook_markers 补正则片段；")
    lines.append("- 禁用语若出现误报，优先怀疑是正文转述而非真违规，可考虑只在标题+前 200 字内查 banned；")
    lines.append("- hook_zone 取 cleaned 前 60 字（已剔除 @作者/图片行，保留标题行），标题也是钩子的一部分。")

    REPORT_MD.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(json.dumps({
        "total": total, "hook_hits": hits, "overall_pct": round(overall, 1),
        "passed": passed, "banned_flagged": len(banned_flags), "missing": len(missing),
        "per_route": {k: f"{per_route_hit[k]}/{per_route_total[k]}" for k in sorted(per_route_total)},
    }, ensure_ascii=False))
    print(f"报告已写入: {REPORT_MD}")


if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""生成 2026-09-06_零预期最赚 deck 的 7 个页面块（复用古话经济学骨架）。"""
import io, sys
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")

P = r"C~/FengMedia/projects/2026-09-06_零预期最赚/ppt/index.html"
s = open(P, encoding="utf-8").read()
start = s.index('<div id="deck">') + len('<div id="deck">')
end = s.index('</div>\n\n<div id="nav">')

SECTIONS = open(r"C~/FengMedia/tools/_deck_sections_v71.html", encoding="utf-8").read()
s = s[:start] + SECTIONS + s[end:]
s = s.replace("中国古话里藏着诺奖级经济学 · 丰林", "零预期，才是最赚的玩法 · 丰林")
open(P, "w", encoding="utf-8").write(s)
print("deck pages:", s.count('<section class="slide'))

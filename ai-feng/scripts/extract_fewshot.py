"""抽取说话风格 few-shot 候选（docs/03 §4）。

启发式：丰羽短发言（20-90字），含追问/类比/"问题是"特征。
产出 assets/fewshot.json（gitignore，需丰羽终审后启用）。
"""
import json
import random
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.ingest.parser import iter_domain
from src.paths import resolve_domain

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets" / "fewshot.json"
FEATURES = re.compile(r"问题是|就像|好比|为什么|？$|难道|本质|说白了")


def main(total=60, seed=7):
    from src.privacy.filter import sanitize
    cands = set()
    for doc in iter_domain("yuanbao", resolve_domain("yuanbao")):
        for t in doc.turns:
            if t.speaker != "feng":
                continue
            text = t.text.strip().splitlines()[0].strip()  # 多行发言取首句
            if not (15 <= len(text) <= 90):
                continue
            if FEATURES.search(text):
                clean, findings = sanitize(t.text)
                if clean:
                    cands.add(clean.strip())
    random.seed(seed)
    picked = random.sample(sorted(cands), min(total, len(cands)))
    OUT.write_text(json.dumps(picked, ensure_ascii=False, indent=1), "utf-8")
    print(f"候选 {len(picked)} 条 → {OUT}（人工终审后保留 20 条）")


if __name__ == "__main__":
    main()

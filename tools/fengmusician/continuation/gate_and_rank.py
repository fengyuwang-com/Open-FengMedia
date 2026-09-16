# -*- coding: utf-8 -*-
"""Gate all AMT-continuation MIDIs with the (read-only) v3 quality gate, emit
gate_results.json + a ranking markdown, and print the list of passers.
"""
import os, sys, json, glob, time
FENG = r"~/FengMedia/fengmusician"
sys.path.insert(0, FENG)
import quality_gate_v3 as QG

BATCH = os.path.join(FENG, "continuation", "amt_batch")
OUT_JSON = os.path.join(FENG, "continuation", "gate_results.json")
OUT_MD = os.path.join(FENG, "continuation", "ranking.md")

mids = sorted(glob.glob(os.path.join(BATCH, "amt*.mid")))
results = []
for p in mids:
    try:
        r = QG.evaluate(p)
    except Exception as e:
        r = {"file": p.replace("\\", "/"), "error": repr(e), "pass": False}
    results.append(r)
    print(os.path.basename(p), "->", "PASS" if r.get("pass") else
          "fail(km=%s ft=%s cad=%s tri=%s)" % (
              r.get("key_match"), r.get("final_tonic"), r.get("mid_cadences"),
              r.get("trigram_ratio")), file=sys.stderr, flush=True)

npass = sum(1 for r in results if r.get("pass"))
payload = {
    "engine": "Anticipatory Music Transformer (stanford-crfm/music-medium-800k, Apache-2.0)",
    "method": "theme-conditioned continuation: real Bach first-4-bars as retained prompt",
    "params": {"top_p": 0.98, "n_pieces": len(results), "themes": 10, "seed0": 20260952},
    "gate": "quality_gate_v3 (key_match AND final_tonic AND mid_cadences>=1 AND trigram_ratio>=0.45)",
    "generated": time.strftime("%Y-%m-%d %H:%M:%S"),
    "pass_count": npass, "total": len(results),
    "results": results,
}
with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(payload, f, indent=2, ensure_ascii=False)

# ranking: passers first, then by trigram_ratio desc
order = sorted(results, key=lambda r: (not r.get("pass"), -(r.get("trigram_ratio") or 0)))
with open(OUT_MD, "w", encoding="utf-8") as f:
    f.write("# Continuation batch — quality_gate_v3 ranking\n\n")
    f.write("Engine: AMT theme-conditioned continuation. Pass **%d/%d**.\n\n" % (npass, len(results)))
    f.write("Gate = key_match AND final_tonic AND mid_cadences>=1 AND trigram_ratio>=0.45.\n\n")
    f.write("| # | file | pass | key_match | final_tonic | cadences | trigram | analyzed_key |\n")
    f.write("|---|------|------|-----------|-------------|----------|---------|--------------|\n")
    for i, r in enumerate(order):
        f.write("| %d | %s | %s | %s | %s | %s | %s | %s |\n" % (
            i+1, os.path.basename(str(r.get("file", "")))[:18],
            "PASS" if r.get("pass") else "fail",
            r.get("key_match"), r.get("final_tonic"), r.get("mid_cadences"),
            r.get("trigram_ratio"), r.get("analyzed_key", "")))
    f.write("\nPassers: " + ", ".join(os.path.basename(str(r['file'])) for r in results if r.get("pass")) + "\n")

print("PASS %d/%d" % (npass, len(results)))
print("JSON:", OUT_JSON)
print("MD:", OUT_MD)

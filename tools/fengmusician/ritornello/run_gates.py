# -*- coding: utf-8 -*-
"""CPU gate runner: for every built ritornello piece, run BOTH gates --
ritornello_check (hard: theme_recur >= 4) and quality_gate_v3 (read-only,
unmodified) -- and record exact numbers in gates.json.
quality_gate_v3.py is imported as-is; nothing is weakened here."""
import os, sys, json

FENG = r"~/FengMedia/fengmusician"
sys.path.insert(0, FENG)
WORK = os.path.join(FENG, "ritornello")

import ritornello_check as RC
import quality_gate_v3 as QG

def main():
    plan = json.load(open(os.path.join(WORK, "plan.json"), encoding="utf-8"))
    rows = []
    for piece in plan["pieces"]:
        name = piece["name"]
        mid = os.path.join(WORK, "pieces", name + ".mid")
        if not os.path.exists(mid):
            continue
        theme_mid = os.path.join(WORK, "prompts", piece["theme"] + "_R.mid")
        meta = json.load(open(os.path.join(WORK, "pieces", name + "_meta.json"),
                              encoding="utf-8"))
        rc = RC.check(mid, theme_mid)
        # correct bar numbers to the SOURCE bar length (3/4 pieces included)
        spq, bpq = rc["sec_per_q"], meta["bpq"]
        for o in rc["occurrences"]:
            o["bar"] = int(round(o["start_s"] / (spq * bpq))) + 1
        v3 = QG.evaluate(mid)
        fails = []
        if not v3.get("key_match"):   fails.append("key_match")
        if not v3.get("final_tonic"): fails.append("final_tonic")
        if v3.get("mid_cadences", 0) < 1: fails.append("mid_cadences=%s" % v3.get("mid_cadences"))
        tr = v3.get("trigram_ratio")
        if tr is None or tr < 0.45: fails.append("trigram=%s" % tr)
        rows.append({
            "piece": name, "theme": piece["theme"], "key": meta["key"],
            "total_sec": meta["total_sec"],
            "theme_recur": rc["theme_recur"], "recur_pass": rc["pass"],
            "occurrences": [{"t": round(o["start_s"], 2), "bar": o["bar"],
                             "trans": o["transposition"], "sim": round(o["similarity"], 3)}
                            for o in rc["occurrences"]],
            "v3_pass": bool(v3.get("pass")), "v3_fails": fails,
            "v3": {k: v3.get(k) for k in ("analyzed_key", "key_match", "final_tonic",
                                          "mid_cadences", "trigram_ratio", "n_notes",
                                          "range_semitones", "phrase_ends_checked")},
            "strict_pass": bool(rc["pass"] and v3.get("pass")),
        })
        print("%-14s recur=%d %s v3=%s %s total=%.1fs" % (
            name, rc["theme_recur"], "PASS" if rc["pass"] else "FAIL",
            "PASS" if v3.get("pass") else "fail " + ",".join(fails),
            "STRICT" if (rc["pass"] and v3.get("pass")) else "",
            meta["total_sec"]), flush=True)
    out = os.path.join(WORK, "gates.json")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(rows, f, indent=2, ensure_ascii=False)
    n = sum(1 for r in rows if r["strict_pass"])
    print("gates: %d/%d strict passers (recur>=4 AND v3) -> %s" % (n, len(rows), out))

if __name__ == "__main__":
    main()

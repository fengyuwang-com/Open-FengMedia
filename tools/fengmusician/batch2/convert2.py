# -*- coding: utf-8 -*-
"""Batch2 step 3: convert ALL ABC -> MIDI (music21 makeMeasures + expandRepeats)."""
import os, sys, json
from music21 import converter

ABC_DIR = r"~/FengMedia/fengmusician/notagen/batch2"
results = {}
files = sorted(f for f in os.listdir(ABC_DIR) if f.endswith(".abc"))
for fn in files:
    src = os.path.join(ABC_DIR, fn)
    dst = os.path.join(ABC_DIR, fn.replace(".abc", ".mid"))
    try:
        piece = converter.parse(src, format='abc').makeMeasures()
        try:
            piece = piece.expandRepeats()
        except Exception:
            pass
        piece.write('midi', fp=dst)
        results[fn] = {"midi": dst, "ok": True, "size": os.path.getsize(dst)}
        print("OK %s -> %s (%d bytes)" % (fn, dst, os.path.getsize(dst)), flush=True)
    except Exception as e:
        results[fn] = {"ok": False, "error": repr(e)}
        print("FAIL %s: %r" % (fn, e), flush=True)

with open(os.path.join(ABC_DIR, "midi_convert.json"), "w", encoding="utf-8") as f:
    json.dump(results, f, indent=2, ensure_ascii=False)
n_ok = sum(1 for r in results.values() if r["ok"])
print("DONE %d/%d converted" % (n_ok, len(results)), flush=True)

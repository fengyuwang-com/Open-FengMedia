# -*- coding: utf-8 -*-
"""Extract the first N bars (real Bach, all voices) of a chorale MIDI as a
theme seed, written to a standalone MIDI.  Used by both AMT and NotaGen lines.
"""
import os, sys
from music21 import converter

SRC_DIR = r"~/FengMedia/fengmusician/scores"

def extract_theme(src_mid, out_mid, n_bars=4):
    piece = converter.parse(src_mid)
    try:
        piece = piece.makeMeasures()
    except Exception:
        pass
    # keep all voices, clip to first n_bars
    theme = piece.measures(1, n_bars)
    # drop empty measures at the tail if any
    theme.write('midi', fp=out_mid)
    return out_mid

if __name__ == '__main__':
    src = sys.argv[1]
    out = sys.argv[2]
    nb = int(sys.argv[3]) if len(sys.argv) > 3 else 4
    if not os.path.isabs(src):
        src = os.path.join(SRC_DIR, src)
    extract_theme(src, out, nb)
    print("wrote", out, os.path.getsize(out), "bytes")

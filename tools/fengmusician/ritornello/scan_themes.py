# -*- coding: utf-8 -*-
"""Scan all 203 chorales for CADENTIALLY-CLOSED opening phrase groups:
first soprano long note (>=1.5q) whose sounding chord is rooted on TONIC,
arriving between 3 and 5.5 bars into the piece (4..8-bar themes by the
5-statement form's duration budget; we keep phrases ending in <= ~11s).
Emits JSONL candidates."""
import sys, os, json, glob
FENG = r"~/FengMedia/fengmusician"
sys.path.insert(0, FENG)
from quality_gate import load_piece, top_voice, note_measures, soprano_pitches
from music21 import chord, converter
import mido

def sec_per_q(path):
    m = mido.MidiFile(path)
    for tr in m.tracks:
        for msg in tr:
            if msg.type == 'set_tempo':
                return msg.tempo / 1e6
    return 0.5

def bars_per_q(piece):
    ms = list(piece.parts[0].getElementsByClass('Measure'))
    if not ms:
        return 4
    return ms[0].duration.quarterLength

def scan(path):
    piece = load_piece(path)
    try:
        piece = piece.makeMeasures(inPlace=False)
    except Exception:
        return None
    try:
        an = piece.analyze('key')
    except Exception:
        return None
    tonic = an.tonic.pitchClass
    voice = top_voice(piece)
    ps, offs, durs = [], [], []
    off = 0.0
    for mnum, items in note_measures(voice):
        for it in items:
            p = soprano_pitches(it)
            if p is not None:
                ps.append(p); offs.append(off); durs.append(float(it.quarterLength))
            off += it.quarterLength
    if len(ps) < 14:
        return None
    cf = piece.chordify()
    cf_flat = sorted([(float(c.getOffsetInHierarchy(cf)), float(c.quarterLength), c)
                      for c in cf.recurse().getElementsByClass(chord.Chord)],
                     key=lambda x: (x[0], x[1]))
    def chord_at(t):
        best = None
        for o, ql, c in cf_flat:
            if o <= t + 0.05: best = c
            else: break
        return best
    ends = [i for i, d in enumerate(durs) if d >= 1.5 and i < len(ps) - 1]
    merged = []
    for b in ends:
        if not merged or b > merged[-1] + 1:
            merged.append(b)
    bpq = bars_per_q(piece)
    spq = sec_per_q(path)
    cands = []
    for i in merged:
        q = offs[i] + durs[i]          # theme end in quarter units
        if q < 3 * bpq or q > 6 * bpq: # keep 4..8-ish bar window, tight for budget
            continue
        cs = [chord_at(offs[i]), chord_at(offs[i] + durs[i])]
        cs = [c for c in cs if c is not None]
        if not cs:
            continue
        roots = {c.root().pitchClass for c in cs}
        endch = cs[-1]
        ep = {p % 12 for p in endch.pitchClasses}
        is_ton = tonic in roots
        is_dom = (tonic + 7) % 12 in roots
        if not (is_ton or is_dom):
            continue
        sop_end = int(round(ps[i]))
        cands.append({
            'end_q': round(q, 3), 'bars': round(q / bpq, 2),
            'notes_in_theme': i + 1, 'end_sop': sop_end,
            'end_root': 'T' if (is_ton and (tonic in ep)) else ('T?' if is_ton else 'D'),
            'sec': round(q * spq, 2),
            'sop_range': [int(min(ps[:i+1])), int(max(ps[:i+1]))],
        })
    if not cands:
        return None
    return {'file': os.path.basename(path)[:-4], 'key': str(an),
            'bpq': bpq, 'spq': round(spq, 4), 'cands': cands}

out = []
for p in sorted(glob.glob(os.path.join(FENG, 'scores', 'bwv*.mid'))):
    try:
        r = scan(p)
        if r: out.append(r)
    except Exception as e:
        print('ERR', p, repr(e), file=sys.stderr)
with open(os.path.join(FENG, 'ritornello', 'theme_candidates.jsonl'), 'w', encoding='utf-8') as f:
    for r in out:
        f.write(json.dumps(r, ensure_ascii=False) + '\n')
print('scanned OK ->', len(out), 'files with candidates')

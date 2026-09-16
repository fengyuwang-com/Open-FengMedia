# -*- coding: utf-8 -*-
"""Phrase/cadence probe: does dur>=1.5 (fermata-style long note) detect Bach phrases?"""
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quality_gate import load_piece, top_voice, note_measures, soprano_pitches, KMAP, header_key_of_abc
from music21 import chord, pitch as m21pitch


def run(path):
    piece = load_piece(path)
    try:
        piece = piece.makeMeasures(inPlace=False)
    except Exception:
        pass
    voice = top_voice(piece)
    ps, offs, durs = [], [], []
    off = 0.0
    for mnum, items in note_measures(voice):
        for it in items:
            p = soprano_pitches(it)
            if p is not None:
                ps.append(p); offs.append(off); durs.append(float(it.quarterLength))
            off += it.quarterLength
    if len(ps) < 12:
        return None
    # phrase ends: long note >=1.5 beats or (next event gap implies rest handled implicitly)
    ends = [i for i, d in enumerate(durs) if d >= 1.5]
    merged = []
    for b in ends:
        if not merged or b > merged[-1] + 1:
            merged.append(b)
    # interior phrase ends exclude the final note of the piece
    interior = [b for b in merged if b < len(ps) - 1]
    tonic_pc = None
    analyzed = piece.analyze('key')
    tonic_pc = analyzed.tonic.pitchClass
    if path.lower().endswith('.abc') and KMAP.get(header_key_of_abc(path)):
        tonic_pc = m21pitch.Pitch(KMAP[header_key_of_abc(path)]).pitchClass
    cf = piece.chordify()
    cf_flat = []
    for c in cf.recurse().getElementsByClass(chord.Chord):
        try:
            cf_flat.append((float(c.getOffsetInHierarchy(cf)), float(c.quarterLength), c))
        except Exception:
            pass
    cf_flat.sort()
    def chord_sounding(t):
        best = None
        for o, ql, c in cf_flat:
            if o <= t + 0.05:
                best = c
            elif o > t + 0.05:
                break
        return best
    n_dt = 0
    checked = 0
    for i in interior[-12:]:
        # harmony at start AND end of the phrase-final note: cadential chord may
        # coincide with either boundary of the fermata note
        cs = [chord_sounding(offs[i]), chord_sounding(offs[i] + durs[i])]
        cs = [c for c in cs if c is not None]
        if not cs:
            continue
        checked += 1
        if any(c.root().pitchClass in (tonic_pc, (tonic_pc + 7) % 12) for c in cs):
            n_dt += 1
    return {'file': path.replace('\\', '/'), 'n_phrase_ends': len(merged),
            'n_interior': len(interior), 'checked': checked, 'dom_ton': n_dt}


paths = sorted(glob.glob('~/FengMedia/fengmusician/scores/bwv*.mid'))
paths += sorted(glob.glob('~/FengMedia/fengmusician/output/notagen/batch/gen*.abc'))
paths += sorted(glob.glob('~/FengMedia/fengmusician/notagen/batch2/gen*.abc'))
with open('~/FengMedia/fengmusician/phrase_probe.jsonl', 'w', encoding='utf-8') as out:
    for p in paths:
        try:
            r = run(p)
            if r:
                r['set'] = 'BACH' if '/scores/' in p.replace('\\', '/') else 'AI'
                out.write(json.dumps(r) + '\n')
        except Exception as e:
            print('ERR', p, repr(e))
print('done')

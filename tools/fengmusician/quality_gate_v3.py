# -*- coding: utf-8 -*-
"""Quality gate v3 for the FengMedia musician pipeline (Bach-baseline calibrated).

Calibration (2026-09-12, full-corpus run over all 203 scores/bwv*.mid):
  Bach full-pass 70.4% (143/203); threshold set chosen so >=70% of real Bach
  chorales pass while AI note-soup stays <=25% (measured 2026-09-12: see
  quality_report_v3.md).

Checks (all top-voice melody + chordified harmony, music21):
  1. key_match       : analyzed key vs ABC K: header (or opening-8-measure key
                       for MIDI, relative maj/min allowed).  [kept from v2]
  2. final_tonic     : final chord of last 2 measures is a tonic triad
                       (root=tonic, third present, fifth present or implied). [kept]
  3. mid_cadences_v3 : interior phrase endings = soprano notes >=1.5 beats
                       (fermata-style long note; the 203-corpus MIDI encodes
                       phrase ends as long notes, NOT rests), harmony at the
                       start or end of that note rooted on tonic or dominant.
                       Require >=1 such cadence.  [replaces v2 rest-based bug]
  4. anti_soup       : distinct 3-note pitch-class-interval families / total
                       3-grams >= 0.45 (Bach corpus 10th pct = 0.53; AI note-soup
                       literally copies runs -> ratio ~0.2).  [new]
  5. motif recurrence: whole-theme recurrence >=3 was DROPPED (0/203 Bach);
                       fragment recurrence also fails (AI copies runs and scores
                       HIGHER than Bach on any recurrence metric).  Recurrence is
                       reported as diagnostics only, not a gate.

Diagnostics reported but not gating: longest_repeat, frag_return_var,
range_semitones, n_notes, n_phrase_ends.

CLI: python quality_gate_v3.py <file.mid|file.abc>   -> JSON, exit 0 iff pass
Batch: python quality_gate_v3.py --batch <out.jsonl> <paths...>
"""
import sys, os, re, json

from music21 import converter, chord, note, key as m21key, pitch as m21pitch
from quality_gate import (load_piece, top_voice, note_measures, soprano_pitches,
                          header_key_of_abc, KMAP)

TRIGRAM_MIN = 0.45
PHRASE_END_MIN_QL = 1.5   # beats; fermata-style long note
MIN_MID_CADENCES = 1


def melody(voice):
    ps, offs, durs = [], [], []
    off = 0.0
    for mnum, items in note_measures(voice):
        for it in items:
            p = soprano_pitches(it)
            if p is not None:
                ps.append(p); offs.append(off); durs.append(float(it.quarterLength))
            off += it.quarterLength
    return ps, offs, durs


def key_match(piece, path, analyzed):
    tonic = analyzed.tonicPitchNameWithCase
    if path.lower().endswith('.abc'):
        hk = header_key_of_abc(path)
        expect = KMAP.get(hk)
        return bool(expect is not None and tonic == expect)
    ms = list(piece.parts[0].getElementsByClass('Measure')) if piece.parts else []
    head = piece.measures(1, 8) if ms else piece
    try:
        opening = head.analyze('key')
    except Exception:
        return False
    if opening.tonicPitchNameWithCase == tonic:
        return True
    return (opening.mode != analyzed.mode and
            (opening.tonic.pitchClass - analyzed.tonic.pitchClass) % 12 in (3, 9))


def tonic_pc_of(piece, path, analyzed):
    if path.lower().endswith('.abc'):
        hk = header_key_of_abc(path)
        if KMAP.get(hk):
            return m21pitch.Pitch(KMAP[hk]).pitchClass
    return analyzed.tonic.pitchClass


def final_tonic(ms_cf, tonic_pc):
    chords = [c for mm in ms_cf[-2:] for c in mm.recurse().getElementsByClass(chord.Chord)]
    if not chords:
        return False
    f = chords[-1]
    pcs = {p.pitchClass for p in f.pitches}
    return bool(f.root().pitchClass == tonic_pc and
                ((tonic_pc + 3) % 12 in pcs or (tonic_pc + 4) % 12 in pcs) and
                ((tonic_pc + 7) % 12 in pcs or len(pcs) <= 2))


def mid_cadences_v3(ps, offs, durs, cf_flat, tonic_pc):
    ends = [i for i, d in enumerate(durs) if d >= PHRASE_END_MIN_QL]
    merged = []
    for b in ends:
        if not merged or b > merged[-1] + 1:
            merged.append(b)
    interior = [b for b in merged if b < len(ps) - 1]
    checked = 0
    n_cad = 0
    for i in interior[-12:]:
        cs = []
        for t in (offs[i], offs[i] + durs[i]):
            best = None
            for o, ql, c in cf_flat:
                if o <= t + 0.05:
                    best = c
                elif o > t + 0.05:
                    break
            if best is not None:
                cs.append(best)
        if not cs:
            continue
        checked += 1
        if any(c.root().pitchClass in (tonic_pc, (tonic_pc + 7) % 12) for c in cs):
            n_cad += 1
    return n_cad, checked, len(interior)


def trigram_ratio(ps):
    pc_int = [int(round(ps[i + 1] - ps[i])) % 12 for i in range(len(ps) - 1)]
    tris = [tuple(pc_int[i:i + 3]) for i in range(len(pc_int) - 2)]
    return (len(set(tris)) / len(tris)) if tris else 0.0


def longest_repeat(ps):
    sint = [round(ps[i + 1] - ps[i]) for i in range(len(ps) - 1)]
    best = 0
    for L in range(3, len(sint) // 2 + 1):
        seen = set()
        for i in range(len(sint) - L + 1):
            t = tuple(sint[i:i + L])
            if t in seen:
                best = L
                break
            seen.add(t)
        if not best or best < L:
            break
    return best


def frag_return_var(ps, frag_n=8):
    """Opening-fragment (diagnostic only) restatements, >=70% interval match,
    any transposition."""
    frag_n = min(frag_n, len(ps) // 2)
    if frag_n < 5 or len(ps) <= frag_n:
        return 0
    ti = [ps[j + 1] - ps[j] for j in range(frag_n - 1)]
    rest = ps[frag_n:]
    count, i = 0, 0
    n = frag_n
    while i + n <= len(rest):
        w = rest[i:i + n]
        wi = [w[j + 1] - w[j] for j in range(len(w) - 1)]
        sim = sum(1 for a, b in zip(ti, wi) if abs(a - b) < 0.5) / len(ti)
        if sim >= 0.70:
            count += 1
            i += n
        else:
            i += 1
    return count


def evaluate(path):
    piece = load_piece(path)
    try:
        piece = piece.makeMeasures(inPlace=False)
    except Exception:
        pass
    analyzed = piece.analyze('key')
    res = {'file': path.replace('\\', '/'), 'analyzed_key': str(analyzed)}
    res['key_match'] = key_match(piece, path, analyzed)
    tonic_pc = tonic_pc_of(piece, path, analyzed)

    cf = piece.chordify()
    ms_cf = list(cf.recurse().getElementsByClass('Measure'))
    res['final_tonic'] = final_tonic(ms_cf, tonic_pc)

    voice = top_voice(piece)
    ps, offs, durs = melody(voice)
    if len(ps) < 12:
        res['error'] = 'too few melody notes'
        res['pass'] = False
        return res

    cf_flat = []
    for c in cf.recurse().getElementsByClass(chord.Chord):
        try:
            cf_flat.append((float(c.getOffsetInHierarchy(cf)), float(c.quarterLength), c))
        except Exception:
            pass
    cf_flat.sort(key=lambda x: (x[0], x[1]))
    n_cad, checked, n_interior = mid_cadences_v3(ps, offs, durs, cf_flat, tonic_pc)
    res['mid_cadences'] = n_cad
    res['phrase_ends_checked'] = checked
    res['n_interior_phrases'] = n_interior
    res['trigram_ratio'] = round(trigram_ratio(ps), 4)
    res['longest_repeat'] = longest_repeat(ps)
    res['frag_return_var'] = frag_return_var(ps)
    res['n_notes'] = len(ps)
    res['range_semitones'] = int(max(ps) - min(ps))

    res['pass'] = bool(res['key_match'] and res['final_tonic'] and
                       n_cad >= MIN_MID_CADENCES and
                       res['trigram_ratio'] >= TRIGRAM_MIN)
    return res


def main():
    args = sys.argv[1:]
    if args and args[0] == '--batch':
        out_path, paths = args[1], args[2:]
        with open(out_path, 'w', encoding='utf-8') as out:
            for p in paths:
                try:
                    r = evaluate(p)
                except Exception as e:
                    r = {'file': p.replace('\\', '/'), 'error': repr(e), 'pass': False}
                out.write(json.dumps(r, ensure_ascii=False) + '\n')
                out.flush()
                print(r.get('file'), '->', 'PASS' if r.get('pass') else 'fail', file=sys.stderr)
        return
    if not args:
        print('usage: python quality_gate_v3.py <file> | --batch out.jsonl <files...>', file=sys.stderr)
        sys.exit(2)
    try:
        res = evaluate(args[0])
    except Exception as e:
        print(json.dumps({'file': args[0], 'error': repr(e), 'pass': False}))
        sys.exit(2)
    print(json.dumps(res, ensure_ascii=False))
    sys.exit(0 if res['pass'] else 1)


if __name__ == '__main__':
    main()

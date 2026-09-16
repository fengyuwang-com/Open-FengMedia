# -*- coding: utf-8 -*-
"""v3 feature extraction for gate calibration.

Dumps one JSON line per piece with candidate structural metrics, so thresholds
can be calibrated against the 203-chorale Bach baseline.

Metrics:
  key_match, final_tonic        : kept from v2 (valid per prior calibration)
  n_phrases                     : melody phrases via long-note / rest boundaries
  phrase_end_dom_or_ton         : interior phrase ends landing on tonic/dominant harmony
  frag_return_exact             : opening 8-note fragment restated later, >=80% interval
                                  match, transposition <=2 semitones
  frag_return_free              : same but any transposition (interval-sequence match)
  frag_return_var               : >=70% interval match, any transposition (variation-tolerant)
  distinct_trigram_ratio        : distinct 3-note pc-interval families / total 3-grams
  longest_repeat                : longest exactly-repeated interval run (AI note-soup marker)
  step_ratio                    : melodic seconds / all intervals
  range_semitones, n_dur_types  : register/variety sanity stats
"""
import sys, os, json, glob
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from quality_gate import (load_piece, top_voice, note_measures, soprano_pitches,
                          header_key_of_abc, KMAP)
from music21 import chord, note, key as m21key, pitch as m21pitch

FRAG_N = 8          # opening fragment length in notes
MIN_FRAG = 5        # use fewer notes if phrase 1 is short


def intervals(ps):
    return [ps[i + 1] - ps[i] for i in range(len(ps) - 1)]


def melody_ps(voice):
    ps, offs, durs = [], [], []
    off = 0.0
    for mnum, items in note_measures(voice):
        for it in items:
            p = soprano_pitches(it)
            if p is not None:
                ps.append(p)
                offs.append(off)
                durs.append(it.quarterLength)
            off += it.quarterLength
    return ps, offs, durs


def frag_return(theme_int, rest_ps, sim_need, max_tp):
    """Count non-overlapping windows in rest matching theme interval sequence.
    Transposition = difference of first pitches; bounded by max_tp (None = free).
    Returns (count, best_similarity)."""
    n = len(theme_int) + 1
    if len(rest_ps) < n or len(theme_int) < MIN_FRAG - 1:
        return 0, 0.0
    count, best = 0, 0.0
    i = 0
    while i + n <= len(rest_ps):
        w = rest_ps[i:i + n]
        wi = [w[j + 1] - w[j] for j in range(len(w) - 1)]
        tp = w[0] - rest_start[0]
        same = sum(1 for a, b in zip(theme_int, wi) if abs(a - b) < 0.5)
        sim = same / len(theme_int)
        best = max(best, sim)
        if sim >= sim_need and (max_tp is None or abs(tp) <= max_tp + 0.5):
            count += 1
            i += n
        else:
            i += 1
    return count, best


def eval_piece(path):
    piece = load_piece(path)
    try:
        piece = piece.makeMeasures(inPlace=False)
    except Exception:
        pass
    analyzed = piece.analyze('key')
    res = {'file': os.path.basename(path).replace('\\', '/')}
    # key_match (from v2 logic, inlined)
    tonic = analyzed.tonicPitchNameWithCase
    if path.lower().endswith('.abc'):
        hk = header_key_of_abc(path)
        expect = KMAP.get(hk)
        res['key_match'] = bool(expect is not None and tonic == expect)
        res['header_key'] = hk
    else:
        ms = list(piece.parts[0].getElementsByClass('Measure')) if piece.parts else []
        head = piece.measures(1, 8) if ms else piece
        try:
            opening = head.analyze('key')
        except Exception:
            opening = analyzed
        res['key_match'] = bool(
            opening.tonicPitchNameWithCase == tonic or
            (opening.mode != analyzed.mode and
             (opening.tonic.pitchClass - analyzed.tonic.pitchClass) % 12 in (3, 9)))
        res['header_key'] = None
    res['analyzed_key'] = tonic

    tonic_pc = analyzed.tonic.pitchClass
    if path.lower().endswith('.abc') and KMAP.get(header_key_of_abc(path)):
        tonic_pc = m21pitch.Pitch(KMAP[header_key_of_abc(path)]).pitchClass

    # final tonic (v2 logic)
    cf = piece.chordify()
    ms_cf = list(cf.recurse().getElementsByClass('Measure'))
    chords_last = [c for mm in ms_cf[-2:] for c in mm.recurse().getElementsByClass(chord.Chord)]
    ft = False
    if chords_last:
        f = chords_last[-1]
        pcs = {p.pitchClass for p in f.pitches}
        ft = bool(f.root().pitchClass == tonic_pc and
                  ((tonic_pc + 3) % 12 in pcs or (tonic_pc + 4) % 12 in pcs) and
                  ((tonic_pc + 7) % 12 in pcs or len(pcs) <= 2))
    res['final_tonic'] = ft

    # melody
    voice = top_voice(piece)
    ps, offs, durs = melody_ps(voice)
    res['n_notes'] = len(ps)
    if len(ps) < 12:
        res['error'] = 'too few melody notes'
        return res
    mean_dur = sum(durs) / len(durs)

    # phrases: boundary = rest >=1 beat, or note duration >= 2*mean (phrase-final long note)
    bounds = []
    for i, d in enumerate(durs):
        if d >= 2 * mean_dur - 0.01:
            bounds.append(i)
    res['long_note_ends'] = len(bounds)
    # merge adjacent
    merged = []
    for b in bounds:
        if not merged or b > merged[-1] + 1:
            merged.append(b)
    phrases = []
    start = 0
    for b in merged:
        if b - start >= 3:
            phrases.append((start, b))
            start = b + 1
    if len(ps) - 1 - start >= 3:
        phrases.append((start, len(ps) - 1))
    res['n_phrases'] = len(phrases)

    # harmony at phrase ends: last chord whose offset range covers phrase-end offset
    # build flattened chord list from chordify with offsets
    cf_flat = []
    for c in cf.recurse().getElementsByClass(chord.Chord):
        try:
            cf_flat.append((c.getOffsetInHierarchy(cf), c.quarterLength, c))
        except Exception:
            pass
    def harmony_at(off):
        best = None
        for o, ql, c in cf_flat:
            if o <= off + 0.01 and o + ql > off - 0.01 or (o <= off + 0.01 and best is None):
                if o <= off + 0.01:
                    best = c
        return best
    dom_ok = 0
    interior_ends = []
    for (s, e) in phrases[:-1] if len(phrases) > 1 else []:
        interior_ends.append(e)
    checked = 0
    for e in interior_ends:
        c = harmony_at(offs[e] + durs[e])
        if c is None:
            continue
        checked += 1
        r = c.root().pitchClass
        if r in (tonic_pc, (tonic_pc + 7) % 12):
            dom_ok += 1
    res['phrase_ends_checked'] = checked
    res['phrase_end_dom_or_ton'] = dom_ok

    # opening fragment recurrence
    frag_n = min(FRAG_N, max(MIN_FRAG, (phrases[0][1] - phrases[0][0] + 1) if phrases else FRAG_N))
    frag_n = min(frag_n, len(ps) // 2)
    theme = ps[:frag_n]
    global rest_start
    rest_start = theme
    t_int = intervals(theme)
    rest = ps[frag_n:]
    cnt_tight, _ = frag_return(t_int, rest, 0.80, 2)
    cnt_free, _ = frag_return(t_int, rest, 0.80, None)
    cnt_var, _ = frag_return(t_int, rest, 0.70, None)
    res['frag_n'] = frag_n
    res['frag_return_exact'] = cnt_tight
    res['frag_return_free'] = cnt_free
    res['frag_return_var'] = cnt_var

    # trigram families (pc intervals)
    pc_int = [int(round(ps[i + 1] - ps[i])) % 12 for i in range(len(ps) - 1)]
    tris = [tuple(pc_int[i:i + 3]) for i in range(len(pc_int) - 2)]
    res['distinct_trigram_ratio'] = round(len(set(tris)) / len(tris), 4) if tris else 0
    # longest exactly repeated interval run (semitone intervals)
    sint = [round(x) for x in intervals(ps)]
    best = 0
    for L in range(3, len(sint) // 2 + 1):
        seen = {}
        found = False
        for i in range(len(sint) - L + 1):
            keyt = tuple(sint[i:i + L])
            if keyt in seen:
                found = True
                break
            seen[keyt] = i
        if found:
            best = L
        else:
            break
    res['longest_repeat'] = best
    # step ratio
    if sint:
        res['step_ratio'] = round(sum(1 for x in sint if abs(x) <= 2) / len(sint), 3)
    res['range_semitones'] = int(max(ps) - min(ps))
    res['n_dur_types'] = len({round(float(d), 3) for d in durs})
    return res


def main():
    out_path = sys.argv[1]
    paths = sorted(glob.glob('~/FengMedia/fengmusician/scores/bwv*.mid'))
    paths += sorted(glob.glob('~/FengMedia/fengmusician/output/notagen/batch/gen*.abc'))
    paths += sorted(glob.glob('~/FengMedia/fengmusician/notagen/batch2/gen*.abc'))
    with open(out_path, 'w', encoding='utf-8') as out, \
         open(out_path + '.err', 'w', encoding='utf-8') as errf:
        for p in paths:
            tag = 'BACH' if '/scores/' in p.replace('\\', '/') else 'AI'
            try:
                r = eval_piece(p)
                r['set'] = tag
                out.write(json.dumps(r, ensure_ascii=False) + '\n')
                out.flush()
                print('OK', tag, r['file'], file=sys.stderr)
            except Exception as e:
                errf.write(json.dumps({'file': p, 'error': repr(e)}) + '\n')
                print('ERR', p, repr(e), file=sys.stderr)
    print('done ->', out_path, file=sys.stderr)


if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""Quality gate for the FengMedia musician pipeline (north-star doc v2, item 2a-d).

CLI: python quality_gate.py <file.mid|file.abc>
Prints JSON {"file","motif_recur","cadence_final_tonic","mid_cadences","key_match","pass"}
Exit code 0 iff pass.

Checks:
  a. motif_recur: opening theme (top voice, first 4 measures, or 8 if 4 is
     note-sparse) recurs in the rest of the piece: equal-length window with
     >=80% interval-sequence similarity and start-pitch transposition <=2
     semitones. Counts non-overlapping matches.
  b. cadence_final_tonic + mid_cadences: chordified harmony. Final chord of
     last 2 measures must be a tonic triad (root = key tonic, third present;
     fifth present or implied). Interior cadences: soprano rest >=1 beat
     preceded by tonic/dominant-function harmony, at most one per 8-measure
     window, interior only.
  c. key_match: music21 analyzed key vs ABC K: header (or MIDI opening key).
"""
import sys, os, re, json

from music21 import converter, chord, note, key as m21key, pitch as m21pitch

# ---------- helpers ----------

KMAP = {'C': 'C', 'G': 'G', 'D': 'D', 'A': 'A', 'E': 'E', 'B': 'B', 'F': 'F',
        'Am': 'a', 'Em': 'e', 'Bm': 'b', 'F#m': 'f#', 'C#m': 'c#', 'G#m': 'g#',
        'Dm': 'd', 'Gm': 'g', 'Cm': 'c', 'Fm': 'f', 'Bbm': 'b-', 'Ebm': 'e-',
        'Eb': 'E-', 'Bb': 'B-', 'Db': 'D-', 'Ab': 'A-', 'C#': 'C#', 'F#': 'F#',
        'Gm': 'g'}

THEME_MEASURES = 4          # opening theme length in measures
THEME_FALLBACK_MEASURES = 8 # used if 4 measures hold too few notes
MIN_THEME_NOTES = 8         # below this, extend to fallback length
SIM_THRESHOLD = 0.80        # interval-sequence similarity
MAX_TRANSPOSE = 2           # semitones
MIN_MOTIF_RECUR = 3
MIN_MID_CADENCES = 2
WINDOW_MEASURES = 8         # mid-cadence window granularity


def load_piece(path):
    if path.lower().endswith('.abc'):
        return _load_abc(path)
    return converter.parse(path)


def _split_abc_voices(text):
    """Split an ABC with [V:x] inline segments into per-voice chunks.
    music21 merges interleaved voices into one sequential stream, so we parse
    each voice separately and rebuild the score."""
    header, voices, order = [], {}, []
    for raw in text.splitlines():
        s = raw.strip()
        if not s:
            continue
        if re.match(r'^\[V:', s):
            segs = re.split(r'\[V:\s*([^\]\s]+)\]', s)
            for i in range(1, len(segs) - 1, 2):
                vid, content = segs[i], segs[i + 1]
                if vid not in voices:
                    voices[vid] = []
                    order.append(vid)
                voices[vid].append(content)
        elif re.match(r'^V:', s):
            continue  # voice definition line
        elif re.match(r'^(X:|L:|M:|K:|%%)', s):
            header.append(s)
        # other lines (T:, w:, continuations) ignored
    return header, voices, order


def _load_abc(path):
    from music21 import stream
    with open(path, encoding='utf-8', errors='replace') as f:
        text = f.read()
    header, voices, order = _split_abc_voices(text)
    if not order:
        return converter.parse(path, format='abc')
    hdr = [h for h in header if not h.startswith('X:')]
    sc = stream.Score()
    for vid in order:
        abc_text = 'X:1\n' + '\n'.join(hdr) + '\n' + '\n'.join(voices[vid]) + '\n'
        try:
            part = converter.parse(abc_text, format='abc')
        except Exception:
            # music21 may not accept invisible rests 'x'; replace with 'z'
            part = converter.parse(abc_text.replace('x', 'z'), format='abc')
        parts = list(part.parts) or [part]
        sc.insert(0, parts[0])
    return sc


def top_voice(piece):
    """Soprano/top voice: non-empty part with the highest average pitch.
    Falls back to piece.flatten()."""
    parts = list(piece.parts)
    if not parts:
        return piece.flatten()
    parts = [p for p in parts if len(p.recurse().notes) > 0]
    if not parts:
        return piece.flatten()
    def avg(p):
        allps = [max(n.pitches).ps if isinstance(n, chord.Chord) else n.pitch.ps
                 for n in p.recurse().notes]
        return sum(allps) / len(allps) if allps else 0
    return max(parts, key=avg)


def note_measures(voice):
    """Return list of (measure_number, [Note/Chord]) for measures that exist."""
    out = []
    for mm in voice.getElementsByClass('Measure'):
        items = [n for n in mm.recurse().notesAndRests]
        out.append((mm.number, items))
    return out


def soprano_pitches(item):
    """Top pitch of a Note/Chord, else None for rests."""
    if isinstance(item, note.Rest):
        return None
    if isinstance(item, chord.Chord):
        return max(p.ps for p in item.pitches)
    return item.pitch.ps


def collect_top_melody(voice, n_measures):
    """Pitch list (midi ps) and measure index where theme region ends."""
    ps, mnums = [], []
    for mnum, items in note_measures(voice)[:n_measures]:
        for it in items:
            p = soprano_pitches(it)
            if p is not None:
                ps.append(p)
                mnums.append(mnum)
    return ps, (mnums[-1] if mnums else 0)


def full_melody_with_measures(voice):
    ps, mnums = [], []
    for mnum, items in note_measures(voice):
        for it in items:
            p = soprano_pitches(it)
            if p is not None:
                ps.append(p)
                mnums.append(mnum)
    return ps, mnums


def intervals(ps):
    return [ps[i + 1] - ps[i] for i in range(len(ps) - 1)]


def motif_recurrences(theme_ps, rest_ps):
    """Count non-overlapping windows in rest_ps matching theme.

    Match: >=SIM_THRESHOLD of consecutive intervals equal, and first pitch
    within MAX_TRANSPOSE semitones of the theme's first pitch (transposition).
    """
    if len(theme_ps) < 4 or len(rest_ps) < len(theme_ps):
        return 0
    ti = intervals(theme_ps)
    n = len(theme_ps)
    t0 = theme_ps[0]
    count = 0
    i = 0
    while i + n <= len(rest_ps):
        w = rest_ps[i:i + n]
        wi = intervals(w)
        same = sum(1 for a, b in zip(ti, wi) if abs(a - b) < 0.5)
        sim = same / len(ti)
        if sim >= SIM_THRESHOLD and abs((w[0] - t0)) <= MAX_TRANSPOSE + 0.5:
            count += 1
            i += n  # non-overlapping: skip past this match
        else:
            i += 1
    return count


# ---------- key ----------

def header_key_of_abc(path):
    with open(path, encoding='utf-8', errors='replace') as f:
        t = f.read()
    m = re.search(r'^K:\s*(\S+)', t, re.M)
    return m.group(1) if m else None


def keys_match(piece, path, analyzed):
    """Compare analyzed key with ABC K: header, or (MIDI) with opening key."""
    tonic = analyzed.tonicPitchNameWithCase  # e.g. 'B-' major / 'g' minor
    if path.lower().endswith('.abc'):
        hk = header_key_of_abc(path)
        expect = KMAP.get(hk)
        return expect is not None and tonic == expect
    # MIDI: opening key = analysis of first 8 measures; relative major/minor
    # of the global key counts as a match (music21 confuses them on openers)
    ms = list(piece.parts[0].getElementsByClass('Measure')) if piece.parts else []
    head = piece.measures(1, 8) if ms else piece
    try:
        opening = head.analyze('key')
    except Exception:
        return False
    if opening.tonicPitchNameWithCase == tonic:
        return True
    # relative major/minor shares the key signature
    return (opening.mode != analyzed.mode and
            (opening.tonic.pitchClass - analyzed.tonic.pitchClass) % 12 in (3, 9))


# ---------- cadences ----------

def last_measure_number(piece):
    cf = piece.chordify()
    ms = list(cf.recurse().getElementsByClass('Measure'))
    return (ms[-1].number if ms else 0), ms


def tonic_pitch_class(piece, path, analyzed):
    if path.lower().endswith('.abc'):
        hk = header_key_of_abc(path)
        expect = KMAP.get(hk)
        if expect:
            return m21pitch.Pitch(expect).pitchClass
    return analyzed.tonic.pitchClass


def mid_cadences(piece, voice, tonic_pc, ms_cf, last_mnum):
    """Interior points: soprano rest >=1 beat preceded by tonic/dominant
    harmony; at most one counted per WINDOW_MEASURES-measure window; interior
    only (exclude first and last 2 measures)."""
    # map measure number -> last chord before end of that measure (chordified)
    chord_by_measure = {}
    for mm in ms_cf:
        cs = list(mm.recurse().getElementsByClass(chord.Chord))
        if cs:
            chord_by_measure[mm.number] = cs[-1]
    windows_used = set()
    count = 0
    for mnum, items in note_measures(voice):
        if mnum <= 2 or mnum >= last_mnum - 1:
            continue
        # find soprano rests >= 1 beat and the harmony in force before them
        offset = 0.0
        prev_sounding = None
        for it in items:
            if isinstance(it, note.Rest) and it.quarterLength >= 1.0 and prev_sounding is not None:
                root = prev_sounding.root().pitchClass
                if root in (tonic_pc, (tonic_pc + 7) % 12):
                    win = (mnum - 1) // WINDOW_MEASURES
                    if win not in windows_used:
                        windows_used.add(win)
                        count += 1
            if not isinstance(it, note.Rest):
                prev_sounding = chord_by_measure.get(mnum)
            offset += it.quarterLength
    return count


# ---------- main ----------

def evaluate(path):
    res = {'file': os.path.basename(path)}
    piece = load_piece(path)
    try:
        piece = piece.makeMeasures(inPlace=False)
    except Exception:
        pass
    analyzed = piece.analyze('key')
    res['analyzed_key'] = str(analyzed)
    res['key_match'] = bool(keys_match(piece, path, analyzed))

    voice = top_voice(piece)
    theme4, end_m4 = collect_top_melody(voice, THEME_MEASURES)
    if len(theme4) < MIN_THEME_NOTES:
        theme, _ = collect_top_melody(voice, THEME_FALLBACK_MEASURES)
    else:
        theme = theme4
    full_ps, _ = full_melody_with_measures(voice)
    # rest of the piece = everything after the theme span
    rest = full_ps[len(theme4):] if theme is theme4 else full_ps[len(theme):]
    res['theme_notes'] = len(theme)
    res['motif_recur'] = motif_recurrences(theme, rest)

    tonic_pc = tonic_pitch_class(piece, path, analyzed)
    last_mnum, ms_cf = last_measure_number(piece)
    res['cadence_final_tonic'] = final_tonic_by_pc(ms_cf, tonic_pc)
    res['mid_cadences'] = mid_cadences(piece, voice, tonic_pc, ms_cf, last_mnum)

    res['pass'] = bool(res['motif_recur'] >= MIN_MOTIF_RECUR and
                       res['cadence_final_tonic'] and
                       res['mid_cadences'] >= MIN_MID_CADENCES and
                       res['key_match'])
    return res


def final_tonic_by_pc(ms_cf, tonic_pc):
    last2 = ms_cf[-2:] if len(ms_cf) >= 2 else ms_cf
    chords = [c for mm in last2 for c in mm.recurse().getElementsByClass(chord.Chord)]
    if not chords:
        return False
    final = chords[-1]
    pcs = {p.pitchClass for p in final.pitches}
    root_ok = final.root().pitchClass == tonic_pc
    third_ok = ((tonic_pc + 3) % 12 in pcs) or ((tonic_pc + 4) % 12 in pcs)
    fifth_ok = (tonic_pc + 7) % 12 in pcs
    return bool(root_ok and third_ok and (fifth_ok or len(pcs) <= 2))


def main():
    if len(sys.argv) < 2:
        print('usage: python quality_gate.py <file.mid|file.abc>', file=sys.stderr)
        sys.exit(2)
    path = sys.argv[1]
    if not os.path.exists(path):
        print(json.dumps({'file': path, 'error': 'not found'}))
        sys.exit(2)
    try:
        res = evaluate(path)
    except Exception as e:
        print(json.dumps({'file': os.path.basename(path), 'error': repr(e)}))
        sys.exit(2)
    out = {k: res[k] for k in ('file', 'motif_recur', 'cadence_final_tonic',
                               'mid_cadences', 'key_match', 'pass')}
    print(json.dumps(out, ensure_ascii=False))
    sys.exit(0 if out['pass'] else 1)


if __name__ == '__main__':
    main()

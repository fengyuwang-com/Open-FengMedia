# -*- coding: utf-8 -*-
"""Score 10 generated ABC pieces for musical coherence; output ranking.json + ranking.md. v2"""
import os, re, json

ABC_DIR = r"~/FengMedia/fengmusician/output/notagen/batch"
BATCH = r"~/FengMedia/fengmusician/notagen/batch"

from music21 import converter, key as m21key, chord, note, pitch as m21pitch

def header_key(abc_text):
    m = re.search(r'^K:\s*(\S+)', abc_text, re.M)
    return m.group(1) if m else None

KMAP = {'C': 'C', 'G': 'G', 'D': 'D', 'A': 'A', 'E': 'E', 'B': 'B', 'F': 'F',
        'Am': 'a', 'Em': 'e', 'Bm': 'b', 'F#m': 'f#', 'C#m': 'c#', 'G#m': 'g#',
        'Dm': 'd', 'Gm': 'g', 'Cm': 'c', 'Fm': 'f', 'Bbm': 'b-', 'Ebm': 'e-',
        'Eb': 'E-', 'Bb': 'B-', 'Db': 'D-', 'Ab': 'A-', 'C#': 'C#', 'F#': 'F#'}


def score_piece(path):
    with open(path, encoding='utf-8') as f:
        abc_text = f.read()
    hk = header_key(abc_text)
    res = {'file': os.path.basename(path), 'header_key': hk, 'errors': []}
    try:
        piece = converter.parse(path, format='abc').makeMeasures()
        try:
            piece = piece.expandRepeats()
        except Exception:
            res['errors'].append('expandRepeats skipped')
    except Exception as e:
        res['errors'].append('parse: %r' % e)
        return res

    # pick the main part (ABC %%score yields empty placeholder parts)
    parts = list(piece.parts) or [piece]
    main = max(parts, key=lambda p: len(p.flatten().notes))
    n_nonempty_parts = sum(1 for p in parts if len(p.flatten().notes) > 0)
    res['n_parts_with_notes'] = n_nonempty_parts
    sop = main

    # key analysis vs header
    try:
        analyzed = piece.analyze('key')
        res['analyzed_key'] = str(analyzed)
        expect = KMAP.get(hk)
        res['key_match'] = (expect is not None and analyzed.tonicPitchNameWithCase == expect)
    except Exception as e:
        res['errors'].append('key: %r' % e)

    # measures / density
    try:
        ms = list(main.getElementsByClass('Measure'))
        n_meas = len(ms)
        empty = 0
        for mm in ms:
            has_note = any(isinstance(n, (note.Note, chord.Chord)) for n in mm.recurse().notesAndRests)
            if not has_note:
                empty += 1
        res['n_measures'] = n_meas
        res['empty_measures'] = empty
        res['empty_frac'] = round(empty / max(n_meas, 1), 3)
    except Exception as e:
        res['errors'].append('density: %r' % e)

    # phrase: soprano (main part) rests >= 1 beat
    try:
        rests = [r for r in sop.flatten().getElementsByClass(note.Rest) if r.quarterLength >= 1.0]
        res['phrase_rests'] = len(rests)
    except Exception as e:
        res['errors'].append('phrase: %r' % e)

    # cadence: chordify last 2 measures, tonic triad?
    try:
        cf = piece.chordify()
        ms2 = list(cf.recurse().getElementsByClass('Measure'))
        last2 = ms2[-2:] if len(ms2) >= 2 else ms2
        finals = [c for mm in last2 for c in mm.recurse().getElementsByClass(chord.Chord)]
        if finals:
            final = finals[-1]
            res['final_chord'] = final.pitchedCommonName
            tonic_name = KMAP.get(hk)
            if tonic_name:
                tonic_pc = m21pitch.Pitch(tonic_name).pitchClass
                root_pc = final.root().pitchClass
                # tolerate single-note tonic (final bass note) as weak cadence
                is_triad = final.isTriad() or final.isMajorTriad() or final.isMinorTriad()
                is_tonic_pitch = (root_pc == tonic_pc)
                res['cadence_tonic'] = bool(is_tonic_pitch and (is_triad or len(final.pitches) >= 1))
                res['cadence_triad'] = bool(is_triad and is_tonic_pitch)
        else:
            res['final_chord'] = 'none'
            res['cadence_tonic'] = False
    except Exception as e:
        res['errors'].append('cadence: %r' % e)
    return res


results = []
for i in range(1, 11):
    p = os.path.join(ABC_DIR, "gen%02d.abc" % i)
    results.append(score_piece(p) if os.path.exists(p) else {'file': 'gen%02d.abc' % i, 'errors': ['missing']})


def composite(r):
    s = 0.0
    s += 1.5 if r.get('key_match') else -1
    s += 1.5 if r.get('cadence_triad') else (1.0 if r.get('cadence_tonic') else -1)
    ef = r.get('empty_frac')
    if ef is not None:
        s += 1.0 if ef <= 0.1 else (0.5 if ef <= 0.25 else 0)
    pr = r.get('phrase_rests')
    if pr is not None:
        s += 1.0 if 1 <= pr <= 20 else (0.5 if 0 <= pr <= 40 else 0)
    s -= 2.0 * len(r.get('errors', []))
    return round(s, 2)


for r in results:
    r['score'] = composite(r)
results.sort(key=lambda r: (-r['score'], r['file']))

with open(os.path.join(BATCH, 'ranking.json'), 'w', encoding='utf-8') as f:
    json.dump(results, f, indent=2, ensure_ascii=False)

lines = ["# NotaGen-X batch ranking (Baroque_Bach_Keyboard, T=1.0, seeds 20260912-21)", "",
         "| rank | file | score | header key | analyzed key | key match | final chord | tonic root | tonic triad | measures (empty) | phrase rests | errors |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
for i, r in enumerate(results, 1):
    lines.append("| %d | %s | %s | %s | %s | %s | %s | %s | %s | %s (%s) | %s | %d |" % (
        i, r['file'], r['score'], r.get('header_key'), r.get('analyzed_key', '?'),
        r.get('key_match'), (r.get('final_chord') or '?')[:34], r.get('cadence_tonic'),
        r.get('cadence_triad'), r.get('n_measures', '?'), r.get('empty_frac', '?'),
        r.get('phrase_rests', '?'), len(r.get('errors', []))))
n_key = sum(1 for r in results if r.get('key_match'))
n_cad = sum(1 for r in results if r.get('cadence_triad'))
n_root = sum(1 for r in results if r.get('cadence_tonic'))
lines += ["", "Key match: %d/10 | tonic-root final chord: %d/10 | full tonic-triad cadence: %d/10" % (n_key, n_root, n_cad),
          "Top-3 for rendering: " + ", ".join(r['file'] for r in results[:3])]
out = "\n".join(lines) + "\n"
with open(os.path.join(BATCH, 'ranking.md'), 'w', encoding='utf-8') as f:
    f.write(out)
print(out)

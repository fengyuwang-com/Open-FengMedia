# -*- coding: utf-8 -*-
"""RITORNELLO recurrence gate for the FengMedia musician pipeline.

Counts non-overlapping auditable statements of a theme inside a finished
piece: the theme's TOP-LINE (soprano) pitch-interval sequence, matched at
transposition 0 (exact, tonic) or +7 semitones (dominant) only, with
interval similarity >= 80%.

Design notes (honesty of the measurement):
  * Both the piece and the theme are read with mido directly (raw tick
    times, no music21 re-quantisation), so note lengths survive exactly.
  * The piece's "soprano" is computed as the sounding TOP LINE at every
    note onset (max active pitch), consecutive equal pitches merged.  In a
    4-part chorale texture this is the soprano voice; in AMT episodes it is
    whatever melody sits on top - the detector is texture-agnostic.
  * The theme's soprano = the voice (MIDI track) with the highest mean
    pitch, its note sequence read monophonically.
  * Occurrences must be non-overlapping; matching is greedy left-to-right.

CLI:
  python ritornello_check.py <piece.mid> --theme <theme.mid> [--json out]
  -> prints JSON {theme_recur, min_required, pass, occurrences:[...]}
     exit 0 iff theme_recur >= RECUR_MIN

import API:
  from ritornello_check import check
  r = check(piece_mid, theme_mid)
"""
import sys, os, json, argparse
import mido

RECUR_MIN = 4
MIN_MATCH = 0.80
TRANSPOSES_OK = (0, 7)   # semitone classes the ritornello form uses: tonic + dominant


# ---------- raw MIDI reading ----------

def _file_timespan_seconds(mid):
    """First tempo meta in the file -> seconds per tick.  (Our files carry one
    global set_tempo; mido's own default is 500000 us/beat = 120 BPM.)"""
    for tr in mid.tracks:
        for msg in tr:
            if msg.type == 'set_tempo':
                return msg.tempo
    return 500000


def read_notes(path):
    """All notes in the file as absolute (start_s, end_s, pitch), per-track
    pitch sequences returned too.  Handles note_on(vel>0)/note_off/note_on(0)."""
    mid = mido.MidiFile(path)
    spb = _file_timespan_seconds(mid) / 1e6 / mid.ticks_per_beat
    notes = []
    voices = []          # list of [(start_s, end_s, pitch), ...]
    for tr in mid.tracks:
        v = []
        open_notes = {}
        t = 0
        for msg in tr:
            t += msg.time
            if msg.type == 'note_on' and msg.velocity > 0:
                open_notes[(msg.channel, msg.note)] = t
            elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                key = (msg.channel, msg.note)
                if key in open_notes:
                    st = open_notes.pop(key)
                    v.append((st * spb, t * spb, key[1]))
        v.sort()
        if v:
            notes.extend(v)
            voices.append(v)
    notes.sort()
    return notes, voices


def top_line(notes):
    """Sounding top line: at each onset time, the max active pitch, keyed by
    the physical note's own onset (start_s, pitch), so a re-attacked repeated
    pitch stays two entries while a held top note over moving lower voices
    stays one.  Returns [(start_s, pitch), ...]."""
    onsets = sorted({st for st, en, p in notes})
    line = []
    for t0 in onsets:
        sounding = [(st, p) for st, en, p in notes if st <= t0 < en]
        if not sounding:
            continue
        top = max(p for _, p in sounding)
        st0 = min(st for st, p in sounding if p == top)
        entry = (st0, top)
        if not line or line[-1] != entry:
            line.append(entry)
    return line


def soprano_line(voices):
    """Theme soprano = voice with the highest mean pitch, note sequence."""
    best = None
    for v in voices:
        avg = sum(p for _, _, p in v) / len(v)
        if best is None or avg > sum(p for _, _, p in best) / len(best):
            best = v
    return [(st, p) for st, en, p in best]


# ---------- matching ----------

def find_occurrences(piece_line, theme_ps, min_match=MIN_MATCH, transposes=TRANSPOSES_OK):
    """Greedy non-overlapping scan of the piece top line for windows whose
    interval sequence matches the theme's at transposition in transposes."""
    ti = [theme_ps[i + 1] - theme_ps[i] for i in range(len(theme_ps) - 1)]
    n = len(theme_ps)
    occ = []
    if n < 4 or len(piece_line) < n:
        return occ
    i = 0
    while i + n <= len(piece_line):
        w = piece_line[i:i + n]
        k = (w[0][1] - theme_ps[0]) % 12
        if k in transposes:
            wi = [w[j + 1][1] - w[j][1] for j in range(n - 1)]
            sim = sum(1 for a, b in zip(ti, wi) if a == b) / len(ti)
            if sim >= min_match:
                occ.append({'start_s': w[0][0], 'end_s': w[-1][0],
                            'start_pitch': w[0][1], 'transposition': k,
                            'similarity': round(sim, 4), 'idx': i})
                i += n
                continue
        i += 1
    return occ


def check(piece_mid, theme_mid, spq_override=None):
    """Full gate: returns dict with theme_recur, pass, occurrence details."""
    pnotes, _ = read_notes(piece_mid)
    tnotes, tvoices = read_notes(theme_mid)
    spq = spq_override
    if spq is None:
        tmid = mido.MidiFile(theme_mid)
        spq = _file_timespan_seconds(tmid) / 1e6
    sop = soprano_line(tvoices)
    theme_ps = [p for _, p in sop]
    line = top_line(pnotes)
    occ = find_occurrences(line, theme_ps)
    # musical bar = 4 quarters at the piece's global tempo; note: AMT
    # episodes are notated on this artificial grid, only theme statements
    # carry real chorale bar structure.
    for o in occ:
        o['bar'] = int(o['start_s'] / (4 * spq)) + 1
    return {
        'piece': piece_mid.replace('\\', '/'),
        'theme': theme_mid.replace('\\', '/'),
        'theme_notes': len(theme_ps),
        'topline_notes': len(line),
        'sec_per_q': round(spq, 4),
        'theme_recur': len(occ),
        'min_required': RECUR_MIN,
        'pass': len(occ) >= RECUR_MIN,
        'occurrences': occ,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('piece')
    ap.add_argument('--theme', required=True)
    ap.add_argument('--json', default=None)
    a = ap.parse_args()
    r = check(a.piece, a.theme)
    js = json.dumps(r, indent=2, ensure_ascii=False)
    if a.json:
        with open(a.json, 'w', encoding='utf-8') as f:
            f.write(js)
    print(js)
    sys.exit(0 if r['pass'] else 1)


if __name__ == '__main__':
    main()

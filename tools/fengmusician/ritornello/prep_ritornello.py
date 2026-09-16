# -*- coding: utf-8 -*-
"""RITORNELLO line, stage PREP (CPU only): select the cadentially-closed theme
excerpt from each source chorale, write standalone prompt MIDIs (R at tonic,
R5 transposed +7 semitones with octave folding), and emit plan.json with the
piece/episode schedule.

Form per piece (9 sections, 5 real-theme statements => 4 audible returns):
  R(tonic) -> E1(AMT) -> R5(+7 dom) -> E2(AMT) -> Rm(tonic) -> E3(AMT)
  -> Rm2(tonic) -> E4(AMT) -> Rf(tonic, real theme closes on its own cadence)
The brief's minimal R/E1/R5/E2/R chain gives only 3 statements; the hard gate
theme_recur>=4 (boss: "主旋律 audibly returns >=4 times") forces the extended
classical ritornello chain.  Documented honestly in REPORT.md.
"""
import os, sys, json, math
import mido

FENG = r"~/FengMedia/fengmusician"
WORK = os.path.join(FENG, "ritornello")
SCORES = os.path.join(FENG, "scores")
TPQ = 1200          # 0.6 s/beat -> 2000 ticks/s -> 10 ms = 20 ticks (AMT grid)

# (bwv, theme end in quarter beats, key label) -- every cut verified via
# probe_cuts.py against quality_gate_v3.final_tonic on the standalone excerpt
# (excerpt itself must close on a tonic triad: the piece ends with this theme).
ALL_THEMES = {
    'bwv262': {'end_q': 16.0, 'key': 'D major (4 bars)'},
    'bwv169': {'end_q': 12.0, 'key': 'A major (3 bars)'},
    'bwv26':  {'end_q': 16.0, 'key': 'a minor (4 bars)'},
    'bwv266': {'end_q': 11.0, 'key': 'e minor (3/4)'},
    'bwv32':  {'end_q': 16.0, 'key': 'G major (4 bars)'},
    # spares for honesty/backup (all probed, cut passes final_tonic):
    'bwv11':  {'end_q': 12.0, 'key': 'D major (3/4, 4 bars) [named in brief; dropped: AMT episodes pushed its pieces to a dominant-key analysis]'},
    'bwv276': {'end_q': 15.0, 'key': 'd minor'},
    'bwv153': {'end_q': 15.0, 'key': 'C major (3/4)'},
    'bwv373': {'end_q': 12.0, 'key': 'G major #2 (3 bars)'},
}
PRODUCTION = ['bwv262', 'bwv169', 'bwv26', 'bwv266', 'bwv32']   # 2 pieces each
SEED0 = 20261101

# ---------- MIDI helpers ----------

def read_notes(path):
    mid = mido.MidiFile(path)
    tempo = 500000
    for tr in mid.tracks:
        for msg in tr:
            if msg.type == 'set_tempo':
                tempo = msg.tempo
                break
        break
    spb = tempo / 1e6 / mid.ticks_per_beat
    out = []
    for tr in mid.tracks:
        op = {}
        t = 0
        for msg in tr:
            t += msg.time
            if msg.type == 'note_on' and msg.velocity > 0:
                op[(msg.channel, msg.note)] = t
            elif msg.type in ('note_off',) or (msg.type == 'note_on' and msg.velocity == 0):
                k = (msg.channel, msg.note)
                if k in op:
                    st = op.pop(k)
                    out.append((st * spb, t * spb, k[1]))
    out.sort()
    return out, tempo / 1e6     # notes-in-seconds, sec-per-beat(quarter)

def fold(p):
    """Octave-fold a +7 transposed note into chorale-safe range."""
    while p > 100:
        p -= 12
    while p < 28:
        p += 12
    return p

def write_score(notes, path, sec_per_q, tsig=(4, 4), prog=53):
    """notes: [(start_s, end_s, pitch, track)] -> type-1 MIDI, 1 voice per track."""
    tracks_by_v = {}
    for st, en, p, v in notes:
        tracks_by_v.setdefault(v, []).append((st, en, p))
    vs = sorted(tracks_by_v, key=lambda v: -sum(p for _, _, p in tracks_by_v[v]) / len(tracks_by_v[v]))
    mid = mido.MidiFile(type=1, ticks_per_beat=TPQ)
    cond = mido.MidiTrack()
    cond.append(mido.MetaMessage('track_name', name='RITORNELLO', time=0))
    cond.append(mido.MetaMessage('time_signature', numerator=tsig[0], denominator=tsig[1], time=0))
    cond.append(mido.MetaMessage('set_tempo', tempo=int(round(sec_per_q * 1e6)), time=0))
    cond.append(mido.MetaMessage('end_of_track', time=0))
    mid.tracks.append(cond)
    for vi, v in enumerate(vs):
        tr = mido.MidiTrack()
        tr.append(mido.Message('program_change', channel=vi, program=prog, time=0))
        ev = []
        for st, en, p in sorted(tracks_by_v[v]):
            t0, t1 = int(round(st / sec_per_q * TPQ)), int(round(max(en, st + 0.05) / sec_per_q * TPQ))
            ev.append((t0, ('on', vi, p, 88)))
            ev.append((t1, ('off', vi, p, 0)))
        ev.sort(key=lambda x: (x[0], 0 if x[1][0] == 'off' else 1))
        cur = 0
        for t, (kind, ch, p, vel) in ev:
            dt = t - cur
            cur = t
            if kind == 'on':
                tr.append(mido.Message('note_on', channel=ch, note=p, velocity=vel, time=dt))
            else:
                tr.append(mido.Message('note_off', channel=ch, note=p, velocity=0, time=dt))
        tr.append(mido.MetaMessage('end_of_track', time=0))
        mid.tracks.append(tr)
    mid.save(path)
    return path

# ---------- prep ----------

def build_excerpt(bwv, end_q):
    """Theme excerpt notes: all voices up to end_q beats, notes crossing the cut
    clamped to it.  Returns (R, sec_per_q); R = [(start_s, end_s, pitch, track)]."""
    src = os.path.join(SCORES, bwv + '.mid')
    notes, spq = read_notes(src)
    tend = end_q * spq
    mid = mido.MidiFile(src)
    by_track = {}
    spb = spq / mid.ticks_per_beat
    for ti, tr in enumerate(mid.tracks):
        if ti == 0 and not any(m.type.startswith('note') for m in tr):
            continue                      # conductor track
        op = {}
        t = 0
        for msg in tr:
            t += msg.time
            if msg.type == 'note_on' and msg.velocity > 0:
                op[(msg.channel, msg.note)] = t
            elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                k = (msg.channel, msg.note)
                if k in op:
                    st = op.pop(k)
                    if st * spb < tend - 0.01:
                        by_track.setdefault(ti, []).append((st * spb, min(t * spb, tend + 0.001), k[1]))
    R = []
    for ti, v in sorted(by_track.items()):
        R.extend([(st, en, p, ti) for st, en, p in v])
    return R, spq

def prep_theme(bwv, end_q):
    src = os.path.join(SCORES, bwv + '.mid')
    R, spq = build_excerpt(bwv, end_q)
    tend = end_q * spq
    R5 = [(st, en, fold(p + 7), ti) for st, en, p, ti in R]
    os.makedirs(os.path.join(WORK, 'prompts'), exist_ok=True)
    p_r = os.path.join(WORK, 'prompts', bwv + '_R.mid')
    p_r5 = os.path.join(WORK, 'prompts', bwv + '_R5.mid')
    tsig = _timesig(src)
    write_score(R, p_r, spq, tsig=tsig)
    write_score(R5, p_r5, spq, tsig=tsig)
    return {'bwv': bwv, 'end_q': end_q, 'sec_per_q': round(spq, 4),
            'theme_sec': round(tend, 3), 'prompt_R': p_r, 'prompt_R5': p_r5,
            'n_notes': len(R)}

def _timesig(path):
    mid = mido.MidiFile(path)
    for tr in mid.tracks:
        for msg in tr:
            if msg.type == 'time_signature':
                return (msg.numerator, msg.denominator)
    return (4, 4)

def main():
    plan = {'themes': {}, 'pieces': []}
    for bwv in ALL_THEMES:                     # prep all 8 candidates (honesty: 8 themes selected)
        info = prep_theme(bwv, ALL_THEMES[bwv]['end_q'])
        T = info['theme_sec']
        e_tgt = min(13.0, max(8.0, (80.0 - 5 * T) / 4.0))
        info['ep_budget_sec'] = round(e_tgt, 2)
        info['est_total_sec'] = round(5 * T + 4 * (e_tgt + 0.7), 1)
        info['key'] = ALL_THEMES[bwv]['key']
        plan['themes'][bwv] = info
    k = 0
    for pi, bwv in enumerate(PRODUCTION):
        for half in (0, 1):
            k += 1
            piece = 'rit%02d_%s' % (k, bwv)
            plan['pieces'].append({
                'name': piece, 'theme': bwv,
                'seeds': [SEED0 + 10 * k + j for j in range(4)],
            })
    with open(os.path.join(WORK, 'plan.json'), 'w', encoding='utf-8') as f:
        json.dump(plan, f, indent=2, ensure_ascii=False)
    print('prepared', len(plan['themes']), 'themes;', len(plan['pieces']), 'pieces scheduled')
    for bwv, i in plan['themes'].items():
        print('  %-7s %-16s theme %.1fs  ep budget %.1fs  est total %.1fs  notes %d'
              % (bwv, i['key'], i['theme_sec'], i['ep_budget_sec'], i['est_total_sec'], i['n_notes']))

if __name__ == '__main__':
    main()

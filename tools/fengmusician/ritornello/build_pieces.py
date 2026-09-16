# -*- coding: utf-8 -*-
"""RITORNELLO line, stage BUILD (CPU only): stitch the 9-section form per piece

  R(0) -> E1 -> R5(+7) -> E2 -> Rm(0) -> E3 -> Rm2(0) -> E4 -> Rf(0)

(spec mandates the +7 dominant only for R5; the two extra returns needed for
the >=4-returns hard gate are tonic statements.)

real theme statements verbatim (chopped at the cadence), AMT episodes placed
between them.  Direct MIDI event manipulation (mido) on one global tempo grid;
every voice stays monophonic (episode notes re-split into 4 continuity voices).
Section boundaries are padded so each statement starts on a whole-bar grid
after an integer number of quarters, with >=0.5 s of silence breathing before
it -- this keeps the chorale's long-note cadences intact for quality_gate_v3.

Writes pieces/<name>.mid + pieces/<name>_meta.json (planned return timepoints).
"""
import os, sys, json, math, glob
import mido

FENG = r"~/FengMedia/fengmusician"
WORK = os.path.join(FENG, "ritornello")
TPQ = 1200
PROG = 53

def read4(path):
    """All notes as (start_s, end_s, pitch, track)."""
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
    for ti, tr in enumerate(mid.tracks):
        op = {}
        t = 0
        for msg in tr:
            t += msg.time
            if msg.type == 'note_on' and msg.velocity > 0:
                op[(msg.channel, msg.note)] = t
            elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                k = (msg.channel, msg.note)
                if k in op:
                    out.append((op.pop(k) * spb, t * spb, k[1], ti))
    out.sort()
    return out

def read_vel(path):
    mid = mido.MidiFile(path)
    spb = 0.5 / mid.ticks_per_beat
    out = []
    for tr in mid.tracks:
        op = {}
        t = 0
        for msg in tr:
            t += msg.time
            if msg.type == 'note_on' and msg.velocity > 0:
                op[(msg.channel, msg.note)] = (t, msg.velocity)
            elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                k = (msg.channel, msg.note)
                if k in op:
                    st, v = op.pop(k)
                    out.append((st * spb, t * spb, k[1], v))
    out.sort()
    return out

def fold(p):
    while p > 100:
        p -= 12
    while p < 28:
        p += 12
    return p

def split4(notes):
    """notes [(s,e,p)] sorted -> 4 monophonic voice lists by pitch continuity.
    If no slot is free, the earliest-freed note's tail is trimmed."""
    voices = [[] for _ in range(4)]          # (s,e,p)
    state = [(-1.0, None) for _ in range(4)] # (end, last pitch)
    for s, e, p in notes:
        free = [i for i in range(4) if state[i][0] <= s + 0.02]
        if free:
            def cost(i):
                return abs(p - state[i][1]) if state[i][1] is not None else 0.0
            i = min(free, key=cost)
        else:
            i = min(range(4), key=lambda j: state[j][0])
            ps, pe, pp = voices[i][-1]
            voices[i][-1] = (ps, s, pp)
        voices[i].append((s, e, p))
        state[i] = (e, p)
    # rank voices by mean pitch (soprano first)
    def avg(v):
        return sum(p for _, _, p in v) / max(1, len(v))
    order = sorted(range(4), key=lambda i: -avg(voices[i]))
    return [voices[i] for i in order]

def build_piece(piece, themes):
    name = piece['name']
    th = themes[piece['theme']]
    spq = th['sec_per_q']
    R = read4(th['prompt_R'])
    # voice ranks inside statements: order tracks by mean pitch desc
    trk = {}
    for s, e, p, v in R:
        trk.setdefault(v, []).append(p)
    order = sorted(trk, key=lambda v: -sum(trk[v]) / len(trk[v]))
    remap = {v: i for i, v in enumerate(order)}
    R = [(s, e, p, remap[v]) for s, e, p, v in R]
    R5 = [(s, e, fold(p + 7), v) for s, e, p, v in R]
    T_q = max(math.ceil(e / spq) for _, e, _, _ in R)
    # Only R5 uses the spec's +7 dominant transposition; the two extra returns
    # of the extended chain stay tonic: two full +7 statements pushed the
    # whole-piece key analysis to the dominant (observed: D->A, e->b etc.).
    plan_secs = [('R', R, 'tonic'), ('E1', None, 'amt'), ('R5', R5, 'dom'),
                 ('E2', None, 'amt'), ('Rm', R, 'tonic'), ('E3', None, 'amt'),
                 ('Rm2', R, 'tonic'), ('E4', None, 'amt'), ('Rf', R, 'tonic')]
    all_notes = []      # (s,e,p,voice,vel)
    meta = {'piece': name, 'theme': piece['theme'], 'key': th['key'],
            'sec_per_q': spq, 'bpq': th.get('time_sig', [4, 4])[0],
            'statements': [], 'episodes': []}
    cur_q = 0.0
    ei = 0
    for label, sec, kind in plan_secs:
        if kind == 'amt':
            ei += 1
            ep = read_vel(os.path.join(WORK, 'eps', '%s_e%d.mid' % (name, ei)))
            if not ep:
                raise RuntimeError('missing/empty episode %s_e%d' % (name, ei))
            vs = split4([(s, e, p) for s, e, p, v in ep])
            span = max(e for s, e, p, v in ep)
            base = cur_q * spq
            for vi, v in enumerate(vs):
                for s, e, p in v:
                    all_notes.append((base + s, base + min(e, span), p, vi, 84))
            L_q = math.ceil((span + 0.5) / spq)
            meta['episodes'].append({'id': 'E%d' % ei, 'start_q': cur_q,
                                     'len_q': L_q, 'span_s': round(span, 2),
                                     'notes': len(ep)})
            cur_q += L_q
        else:
            base = cur_q * spq
            for s, e, p, v in sec:
                all_notes.append((base + s, base + e, p, v, 88))
            meta['statements'].append({'id': label, 'start_q': cur_q,
                                       'start_s': round(base, 2),
                                       'end_s': round(base + T_q * spq, 2),
                                       'transposition': 0 if kind == 'tonic' else 7,
                                       'key_area': kind})
            cur_q += T_q
    total_s = cur_q * spq
    meta['total_sec'] = round(total_s, 1)
    meta['total_q'] = cur_q
    # write final MIDI: conductor + 4 tracks
    os.makedirs(os.path.join(WORK, 'pieces'), exist_ok=True)
    mid = mido.MidiFile(type=1, ticks_per_beat=TPQ)
    cond = mido.MidiTrack()
    cond.append(mido.MetaMessage('track_name', name=name, time=0))
    ts = th.get('time_sig', (4, 4))
    cond.append(mido.MetaMessage('time_signature', numerator=ts[0], denominator=ts[1], time=0))
    cond.append(mido.MetaMessage('set_tempo', tempo=int(round(spq * 1e6)), time=0))
    cond.append(mido.MetaMessage('end_of_track', time=0))
    mid.tracks.append(cond)
    for vi in range(4):
        tr = mido.MidiTrack()
        tr.append(mido.Message('program_change', channel=vi, program=PROG, time=0))
        vs = [(s, e, p, v) for s, e, p, w, v in all_notes if w == vi]
        ev = []
        for s, e, p, v in vs:
            t0, t1 = int(round(s / spq * TPQ)), int(round(e / spq * TPQ))
            ev.append((t0, ('on', p, v)))
            ev.append((t1, ('off', p, 0)))
        ev.sort(key=lambda x: (x[0], 0 if x[1][0] == 'off' else 1))
        cur = 0
        for t, (kind, p, v) in ev:
            tr.append(mido.Message('note_on' if kind == 'on' else 'note_off',
                                   channel=vi, note=p, velocity=v, time=t - cur))
            cur = t
        tr.append(mido.MetaMessage('end_of_track', time=0))
        mid.tracks.append(tr)
    out = os.path.join(WORK, 'pieces', name + '.mid')
    mid.save(out)
    with open(os.path.join(WORK, 'pieces', name + '_meta.json'), 'w', encoding='utf-8') as f:
        json.dump(meta, f, indent=2, ensure_ascii=False)
    return out, meta

def main():
    plan = json.load(open(os.path.join(WORK, 'plan.json'), encoding='utf-8'))
    # carry source time signature into theme info
    for bwv, th in plan['themes'].items():
        m = mido.MidiFile(os.path.join(FENG, 'scores', bwv + '.mid'))
        for tr in m.tracks:
            for msg in tr:
                if msg.type == 'time_signature':
                    th['time_sig'] = [msg.numerator, msg.denominator]
                    break
            else:
                continue
            break
        th.setdefault('time_sig', [4, 4])
    built = []
    for piece in plan['pieces']:
        eps = glob.glob(os.path.join(WORK, 'eps', '%s_e*.mid' % piece['name']))
        if len(eps) < 4:
            print('skip %s: %d/4 episodes' % (piece['name'], len(eps)))
            continue
        out, meta = build_piece(piece, plan['themes'])
        built.append((out, meta['total_sec'], meta))
        print('%s -> %s total %.1fs' % (piece['name'], out, meta['total_sec']))
    print('built', len(built), 'pieces')

if __name__ == '__main__':
    main()

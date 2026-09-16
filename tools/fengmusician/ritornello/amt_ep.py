# -*- coding: utf-8 -*-
"""RITORNELLO episode generator (GPU, one FRESH subprocess per episode -- the
8GB-safe pattern proven in fengmusician/continuation/amt_driver.py):
load music-medium-800k in fp16, condition on a prompt MIDI (a real theme or
its +7 dominant transposition), continue in AMT's real-time event space,
decode, keep ONLY the continuation (prompt retained only while conditioning),
re-anchor to t=0 and write a single-voice-pool MIDI on the global 10ms grid.

Usage: python amt_ep.py <prompt_mid> <cont_seconds> <seed> <out_mid>
"""
import os, sys, time, random
import numpy as np, torch

sys.path.insert(0, r"~/FengMedia/fengmusician/continuation")
MODEL_DIR = r"~/FengMedia/fengmusician/amt_probe/model"

def set_seed(s):
    random.seed(s); np.random.seed(s); torch.manual_seed(s); torch.cuda.manual_seed_all(s)

def write_plain(notes, path, tpq=1200, sec_per_q=0.5):
    """notes [(start_s, end_s, pitch, vel)] -> type-1 single note track, prog 53."""
    import mido
    mid = mido.MidiFile(type=1, ticks_per_beat=tpq)
    cond = mido.MidiTrack()
    cond.append(mido.MetaMessage('set_tempo', tempo=int(sec_per_q * 1e6), time=0))
    cond.append(mido.MetaMessage('end_of_track', time=0))
    mid.tracks.append(cond)
    tr = mido.MidiTrack()
    tr.append(mido.Message('program_change', program=53, time=0))
    ev = []
    for st, en, p, v in notes:
        t0, t1 = int(round(st / sec_per_q * tpq)), int(round(max(en, st + 0.02) / sec_per_q * tpq))
        ev.append((t0, ('on', p, v)))
        ev.append((t1, ('off', p, 0)))
    ev.sort(key=lambda x: (x[0], x[1][0] == 'on'))
    cur = 0
    for t, (kind, p, v) in ev:
        tr.append(mido.Message('note_on' if kind == 'on' else 'note_off',
                               channel=0, note=p, velocity=v, time=t - cur))
        cur = t
    tr.append(mido.MetaMessage('end_of_track', time=0))
    mid.tracks.append(tr)
    mid.save(path)

def main():
    prompt_mid, cont_s, seed, out_mid = sys.argv[1], float(sys.argv[2]), int(sys.argv[3]), sys.argv[4]
    set_seed(seed)
    import mido
    from anticipation.convert import midi_to_events, events_to_midi
    from anticipation import ops

    events = midi_to_events(prompt_mid)
    t0 = ops.max_time(events)
    print(f"prompt ends {t0:.2f}s, {len(events)//3} events", flush=True)

    from transformers import AutoModelForCausalLM
    tl = time.time()
    model = AutoModelForCausalLM.from_pretrained(MODEL_DIR, torch_dtype=torch.float16).to("cuda")
    model.eval()
    print(f"model loaded in {time.time()-tl:.1f}s", flush=True)

    from anticipation.sample import generate
    g0 = time.time()
    with torch.inference_mode():
        cont = generate(model, start_time=t0, end_time=t0 + cont_s, inputs=events, top_p=0.98)
    del model
    torch.cuda.empty_cache()
    print(f"generated {len(cont)//3} events in {time.time()-g0:.1f}s", flush=True)

    mid = events_to_midi(cont)
    tmp = out_mid + '.raw.mid'
    mid.save(tmp)
    # decode to raw seconds, keep only post-prompt notes, re-anchor
    spb = 0.5 / 50  # events_to_midi: 120 BPM, tpq 50 (10 ms/tick); verify from file
    mm = mido.MidiFile(tmp)
    tempo = 500000
    for trk in mm.tracks:
        for msg in trk:
            if msg.type == 'set_tempo':
                tempo = msg.tempo
    spb = tempo / 1e6 / mm.ticks_per_beat
    notes = []
    for trk in mm.tracks:
        op = {}
        t = 0
        for msg in trk:
            t += msg.time
            if msg.type == 'note_on' and msg.velocity > 0:
                op[(msg.channel, msg.note)] = (t, msg.velocity)
            elif msg.type == 'note_off' or (msg.type == 'note_on' and msg.velocity == 0):
                k = (msg.channel, msg.note)
                if k in op:
                    st, vel = op.pop(k)
                    s, e = st * spb, t * spb
                    if s >= t0 - 0.02:
                        notes.append((s, e, k[1], vel))
    os.remove(tmp)
    notes.sort()
    if notes:
        # trim tail: nothing may sustain past the nominal window, and leave a
        # >=0.35 s breath before the next real-theme entry
        tail = t0 + cont_s - 0.35
        cut = []
        for s, e, p, vel in notes:
            s2 = max(s - t0, 0.0)
            if s2 >= tail - t0 + 0.001:
                continue
            e2 = max(min(e - t0, tail - t0), s2 + 0.05)
            if e2 - s2 >= 0.03:
                cut.append((s2, e2, p, vel))
        notes = cut
    dur = max((e for _, e, _, _ in notes), default=0.0)
    write_plain(notes, out_mid)
    print("wrote", out_mid, len(notes), "notes, span %.1fs" % dur,
          os.path.getsize(out_mid), "bytes", flush=True)

if __name__ == '__main__':
    main()

# -*- coding: utf-8 -*-
"""Anticipatory Music Transformer: theme-conditioned continuation of a real Bach
chorale.  Seed = first n_bars of a PD chorale (real Bach, all 4 voices).  The
model continues it; `generate()` returns theme+continuation with the theme
retained verbatim (it is the prompt).  Decode back to MIDI.

Usage: python amt_gen.py <chorale_id> <n_bars> <cont_seconds> <seed> <out_mid>
"""
import os, sys, time, random
import numpy as np, torch

sys.path.insert(0, r"~/FengMedia/fengmusician/continuation")
MODEL_DIR = r"~/FengMedia/fengmusician/amt_probe/model"

def set_seed(s):
    random.seed(s); np.random.seed(s); torch.manual_seed(s); torch.cuda.manual_seed_all(s)

def main():
    cid, n_bars, cont_s, seed, out_mid = sys.argv[1], int(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]), sys.argv[5]
    set_seed(seed)

    from extract_theme import extract_theme
    src = rf"~/FengMedia/fengmusician/scores/{cid}.mid"
    theme_mid = rf"~/FengMedia/fengmusician/continuation/themes/{cid}_th{seed}.mid"
    extract_theme(src, theme_mid, n_bars)

    from anticipation.convert import midi_to_events, events_to_midi
    from anticipation import ops
    events = midi_to_events(theme_mid)
    t0 = ops.max_time(events)          # seconds where real theme ends
    print(f"theme {cid}: {len(events)//3} events, ends {t0:.2f}s", flush=True)

    # load model
    from transformers import AutoModelForCausalLM
    t_load = time.time()
    model = AutoModelForCausalLM.from_pretrained(MODEL_DIR, torch_dtype=torch.float16).to("cuda")
    model.eval()
    print(f"model loaded in {time.time()-t_load:.1f}s  device={model.device}", flush=True)

    from anticipation.sample import generate
    gen0 = time.time()
    with torch.inference_mode():
        cont = generate(model, start_time=t0, end_time=t0 + cont_s, inputs=events, top_p=0.98)
    print(f"generated {len(cont)//3} events total in {time.time()-gen0:.1f}s "
          f"(+{ops.max_time(cont)-t0:.1f}s music)", flush=True)

    mid = events_to_midi(cont)
    mid.save(out_mid)
    print("wrote", out_mid, os.path.getsize(out_mid), "bytes", flush=True)

if __name__ == '__main__':
    main()

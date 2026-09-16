# -*- coding: utf-8 -*-
"""Batch2: generate 30 ABC pieces with NotaGen-X, T=0.9, Bach keyboard prompt.
Production re-run after v2 quality verdict. GPU exclusive job."""
import sys, os, random, time
sys.path.insert(0, r"~/FengMedia/fengmusician/notagen/NotaGen/gradio")
os.chdir(r"~/FengMedia/fengmusician/notagen/NotaGen/gradio")

OUT_DIR = r"~/FengMedia/fengmusician/notagen/batch2"
os.makedirs(OUT_DIR, exist_ok=True)
PROGRESS = os.path.join(OUT_DIR, "PROGRESS.log")

def log(msg):
    line = "[%s] %s" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg)
    print(line, flush=True)
    with open(PROGRESS, "a", encoding="utf-8") as f:
        f.write(line + "\n")

log("batch2 start: 30 pieces, T=0.9, TOP_K=9, TOP_P=0.9, seeds 20260922..20260951")

import inference
inference.TEMPERATURE = 0.9   # v2 discipline: T <= 1.0; lower than batch1's 1.0
# TOP_K=9, TOP_P=0.9 already defaults in config.py (verify at runtime)

import config
log("TEMPERATURE=%s TOP_K=%s TOP_P=%s" % (inference.TEMPERATURE,
    getattr(config, 'TOP_K', '?'), getattr(config, 'TOP_P', '?')))

total0 = time.time()
times = []
for i in range(30):
    seed = 20260922 + i
    random.seed(seed); import numpy as np; np.random.seed(seed)
    import torch; torch.manual_seed(seed); torch.cuda.manual_seed_all(seed)

    t0 = time.time()
    try:
        abc = inference.inference_patch('Baroque', 'Bach, Johann Sebastian', 'Keyboard')
    except Exception as e:
        log("GEN%02d seed=%d FAILED: %r" % (i + 1, seed, e))
        times.append(-1)
        continue
    el = time.time() - t0
    times.append(el)

    out = os.path.join(OUT_DIR, "gen%02d.abc" % (i + 1))
    with open(out, 'w', encoding='utf-8') as f:
        f.write(abc)
    log("GEN%02d seed=%d done in %.1fs -> %s (%d bytes)" % (i + 1, seed, el, out, os.path.getsize(out)))

total = time.time() - total0
n_ok = sum(1 for t in times if t >= 0)
log("ALL DONE. total %.1fs, ok %d/30, per-piece avg %.1fs" % (
    total, n_ok, total / max(n_ok, 1)))
with open(os.path.join(OUT_DIR, "gen_times.txt"), "w") as f:
    f.write("total %.1fs ok %d/30\n" % (total, n_ok))
    for i, t in enumerate(times):
        f.write("gen%02d %s\n" % (i + 1, ("%.1fs" % t) if t >= 0 else "FAILED"))

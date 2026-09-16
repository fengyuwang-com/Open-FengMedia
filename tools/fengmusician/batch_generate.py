# -*- coding: utf-8 -*-
"""Batch generate 10 ABC pieces with NotaGen-X, T=1.0, Bach keyboard prompt."""
import sys, os, random, time
sys.path.insert(0, r"~/FengMedia/fengmusician/notagen/NotaGen/gradio")
os.chdir(r"~/FengMedia/fengmusician/notagen/NotaGen/gradio")

OUT_DIR = r"~/FengMedia/fengmusician/output/notagen/batch"
os.makedirs(OUT_DIR, exist_ok=True)

import inference
inference.TEMPERATURE = 1.0   # lower than previous 1.2 run (coherence)
# TOP_K=9, TOP_P=0.9 are already defaults in config.py

total0 = time.time()
times = []
for i in range(10):
    seed = 20260912 + i
    random.seed(seed); import numpy as np; np.random.seed(seed)
    import torch; torch.manual_seed(seed); torch.cuda.manual_seed_all(seed)

    t0 = time.time()
    abc = inference.inference_patch('Baroque', 'Bach, Johann Sebastian', 'Keyboard')
    el = time.time() - t0
    times.append(el)

    out = os.path.join(OUT_DIR, "gen%02d.abc" % (i + 1))
    with open(out, 'w', encoding='utf-8') as f:
        f.write(abc)
    print("\nGEN%02d seed=%d done in %.1fs -> %s (%d bytes)" % (i + 1, seed, el, out, os.path.getsize(out)), flush=True)

total = time.time() - total0
print("\nALL DONE. total %.1fs, per-piece avg %.1fs" % (total, total / 10), flush=True)
with open(os.path.join(OUT_DIR, "gen_times.txt"), "w") as f:
    f.write("total %.1fs\n" % total)
    for i, t in enumerate(times):
        f.write("gen%02d %.1fs\n" % (i + 1, t))

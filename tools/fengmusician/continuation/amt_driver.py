# -*- coding: utf-8 -*-
"""Driver: run each AMT continuation in a FRESH subprocess (clean CUDA context)
to avoid WDDM 8GB fragmentation that killed the single-process batch.  Resumable.
"""
import os, sys, time, subprocess
FENG = r"~/FengMedia/fengmusician/continuation"
VENV = r"~/FengMedia/fengmusician/notagen/.venv/Scripts/python.exe"
OUT_DIR = os.path.join(FENG, "amt_batch")
PROG = os.path.join(OUT_DIR, "DRIVER.log")
THEMES = ['bwv10','bwv11','bwv123','bwv153','bwv169','bwv180','bwv244','bwv253','bwv276','bwv293']
N = 30; CONT = "28"; SEED0 = 20260952

env = dict(os.environ); env["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"; env["PYTHONUNBUFFERED"] = "1"

def log(m):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), m)
    print(line, flush=True)
    with open(PROG, "a", encoding="utf-8") as f: f.write(line + "\n")

os.makedirs(OUT_DIR, exist_ok=True)
t0 = time.time(); done = 0; skipped = 0; failed = 0
for i in range(N):
    seed = SEED0 + i
    cid = THEMES[i % len(THEMES)]
    name = "amt%02d_%s" % (i+1, cid)
    out = os.path.join(OUT_DIR, name + ".mid")
    if os.path.exists(out) and os.path.getsize(out) > 0:
        skipped += 1; continue
    log("%s cid=%s seed=%d -> subprocess gen..." % (name, cid, seed))
    r = subprocess.run([VENV, os.path.join(FENG, "amt_gen.py"), cid, "4", CONT, str(seed), out],
                       env=env, cwd=FENG, capture_output=True, text=True, timeout=300)
    if r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 0:
        tail = [l for l in r.stdout.splitlines() if "generated" in l or "wrote" in l]
        log("%s OK  %s" % (name, " | ".join(tail[-2:]))); done += 1
    else:
        log("%s FAIL rc=%s err=%s" % (name, r.returncode, (r.stderr or "")[-300:]))
        failed += 1

log("=== DRIVER DONE: %d new, %d skipped, %d failed in %.0fs ===" % (done, skipped, failed, time.time()-t0))

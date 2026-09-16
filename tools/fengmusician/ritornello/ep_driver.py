# -*- coding: utf-8 -*-
"""RITORNELLO episode driver: fresh subprocess per AMT episode (clean CUDA
context; the proven 8GB pattern), resumable (skips existing outputs), one job
at a time, refuses to run while a foreign GPU process holds memory.
"""
import os, sys, json, time, subprocess

WORK = r"~/FengMedia/fengmusician/ritornello"
VENV = r"~/FengMedia/fengmusician/notagen/.venv/Scripts/python.exe"
EPS = os.path.join(WORK, "eps")
LOG = os.path.join(EPS, "EPDRIVER.log")
env = dict(os.environ)
env["PYTORCH_CUDA_ALLOC_CONF"] = "expandable_segments:True"
env["PYTHONUNBUFFERED"] = "1"

def log(m):
    line = "[%s] %s" % (time.strftime("%H:%M:%S"), m)
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")

def gpu_free(max_mb=300, wait_s=120):
    t0 = time.time()
    while True:
        try:
            r = subprocess.run(
                ["nvidia-smi", "--query-compute-apps=pid,used_memory",
                 "--format=csv,noheader,nounits"],
                capture_output=True, text=True, timeout=15)
            busy = [l for l in r.stdout.strip().splitlines() if l and int(l.split(",")[-1]) > max_mb]
        except Exception:
            busy = []
        if not busy:
            return True
        if time.time() - t0 > wait_s:
            return False
        log("GPU busy %s; waiting..." % busy)
        time.sleep(10)

def main():
    os.makedirs(EPS, exist_ok=True)
    plan = json.load(open(os.path.join(WORK, "plan.json"), encoding="utf-8"))
    jobs = []
    for p in plan["pieces"]:
        th = plan["themes"][p["theme"]]
        for i, seed in enumerate(p["seeds"]):
            prompt = th["prompt_R"] if i % 2 == 0 else th["prompt_R5"]
            out = os.path.join(EPS, "%s_e%d.mid" % (p["name"], i + 1))
            jobs.append((p["name"], i + 1, prompt, th["ep_budget_sec"], seed, out))
    t0 = time.time()
    done = skip = fail = 0
    gpu_secs = 0.0
    for name, idx, prompt, cont, seed, out in jobs:
        if os.path.exists(out) and os.path.getsize(out) > 0:
            skip += 1
            continue
        if not gpu_free():
            log("ABORT: GPU occupied by foreign process"); fail += 1; continue
        r0 = time.time()
        r = subprocess.run([VENV, os.path.join(WORK, "amt_ep.py"), prompt,
                            str(cont), str(seed), out],
                           env=env, capture_output=True, text=True, timeout=600)
        dt = time.time() - r0
        ok = r.returncode == 0 and os.path.exists(out) and os.path.getsize(out) > 0
        if ok:
            tail = [l for l in r.stdout.splitlines() if "wrote" in l or "generated" in l]
            log("%s e%d OK %.0fs | %s" % (name, idx, dt, " | ".join(tail[-2:])))
            done += 1; gpu_secs += dt
        else:
            log("%s e%d FAIL rc=%s err=%s" % (name, idx, r.returncode, (r.stderr or "")[-300:]))
            fail += 1
    log("=== DRIVER DONE: %d new, %d skipped, %d failed in %.0fs (gpu-active %.0fs) ==="
        % (done, skip, fail, time.time() - t0, gpu_secs))
    with open(os.path.join(EPS, "gpu_time.json"), "w") as f:
        json.dump({"new": done, "skipped": skip, "failed": fail,
                   "active_gpu_secs": round(gpu_secs, 1),
                   "wall_secs": round(time.time() - t0, 1)}, f, indent=2)

if __name__ == "__main__":
    main()

# -*- coding: utf-8 -*-
"""Render ONLY gate-passing continuation MIDIs to mp3, then verify >=30s and
mean_volume > -40dB.  Output -> fengmusician/output/continuation/pass/.
"""
import os, sys, json, subprocess, re

FENG = r"~/FengMedia/fengmusician"
FS   = os.path.join(FENG, "bin", "fluidsynth.exe")
SF2  = os.path.join(FENG, "soundfonts", "FluidR3_GM_GS.sf2")
BATCH = os.path.join(FENG, "continuation", "amt_batch")
PASS  = os.path.join(FENG, "output", "continuation", "pass")
GATE  = os.path.join(FENG, "continuation", "gate_results.json")
os.makedirs(PASS, exist_ok=True)

def run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True)

def probe_dur(mp3):
    r = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
             "-of", "default=nk=1:nw=1", mp3])
    try:
        return float(r.stdout.strip())
    except Exception:
        return -1

def mean_volume(mp3):
    r = run(["ffmpeg", "-i", mp3, "-af", "volumedetect", "-f", "null", "-"])
    m = re.search(r"mean_volume:\s*(-?[\d.]+)\s*dB", r.stderr)
    return float(m.group(1)) if m else -999.0

data = json.load(open(GATE, encoding="utf-8"))
passers = [os.path.basename(r["file"]) for r in data["results"] if r.get("pass")]
print("Rendering %d passers" % len(passers))
report = []
for mid_name in passers:
    mid = os.path.join(BATCH, mid_name)
    base = mid_name[:-4]
    wav = os.path.join(PASS, base + ".wav")
    mp3 = os.path.join(PASS, base + ".mp3")
    r = run([FS, "-n", "-i", "-g", "0.7", "-r", "44100", "-F", wav, SF2, mid])
    if r.returncode != 0 or not os.path.exists(wav):
        print("FLUIDSYNTH FAIL", mid_name, r.stderr[:200]); continue
    r = run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav,
             "-codec:a", "libmp3lame", "-q:a", "2", mp3])
    os.remove(wav)
    if not os.path.exists(mp3):
        print("FFMPEG FAIL", mid_name); continue
    dur = probe_dur(mp3); vol = mean_volume(mp3)
    ok = dur >= 30.0 and vol > -40.0
    report.append({"file": mp3.replace("\\","/"), "dur_s": round(dur,1),
                   "mean_volume_dB": vol, "ok": ok})
    print("%s dur=%.1fs vol=%.1fdB %s" % (base, dur, vol, "OK" if ok else "REJECT"), flush=True)
    if not ok:
        os.remove(mp3)   # do not deliver a failed render

with open(os.path.join(PASS, "render_report.json"), "w", encoding="utf-8") as f:
    json.dump(report, f, indent=2, ensure_ascii=False)
n_ok = sum(1 for x in report if x["ok"])
print("RENDERED-VERIFIED %d/%d passers -> %s" % (n_ok, len(passers), PASS))

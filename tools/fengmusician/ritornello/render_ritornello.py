# -*- coding: utf-8 -*-
"""Render ritornello hard-gate passers (theme_recur >= 4) with the proven
continuation-line pipeline (fluidsynth + ffmpeg, verify >=30s & mean_volume
> -40dB; failed renders are NOT delivered).  Strict passers (recur AND v3)
go to output/ritornello/pass/; recur-only passers go to
output/ritornello/hard-gate-only/ so the boss can hear the recurrence while
the report lists their exact v3 misses.  Every rendered piece gets a
*_recurrence_timepoints.txt (statement map + detector-confirmed occurrences).
"""
import os, sys, json, subprocess, re

FENG = r"~/FengMedia/fengmusician"
FS   = os.path.join(FENG, "bin", "fluidsynth.exe")
SF2  = os.path.join(FENG, "soundfonts", "FluidR3_GM_GS.sf2")
WORK = os.path.join(FENG, "ritornello")
OUT  = os.path.join(FENG, "output", "ritornello")
PASS, NEAR = os.path.join(OUT, "pass"), os.path.join(OUT, "hard-gate-only")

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

def timepoints_text(row, meta):
    L = ["RITORNELLO recurrence map -- %s (theme %s, %s)" % (row["piece"], row["theme"], row["key"]),
         "total %.1fs | statement grid from stitching meta; occurrences from ritornello_check detector" % row["total_sec"],
         ""]
    for st in meta["statements"]:
        L.append("  %-3s  key=%-5s  bar %2d (%5.1fs) -> bar %2d (%5.1fs)  %s" % (
            st["id"], st["key_area"],
            int(round(st["start_q"] / meta["bpq"])) + 1, st["start_s"],
            int(round((st["start_q"] + (st["end_s"] - st["start_s"]) / meta["sec_per_q"])) / meta["bpq"]) + 1,
            st["end_s"],
            "theme +7 semitones" if st["transposition"] else "theme at tonic"))
    L.append("")
    L.append("detector occurrences (top-line interval-sequence match, sim>=0.80, offset 0 or +7):")
    for o in row["occurrences"]:
        L.append("  t=%5.1fs bar %2d  transp=+%d  sim=%.3f" % (o["t"], o["bar"], o["trans"], o["sim"]))
    L.append("theme_recur = %d (hard gate: >= %d)" % (row["theme_recur"], 4))
    if not row["v3_pass"]:
        L.append("")
        L.append("NOTE: this piece failed quality_gate_v3 only on: " + ", ".join(row["v3_fails"]))
    return "\n".join(L) + "\n"

def render(row, dest):
    name = row["piece"]
    mid = os.path.join(WORK, "pieces", name + ".mid")
    meta = json.load(open(os.path.join(WORK, "pieces", name + "_meta.json"), encoding="utf-8"))
    os.makedirs(dest, exist_ok=True)
    tp = timepoints_text(row, meta)
    with open(os.path.join(WORK, "pieces", name + "_recurrence_timepoints.txt"), "w",
              encoding="utf-8") as f:
        f.write(tp)
    wav = os.path.join(dest, name + ".wav")
    mp3 = os.path.join(dest, name + ".mp3")
    r = run([FS, "-n", "-i", "-g", "0.7", "-r", "44100", "-F", wav, SF2, mid])
    if r.returncode != 0 or not os.path.exists(wav):
        print("FLUIDSYNTH FAIL", name, r.stderr[:200]); return None
    r = run(["ffmpeg", "-y", "-loglevel", "error", "-i", wav,
             "-codec:a", "libmp3lame", "-q:a", "2", mp3])
    os.remove(wav)
    if not os.path.exists(mp3):
        print("FFMPEG FAIL", name); return None
    dur = probe_dur(mp3); vol = mean_volume(mp3)
    ok = dur >= 30.0 and vol > -40.0
    print("%-14s %-15s dur=%5.1fs vol=%5.1fdB %s" % (
        name, os.path.basename(dest), dur, vol, "OK" if ok else "REJECT"), flush=True)
    if not ok:
        os.remove(mp3); return None
    with open(os.path.join(dest, name + "_recurrence_timepoints.txt"), "w",
              encoding="utf-8") as f:
        f.write(tp)
    return {"file": mp3.replace("\\", "/"), "dur_s": round(dur, 1),
            "mean_volume_dB": vol, "strict": row["strict_pass"]}

def main():
    rows = json.load(open(os.path.join(WORK, "gates.json"), encoding="utf-8"))
    report = []
    for row in rows:
        if not row["recur_pass"]:
            print("skip (hard gate fail):", row["piece"]); continue
        r = render(row, PASS if row["strict_pass"] else NEAR)
        if r:
            report.append(r)
    with open(os.path.join(OUT, "render_report.json"), "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)
    print("rendered %d pieces (%d strict) -> %s" % (
        len(report), sum(1 for x in report if x["strict"]), OUT))

if __name__ == "__main__":
    main()

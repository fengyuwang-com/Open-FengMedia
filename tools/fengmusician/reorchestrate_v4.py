# -*- coding: utf-8 -*-
"""reorchestrate_v4.py — 协奏版满编配器：全奏/室内乐按曲式分段交替。

v3 满编但每段一样厚，缺了 ritornello 曲式的听感核心：**R 全奏、插段减薄**。
本脚本读 pieces/<x>_meta.json 的五次再现窗口，逐音判定所属段别（R/R5/E），
R=15 部全奏+定音鼓+tutti 层（CC11 118），R5=属调半全奏（弦+木管+圆号，112），
E=弦乐室内乐+柔笛+轻通奏（96）。通道复用（段在时间上不重叠），共 15 轨。
用法：python reorchestrate_v4.py <piece.mid> <piece_meta.json> <out.mid>
"""
import sys, json, re, mido

LETTER_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}
EXPR = {"E": 96, "R5": 112, "R": 118}
# (voice, bank, program, {kind: gain}, pan, 注释)  voice: 0S 1A 2T 3B / -1=生成
LAYOUT = [
    (0, 0, 40, {"R": 1.00, "R5": 1.00, "E": 0.95}, 32, "Violin I"),
    (0, 0, 40, {"R": 0.70, "R5": 0.70, "E": 0.55}, 48, "Violin II"),
    (1, 0, 41, {"R": 1.00, "R5": 1.00, "E": 0.95}, 58, "Viola"),
    (2, 0, 42, {"R": 1.00, "R5": 1.00, "E": 0.95}, 70, "Cello"),
    (3, 0, 43, {"R": 1.00, "R5": 1.00, "E": 0.90}, 88, "Double Bass"),
    (3, 0, 19, {"R": 0.22, "R5": 0.20, "E": 0.15}, 64, "Pipe Organ"),
    (0, 0, 49, {"R": 0.28}, 64, "Slow Strings pad"),
    (0, 0, 73, {"R": 0.45, "R5": 0.40, "E": 0.35}, 55, "Flute"),
    (0, 0, 68, {"R": 0.38, "R5": 0.42}, 73, "Oboe"),
    (1, 0, 71, {"R": 0.45}, 61, "Clarinet"),
    (2, 0, 70, {"R": 0.50}, 67, "Bassoon"),
    (1, 0, 60, {"R": 0.40, "R5": 0.48}, 79, "French Horns"),
    (3, 0, 57, {"R": 0.40}, 73, "Trombone"),
    (-1, 0, 47, {"R": 0.75, "R5": 0.75}, 64, "Timpani"),
    (0, 12, 48, {"R": 0.20}, 64, "Full Orchestra tutti"),
]


def key_pcs(meta):
    head = meta["key"].split()[0]
    pc = LETTER_PC[head[0].upper()]
    if "b" in head[1:]:
        pc -= 1
    return pc, (pc + 7) % 12


def kind_windows(meta, tpb):
    """[(start_tick, end_tick, kind)] 按五再现窗口；R5=有移调的再现。"""
    spq = meta["sec_per_q"]
    win = []
    for s in meta["statements"]:
        t0 = int(s["start_q"] * tpb)
        t1 = int(s["end_s"] / spq * tpb)
        win.append((t0, t1, "R5" if s["transposition"] else "R"))
    return win


def kind_at(tick, win):
    for t0, t1, k in win:
        if t0 <= tick < t1:
            return k
    return "E"


def main(in_mid, in_meta, out_path):
    src = mido.MidiFile(in_mid)
    meta = json.load(open(in_meta, encoding="utf-8"))
    tpb = src.ticks_per_beat
    win = kind_windows(meta, tpb)
    pcs = key_pcs(meta)
    voices = [t for t in src.tracks[1:] if any(
        m.type == "note_on" and m.velocity > 0 for m in t)]
    if len(voices) != 4:
        sys.exit(f"expect 4 voices, got {len(voices)}")
    dst = mido.MidiFile(type=1, ticks_per_beat=tpb)
    head = mido.MidiTrack()
    for m in src.tracks[0]:
        if m.type in ("set_tempo", "time_signature", "key_signature"):
            head.append(m.copy())
    dst.tracks.append(head)
    ch = 0
    ntime = 0
    for voice, bank, prog, gains, pan, label in LAYOUT:
        tr = mido.MidiTrack(); tr.name = label
        if ch == 9:
            ch += 1
        if bank:
            tr.append(mido.Message("control_change", control=0, value=bank, channel=ch, time=0))
        tr.append(mido.Message("program_change", program=prog, channel=ch, time=0))
        tr.append(mido.Message("control_change", control=10, value=pan, channel=ch, time=0))
        evs = []  # (abs_tick, prio, msg)  prio: 0=off 1=cc 2=on
        if voice == -1:  # 定音鼓：低音轨结构长音（主/属），再现窗口内才进
            t = 0; pend = None; last = -10**9
            for m in voices[3]:
                t += m.time
                if m.type == "note_on" and m.velocity > 0:
                    pend = (t, m)
                elif m.type == "note_off" and pend and pend[1].note == m.note:
                    t0, nn = pend; pend = None
                    k = kind_at(t0, win)
                    if (t - t0 >= tpb + tpb // 2 and nn.note % 12 in pcs
                            and t - last >= tpb and k in gains):
                        last = t; ntime += 1
                        p = 40 + ((nn.note % 12 - 4) % 12)
                        evs.append((t0, 2, mido.Message("note_on", channel=ch,
                                     note=p, velocity=int(127 * gains[k]))))
                        evs.append((t0 + min(t - t0, 2 * tpb), 0,
                                    mido.Message("note_off", channel=ch, note=p)))
        else:
            t = 0; pend = None
            for m in voices[voice]:
                t += m.time
                if m.type == "note_on" and m.velocity > 0:
                    pend = (t, m)
                elif m.type == "note_off" and pend and pend[1].note == m.note:
                    t0, nm = pend; pend = None
                    k = kind_at(t0, win)
                    if k in gains:
                        g = gains[k]
                        evs.append((t0, 2, nm.copy(
                            channel=ch, velocity=max(1, int(nm.velocity * g)))))
                    evs.append((t, 0, m.copy(channel=ch)))
        cur = kind_at(0, win)
        evs.append((0, 1, mido.Message("control_change", control=11,
                     value=EXPR[cur])))
        prev = cur
        for tick, _p, _m in sorted(evs):
            k = kind_at(tick, win)
            if k != prev:
                evs.append((tick, 1, mido.Message("control_change",
                             control=11, value=EXPR[k])))
                prev = k
        cur_t = 0
        for tick, prio, msg in sorted(evs, key=lambda x: (x[0], x[1])):
            msg.time = max(0, tick - cur_t); cur_t = tick; tr.append(msg)
        dst.tracks.append(tr)
        ch += 1
    dst.save(out_path)
    print(out_path, "tracks:", len(dst.tracks), "key:", meta["key"],
          "timpani:", ntime, "windows:", [(a, b, k) for a, b, k in win])


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])

# -*- coding: utf-8 -*-
"""reorchestrate_v3.py — 满编交响乐配器（GeneralUser GS 实测音色）。

丰羽判 quartet/orchestra 版「不是完整交响乐团」。本脚本把 SATB 四声部
扩编成 15 分部的管弦乐总谱（≤16 MIDI 通道，避开 ch9 鼓道）：
  弦乐组分部 VlnI/VlnII/Vla/Vc/Cbs + Slow Strings 垫
  木管组 Fl/Obo/Cl/Bsn 同度叠奏
  铜管 Horns+Trombone 垫中低音
  定音鼓=从低音声部生成的主/属持续音结构点（时长≥3拍）
  管风琴(19)通奏低音粘合 + bank12 p48 "Full Orchestra" 全奏层模拟
声像 CC10 按乐团坐位（0最左127最右，64中）。GM 编号全部 GUGS phdr 实测。
用法：python reorchestrate_v3.py <piece.mid> <piece_meta.json> <out.mid>
"""
import sys, json, re, mido

# (voice 0=S 1=A 2=T 3=B, bank, program, gain, pan, 注释)
LAYOUT = [
    (0, 0, 40, 1.00, 32,  "Violin I"),
    (0, 0, 40, 0.70, 48,  "Violin II"),
    (1, 0, 41, 1.00, 58,  "Viola"),
    (2, 0, 42, 1.00, 70,  "Cello"),
    (3, 0, 43, 1.00, 88,  "Double Bass"),
    (0, 0, 49, 0.28, 64,  "Slow Strings pad(S)"),
    (3, 0, 19, 0.22, 64,  "Pipe Organ continuo"),
    (-1, 0, 47, 0.75, 64, "Timpani(generated)"),
    (0, 0, 73, 0.45, 55,  "Flute"),
    (0, 0, 68, 0.38, 73,  "Oboe"),
    (1, 0, 71, 0.45, 61,  "Clarinet"),
    (2, 0, 70, 0.50, 67,  "Bassoon"),
    (1, 0, 60, 0.40, 79,  "French Horns"),
    (3, 0, 57, 0.40, 73,  "Trombone"),
    (0, 12, 48, 0.20, 64, "Full Orchestra tutti(S)"),
]
LETTER_PC = {"C":0,"D":2,"E":4,"F":5,"G":7,"A":9,"B":11}
TIMP_MIN_TICKS = 1800  # ≥3 拍的低音结构音才配定音鼓


def key_pcs(meta):
    m = re.match(r"([A-Ga-g])[b#]?\s+(major|minor)", meta["key"])
    pc = LETTER_PC[m.group(1).upper()]
    if "b" in meta["key"].split()[0]:
        pc -= 1
    return pc, (pc + 7) % 12


def main(in_mid, in_meta, out_path):
    src = mido.MidiFile(in_mid)
    meta = json.load(open(in_meta, encoding="utf-8"))
    pcs = key_pcs(meta)
    tpb = src.ticks_per_beat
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
    for voice, bank, prog, gain, pan, label in LAYOUT:
        tr = mido.MidiTrack(); tr.name = label
        if ch == 9:
            ch += 1
        if bank:
            tr.append(mido.Message("control_change", control=0, value=bank, channel=ch, time=0))
        tr.append(mido.Message("program_change", program=prog, channel=ch, time=0))
        tr.append(mido.Message("control_change", control=10, value=pan, channel=ch, time=0))
        if voice == -1:  # 定音鼓：从 B 轨生成（绝对 tick 累加后转 delta）
            evs, pend, last = [], None, -10**9
            t = 0
            for m in voices[3]:
                t += m.time
                if m.type == "note_on" and m.velocity > 0:
                    pend = (t, m)
                elif m.type == "note_off" and pend and pend[1].note == m.note:
                    t0, nn = pend; pend = None
                    if (t - t0 >= TIMP_MIN_TICKS and nn.note % 12 in pcs
                            and t - last >= tpb):
                        last = t
                        # 定音鼓按音级定音：以 E2(40) 为基，pc 映到 40-51 区
                        p = 40 + ((nn.note % 12 - 4) % 12)
                        evs.append((t0, mido.Message("note_on", note=p,
                                     velocity=int(127*gain), time=0)))
                        evs.append((t0 + min(t - t0, 2*tpb),
                                    mido.Message("note_off", note=p, time=0)))
            cur = 0
            for t0, msg in sorted(evs, key=lambda x: x[0]):
                msg.time = max(0, t0 - cur); cur = t0; tr.append(msg)
        else:
            for m in voices[voice]:
                if m.type in ("note_on", "note_off"):
                    mm = m.copy(channel=ch)
                    if m.type == "note_on" and gain < 1.0:
                        mm.velocity = max(1, int(m.velocity * gain))
                    tr.append(mm)
        dst.tracks.append(tr)
        ch += 1
    dst.save(out_path)
    hits = sum(1 for t in dst.tracks if t.name.startswith("Timpani")
               for m in t if m.type == "note_on")
    print(out_path, "tracks:", len(dst.tracks), "channels:", ch,
          "key:", meta["key"], "timpani_hits:", hits)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])

# -*- coding: utf-8 -*-
"""reorchestrate_v2.py — 为 GeneralUser GS (GUGS) 定制的回旋曲重配器。

与 v1 (reorchestrate.py) 的差异：
  1. 音色项支持 (bank, program)，bank>0 时发送 CC0 bank-select；
  2. 方案针对 GUGS phdr 实测音色（288 presets）：
     quartet   S/A/T/B → 40/41/42/43（GUGS Violin/Viola/Cello/Double Bass，
               多层采样，比 FluidR3 同程序号厚）
     orchestra 主体同上；叠奏 = 木管（flute73/oboe68/clarinet71/bassoon70）×0.5
               + Slow Strings 合奏垫(49)×0.30 逐声部加厚（chorale 连续性）
     gugs_pad  仅主体弦乐 + 全局 Slow Strings 垫（干净对照方案）
用法：python reorchestrate_v2.py <in.mid> <scheme> <out.mid>
"""
import sys, mido

# 层定义：(instrument, gain)，instrument = program 或 (bank, program)
SCHEMES = {
    "quartet": [
        [(40, 1.0)],
        [(41, 1.0)],
        [(42, 1.0)],
        [(43, 1.0)],
    ],
    "orchestra": [
        [(40, 1.0), (73, 0.50), (49, 0.30)],   # S: violin + flute + strings pad
        [(41, 1.0), (68, 0.50), (49, 0.30)],   # A: viola + oboe
        [(42, 1.0), (71, 0.50), (49, 0.30)],   # T: cello + clarinet
        [(43, 1.0), (70, 0.50), (49, 0.30)],   # B: double bass + bassoon
    ],
    "gugs_pad": [
        [(40, 1.0), (49, 0.28)],
        [(41, 1.0), (49, 0.28)],
        [(42, 1.0), (49, 0.28)],
        [(43, 1.0), (49, 0.28)],
    ],
}

def prog_bank(inst):
    return inst if isinstance(inst, tuple) else (0, inst)

def clone_voice(trk, inst, ch, gain):
    bank, prog = prog_bank(inst)
    out = mido.MidiTrack()
    out.name = trk.name
    if bank > 0:
        out.append(mido.Message("control_change", control=0, value=bank, channel=ch, time=0))
    out.append(mido.Message("program_change", program=prog, channel=ch, time=0))
    for m in trk:
        if m.type in ("note_on", "note_off"):
            mm = m.copy(channel=ch)
            if m.type == "note_on" and gain < 1.0:
                mm.velocity = max(1, int(m.velocity * gain))
            out.append(mm)
    return out

def main(in_path, scheme, out_path):
    if scheme not in SCHEMES:
        sys.exit(f"unknown scheme {scheme}; use {list(SCHEMES)}")
    src = mido.MidiFile(in_path)
    dst = mido.MidiFile(type=1, ticks_per_beat=src.ticks_per_beat)
    head = mido.MidiTrack()
    for m in src.tracks[0]:
        if m.type in ("set_tempo", "time_signature", "key_signature"):
            head.append(m.copy())
    head.name = src.tracks[0].name
    dst.tracks.append(head)
    voices = [t for t in src.tracks[1:] if any(
        m.type == "note_on" and m.velocity > 0 for m in t)]
    if len(voices) != 4:
        sys.exit(f"expect 4 voice tracks, got {len(voices)}")
    ch = 0
    for trk, layers in zip(voices, SCHEMES[scheme]):
        for inst, gain in layers:
            if ch == 9:  # GM 通道 10 是鼓组，跳过
                ch += 1
            dst.tracks.append(clone_voice(trk, inst, ch, gain))
            ch += 1
    dst.save(out_path)
    print(out_path, "tracks:", len(dst.tracks), "scheme:", scheme)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])

# -*- coding: utf-8 -*-
"""reorchestrate.py — 把回旋产线 SATB 四声部 MIDI 重配器（GM 程序号方案）。

背景：build_pieces.py 把四声部硬编码 PROG=53（GM "Ohh Voices" 合成人声垫），
丰羽验收判"这什么乐器"不合格。本脚本按方案重写每轨 program_change，不改音符。

方案（40=Violin 41=Viola 42=Cello 43=Contrabass 均自 FluidR3 phdr 实测）：
  piano    全轨→0，配 SalamanderGrandPiano-V3.sf2（音乐厅三角钢琴）
  quartet  S/A/T/B → 40/41/42/43（弦乐四重奏）
  orchestra 弦乐本体 + 木管八度外同度叠奏：S→40+73 flute, A→41+68 oboe,
           T→42+71 clarinet, B→43+70 bassoon；叠奏轨力度×0.6 不抢主体
用法：python reorchestrate.py <in.mid> <scheme> <out.mid>
"""
import sys, mido

SCHEMES = {
    "piano":     [(0,), (0,), (0,), (0,)],
    "quartet":   [(40,), (41,), (42,), (43,)],
    "orchestra": [(40, 73), (41, 68), (42, 71), (43, 70)],  # (主体, 叠奏...)
}
DOUBLE_GAIN = 0.6

def clone_voice(trk, prog, ch, gain):
    out = mido.MidiTrack()
    out.name = trk.name
    out.append(mido.Message("program_change", program=prog, channel=ch, time=0))
    for m in trk:
        if m.type in ("note_on", "note_off"):
            mm = m.copy(channel=ch)
            if m.type == "note_on" and gain < 1.0:
                mm.velocity = max(1, int(m.velocity * gain))
            out.append(mm)
    return out

def trk_channel(trk):
    for m in trk:
        if m.type in ("program_change", "note_on"):
            return m.channel
    return 0

def main(in_path, scheme, out_path):
    if scheme not in SCHEMES:
        sys.exit(f"unknown scheme {scheme}; use {list(SCHEMES)}")
    src = mido.MidiFile(in_path)
    dst = mido.MidiFile(type=1, ticks_per_beat=src.ticks_per_beat)
    head = mido.MidiTrack()  # 轨0：tempo/拍号等元信息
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
    for trk, progs in zip(voices, SCHEMES[scheme]):
        for i, p in enumerate(progs):
            gain = 1.0 if i == 0 else DOUBLE_GAIN
            dst.tracks.append(clone_voice(trk, p, ch, gain))
            ch += 1
    dst.save(out_path)
    print(out_path, "tracks:", len(dst.tracks), "scheme:", scheme)

if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3])

#!/usr/bin/env python
"""Humanizer: turn a mechanical MIDI into an expressive performance.

Usage: python humanize.py in.mid out.mid

Layer applied (pure mido, no music21):
  1. Tempo rubato   - per-phrase arcs, ritardando at phrase ends,
                      gentle accelerando into phrase starts, slow +-5% drift.
  2. Dynamics       - voice balance (soprano +10, inner -10, bass firm),
                      per-phrase crescendo/decrescendo arcs (+-15),
                      cadence notes emphasized, weak beats -10.
  3. Articulation   - non-cadence notes shortened to 90% (detache),
                      cadence chords kept full length.
"""
import sys
import math
import mido

TEMPO_DRIFT = 0.05        # +-5% slow overall tempo variation
RIT_FACTOR = 0.92         # final tempo multiplier at a phrase end (-8%)
RIT_SPAN_BEATS = 1.0      # ritardando spans the last ~1 beat of a phrase
ACC_FACTOR = 1.03         # accelerando into phrase start (+3%)
DYN_ARC = 15              # velocity swing of the per-phrase crescendo arc
VOICE_TOP = 10            # soprano boost
VOICE_INNER = -10         # inner voices softer
WEAK_BEAT_PENALTY = 10    # weak-beat penalty
CADENCE_BOOST = 8         # phrase-end (cadence) note emphasis
ARTIC_RATIO = 0.90        # detache: keep 90% of written duration
BEAT_GAP = 1.0            # gap (beats) in soprano/bass that ends a phrase
BLOCK_BARS = 4            # fallback phrase length


def analyze_voices(track_notes):
    """track_notes: list per track of [(start_tick, end_tick, pitch)]."""
    starts = []
    for notes in track_notes:
        for s, e, p in notes:
            starts.append((s, p))
    if not starts:
        return set()
    top = max(p for _, p in starts)
    bottom = min(p for _, p in starts)
    return {"top": top, "bottom": bottom}


def build_phrases(events, tpb, total_ticks):
    """Phrase boundaries from soprano/bass gaps >= 1 beat, else 4-bar blocks."""
    timeline = []
    for start, _, _, pitch, _ in events:
        timeline.append((start, pitch))
    timeline.sort()
    pitches = [p for _, p in timeline]
    if pitches:
        top, bottom = max(pitches), min(pitches)
    else:
        top = bottom = 60
    # note end times per pitch class (soprano/bass)
    boundaries = set()
    for start, dur, pitch, _, _ in events:
        if pitch in (top, bottom):
            boundaries.add(start + dur)  # potential phrase end
    phrase_ends = set()
    for end in boundaries:
        # gap = next onset in same voice after end
        nexts = [s for s, _, _, _, _ in events if p in (top, bottom) and s >= end]
        if nexts:
            nxt = min(nexts)
            if (nxt - end) / tpb >= BEAT_GAP:
                phrase_ends.add(end)
        else:
            phrase_ends.add(end)
    # fallback: 4-bar blocks
    block = BLOCK_BARS * 4 * tpb
    for t in range(block, total_ticks, block):
        phrase_ends.add(t)
    return sorted(phrase_ends)


def tempo_multiplier(tick, tpb, phrase_ends, drift_phase):
    """Rubato curve: accelerando into phrase start, ritardando into end,
    plus a smooth global +-5% drift."""
    m = 1.0 + TEMPO_DRIFT * math.sin(drift_phase + tick / (8.0 * tpb))
    # find enclosing phrase
    prev_end = 0
    next_end = None
    for e in phrase_ends:
        if e <= tick:
            prev_end = e
        elif e > tick:
            next_end = e
            break
    if next_end is None:
        next_end = tick + 4 * tpb
    span = max(next_end - prev_end, tpb)
    pos = (tick - prev_end) / span  # 0..1 within phrase
    # accelerando: first 15% of phrase eases from 0.97 to 1.0
    if pos < 0.15:
        m *= 1.0 - (1.0 - ACC_FACTOR) * (0.15 - pos) / 0.15
    # ritardando: last RIT_SPAN_BEATS before phrase end slows to RIT_FACTOR
    rit_ticks = RIT_SPAN_BEATS * tpb
    dist = next_end - tick
    if dist < rit_ticks:
        frac = 1.0 - dist / rit_ticks  # 0..1 approaching cadence
        m *= 1.0 - (1.0 - RIT_FACTOR) * frac
    return m


def main():
    if len(sys.argv) != 3:
        print(__doc__)
        sys.exit(1)
    inp, outp = sys.argv[1:3]
    mid = mido.MidiFile(inp)
    tpb = mid.ticks_per_beat

    # Collect note on/off pairs per original track.
    track_notes = []   # per track: list of (start, end, pitch, channel, velocity)
    for tr in mid.tracks:
        t, open_notes = 0, {}
        notes = []
        for msg in tr:
            t += msg.time
            if msg.type == "note_on" and msg.velocity > 0:
                open_notes.setdefault((msg.channel, msg.note), []).append((t, msg.velocity))
            elif msg.type in ("note_off", "note_on"):
                key = (msg.channel, msg.note)
                if open_notes.get(key):
                    st, vel = open_notes[key].pop(0)
                    notes.append((st, t, msg.note, msg.channel, vel))
        track_notes.append(notes)

    all_notes = [n for notes in track_notes for n in notes]
    if not all_notes:
        sys.exit("no notes found")
    total_ticks = max(e for _, e, _, _, _ in all_notes) + tpb
    phrase_ends = build_phrases(all_notes, tpb, total_ticks)

    # Voice identification by pitch extremes.
    pitches = [p for _, _, p, _, _ in all_notes]
    top_pitch, bottom_pitch = max(pitches), min(pitches)

    out = mido.MidiFile(type=mid.type, ticks_per_beat=tpb)

    for ti, tr in enumerate(mid.tracks):
        notes = track_notes[ti]
        # phrase-local dynamics arc: map note start -> phrase index
        def phrase_pos(tick):
            prev, idx = 0, 0
            for i, e in enumerate(phrase_ends):
                if e <= tick:
                    prev, idx = e, i
                else:
                    return prev, e, i
            return prev, tick + tpb * 4, len(phrase_ends)

        # build events: apply dynamics/articulation to note boundaries
        events = []  # (abs_tick, msg)
        for (st, en, pitch, ch, vel) in notes:
            if pitch >= top_pitch:
                vel += VOICE_TOP
            elif pitch <= bottom_pitch:
                pass  # bass stays firm
            else:
                vel += VOICE_INNER
            # per-phrase crescendo/decrescendo arc (peak mid-phrase)
            prev_end, next_end, _ = phrase_pos(st)
            span = max(next_end - prev_end, 1)
            pos = min(max((st - prev_end) / span, 0.0), 1.0)
            vel += int(round(DYN_ARC * math.sin(math.pi * pos) * (1 if pos < 0.5 else 1)))
            # weak-beat penalty: offbeat (beat fraction != 0) gets -10
            beat_pos = (st / tpb) % 1.0
            if beat_pos > 0.05:
                vel -= WEAK_BEAT_PENALTY
            # cadence emphasis: notes inside last rit span of a phrase
            if next_end - st <= RIT_SPAN_BEATS * tpb:
                vel += CADENCE_BOOST
            vel = max(1, min(127, vel))
            # articulation: shorten non-cadence notes to 90%
            dur = en - st
            if next_end - st > RIT_SPAN_BEATS * tpb:
                dur = max(int(dur * ARTIC_RATIO), dur - tpb // 4, 10)
            events.append((st, mido.Message("note_on", note=pitch, velocity=vel, channel=ch)))
            events.append((st + dur, mido.Message("note_off", note=pitch, velocity=0, channel=ch)))

        # tempo rubato: rewrite set_tempo messages into a dense curve
        # strategy: sample tempo every half-beat across the piece for this
        # first tempo track only (track 0), others keep non-tempo events.
        if ti == 0:
            drift_phase = 0.0
            cur_tick = 0
            base_usp = 500000
            for msg in tr:
                if msg.type == "set_tempo":
                    base_usp = msg.tempo
            half = tpb // 2
            end_tick = total_ticks + 4 * tpb
            t = 0
            while t < end_tick:
                m = tempo_multiplier(t, tpb, phrase_ends, drift_phase)
                usp = int(base_usp / max(m, 0.05))
                events.append((t, mido.MetaMessage("set_tempo", tempo=usp)))
                t += half
            # drop original tempo messages, keep markers/text/copyright etc.
            t = 0
            kept = []
            for msg in tr:
                t += msg.time
                if msg.type == "set_tempo":
                    continue
                kept.append((t, msg))
            events.extend(kept)
        else:
            t = 0
            for msg in tr:
                t += msg.time
                if msg.type == "set_tempo":
                    continue  # tempo handled on track 0
                events.append((t, msg))

        events.sort(key=lambda e: e[0])
        new_tr = mido.MidiTrack()
        last = 0
        for tick, msg in events:
            msg.time = tick - last
            last = tick
            new_tr.append(msg)
        out.tracks.append(new_tr)

    out.save(outp)
    print(f"wrote {outp}: {len(out.tracks)} tracks, tpb={tpb}, "
          f"{len(phrase_ends)} phrase boundaries")


if __name__ == "__main__":
    main()

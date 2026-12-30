#!/usr/bin/env python3
"""Finds where bar 1 of a song's chart falls in its recording, by listening for the tune.

    python find-start.py chimera/songs/dare.song

The chart is never questioned: its words, their beats and their notes all come from the sheet and
are taken as true. This only looks for the one number the sheet cannot give — the moment the
recording reaches bar 1 — and prints the line to put in the song file.

How it listens: the sheet says that at a certain moment a certain note is sung. So the chart is
laid over the recording at every plausible moment, and at each one we ask how much sound there is
at exactly those pitches at exactly those times. Drums and handclaps are loud at every pitch at
once, so they help no shift more than another and drop out of the answer; a sung note is loud at
its own pitch and quiet elsewhere, so the right shift stands out.

Two warnings it may give:

  "too close to call"   several shifts score alike, usually because the song repeats itself. The
                        answer has to come from your ear instead.
  "nothing stands out"  the recording may be the wrong one, or the chart's pitches may be an
                        octave out (Ultimate Guitar vocal sheets are written an octave high).
"""
import argparse
import subprocess
import sys
from pathlib import Path

import numpy as np
from scipy.signal import stft

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "chimera"))
import song as songs                                # noqa: E402  (the .song reader)

RATE = 22050                 # enough for singing: everything we listen for is below 2 kHz
HOP = 256                    # a reading every 11.6 ms
LOOK = 25.0                  # how far into the recording bar 1 might be, in seconds
STEP = 0.01                  # how finely we try
HARMONICS = (1, 2, 3)        # a sung note is heard at its own pitch and at twice and three times it


def hear(mp3):
    """The recording as a picture of which pitches are sounding when."""
    raw = subprocess.run(["ffmpeg", "-v", "quiet", "-i", str(mp3), "-ac", "1", "-ar", str(RATE),
                          "-f", "s16le", "-"], capture_output=True).stdout
    if not raw:
        raise SystemExit(f"ffmpeg could not read {mp3}. Is ffmpeg installed and the file sound?")
    wave = np.frombuffer(raw, dtype="<i2").astype(np.float32) / 32768
    freqs, times, spectrum = stft(wave, RATE, nperseg=2048, noverlap=2048 - HOP)
    power = np.abs(spectrum)
    # How loud each moment is overall, so a loud passage does not win just by being loud.
    everywhere = power.sum(axis=0) + 1e-9
    return freqs, times, power / everywhere, len(wave) / RATE


def notes_of(one):
    """Every sung note in the chart: when it starts, how long it lasts, and its pitch."""
    sec = 60 / one["bpm"]
    out = []
    for line in one["lines"]:
        for syllable in line["syllables"]:
            for note in syllable.get("notes") or []:
                out.append((note["start"] * sec, max(.08, note["len"] * sec), note["pitch"]))
    return out


def main():
    ap = argparse.ArgumentParser(description="Finds where bar 1 of a chart falls in its recording.")
    ap.add_argument("song", type=Path, help="chimera/songs/<id>.song")
    ap.add_argument("--mp3", type=Path, help="the recording, if it is not the one in songs/<folder>/")
    ap.add_argument("--octave", type=int, default=0, help="shift the chart's pitches by this many octaves")
    args = ap.parse_args()

    one = songs.load(args.song)
    mp3 = args.mp3
    if mp3 is None:
        import serve                                 # it already knows how to find a song's recording
        mp3 = serve.recording(one["id"])
        if mp3 is None:
            raise SystemExit(f"No recording for {one['id']}. Give one with --mp3.")
    print(f"{one['title']} — {one['artist']}: {one['beats']:g} beats at {one['bpm']:g} bpm "
          f"= {one['beats'] * 60 / one['bpm']:.1f} s")
    print(f"listening to {Path(mp3).name}")

    freqs, times, power, length = hear(mp3)
    print(f"recording is {length:.1f} s long\n")

    sung = notes_of(one)
    if not sung:
        raise SystemExit("This chart has no notes, so there is nothing to listen for.")

    # Which row of the picture each note's pitch and its harmonics fall on.
    rows, when, last = [], [], []
    for start, held, pitch in sung:
        hz = 440 * 2 ** ((pitch + 12 * args.octave - 69) / 12)
        rows.append([int(np.argmin(np.abs(freqs - hz * h))) for h in HARMONICS])
        when.append(start)
        last.append(held)
    rows, when, last = np.array(rows), np.array(when), np.array(last)
    gap = times[1] - times[0]

    def listen(shift):
        """How much of the chart's own tune is actually there, with the chart moved by `shift`."""
        begin = ((when + shift) / gap).astype(int)
        end = ((when + shift + np.minimum(last, .5)) / gap).astype(int)
        keep = (begin >= 0) & (end < power.shape[1])
        if keep.sum() < len(when) * .6:              # most of the chart must land inside the recording
            return 0.0
        total = 0.0
        for row, a, b in zip(rows[keep], begin[keep], end[keep]):
            total += power[row, a:b + 1].max(axis=1).sum()
        return total / keep.sum()

    shifts = np.arange(-1.0, LOOK, STEP)
    scores = np.array([listen(s) for s in shifts])
    best = int(np.argmax(scores))

    # The best few moments that are not the same moment twice.
    apart, chosen = [], []
    for i in np.argsort(scores)[::-1]:
        if all(abs(shifts[i] - shifts[j]) > .3 for j in chosen):
            chosen.append(i); apart.append(i)
        if len(chosen) == 5:
            break

    print("the five best moments, each a different one:")
    for i in chosen:
        print(f"  bar 1 at {shifts[i]:7.3f} s   how much of the tune is there: {scores[i]:.4f}")

    runner = scores[chosen[1]] if len(chosen) > 1 else 0
    lead = scores[best] / (runner or 1)
    print()
    if scores[best] <= 0:
        print("nothing stands out. Check the recording is the right one, and try --octave -1 or 1.")
    elif lead < 1.05:
        print(f"too close to call: the best is only {lead:.2f}x the next. This song repeats itself "
              "too much to hear the difference. Set it by ear.")
    else:
        print(f"a clear answer: {lead:.2f}x the next best.")
        print(f"\nPut this line in the head of {args.song}:\n\n    track start: {shifts[best]:.2f}\n")


if __name__ == "__main__":
    main()

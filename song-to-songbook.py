#!/usr/bin/env python3
"""Turns a Chimera song file into a song for the karaoke player.

    python song-to-songbook.py chimera/songs/agony.song --chords chords/agony.txt

The sheet path: the words, their syllables and the beat each one falls on all come from the
song file, which was read from the vocals PDF. Nothing is listened to and nothing is guessed,
so the lyrics are right and their timing is exact. The chords come from a chord file you write
beside it, bar by bar, from the "lyrics chords" PDF.

The result is appended to karaoke-songs.txt. In the player: Open songbook, Add new songs.

For a recording with no sheets, use song-to-karaoke.py instead: it listens and works everything
out, at the cost of hearing 40-88 % of the words right.

The chord file is bars between | bars, as many as the song file says:

    # Agony, from lyrics chords.pdf
    [Intro]   | C#m | A | E | B |
    [Verse 1] | C#m | A | E | B |
              | C#m A | E | - | B |      two chords share a bar; - carries the last one on

Section names in [brackets] and # comments are ignored; they are only there to read by.
Write N.C. for a bar that is deliberately without a chord.
"""
import argparse
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE / "chimera"))
import song as songs                                      # noqa: E402  the .song reader, which checks every bar

NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]
SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
FLAT = ["C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"]
STEP = dict(C=0, D=2, E=4, F=5, G=7, A=9, B=11)
MAJ = [6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88]
MIN = [6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17]
TONES = {"": [0, 4, 7], "m": [0, 3, 7], "7": [0, 4, 7, 10], "m7": [0, 3, 7, 10], "maj7": [0, 4, 7, 11],
         "dim": [0, 3, 6], "aug": [0, 4, 8], "sus4": [0, 5, 7], "sus2": [0, 2, 7]}


def say(text):
    print("  " + text, flush=True)


# ---------- the chords ----------
def pc(name):
    return (STEP[name[0]] + name.count("#") - name.count("b")) % 12


def kind_of(q):
    """The chord's quality, kept to the few kinds that are quick to read on stage."""
    q = q.strip()
    low = q.lower()
    if low.startswith(("maj7", "maj9", "ma7", "m7+")) or q.startswith("M7"):
        return "maj7"
    if low.startswith(("min", "m")) and not low.startswith("maj"):
        return "m7" if "7" in low else "m"
    if low.startswith(("dim", "°", "o")):
        return "dim"
    if low.startswith(("aug", "+")):
        return "aug"
    if low.startswith("sus2"):
        return "sus2"
    if low.startswith("sus"):
        return "sus4"
    if (low[:1] and low[:1] in "79") or low[:2] in ("11", "13"):
        return "7"
    return ""


CARRY = object()                                          # "-": the bar keeps the chord before it


def read_chord(token):
    if token in ("-", "..", "--"):
        return CARRY
    if re.fullmatch(r"[Nn]\.?[Cc]\.?", token):
        return None
    m = re.fullmatch(r"([A-G][#b]?)([^/]*)(?:/[A-G][#b]?)?", token)
    if not m:
        raise ValueError(f'"{token}" is not a chord I can read')
    return pc(m[1]), kind_of(m[2])


def read_chord_file(path, bar_count, per_bar):
    """One chord per beat, from a file of bars between | bars."""
    # a comment is a whole line: # is part of chord names like C#m
    text = re.sub(r"(?m)^[ \t]*#[^\n]*", " ", path.read_text(encoding="utf-8"))
    text = re.sub(r"\[[^\]\n]*\]", " ", text)             # section names are only there to read by
    bars = [b for b in (seg.split() for seg in text.split("|")) if b]
    if len(bars) != bar_count:
        raise SystemExit(f"{path.name}: {len(bars)} bars, but the song file has {bar_count}. "
                         f"Count the | bars: every bar of the song needs one, even an empty one written | - |.")
    line, last = [], None
    for n, bar in enumerate(bars, 1):
        try:
            got = [read_chord(t) for t in bar]
        except ValueError as e:
            raise SystemExit(f"{path.name}, bar {n}: {e}")
        got = [last if c is CARRY else c for c in got]
        if len(got) > per_bar:
            raise SystemExit(f"{path.name}, bar {n}: {len(got)} chords in a bar of {per_bar} beats")
        share = per_bar // len(got)
        for i, c in enumerate(got):                       # chords share the bar evenly
            line += [c] * (share + (per_bar - share * len(got) if i == len(got) - 1 else 0))
        last = got[-1]
    return line


def corr(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    da, db = [x - ma for x in a], [y - mb for y in b]
    bottom = (sum(x * x for x in da) * sum(y * y for y in db)) ** 0.5
    return sum(x * y for x, y in zip(da, db)) / bottom if bottom else 0.0


def find_key(line):
    """The key the chords are in, as (tonic, minor)."""
    h, on = [0.0] * 12, [[0.0, 0.0] for _ in range(12)]
    for ch in line:
        if ch:
            for t in TONES[ch[1]]:
                h[(ch[0] + t) % 12] += 1
            h[ch[0]] += 1
            on[ch[0]][int(ch[1].startswith("m") and ch[1] != "maj7")] += 1
    if not any(h):
        raise SystemExit("the chord file has no chords in it")
    total = sum(sum(r) for r in on) or 1
    known = [c for c in line if c]
    best = []
    for tonic in range(12):
        for minor, prof in enumerate((MAJ, MIN)):
            rolled = h[tonic:] + h[:tonic]
            s = corr(rolled, prof) + 0.8 * on[tonic][minor] / total
            s += 0.08 * sum(c[0] == tonic and (c[1].startswith("m") and c[1] != "maj7") == bool(minor)
                            for c in (known[0], known[-1]))
            best.append((s, tonic, minor))
    return max(best)[1:]


def read_key(text):
    m = re.fullmatch(r"\s*([A-G][#b]?)\s*(m|min|minor)?\s*", text or "")
    if not m:
        raise SystemExit(f'--key "{text}": write it like C, F#m or Bb')
    return pc(m[1]), bool(m[2])


def even_bars(one, per_bar):
    """The karaoke player gives every bar the same number of beats, so a song with a short bar in it
    (Dare has a single 2/4 bar before its last chorus) cannot be written down as it stands. Rather than
    refuse the song, the short bar is filled out to the song's own time signature and everything after it
    moves along by the beats that were added. The chart then agrees with itself, but from that bar on it
    sits a little later than the record does. Returns the bars that were padded, so the user is told."""
    pads = []
    for bar in one["bars"]:
        if bar["beats"] < per_bar:
            pads.append((round(bar["start"] + bar["beats"], 3), per_bar - bar["beats"]))
    if not pads:
        return []
    moved = lambda t: t + sum(n for where, n in pads if where <= t + 0.001)
    for bar in one["bars"]:
        bar["start"], bar["beats"] = round(moved(bar["start"]), 3), per_bar
    for sec in one["sections"]:
        sec["start"], sec["end"] = round(moved(sec["start"]), 3), round(moved(sec["end"]), 3)
    for ln in one["lines"]:
        ln["start"], ln["end"] = round(moved(ln["start"]), 3), round(moved(ln["end"]), 3)
        for syl in ln["syllables"]:
            syl["start"], syl["end"] = round(moved(syl["start"]), 3), round(moved(syl["end"]), 3)
    one["beats"] = round(moved(one["beats"]), 3)
    return pads


# ---------- writing the song ----------
def write_song(one, line, key, per_bar):
    """The karaoke player's own format: chords in brackets over the words, one cell per beat,
    and a {timing:} list that gives every syllable the beat the sheet puts it on."""
    tonic, minor = key
    flat = ((tonic + 3) % 12 if minor else tonic) in (5, 10, 3, 8, 1)
    names = FLAT if flat else SHARP
    chord = lambda c: names[c[0]] + c[1] if c else "N.C."
    total = len(line)

    at = [[] for _ in range(total)]
    for ln in one["lines"]:
        # "chas-" in the song file means the next syllable follows it without a space, which the player writes "~"
        glued = [False] + [s["joined"] for s in ln["syllables"][:-1]]
        for i, syl in enumerate(ln["syllables"]):
            beat = min(total - 1, max(0, int(syl["start"] + 0.12)))   # a syllable just ahead of the beat belongs to it
            at[beat].append({"text": syl["text"], "join": glued[i],
                             "start": syl["start"], "end": syl["end"], "line": i == 0})

    out, timing, prev, sung_until = [], [], "start", None
    for b in range(0, total, per_bar):
        beats = range(b, b + per_bar)
        most = max(1, max(len(at[i]) for i in beats))
        cells = []
        for i in beats:
            for k in range(most):
                c = ""
                if k == 0 and line[i] != prev:
                    if not (prev == "start" and line[i] is None):
                        c = f"[{chord(line[i])}]"
                    prev = line[i]
                if k < len(at[i]):
                    w = at[i][k]
                    cells.append(("\n" if w["line"] else "") + c + ("~" if w["join"] else "") + w["text"])
                    timing.append((w["start"], w["end"]))
                    sung_until = w["end"]
                else:
                    brk = sung_until is not None and i >= sung_until + 1
                    if brk:
                        sung_until = None
                    cells.append(("\n" if brk else "") + c + ".")
        if most == 1 and not any(at[i] for i in beats):               # a bar with no words: only the chord changes
            changes = [i for i, c in enumerate(cells) if "[" in c]
            if changes in ([], [0]):
                cells = [cells[0]]
            elif per_bar == 4 and set(changes) <= {0, 2}:
                cells = [cells[0], cells[2]]
        out.append(" ".join(cells))

    text = re.sub(r" *\n", "\n", "|" + " |".join(out))
    head = [f"{{title: {one['title']}}}"]
    if one["artist"]:
        head.append(f"{{artist: {one['artist']}}}")
    head += [f"{{key: {NAMES[tonic]}{'m' if minor else ''}}}", f"{{bpm: {round(one['bpm'])}}}", f"{{time: {per_bar}/4}}"]
    head.append("{timing: " + ",".join(f"{max(0, a):.2f}-{max(0.05, z):.2f}" for a, z in timing) + "}")
    return "\n".join(head) + "\n" + text + "\n", len(timing)


# ---------- the songbook ----------
def blocks(out):
    return (out.read_text(encoding="utf-8").strip() if out.exists() else "").split("\n\n{new_song}\n")


def title_of(block):
    m = re.search(r"\{title: (.*)\}", block)
    a = re.search(r"\{artist: (.*)\}", block)
    return (m[1].strip().lower() if m else ""), (a[1].strip().lower() if a else "")


def put_in_songbook(song, title, artist, out, replace):
    old = [b for b in blocks(out) if b.strip()]
    here = [i for i, b in enumerate(old) if title_of(b) == (title.strip().lower(), artist.strip().lower())]
    if here and not replace:
        return "already"
    if here:
        old[here[0]] = song.strip()
    else:
        old.append(song.strip())
    new = out.with_name(out.name + ".new")                # swapped in whole, so nobody reads half a file
    new.write_text("\n\n{new_song}\n".join(old) + "\n", encoding="utf-8")
    new.replace(out)
    return "replaced" if here else "added"


def main():
    ap = argparse.ArgumentParser(description="Turns a Chimera song file into a song for the karaoke player.")
    ap.add_argument("songs", nargs="+", type=Path, help="chimera/songs/<id>.song")
    ap.add_argument("--chords", type=Path, help="the chord file for it (default: chords/<id>.txt beside this script)")
    ap.add_argument("--key", help="the key, such as C or F#m (default: worked out from the chords)")
    ap.add_argument("--again", action="store_true", help="replace the song if the songbook already holds it")
    ap.add_argument("-o", "--out", type=Path, default=Path("karaoke-songs.txt"))
    args = ap.parse_args()
    if args.chords and len(args.songs) > 1:
        raise SystemExit("--chords is for one song at a time; otherwise it looks for chords/<id>.txt")

    done = 0
    for path in args.songs:
        print(path.name, flush=True)
        if not path.exists():
            say("There is no song file there."); continue
        try:
            one = songs.load(path)                        # refuses the song if a bar doesn't add up
        except (ValueError, KeyError) as e:
            say(f"The song file was refused: {e}"); continue

        sizes = {}
        for bar in one["bars"]:
            sizes[bar["beats"]] = sizes.get(bar["beats"], 0) + 1
        per_bar = int(max(sizes, key=sizes.get))          # the length nearly every bar has
        if any(bar["beats"] > per_bar for bar in one["bars"]):
            say(f"Some bars are longer than {per_bar}/4, which the karaoke player cannot show. It gives every "
                "bar the same number of beats, so a song like this has to be written by hand.")
            continue
        pads = even_bars(one, per_bar)
        if pads:
            say(f"{len(pads)} short {'bar was' if len(pads) == 1 else 'bars were'} filled out to {per_bar}/4. "
                f"The chart agrees with itself, but from there on it runs "
                f"{sum(n for _, n in pads):g} beat(s) behind the record.")

        chords = args.chords or HERE / "chords" / f"{path.stem}.txt"
        if not chords.exists():
            say(f"No chord file: write the bars from the lyrics chords PDF into {chords}, "
                f"{len(one['bars'])} bars between | bars.")
            continue
        line = read_chord_file(chords, len(one["bars"]), per_bar)
        key = read_key(args.key) if args.key else find_key(line)

        song, n = write_song(one, line, key, per_bar)
        what = put_in_songbook(song, one["title"], one["artist"], args.out, args.again)
        if what == "already":
            say(f"Already in {args.out.name}. Use --again to replace it."); continue
        say(f"{one['title']}: {NAMES[key[0]]}{'m' if key[1] else ''}, {one['bpm']:g} bpm, {per_bar}/4, "
            f"{len(one['bars'])} bars, {n} syllables, timing from the sheet")
        if not args.key:
            say(f"The key was worked out from the chords. Pass --key if {NAMES[key[0]]}{'m' if key[1] else ''} is wrong.")
        done += 1

    if done:
        print(f"\n{done} {'song' if done == 1 else 'songs'} in {args.out.resolve()}\n"
              f"In the karaoke player: Open songbook, then Add new songs.")
    sys.exit(0 if done else 1)


if __name__ == "__main__":
    main()

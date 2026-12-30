#!/usr/bin/env python3
"""Makes everything a song needs, from whatever that song has.

    python tools/make-song.py dare            one song
    python tools/make-song.py dare jolene     a few
    python tools/make-song.py --all           every song in the store

A song is made out of two quite different kinds of knowledge, and neither one is enough on its own:

  The sheets know the song.  Which syllable falls on which beat, how a word is split for singing,
  and what note it is sung on. Nothing can hear those reliably, so they are transcribed by hand
  into output/vocals.song and written out into output/chords.txt. This is the half that feeds the
  Chimera voice, and the half the karaoke player's words and timing come from.

  The recording knows the night. The tempo the band actually played, as against the tempo the
  publisher printed; the key you hear, which is not the key a capoed guitar is written in; and the
  chords as they were really played rather than as a chord site simplified them. These are the
  things that go out to Logic — the key on channel 16, the chords on 15 — so a chart made from the
  sheets alone is not enough for the night. Listening writes them into output/heard.txt.

This script looks at what a song has, in input/info.txt, and does whatever that allows:

    a recording, and sheets too   listen only for the tempo, the key and the chords -> heard.txt
    a recording and no sheets     listen for the words as well, and make the chart from them
    vocals.song written out       make the chart from the sheets, using heard.txt where it helps
    vocals.pdf not yet written    say so: a person has to transcribe it, and only then can Chimera
                                  sing it. See .claude/skills/chimera-song/
    any sheet PDF                 draw the pictures of it

and makes the library the karaoke player reads once at the end.

Listening needs uv, which installs what it needs into a throwaway environment:
https://docs.astral.sh/uv/. Everything else here is standard library.
"""
import argparse
import shutil
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import songbook                                      # noqa: E402  (the song store, from the tools' side)
import song as songs                                 # noqa: E402  (the .song reader; songbook put it on the path)


def say(text, indent=2):
    print(" " * indent + text, flush=True)


def how_long(seconds):
    """A length of time as a person would say it: 48s, 3m 20s, 1h 04m."""
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m {seconds % 60:02d}s"
    return f"{seconds // 3600}h {seconds % 3600 // 60:02d}m"


class Steps:
    """Counts the steps of one song, so each line says how far along it is. The steps are worked out
    before any of them runs, so "step 2 of 3" is true rather than hopeful."""

    def __init__(self, names):
        self.names = names
        self.at = 0
        self.began = time.monotonic()

    def next(self, name):
        self.at += 1
        say(f"[step {self.at} of {len(self.names)}] {name}")

    def took(self):
        return time.monotonic() - self.began


def run(command, why):
    """Runs one of the other tools and says so. True if it worked."""
    say(why)
    done = subprocess.run(command, cwd=HERE.parent)
    if done.returncode:
        say(f"  that did not work (it stopped with {done.returncode}).")
    return done.returncode == 0


def listening_works():
    """Whether uv is here to run the listening script with. It carries its own dependencies."""
    return shutil.which("uv") is not None


def make_one(song_id, args, nth, of_many, whole_run):
    """Everything that can be made for one song. Returns what was done and how long it took, for the
    closing report. nth and of_many are only for saying where in the run this song is."""
    print(f"[{nth} of {of_many}] {song_id}" + (f"   ({how_long(whole_run)} so far)" if nth > 1 else ""),
          flush=True)
    there = songbook.write_info(song_id)             # the note is written again from what is in the folder
    kinds = [k for k in ("vocals", "chords", "backing", "recording") if k in there]
    say("has: " + (", ".join(kinds) if kinds else "nothing in input/ yet"))
    if not kinds:
        say("Put the sheets or the recording in songs/%s/input/ and run this again." % song_id)
        return "empty", 0.0

    song_file = songs.song_file(song_id)
    written_out = song_file.exists()
    sheets_here = "vocals" in there
    heard = songbook.read_heard(song_id)
    did = []

    # What this song's steps will be, worked out before any of them runs.
    plan = []
    if "recording" in there and not args.no_listen and listening_works() and not (heard and not args.listen_again):
        plan.append("listen to the recording, for what the sheet cannot know")
    if written_out:
        plan.append("the chart, from the sheet")
    if not args.no_pictures and ("chords" in there or "vocals" in there):
        plan.append("the pictures, from the sheet PDF")
    steps = Steps(plan)
    say("to do: " + (", ".join(plan) if plan else "nothing that can be done without hand work"))

    # Say where the sheet enters, because otherwise it is invisible: the reading of it happened by hand,
    # perhaps months ago, and all the pipeline ever sees is the two files that came out of it.
    if written_out:
        one = songs.load(song_file)
        chord_bars = songs.chord_file(song_id)
        say(f"the sheet, already read by hand: vocals.song has {len(one['bars'])} bars and "
            f"{sum(len(l['syllables']) for l in one['lines'])} syllables, from input/{there.get('vocals', 'vocals.pdf')}"
            + (f"; chords.txt alongside it, from input/{there['chords']}" if chord_bars.exists() and "chords" in there else ""))

    # ---- the recording, for what the sheet cannot know ----
    if "recording" in there and not args.no_listen:
        if heard and not args.listen_again:
            say(f"already heard: {heard.get('key', '?')}, {heard.get('bpm', '?')} bpm, "
                f"{heard.get('time', '?')} (delete output/heard.txt to hear it again)")
        elif not listening_works():
            say("skipping the listening: uv is not installed, and the listening script carries its "
                "dependencies inside it. See https://docs.astral.sh/uv/ — everything else still runs.")
        else:
            # The words are skipped only when there is a song file to supply them. A vocals.pdf that
            # nobody has transcribed yet supplies nothing today, so such a song is listened to in full
            # and gets a chart it can be sung from tonight; transcribing it later replaces that chart
            # and narrows the listening to the tempo and the key.
            only_numbers = written_out
            why = ("listening for the tempo, the key and the chords — the words come from the sheet"
                   if only_numbers else
                   "listening for everything, words included: nothing has been transcribed yet")
            command = ["uv", "run", "--script", str(HERE / "listen.py"), song_id]
            if only_numbers:
                command += ["--no-lyrics", "--no-chart"]
            if args.again:
                command += ["--again"]
            steps.next("listen to the recording, for what the sheet cannot know")
            if run(command, why):
                did.append("heard")
                heard = songbook.read_heard(song_id)

    # ---- the chart ----
    if written_out:
        steps.next("the chart, from the sheet")
        if run([sys.executable, str(HERE / "song-to-songbook.py"), song_id],
               "making the chart from the sheets"):
            did.append("chart")
    if sheets_here and not written_out:
        say("the sheet has not been read yet, so any chart above was made by listening and is a "
            "placeholder: the words are roughly heard, there are no syllable splits, and the Chimera "
            "tab cannot sing it.")
        say("")
        say("THE NEXT STEP IS BY HAND, and it is the one step nothing here can do. The notation has to "
            "be looked at and written out a bar at a time; no reader turns a scan of music into notes, "
            "and a guess would break the rule that timing comes from the sheet. Ask Claude to run the "
            "chimera-song skill on this song:")
        say("")
        say(f"    /chimera-song {song_id}")
        say("")
        say("It renders the sheets big enough to read with .claude/skills/chimera-song/sheet.py, writes "
            f"output/vocals.song and output/chords.txt, and then this command finishes the song:")
        say(f"    python tools/make-song.py {song_id}")
    if not songbook.chart_file(song_id).exists():
        say("no chart yet, so this song is not in the karaoke player.")

    # ---- the pictures ----
    if not args.no_pictures:
        if written_out and "chords" in there:
            steps.next("the pictures, from the sheet PDF")
            if run([sys.executable, str(HERE / "make-lyrics.py"), song_id],
                   "drawing the words to scroll, and the page to read"):
                did.append("pictures")
        elif "chords" in there or "vocals" in there:
            steps.next("the pictures, from the sheet PDF")
            if run([sys.executable, str(HERE / "pdf-to-png.py"), song_id],
                   "drawing the page to read (the scrolling words need vocals.song first)"):
                did.append("pictures")

    took = steps.took()
    say(f"done in {how_long(took)}: {', '.join(did) if did else 'nothing new'}")
    return (", ".join(did) if did else "nothing new"), took


def main():
    ap = argparse.ArgumentParser(description="Makes everything a song needs, from whatever it has.")
    ap.add_argument("songs", nargs="*", help="the songs' ids, such as dare jolene")
    ap.add_argument("--all", action="store_true", help="every song in the store")
    ap.add_argument("--no-listen", action="store_true", help="leave the recording alone (the slow part)")
    ap.add_argument("--listen-again", action="store_true", help="listen again even if heard.txt is there")
    ap.add_argument("--no-pictures", action="store_true", help="do not draw the sheets")
    ap.add_argument("--again", action="store_true", help="remake a chart the listening route already made")
    args = ap.parse_args()
    ids = songbook.all_ids() if args.all else args.songs
    if not ids:
        raise SystemExit("Name a song, such as  dare, or use --all. The store holds: "
                         + ", ".join(songbook.all_ids()))
    unknown = [i for i in ids if not (songbook.STORE / i).is_dir()]
    if unknown:
        raise SystemExit(f"No such song in the store: {', '.join(unknown)}.\nThe store holds: "
                         + ", ".join(songbook.all_ids()))

    began = time.monotonic()
    print(f"{len(ids)} {'song' if len(ids) == 1 else 'songs'} to do: {', '.join(ids)}\n", flush=True)

    done = {}
    for nth, song_id in enumerate(ids, 1):
        done[song_id] = make_one(song_id, args, nth, len(ids), time.monotonic() - began)
        print(flush=True)

    made = songbook.rebuild()
    width = max(len(i) for i in done)
    whole = time.monotonic() - began
    finished = [i for i, (what, _) in done.items() if "chart" in what]
    print("What was made:")
    for song_id, (what, took) in done.items():
        print(f"  {song_id:{width}}  {how_long(took):>8}  {what}")
    print(f"\n{len(done)} {'song' if len(done) == 1 else 'songs'} in {how_long(whole)}, "
          f"{len(finished)} with a chart of {'its' if len(done) == 1 else 'their'} own.")
    print(f"The library is now {len(made)} {'song' if len(made) == 1 else 'songs'}: {', '.join(made)}\n"
          f"  {songbook.LIBRARY.resolve()}\n"
          f"Reload the karaoke player's page and it is there: it fetches the library itself.")


if __name__ == "__main__":
    main()

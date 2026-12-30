#!/usr/bin/env python3
"""Turns a song's sheet PDF into one tall PNG that can be read without a PDF reader.

    python tools/pdf-to-png.py imagine            the "lyrics chords" PDF of one song
    python tools/pdf-to-png.py imagine --vocals   its vocal notation instead
    python tools/pdf-to-png.py --all              every song in the store that has the sheet
    python tools/pdf-to-png.py "some file.pdf" --out somewhere.png

The pages are put one under another with their white margins cut away, so the whole song reads as a
single strip instead of three sheets of mostly nothing. It goes to songs/<id>/output/.

This is for a song that has not been transcribed yet, when all you want is to look at the sheet.
Once a song has a song file, make-lyrics.py makes this same picture along with the scrolling words,
so preparing a song fully needs no separate command. The work itself is in sheets.py, which both use.
"""
import argparse
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent       # the repo: this script lives in tools/
sys.path.insert(0, str(HERE / "tools"))
import sheets                                       # noqa: E402  (the drawing, and where it goes)
songs = sheets.songs                                # the song store


def say(text):
    print("  " + text, flush=True)


def main():
    ap = argparse.ArgumentParser(description="A song's sheet PDF as one tall PNG.")
    ap.add_argument("songs", nargs="*", help="the song's id, such as imagine, or a path to a PDF")
    ap.add_argument("--all", action="store_true", help="every song in the store that has the sheet")
    ap.add_argument("--vocals", action="store_true", help="the vocal notation instead of the chords page")
    ap.add_argument("--dpi", type=int, default=sheets.DPI, help=f"how fine to draw it (default {sheets.DPI})")
    ap.add_argument("--out", type=Path, help="where the PNG goes (one song at a time)")
    args = ap.parse_args()

    want = "vocals.pdf" if args.vocals else "lyrics chords.pdf"
    jobs = []                                       # (what to call it, the PDF, where the PNG goes)
    if args.all:
        for song_id in sorted(p.name for p in songs.STORE.iterdir() if p.is_dir()):
            pdf = songs.input_folder(song_id) / want
            if pdf.is_file():
                jobs.append((song_id, pdf, sheets.readable_path(song_id, pdf)))
    for name in args.songs:
        straight = Path(name)
        if straight.suffix.lower() == ".pdf":
            jobs.append((straight.name, straight, args.out or straight.with_suffix(".png")))
        else:
            pdf = songs.input_folder(name) / want
            jobs.append((name, pdf, args.out or sheets.readable_path(name, pdf)))
    if not jobs:
        raise SystemExit("Name a song, or a PDF, or use --all.")
    if args.out and len(jobs) > 1:
        raise SystemExit("--out is for one song at a time.")

    done = 0
    for name, pdf, out in jobs:
        print(name, flush=True)
        if not pdf.is_file():
            say(f"There is no {want} for this one. Put it in {pdf.parent}."); continue
        pages, page = sheets.readable(pdf, out, args.dpi)
        if not pages:
            say(f"Every page of {pdf.name} is blank."); continue
        say(f"{pages} page{'' if pages == 1 else 's'} -> {out.name}, {page.width}x{page.height}, "
            f"{out.stat().st_size / 1024:.0f} KB")
        done += 1
    if done:
        print(f"\n{done} sheet{'' if done == 1 else 's'} drawn.")
    sys.exit(0 if done else 1)


if __name__ == "__main__":
    main()

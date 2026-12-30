#!/usr/bin/env python3
"""Measures a page of notation, so that pitches are read off the engraving rather than guessed by eye.

    python .claude/skills/chimera-song/notes.py songs/dare/input/vocals.pdf 0
    python .claude/skills/chimera-song/notes.py songs/dare/input/vocals.pdf 0 --system 3

It finds the staff lines, then the bar lines, then the note heads, and turns each head's height into a
note name. For every system it prints the bars in order and the notes in each bar, with the x position
of each, so that a note can be matched to the word printed under it.

What it does NOT do, and what you still have to look at:

  * It gives the note **as written**, with no key signature and no accidental. A head on the middle
    line is reported B4 whether the key signature makes it B natural or B flat. Read the key signature
    yourself and apply it. And an Ultimate Guitar vocal sheet sounds an octave below what it prints,
    so the song file wants one octave lower still: a printed B4 in two flats is Bb3 in the song file.
  * It says nothing about how long a note is. Beams, flags, dots, ties and rests have to be looked at,
    which is what sheet.py beside this file is for. The x gaps printed here are a weak hint and have
    been wrong before: in Dare, bar 25 had an eighth note whose gap was the same as its neighbours'.
  * "filled" heads are reliable. "hollow" finds half and whole notes but also catches the holes in a
    clef, a flat sign or a time signature, so check any hollow head against a picture before using it.

Together with sheet.py this is the whole of reading a sheet: this says which note and which bar,
sheet.py shows how long it is held and which word is sung on it.
"""
import argparse, sys, warnings
warnings.filterwarnings("ignore")                  # pymupdf chatters about fonts it cannot find
import numpy as np
import pymupdf
from scipy import ndimage

LETTERS = "C D E F G A B".split()


def page_ink(pdf, page, zoom=4.0):
    """The page as a picture of where the ink is. The cut-off is light rather than black because the
    staff lines are drawn thin and come out grey once the page has been smoothed."""
    pm = pymupdf.open(pdf)[page].get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), colorspace=pymupdf.csGRAY)
    return np.frombuffer(pm.samples, dtype=np.uint8).reshape(pm.height, pm.width) < 200


def staff_systems(ink):
    """The five lines of every staff on the page, top line first. A staff line is a row of ink that
    runs nearly the whole width of the page, and five of them evenly spaced make one system."""
    height, width = ink.shape
    wide = ink.sum(axis=1) > 0.40 * width
    lines, y = [], 0
    while y < height:
        if wide[y]:
            start = y
            while y < height and wide[y]:
                y += 1
            lines.append((start + y - 1) / 2)
        else:
            y += 1
    systems, i = [], 0
    while i + 4 < len(lines):
        five = lines[i:i + 5]
        gaps = np.diff(five)
        if gaps.max() < 2.2 * gaps.min():          # evenly spaced, so one staff and not two
            systems.append(five)
            i += 5
        else:
            i += 1
    return systems


def bar_lines(ink, five, space):
    """Where the bars of one system end. A bar line is a column of ink that covers the staff from the
    top line to the bottom one. Anything short of that is let through as a stem: a stem reaches about
    three and a half spaces, which is most of the staff but never all of it, and an earlier version of
    this that allowed 85 % counted stems as bars."""
    top, bottom = int(five[0]), int(five[-1])
    tall = ink[top + 1:bottom - 1].sum(axis=0) >= (bottom - top - 2)
    found, x = [], 0
    while x < len(tall):
        if tall[x]:
            start = x
            while x < len(tall) and tall[x]:
                x += 1
            found.append((start + x - 1) / 2)
        else:
            x += 1
    # the clef, the key signature and the time signature stand at the start of every system and have
    # tall strokes of their own, so the first bar of music begins after them
    return [b for b in found if b > found[0] + 6 * space] if found else []


def heads(ink, five, space):
    """Every note head of one system, as (x, y, kind) from left to right. A filled head survives being
    eaten away from all sides, which a stem (too thin) and a beam (too flat) do not; a hollow head is
    found instead by its hole."""
    top, bottom = five[0], five[-1]
    off = int(top - 4 * space)
    band = ink[off:int(bottom + 4 * space)]
    masks = (("filled", ndimage.binary_erosion(band, np.ones((max(3, int(.62 * space)),
                                                              max(3, int(.52 * space)))))),
             ("hollow", ndimage.binary_fill_holes(band) & ~band))
    size = {"filled": (.3, 1.4, .3, 1.6), "hollow": (.2, 1.1, .2, 1.4)}
    found = []
    for kind, mask in masks:
        labels, count = ndimage.label(mask)
        if not count:
            continue
        where = ndimage.find_objects(labels)
        middles = ndimage.center_of_mass(mask, labels, range(1, count + 1))
        low_h, high_h, low_w, high_w = size[kind]
        for box, (cy, cx) in zip(where, middles):
            tall = box[0].stop - box[0].start
            wide = box[1].stop - box[1].start
            if low_h * space < tall < high_h * space and low_w * space < wide < high_w * space:
                found.append((cx, cy + off, kind))
    return sorted(found)


def note_name(y, five, space):
    """The note a head at this height is written as. In the treble clef the top line is F5, and half a
    space up or down is one letter. No key signature is applied: see the note at the top of this file."""
    steps = round((five[0] - y) / (space / 2))
    n = LETTERS.index("F") + 7 * 5 + steps
    return f"{LETTERS[n % 7]}{n // 7}"


def main():
    ap = argparse.ArgumentParser(description="Reads the note heads off a page of notation.")
    ap.add_argument("pdf", help="a sheet PDF, such as songs/dare/input/vocals.pdf")
    ap.add_argument("page", type=int, help="which page, counting from 0")
    ap.add_argument("--system", type=int, action="append",
                    help="only this system, counting from 1; give it more than once for several")
    ap.add_argument("--zoom", type=float, default=4.0, help="how large to draw the page before measuring")
    args = ap.parse_args()

    ink = page_ink(args.pdf, args.page, args.zoom)
    systems = staff_systems(ink)
    if not systems:
        raise SystemExit(f"No staves found on page {args.page} of {args.pdf}. Is that the right page, "
                         f"and is it notation rather than a page of words and chord names?")
    print(f"{args.pdf}, page {args.page + 1}: {len(systems)} systems, drawn {args.zoom}x")
    for n, five in enumerate(systems, 1):
        if args.system and n not in args.system:
            continue
        space = (five[-1] - five[0]) / 4
        bars = bar_lines(ink, five, space)
        found = heads(ink, five, space)
        print(f"\n=== system {n}: {len(bars)} bar lines, one space is {space:.1f} wide")
        edges = [0] + bars + [ink.shape[1]]
        for i in range(len(edges) - 1):
            inside = [h for h in found if edges[i] < h[0] <= edges[i + 1] and h[2] == "filled"]
            hollow = [h for h in found if edges[i] < h[0] <= edges[i + 1] and h[2] == "hollow"
                      and abs(h[1] - (five[0] + five[-1]) / 2) < 5 * space]
            if not inside and not hollow:
                print(f"  bar {i + 1}: no note heads, so a rest bar or a many-bar rest")
                continue
            print(f"  bar {i + 1}: " + "  ".join(f"{note_name(h[1], five, space)}@{h[0]:.0f}" for h in inside))
            if hollow:
                print(f"       half or whole notes to check against a picture: "
                      + "  ".join(f"{note_name(h[1], five, space)}@{h[0]:.0f}" for h in hollow))


if __name__ == "__main__":
    main()

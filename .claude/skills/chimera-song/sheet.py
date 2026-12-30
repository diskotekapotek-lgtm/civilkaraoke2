#!/usr/bin/env python3
"""Renders part of a sheet PDF large enough to read the notes one by one.

    python .claude/skills/chimera-song/sheet.py songs/my-way/input/vocals.pdf 0 --out bars.png
    python .claude/skills/chimera-song/sheet.py songs/my-way/input/vocals.pdf 0 --y .15 .27 --zoom 6
    python .claude/skills/chimera-song/sheet.py songs/my-way/input/vocals.pdf 0 --x .25 .46 --y .16 .26 --zoom 18

The Ultimate Guitar PDFs are scans: pictures, with no notes and no text inside them. Nothing can be
pulled out of them, so they have to be looked at. One staff system at --zoom 4.5 is enough to see the
bar numbers, the lyrics and the rhythm; a single bar at --zoom 12 or more is what it takes to be sure
of a pitch or to tell an eighth rest (one hook) from a sixteenth rest (two).

--x and --y are fractions of the page, 0 to 1, from its top left corner. Leave them out for the
whole page. Needs pymupdf (requirements.txt); poppler's pdftoppm is not installed on the PC.
"""
import argparse
from pathlib import Path

import pymupdf


def main():
    ap = argparse.ArgumentParser(description="Render part of a sheet PDF as a picture.")
    ap.add_argument("pdf", type=Path)
    ap.add_argument("page", type=int, nargs="?", default=0, help="counted from 0")
    ap.add_argument("--x", type=float, nargs=2, default=(0.0, 1.0), metavar=("FROM", "TO"))
    ap.add_argument("--y", type=float, nargs=2, default=(0.0, 1.0), metavar=("FROM", "TO"))
    ap.add_argument("--zoom", type=float, default=4.5, help="4.5 reads a system, 12+ reads one bar")
    ap.add_argument("--out", type=Path, default=Path("sheet.png"))
    a = ap.parse_args()

    page = pymupdf.open(a.pdf)[a.page]
    r = page.rect
    w, h = r.x1 - r.x0, r.y1 - r.y0
    clip = pymupdf.Rect(r.x0 + w * a.x[0], r.y0 + h * a.y[0], r.x0 + w * a.x[1], r.y0 + h * a.y[1])
    page.get_pixmap(matrix=pymupdf.Matrix(a.zoom, a.zoom), clip=clip).save(a.out)
    print(f"{a.out}  ({a.pdf.name} page {a.page + 1}, x {a.x[0]:g}-{a.x[1]:g}, y {a.y[0]:g}-{a.y[1]:g}, zoom {a.zoom:g})")


if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""Makes the pictures of a song's sheet, from its "lyrics chords" PDF: the words for the stage to
scroll, and the page itself as something you can read.

    python tools/make-lyrics.py dare                         (the PDF named in the song's own head)
    python tools/make-lyrics.py dare --pdf "some other.pdf"
    python tools/make-lyrics.py dare --no-pdf                (the words are set in type instead)

Writes three things into songs/<id>/output/:

    text.png              the words in white on nothing, for the stage to scroll
    places.json           where every line and word of the song sits in that picture
    lyrics chords.png     the PDF's pages trimmed and stacked into one tall, readable picture

The stage reads the first two over /karaoke/sheet/<id>/. The third is for people: to read while writing
the chord file, or to put on a screen as it is. It is the same picture pdf-to-png.py makes on its own,
for a song that has no song file yet; here it comes with the rest, so preparing a song fully is one
command and never leaves it out.

How the PDF is read: it is a scan with no text in it, but every letter is the same width, so each row
of ink gives the lengths of its words. "Hold it down" is 4 2 4. Those run-lengths are followed through
the song's own lyric lines in order, which finds the lyric rows and skips the chord and heading rows,
without reading a single letter. After vision/chimera/video/sheet.py, with pymupdf and Pillow in place
of poppler and OpenCV, so it runs on this PC.
"""
import argparse
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent.parent        # the repo: this script lives in tools/
sys.path.insert(0, str(HERE / "tools"))
sys.path.insert(0, str(HERE / "chimera"))
import song as songs                                 # noqa: E402  (the .song reader and the song store)
import sheets                                        # noqa: E402  (the readable picture of a sheet)

DPI = 300
AHEAD = 12          # song words the PDF may leave out in one place (repeats, ad-libs)
GREY = 170          # darker than this is ink, when looking for rows and words


def pages_of(pdf):
    """Every page of the PDF as a grey picture, the way pdftoppm -gray would give it."""
    import pymupdf
    from PIL import Image
    out = []
    for page in pymupdf.open(pdf):
        pm = page.get_pixmap(matrix=pymupdf.Matrix(DPI / 72, DPI / 72), colorspace=pymupdf.csGRAY)
        out.append(np.asarray(Image.frombytes("L", (pm.width, pm.height), pm.samples)))
    return out


def runs(busy, gap):
    """(from, to) of every stretch of True; holes up to `gap` don't count."""
    out = []
    for i in np.flatnonzero(busy):
        if out and i - out[-1][1] <= gap:
            out[-1][1] = i + 1
        else:
            out.append([i, i + 1])
    return out


def rows_of(page):
    """(top, bottom) of every row of text on the page; the page number at the bottom is left out."""
    high = page.shape[0]
    return [(a, b) for a, b in runs((page[:int(high * .957)] < GREY).any(1), 3) if b - a > 12]


def words(row, cell):
    """(from, to) of every word in the row."""
    return runs((row < GREY).any(0), cell * .95)


def read_pdf(pdf, lines, split=()):
    """Gives (the ink as one tall strip, 0..1, [(top, bottom, [(x0, x1, top, bottom) of each word]) per lyric line]).

    split: the lines whose last word carries on at the start of the next one, because the song file breaks a
    word ("bad-" | "dest") where the PDF has it whole."""
    pages = pages_of(pdf)
    stream = []                                      # ([the lines it is on], how many letters) of every whole word
    for n, line in enumerate(lines):
        for k, w in enumerate(line.split()):
            if k == 0 and n - 1 in split and stream:
                stream[-1] = (stream[-1][0] + [n], stream[-1][1] + len(w))
            else:
                stream.append(([n], len(w)))
    rows = [(page, a, b) for page in pages for a, b in rows_of(page)]
    if not rows:
        raise SystemExit("no rows of text found in the PDF")

    def close(got, want):
        return len(got) == len(want) and all(abs(g - w) <= (1 if w > 3 else 0) for g, w in zip(got, want))

    def follow(cell):
        """The rows that carry the song's words, as [(row, where its first word is in the stream, its words)].
        Only rows of three words or more may skip ahead, so a short chord row cannot pull the reading off course."""
        at, used = 0, []
        for i, (page, a, b) in enumerate(rows):
            if at >= len(stream):
                break
            ws = words(page[a:b], cell)
            got = [round((x1 - x0) / cell + .15) for x0, x1 in ws]
            if not got or (not used and len(got) < 3):
                continue                             # the first lyric row must be a real one: a title or a
                                                     # "Key: Gm" above it would otherwise anchor the whole reading
            for skip in range(0, AHEAD + 1 if len(got) >= 3 else 1):
                if close(got, [k for _, k in stream[at + skip:at + skip + len(got)]]):
                    used.append((i, at + skip, ws)); at += skip + len(got); break
        return used, sum(len(ws) for _, _, ws in used)

    cell = max(np.arange(16, 60, .25), key=lambda c: follow(c)[1])     # the letter width that finds the most words
    used, covered = follow(cell)
    if covered < .8 * len(stream):
        raise SystemExit(f"the PDF and the song file differ too much: {covered} of {len(stream)} words found")

    found = [i for i, _, _ in used]
    pitch = float(np.median([rows[i][2] - rows[i - 1][2] for i in found
                             if i and rows[i][0] is rows[i - 1][0]] or [rows[found[0]][2] - rows[found[0]][1]]))
    first = max(0, found[0] - 2)                     # start at the heading just above the first lyric row
    left = min(int(np.flatnonzero((p[a:b] < GREY).any(0))[0]) for p, a, b in rows[first:]) - 4
    right = max(int(np.flatnonzero((p[a:b] < GREY).any(0))[-1]) for p, a, b in rows[first:]) + 5
    parts, where, y, before = [], {}, 0, None
    for i, (page, a, b) in enumerate(rows[first:], first):
        if before is not None:                       # normal spacing, and the same gap where one page ends and the next starts
            space = a - before[1] if before[0] is page else int(pitch - (b - a))
            parts.append(np.zeros((max(space, 0), right - left), np.float32)); y += max(space, 0)
        parts.append(np.clip((245 - page[a:b, left:right].astype(np.float32)) / 200, 0, 1))
        where[i] = (y, y + b - a); y += b - a; before = (page, b)

    places = [[None, None, []] for _ in lines]
    for i, at, ws in used:
        top, bottom = where[i]
        for k, (x0, x1) in enumerate(ws):
            for n in stream[at + k][0]:              # a word the song file breaks lights up on both of its lines
                line = places[n]
                line[0] = top if line[0] is None else min(line[0], top)
                line[1] = bottom if line[1] is None else max(line[1], bottom)
                line[2].append((x0 - left, x1 - left, top, bottom))
    known = [i for i, p in enumerate(places) if p[0] is not None]
    if not known:
        raise SystemExit("none of the song's lines were found in the PDF")
    for i, p in enumerate(places):                   # a line the PDF leaves out sits between the ones around it
        if p[0] is None:
            before_i = max((k for k in known if k < i), default=None)
            after_i = min((k for k in known if k > i), default=None)
            near = places[before_i if after_i is None else after_i if before_i is None else before_i]
            if before_i is not None and after_i is not None:
                u = (i - before_i) / (after_i - before_i)
                y0 = places[before_i][1] + (places[after_i][0] - places[before_i][1]) * u
                p[0], p[1] = int(y0), int(y0) + (near[1] - near[0])
            else:
                p[0], p[1] = near[0], near[1]
    for n, p in enumerate(places):                   # a word that was not found has nothing to light up
        while len(p[2]) < len(lines[n].split()):
            p[2].append((0, 0, p[0], p[1]))
    return np.vstack(parts), [tuple(p) for p in places]


def a_font(size):
    """A bold face to set the words in, wherever this computer keeps one."""
    from PIL import ImageFont
    for name in ("C:/Windows/Fonts/arialbd.ttf", "C:/Windows/Fonts/segoeuib.ttf",
                 "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
                 "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        if Path(name).exists():
            return ImageFont.truetype(name, size)
    return ImageFont.load_default(size)


def typeset(one, size=46):
    """The song file's own lyric lines in type, one row each, a gap before every new section.
    Used when there is no PDF, or when the PDF does not match the words."""
    from PIL import Image, ImageDraw
    font, pitch, gap = a_font(size), int(size * 1.5), int(size * 1.1)
    rows, y, section = [], 0, None
    for line in one["lines"]:
        if section is not None and line["section"] != section:
            y += gap
        section = line["section"]
        out, word = [], ""
        for syl in line["syllables"]:
            word += syl["text"]
            if not syl["joined"]:
                out.append(word); word = ""
        if word:
            out.append(word)
        rows.append((y, out)); y += pitch
    space = font.getlength(" ")
    width = int(max(sum(font.getlength(w) for w in ws) + space * (len(ws) - 1) for _, ws in rows)) + 8
    picture = Image.new("L", (width, y + 8), 0)
    draw, places = ImageDraw.Draw(picture), []
    for top, ws in rows:
        x, spots = 4.0, []
        for w in ws:
            draw.text((x, top), w, font=font, fill=255)
            end = x + font.getlength(w)
            spots.append((int(x), int(end), top, top + int(size * 1.2))); x = end + space
        places.append((top, top + int(size * 1.2), spots))
    return np.asarray(picture, np.float32) / 255, places


def main():
    ap = argparse.ArgumentParser(description="The scrolling words for the Chimera stage.")
    ap.add_argument("song", help="the song's id, such as dare, or a path to a .song file")
    ap.add_argument("--pdf", type=Path,
                    help='the song\'s "lyrics chords" PDF (default: the one named in the song\'s head)')
    ap.add_argument("--no-pdf", action="store_true", help="set the words in type instead of reading a PDF")
    ap.add_argument("--out", type=Path, help="where the sheet goes (default: songs/<id>/output/)")
    ap.add_argument("--no-page", action="store_true",
                    help="only the scrolling words: skip the readable picture of the page")
    args = ap.parse_args()

    one = songs.load(songs.find(args.song))
    lines = songs.text_lines(one)
    if not args.pdf and not args.no_pdf and one["sheet"]:
        args.pdf = Path(one["sheet"])            # the song's own "lyrics chords" PDF, from its input folder
    if args.no_pdf:
        args.pdf = None
    if args.pdf and not args.pdf.exists():
        raise SystemExit(f"There is no PDF at {args.pdf}.")
    try:
        if not args.pdf:
            raise SystemExit("no PDF was given")
        split = {n for n, ln in enumerate(one["lines"]) if ln["syllables"][-1]["joined"]}
        ink, places = read_pdf(args.pdf, lines, split)
        how = f"read from {args.pdf.name}"
    except SystemExit as why:
        print(f"  The PDF was not used: {why}", flush=True)
        ink, places = typeset(one)
        how = "set in type from the song file"

    from PIL import Image
    folder = args.out or songs.sheet_folder(one["id"])
    folder.mkdir(parents=True, exist_ok=True)
    picture = np.full((*ink.shape, 4), 255, np.uint8)
    picture[:, :, 3] = np.round(ink * 255)
    Image.fromarray(picture, "RGBA").save(folder / "text.png")
    (folder / "places.json").write_text(json.dumps(
        {"width": int(ink.shape[1]), "height": int(ink.shape[0]),
         "lines": [[int(a), int(b), [[int(v) for v in w] for w in ws]] for a, b, ws in places]}), encoding="utf-8")
    print(f"{folder.resolve()}\n  {one['title']}: {len(places)} lines, {ink.shape[1]}x{ink.shape[0]}, {how}.")

    # And the page as it looks, which only a PDF can give: with no PDF the words were set in type here,
    # and a picture of that would say nothing the song file does not already say.
    if args.pdf and not args.no_page:
        out = folder / sheets.readable_name(args.pdf)
        pages, page = sheets.readable(args.pdf, out)
        if pages:
            print(f"  the page to read: {out.name}, {pages} page{'' if pages == 1 else 's'}, "
                  f"{page.width}x{page.height}, {out.stat().st_size / 1024:.0f} KB")
        else:
            print(f"  no page to read: every page of {args.pdf.name} is blank.")


if __name__ == "__main__":
    main()

"""The pictures a song's sheets are turned into, and where they are kept.

A song's output folder holds two quite different pictures, both made from the same "lyrics chords" PDF:

    songs/<id>/output/text.png + places.json    the words alone, with a note of where every word
                                                sits — what the stage scrolls behind the singer
    songs/<id>/output/lyrics chords.png         the whole page: the chords over the words, and the
                                                piano diagrams and tempo above them

Both are white ink on nothing, because everything here is shown on a dark screen. A viewer that puts
them on white will show an empty picture; that is the picture being right, not wrong.

make-lyrics.py makes both in one go, so preparing a song fully never needs a second command. This file
holds the second one, because the name pdf-to-png.py cannot be imported (a dash is not allowed in one).
"""
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent       # the repo: this file lives in tools/
sys.path.insert(0, str(HERE / "chimera"))
import song as songs                                # noqa: E402  (the song store)

DPI = 250           # the words come out about as big as the strip make-lyrics.py makes
GAP = 40            # space left between one page and the next
EDGE = 24           # space kept around the ink
GREY = 245          # lighter than this counts as paper, when looking for the edge of the ink


def pages_of(pdf, dpi=DPI):
    """Every page of the PDF as a picture, with the white margin cut away. A blank page is left out."""
    import warnings
    warnings.filterwarnings("ignore")               # pymupdf still answers to its old name, fitz
    import pymupdf
    import numpy as np
    from PIL import Image

    out = []
    with pymupdf.open(pdf) as book:
        for page in book:
            pic = page.get_pixmap(dpi=dpi)
            img = Image.frombytes("RGB", (pic.width, pic.height), pic.samples)
            ink = np.asarray(img.convert("L")) < GREY
            if not ink.any():
                continue
            rows, cols = np.flatnonzero(ink.any(1)), np.flatnonzero(ink.any(0))
            out.append(img.crop((max(0, cols[0] - EDGE), max(0, rows[0] - EDGE),
                                 min(img.width, cols[-1] + EDGE), min(img.height, rows[-1] + EDGE))))
    return out


def stacked(parts):
    """The pages one under another in a single picture, each centred on the widest."""
    from PIL import Image
    width = max(p.width for p in parts)
    height = sum(p.height for p in parts) + GAP * (len(parts) - 1)
    sheet = Image.new("RGB", (width, height), "white")
    y = 0
    for p in parts:
        sheet.paste(p, ((width - p.width) // 2, y))
        y += p.height + GAP
    return sheet


def readable(pdf, out, dpi=DPI):
    """Writes the PDF as one tall PNG that can be read without a PDF reader. Returns (pages, picture),
    or (0, None) if every page of it was blank."""
    parts = pages_of(pdf, dpi)
    if not parts:
        return 0, None
    sheet = white_on_nothing(stacked(parts))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, optimize=True)
    return len(parts), sheet


def white_on_nothing(sheet):
    """The page turned inside out: white ink on nothing instead of black ink on white paper.

    Everything in this repo is shown on a dark screen, and the picture make-lyrics.py makes of the words
    is already white on nothing, so a sheet of white paper would be the one glaring thing in it. Turning
    it over costs nothing and loses nothing: the paper becomes see-through, the ink becomes white, and
    how dark a pixel was is how solid it now is, so the edges of the letters stay smooth. It also makes
    the file smaller, because the paper is all one value."""
    import numpy as np
    from PIL import Image
    ink = 255 - np.asarray(sheet.convert("L"))          # black paper -> nothing, black ink -> solid
    out = np.full((*ink.shape, 4), 255, np.uint8)       # white everywhere
    out[:, :, 3] = ink                                  # and seen only where the ink was
    return Image.fromarray(out, "RGBA")


def readable_name(pdf):
    """What the readable picture of a sheet is called: the PDF's own name, as a PNG."""
    return Path(pdf).stem + ".png"


def readable_path(song_id, pdf):
    """Where it goes: in with the song's other made pictures, which Git leaves out."""
    return songs.sheet_folder(song_id) / readable_name(pdf)

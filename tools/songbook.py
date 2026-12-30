"""The songbook: one song's karaoke chart, and the library that holds every song's.

Each song keeps its own chart in its own folder:

    songs/<id>/output/songbook.txt

and the library is all of them, one after another, in the file the karaoke player reads:

    songs/karaoke-songs.txt

So a song is written once, in its own folder, and the library is made again from the folders
whenever one of them changes. Nothing has to be found inside the library and edited in place,
and a song can be thrown away by deleting its folder.

The player tells one song from the next by a line reading {new_song}, which is why the library
is joined that way and not simply concatenated.
"""
import re
import shutil
import sys
import unicodedata
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent       # the repo: this file lives in tools/
sys.path.insert(0, str(HERE / "chimera"))
import song as songs                                # noqa: E402  (the .song reader and the song store)

STORE = songs.STORE                                 # songs/, one folder per song
LIBRARY = STORE / "karaoke-songs.txt"               # every song's chart in one file
BETWEEN = "\n\n{new_song}\n"                        # what the player splits the library on


def all_ids():
    """Every song in the store, whether or not anything has been made for it yet. songs.ids() is the
    narrower list: the songs that have been written out as a song file."""
    return sorted(p.name for p in STORE.iterdir() if p.is_dir() and (p / "input").is_dir())


def chart_file(song_id):
    """Where one song's karaoke chart is kept."""
    return STORE / song_id / "output" / "songbook.txt"


def name_for(title, artist=""):
    """The id — the name of the song's folder in the store — made from its title: "Ha det kul"
    becomes ha-det-kul. A title that comes to nothing usable falls back to the artist."""
    for text in (title, artist):
        word = unicodedata.normalize("NFD", (text or "").lower())
        word = "".join(c for c in word if not unicodedata.combining(c))
        word = word.replace("'", "").replace("\u2019", "")   # can't -> cant, not can-t
        word = re.sub(r"[^a-z0-9]+", "-", word).strip("-")
        if word:
            return word[:60]
    return "song"


def titles_in(chart):
    """The title and artist written in a karaoke chart."""
    title = re.search(r"\{title: (.*)\}", chart)
    artist = re.search(r"\{artist: (.*)\}", chart)
    return (title[1].strip() if title else ""), (artist[1].strip() if artist else "")


SOUNDS = {".mp3", ".wav", ".m4a", ".flac", ".ogg", ".opus", ".aac", ".wma", ".aiff", ".aif", ".mp4"}


# ---------- what came in: songs/<id>/input/info.txt ----------
# The note a song keeps about itself. It holds the artist and title, and a line for each file that
# came in from outside, so that one short file says what can be made for this song without anything
# having to go looking through the folder.

INFO_ABOUT = """\
# What came in from outside. The pipeline reads these lines to decide what it can make for this song,
# so a file not named here is a file it will not use. Run  python tools/make-song.py <id>  to write
# them again after putting a file in or taking one out.
"""


def info_file(song_id):
    """Where a song's note about itself is kept."""
    return STORE / song_id / "input" / "info.txt"


def read_info(song_id):
    """A song's note as a dictionary. An empty one if there is no note yet."""
    return read_lines(info_file(song_id))


def read_lines(path):
    """The "name: value" lines of one of the store's small text files, comments and blanks skipped."""
    out = {}
    if path.exists():
        for row in path.read_text(encoding="utf-8").splitlines():
            row = row.strip()
            if row and not row.startswith("#") and ":" in row:
                name, value = row.split(":", 1)
                out[name.strip()] = value.strip()
    return out


def what_is_there(song_id):
    """Which of a song's four kinds of input are actually in its input folder, by file name:

        vocals     the sung melody as notes, the one thing the Chimera voice cannot do without
        chords     the chords written over the words
        backing    any backing-vocal sheets, which nothing reads yet but which came in with the rest
        recording  the record itself

    A kind that is not there is left out, so  "vocals" in what_is_there(id)  asks whether this song
    can be transcribed at all."""
    folder = STORE / song_id / "input"
    there = {}
    if not folder.is_dir():
        return there
    for kind, name in (("vocals", "vocals.pdf"), ("chords", "lyrics chords.pdf")):
        if (folder / name).exists():
            there[kind] = name
    backing = sorted(f.name for f in folder.glob("backing vocals*.pdf"))
    if backing:
        there["backing"] = ", ".join(backing)
    sound = sorted(f.name for f in folder.iterdir() if f.suffix.lower() in SOUNDS)
    if sound:
        there["recording"] = sound[0]
    return there


def write_info(song_id, artist=None, title=None, came_from=None):
    """Writes the song's note again: the artist and title, then a line for each file that is there
    now. What is already written stays unless it is given again, so refreshing the list of files
    never costs a title that was corrected by hand. Returns the lines as a dictionary."""
    was = read_info(song_id)
    folder = make_folders(song_id) / "input"
    artist = was.get("artist", "") if artist is None else artist
    title = was.get("title", "") if title is None else title
    came_from = was.get("from", "") if came_from is None else str(came_from)
    there = what_is_there(song_id)
    rows = [f"artist: {artist}", f"title: {title}"]
    if came_from:
        rows.append(f"from: {came_from}")
    rows += ["", INFO_ABOUT.rstrip("\n")]
    rows += [f"{kind}: {name}" for kind, name in there.items()] or ["# nothing yet."]
    (folder / "info.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    return {"artist": artist, "title": title, **({"from": came_from} if came_from else {}), **there}


# ---------- what the recording says: songs/<id>/output/heard.txt ----------
# The two halves of a song know different things, and this is where the listening half puts what it
# knows. A sheet cannot tell you the tempo of a record — its own tempo mark is what the publisher
# meant, not what the band did — and it cannot tell you the key you hear when the guitar is capoed,
# because it is written for the shapes under the fingers. Both of those come from the recording.
#
# Nothing here outranks a person: a line in the head of vocals.song is a decision and wins over
# anything found by listening.

HEARD_ABOUT = """\
# What the recording itself says, found by listening with tools/listen.py. These are the
# things the sheet cannot know: a printed tempo is what the publisher meant rather than what the
# band played, and a capo makes the written key differ from the key you hear.
#
# A line in the head of output/vocals.song beats anything here, because that is a person's decision
# and this is a measurement. Delete this file and it is found again by listening.
"""


def heard_file(song_id):
    """Where what was heard in a song's recording is kept."""
    return STORE / song_id / "output" / "heard.txt"


def read_heard(song_id):
    """What was heard in a song's recording, as a dictionary. Empty if nobody has listened yet."""
    return read_lines(heard_file(song_id))


def write_heard(song_id, **found):
    """Writes down what listening to the recording found. Values given as None are left out."""
    rows = [HEARD_ABOUT.rstrip("\n"), ""]
    rows += [f"{name.replace('_', ' ')}: {value}" for name, value in found.items() if value is not None]
    path = heard_file(song_id)
    make_folders(song_id)
    path.write_text("\n".join(rows) + "\n", encoding="utf-8")
    return path


def keep_input(song_id, recording, title, artist):
    """Copies the recording into songs/<id>/input/ and writes the song's note beside it, so that the
    song stands on its own once the file it was made from has been moved or deleted. A recording that
    is already in the song's own input folder is left where it is. Raises OSError if the copy fails."""
    folder = make_folders(song_id) / "input"
    here = None
    if recording is not None:
        recording = Path(recording)
        here = folder / recording.name
        if recording.resolve() != here.resolve() and not here.exists():
            shutil.copy2(recording, here)
        here = here if here.exists() else None
    # the note is written after the copy, so that the recording is in the list of what is there
    write_info(song_id, artist=artist, title=title,
               came_from=Path(recording).resolve() if recording is not None else None)
    return here


def make_folders(song_id):
    """The song's folder, with its two halves, made if they are not there yet."""
    folder = STORE / song_id
    (folder / "input").mkdir(parents=True, exist_ok=True)
    (folder / "output").mkdir(parents=True, exist_ok=True)
    return folder


def put(song_id, chart):
    """Writes one song's chart into its own folder, replacing whatever was there before."""
    make_folders(song_id)
    path = chart_file(song_id)
    path.write_text(chart.strip() + "\n", encoding="utf-8")
    return path


def charts():
    """Every song that has a chart, as (id, chart), in order."""
    out = []
    for path in sorted(STORE.glob("*/output/songbook.txt")):
        text = path.read_text(encoding="utf-8").strip()
        if text:
            out.append((path.parent.parent.name, text))
    return out


def rebuild(out=None):
    """Writes the library again from every song's own chart. Returns the ids that went into it."""
    out = Path(out) if out else LIBRARY
    made = charts()
    out.parent.mkdir(parents=True, exist_ok=True)
    new = out.with_name(out.name + ".new")          # swapped in whole, so nobody reads half a file
    new.write_text(BETWEEN.join(c for _, c in made) + "\n", encoding="utf-8")
    new.replace(out)
    return [i for i, _ in made]


if __name__ == "__main__":
    made = rebuild()
    print(f"{LIBRARY}\n  {len(made)} song{'' if len(made) == 1 else 's'}: {', '.join(made) or 'none'}")

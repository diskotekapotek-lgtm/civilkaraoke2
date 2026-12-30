# chimera-mac

One page with two tabs: the **karaoke player** (chords and lyrics for the audience to play along to)
and **Chimera** (a voice that sings a prepared song's own syllables as you play its notes). `README.md`
says how to start it and what works where; this file is for working on it.

    python serve.py        # Windows, http://localhost:8060
    python3 serve.py       # macOS

## Skills

| Skill | Use it for |
|---|---|
| `.claude/skills/chimera-song/` | Writing a song file from a song's PDFs, writing its chord file, and getting either into the Chimera tab or the karaoke songbook. Read it before transcribing anything or touching `chimera/songs/*.song`, `chords/*.txt` or `karaoke-songs.txt`. |

It carries `sheet.py`, which renders part of a sheet PDF big enough to read the notes. The sheet PDFs are
scans with no text inside, so that is the only way to read them.

`docs/what-we-built.md` is the record of what was done to this repo and why: which files came with
it, which were changed, what has been checked in a browser and what has not, and the problems that
are known and still open. Read it before deciding something here is broken.

## Where a song comes from

Two ways in, both ending in the same songbook format:

- **From the sheets.** `songs/<folder>/vocals.pdf` is transcribed by hand into `chimera/songs/<id>.song`;
  `songs/<folder>/lyrics chords.pdf` is written out as `chords/<id>.txt`; `song-to-songbook.py` puts the two
  together into `karaoke-songs.txt`. The song file also feeds the Chimera tab directly, over `serve.py`.
- **From a recording.** `mp3-to-karaoke.py` (or `song-to-karaoke.py`) listens to an mp3 and writes the same
  songbook entry on its own. It reaches only the karaoke player: it hears 40-88 % of the words, writes whole
  words with no syllable splits, and finds no melody, so it cannot feed Chimera.

**Timing comes only from the sheet, never from a recording** — the user's rule. The one exception is
`track start:`, which the sheet cannot know: it is where bar 1 falls in the recording, and
`find-start.py` finds it by listening. It moves the whole chart and changes no beat inside it. Use the listening scripts
only where there is no sheet.

Pitch is required by `chimera/song.py` but read only by the Chimera tab, for the singing and the falling-note
guide. The songbook entry depends on the words, their syllable splits and their beats, and nothing else.

## Layout

| | |
|---|---|
| `index.html` | the two tabs |
| `KaraokePlayer.html`, `karaoke-form.js` | the karaoke player; its songbook is `karaoke-songs.txt` (not in Git) |
| `chimera.html` | the Chimera tab: the falling guide, the key strip, the head |
| `chimera/song.py` | reads a `.song` file and refuses it unless every bar adds up |
| `chimera/songs/*.song` | the prepared songs `serve.py` offers |
| `chimera/web/` | Chimera itself, vendored: the wasm voice engine, the renderers, `chimera-view.js` |
| `songs/<folder>/` | one folder per song: `info.txt`, `vocals.pdf`, `lyrics chords.pdf`, the mp3 |
| `KaraokePlayer2.html` | the new player: the 3D singer, the scrolling words, the falling notes over a piano |
| `chimera/web/lab-layer/` | Chimera's own song player, vendored: the clock, the voice, `drawKeys` |
| `find-start.py` | listens for the tune to find where bar 1 falls in the recording (`track start:`) |
| `serve.py` | the server; `/api/song/<id>` is a song file as the page wants it, `/karaoke/track/<id>/music` its recording |
| `KaraokeKeyFollow.js` | the Logic Scripter side, for the night itself |

## Running Python here

`serve.py`, `song-to-songbook.py` and `chimera/song.py` are standard library only — nothing to install.
The two listening scripts carry their dependencies inside them (PEP 723) and want `uv`, which installs them
into a throwaway environment and picks the CPU build of torch on Linux:

    uv run mp3-to-karaoke.py "songs/frank/Frank Sinatra - My Way - 2008 Remastered.mp3"

`requirements.txt` spells the same set out for pip, for when `uv` is not an option. Those two scripts want
Python 3.11 or 3.12. `pymupdf` is listed there too, for reading sheets.

Write throwaway files (rendered sheet crops, test output) into the session scratchpad, never into the repo.

## House style

Both the code and its prose are written to be read by someone who is not a programmer: plain words, full
sentences in comments and docstrings, and messages that say what to do about a problem rather than only
what went wrong. `song-to-songbook.py` is the model — follow it rather than introducing a terser style.

Nothing is committed unless the user asks.

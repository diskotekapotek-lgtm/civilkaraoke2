# What we built, and what came with the box

This is the record of a working session on 2026-12-29 and 30. It says what this repo could do
before, what it can do now, which files are original and which were changed, and — just as
importantly — which claims have been checked in a real browser and which have not.

`CLAUDE.md` says how to work here. This file says what happened.


## The short version

The repo began as the karaoke player plus a Chimera tab that could sing a prepared song. It now
also has:

- **a way to get a song in from its sheets**, ending in both the karaoke chart and the Chimera tab;
- **a new player** that puts Chimera's own 3D singer, its scrolling words and its falling notes over
  a piano on one screen, playing along with the record;
- **a way to see the page as a user sees it** — a headless browser that loads the page, clicks it,
  reads out what the code is doing and takes a picture.

That last one matters more than it sounds. Three real bugs were found only by running the page,
and two of them would have been invisible to any amount of reading.


## What works today

Dare, by Gorillaz, goes all the way through:

    songs/gorillaz/vocals.pdf          the vocal melody, scanned
    songs/gorillaz/lyrics chords.pdf   the words with chords over them, scanned
            |
            |  transcribed by hand (the sheets are scans: no text inside them)
            v
    chimera/songs/dare.song            122 bars, 308 syllables, 120 bpm, Gm
    chords/dare.txt                    one chord line per bar
            |
            |  song-to-songbook.py
            v
    karaoke-songs.txt                  the karaoke chart
            |
            |  make-lyrics.py
            v
    sheets/dare/text.png + places.json the words as a strip, with every word's place on it

and the browser then shows it three ways: the old chart, the Chimera tab, and the new player.


## The new player

`KaraokePlayer2.html` is about 170 lines, and almost none of the work happens in it. It is glue
over three pieces of Chimera's own code, which were copied in from the `vision` repo unchanged:

| piece | what it does |
|---|---|
| `chimera/web/lab-layer/` | the song, the voice, the clock, and the falling notes over a real piano |
| `chimera/web/backdrop.js` | the words, scrolling, filling in green as they are sung |
| `chimera/web/chimera-3d.js` | the singer itself, in three dimensions, with its vocal tract moving |

The clock is the record. `lab-layer` plays the song's own mp3 through an `<audio>` element and
every screen reads its position, so the words cannot drift from the notes. Keys come in over Web
MIDI — an APC plugged into this computer works directly, with no Pi in between.

An earlier attempt drew the falling notes with `pitch()` from `chimera-view.js`. That was the
wrong function: it is the Voice lab's piano *roll*, which runs left to right with note names down
the side. The piano is `drawKeys`, inside `lab-layer`. Reading the screenshot of the mistake is
what found it.


## Original, changed, new

### Original, untouched

Everything under `chimera/web/chimera/` — the wasm voice engine, the renderers, the rig, three.js,
the fonts. `chimera/song.py`, `chimera/web/chimera-view.js`, `chimera.html`, `KaraokeKeyFollow.js`
(which is byte-for-byte the same as the `vision` repo's copy), `song-to-karaoke.py`.

`chimera/songs/dare.song` is **also original** — it came with the repo. It was not written in this
session. It was checked against `songs/gorillaz/vocals.pdf` section by section instead, because
checking took fifteen minutes and retyping 122 bars would have taken hours. Every printed section
number matched, and an independent reading of bar 1 came out identical to it.

### Changed

**`serve.py`** — the most changed file, and the one where the worst bug lived.

- Was `socketserver.TCPServer`, which answers **one request at a time**. The moment a song started,
  the browser held that one connection open for the whole recording and everything else froze: the
  words, the song list, the sheet. Now a `ThreadingTCPServer`. This would have failed on the night.
- `/karaoke/track/<id>/music` serves the song's own recording from `songs/<folder>/`, found by the
  title in `info.txt`, with byte ranges so the browser can move through the song. Without this the
  player has no clock at all and nothing moves.
- `/karaoke/sheet/<id>/` serves the scrolling words that `make-lyrics.py` makes.
- `/karaoke/song/<id>` and `/karaoke/api/songs` are the names `lab-layer` asks for; they answer the
  same as `/api/song/<id>` and `/api/songs`.
- `/api/songs` now also says, per song, whether it has a recording and whether it has words, so a
  song that is not ready can say what it wants rather than quietly failing.

**`KaraokePlayer.html`** — songs used to arrive only through Settings and an "Add new songs"
button, so a freshly built song did not appear. It now brings in `karaoke-songs.txt` by itself,
adding only songs it does not already have, and leaving your own edits alone.

**`index.html`** — a third tab, **New player**.

**`chimera/songs/`** — six songs that came vendored from another repo (agony, american-boy,
it-aint-me-babe, new-light, o-helga-natt, rock-with-you) were moved into
`chimera/songs/from-vision/`. They are kept, but `serve.py` only looks for `chimera/songs/*.song`
and does not look in folders, so they are never offered. Only the user's own songs should appear.

### New

| file | what it is |
|---|---|
| `KaraokePlayer2.html` | the new player described above |
| `song-to-songbook.py` | puts a `.song` file and a chord file together into a karaoke chart |
| `make-lyrics.py` | turns `lyrics chords.pdf` into the scrolling word strip |
| `make-standalone.py` | writes the songs into a copy of the chart player, to keep as one file |
| `mp3-to-karaoke.py` | listens to a recording and writes a chart, for songs with no sheet |
| `chords/dare.txt` | Dare's chords, one line per bar |
| `sheets/dare/` | Dare's word strip and the place of every word on it |
| `.claude/skills/chimera-song/` | how to read a sheet and write a song file; carries `sheet.py` |
| `CLAUDE.md` | how to work in this repo |
| `requirements.txt` | what the listening scripts need |
| `start.cmd` | starts the server and opens the page |
| `docs/transcription-notes.md` | notes taken while reading the sheets |

Copied in from `vision`, unchanged: `chimera/web/lab-layer/`, `backdrop.js`, `chimera-3d.js`,
`live.js`, `singer.html`. `singer.html` is kept for reference only — it is bound to the Pi's API,
its pre-sung audio and its video stream, and is not reachable from the tabs.

`stage.html` is an earlier attempt at the same screen, kept but not on the tabs.


## Three bugs that only running it could find

**The server answered one request at a time.** Described above. Reading the code would not have
shown it, because nothing is wrong with the code until something holds a connection open.

**The player had no clock.** `lab-layer`'s position *is* the `<audio>` element's position, and the
recording was not being served, so `play()` was rejected and nothing moved. The symptom — words
piling up and ignoring the beat — looked like a timing bug in the drawing.

**A voice name was invented.** The engine knows `male` and `female`; the code asked for `alto`.
The 3D singer died with `engine model: body: data did not match any variant of untagged enum Wire`,
which says nothing about voices at all. There is a Woman/Man picker now.

Also: the 3D singer needs an import map for the bare name `three`, exactly as `singer.html` has.


## What has been checked, and what has not

**Checked in a real browser**, by loading the page, clicking Play and reading the state back:
the song loads; the clock runs (2.6 s, then 6.7 s, four seconds apart); the words scroll and fill
in green in time; the syllables fall onto the right keys; the 3D singer draws. A picture was taken
each time and looked at.

**Not checked at all:** anything to do with Logic. `KaraokeKeyFollow.js` was not opened this
session. Nothing has been played through Logic, and no claim is made that it works.

**Not checked:** sound. The browser was driven without a working audio device, so the voice was
never heard. Everything up to the moment of making a sound is known to work.


## Known problems, worst first

**Dare has no `track start:`.** The chart's bar 1 and the recording's bar 1 are not the same
moment, so the falling notes sit slightly ahead of or behind the record. Two attempts to find the
offset by measurement both failed, and the second one failed usefully: matching the chart's own
rhythm against the recording scores almost exactly the same at shifts one second apart, because
the intro chant repeats every bar. **It has to be set by ear.** Put `track start: <seconds>` in the
head of `chimera/songs/dare.song`; `chimera/song.py` already reads it. What is known: the recording
is 245.0 s, the chart is 243.0 s, and the record really is 120 bpm, so the offset is small — under
a second or two, not ten.

**Bar 78 is in 2/4 and the player cannot draw it.** `KaraokePlayer.html` works out one bar length
for the whole song. `song-to-songbook.py` fills the short bar out to 4/4 and says so, which keeps
the chart honest with itself but leaves it two beats behind the record from bar 78 to the end —
about one second. Free-running that is invisible. Against Logic it is not. Fixing it properly
means teaching the chart and the player per-bar lengths.

**My Way is not transcribed.** `songs/frank/` has its sheets and its recording, and nothing else.
The sheet is a hard read and six of its fifteen systems were done before it was abandoned rather
than invented. Dare replaced it.

**`songs/civilpolis/` has only an mp3** — no sheets, so only the listening route could reach it,
and that route cannot feed Chimera.

**`sheets/` is not in `.gitignore`** and each `text.png` is about a megabyte.


## Running it

    start.cmd                     starts the server, opens http://localhost:8060
    python serve.py               the same thing by hand

Three tabs: the old chart, the Chimera tab, and **New player**.

Making a song, after writing `chimera/songs/<id>.song` and `chords/<id>.txt`:

    python song-to-songbook.py                             the karaoke chart
    python make-lyrics.py chimera/songs/<id>.song --pdf "songs/<folder>/lyrics chords.pdf"
    python make-standalone.py --out "<somewhere>/Karaoke.html"    the chart as one file

**A single local file can only ever be the chart.** The 3D singer, the voice and the falling notes
load as modules and wasm over http, and a browser refuses both from a `file://` page. That is a
rule of the browser, not something that can be coded around. `make-standalone.py` gives you the
chart with the songs baked in, and that is the limit.

**Web MIDI asks permission once per address.** Click Allow rather than dismissing it, or add
`http://localhost:8060` under Allowed at `chrome://settings/content/midiDevices`. Keep the port at
8060 and it will be remembered.

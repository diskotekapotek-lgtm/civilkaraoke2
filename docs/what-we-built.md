# What we built, and what came with the box

This is the record of a working session on 2026-12-29 and 30. It says what this repo could do
before, what it can do now, which files are original and which were changed, and — just as
importantly — which claims have been checked in a real browser and which have not.

`CLAUDE.md` says how to work here. This file says what happened.

> **2026-12-30, later the same day: everything was moved.** The files that had been loose in the root
> are now in four folders — `server/` (the server and `start.cmd`), `pages/` (every page and the two
> player scripts), `tools/` (every script that makes a song), and `songs/`, which became a proper song
> store: one folder per song, named by the song's id, with `input/` for what came from outside and
> `output/` for everything made from it. The paths named further down this file are the old ones.
> `CLAUDE.md` and `README.md` have the new layout. What each piece *does* did not change, and the
> server was checked route by route afterwards: every page, the songbook, `/api/songs`, `/api/song/dare`,
> the vendored engine, the word strip, and byte-ranges on the recording.
>
> Three things changed in substance rather than place:
>
> - **The songbook is made, not appended to.** Each song keeps its own chart in
>   `songs/<id>/output/songbook.txt`, and `songs/karaoke-songs.txt` is all of them joined by
>   `tools/songbook.py`. Running a script twice on a song replaces that song instead of needing
>   `--again`, and nothing has to be found and edited inside the library.
> - **A song file can name its key.** Dare's chart said `Gm`, but the chords alone hear G major: that key
>   had been passed by hand on the command line and was silently lost the first time the chart was made
>   again. `key: Gm` now sits in the head of its song file, where it survives.
> - **The sheets are drawn as pictures too.** `tools/make-lyrics.py` already made the scrolling word
>   strip, which is vision's `chimera/video/sheet.py` ported to pymupdf and Pillow. It now also writes
>   `output/lyrics chords.png` — the PDF's pages trimmed of their margins and stacked into one tall
>   readable strip — so preparing a song fully never needs a separate command for it. The drawing lives in
>   `tools/sheets.py` so that `tools/pdf-to-png.py`, which does the same for a song that has no song file
>   yet, makes exactly the same picture.
> - **Twenty more songs went into the store.** Their recordings and sheets were filed by id, the sheets
>   renamed to `vocals.pdf`, `lyrics chords.pdf` and `backing vocals.pdf` after looking inside each one
>   rather than trusting its name. Eight have both sheets and can go the sheets route; one has only the
>   chords page; the rest have a recording alone.
> - **A song made from sheets was sending drums nobody asked for.** Comparing Dare's chart with the
>   kit's own Amazing Grace showed that the examples declare `{beat: waltz}` or `{beat: shuffle}` while
>   `song-to-songbook.py` never wrote a beat line at all — and the player, given none, quietly picks
>   `rock` for any 4/4 song. Dare was therefore sending a rock kit to Logic on channel 10 on top of its
>   own recording's drums. The song file can now say `beat:`, the chart always carries the line, and
>   Dare is set to `beat: none` with a comment in its head saying why, for the user to review.
> - **Two tabs, not three, and different keys.** The old Chimera tab (`pages/chimera.html`) was dropped and
>   the New player took its name, so the tabs are Karaoke and Chimera. `pages/stage.html` went with it: it
>   was an earlier try at the same screen and shared the same vendored pieces. The sixteen files under
>   `chimera/web/chimera/` that only those two used (the `audio/` voice path, `ui/singing.js`, `ui/words.js`,
>   `ui/speech.js`, `ui/skipped.js`, `song/fit.js`, `song/tunes.js`, `worklet/processor.js`, and the react
>   and zustand copies they pulled in) were deleted. The thirty-three files the player that remains needs
>   were worked out by following its imports, and every one was fetched over http afterwards to prove it is
>   still there. **Esc** now asks for full screen instead of `f`, and the **back arrow** goes back a step —
>   which is what Esc used to do inside the karaoke player.
> - **The listening scripts put songs in the store.** `tools/listen.py` makes the song's folder,
>   writes `input/info.txt` with the artist, the title and where the recording came from, copies the
>   recording in beside it, and writes the chart. `tools/listen-radio.py` does the same when it is run
>   here; installed alone on the radio box, where there is no store, it writes one flat file as before.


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
(which is byte-for-byte the same as the `vision` repo's copy), `listen-radio.py`.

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

**`index.html`** — a third tab, **New player**. (It became the Chimera tab itself on 2026-12-30,
when the old one was dropped; see the note at the top of this file.)

**`chimera/songs/`** — six songs that came vendored from another repo (agony, american-boy,
it-aint-me-babe, new-light, o-helga-natt, rock-with-you) were moved out of the way. They are kept,
but were never offered by the server: only the user's own songs should appear. They are now in
`docs/from-vision/`, outside the song store altogether, because this repo has no sheets and no
recordings for them — they are there as examples of how a song file is written.

### New

| file | what it is |
|---|---|
| `KaraokePlayer2.html` | the new player described above |
| `song-to-songbook.py` | puts a `.song` file and a chord file together into a karaoke chart |
| `make-lyrics.py` | turns `lyrics chords.pdf` into the scrolling word strip |
| `make-standalone.py` | writes the songs into a copy of the chart player, to keep as one file |
| `listen.py` | listens to a recording and writes a chart, for songs with no sheet |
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

`stage.html` was an earlier attempt at the same screen, kept but not on the tabs. It was dropped on
2026-12-30 along with the old Chimera tab, which it shared its vendored pieces with.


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

**Dancing on My Own has a sheet and a recording from two different performances, and its tempo is
provisional.** Both PDFs in `songs/dancing-on-my-own/input/` are the Calum Scott cover — the notation
is headed "OFFICIAL DANCING ON MY OWN CHORDS & TABS by Calum Scott" and the chords page says
"Capo: 1st fret, Key: Db" — while `input/Robyn - Dancing on My Own.mp3` is Robyn's original, which
listening measured at key B, 116.9 bpm, 136 bars. The sheet is 120 bars at 113. So the song file
describes one performance and the recording beside it is another: the falling notes and the words are
right for the sheet, and playing that mp3 underneath them will not line up.

Asked to decide, the user chose to go on with what is in the folder, and to **assume the recording's
tempo for now** — `bpm: 116.9` is written in the head of `output/vocals.song` in place of the sheet's
113, with a comment saying so. **That number is expected to need fixing.** Only the tempo was taken
from the recording; every beat position is still the sheet's, which is the project's rule.

Settling it properly means deciding which performance this song is for, and then either putting a
Calum Scott recording in `input/` and finding `track start:` against it, or finding Robyn sheets and
transcribing again. Until then the song is usable for a band playing live off the chart — the key and
the chords reach Logic and nothing depends on the record — and not usable for playing along to.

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

**`songs/ha-det-kul/` has only an mp3** (it was `songs/civilpolis/`) — no sheets, so only the listening
route could reach it, and that route cannot feed Chimera. An `input/info.txt` was written for it in the
move, since every song in the store needs one.

~~**`sheets/` is not in `.gitignore`** and each `text.png` is about a megabyte.~~ Settled the other way,
on 2026-12-30: the word strips are now `songs/<id>/output/` and everything a song's folder holds is
kept in Git, made things included, so that a clone has the whole songbook without running anything. Only
the recordings are left out. The readable pictures are drawn in sixteen greys instead of full colour,
which took them from 18.8 MB to 6.1 MB across the twenty songs.


## Running it

    server/start.cmd              starts the server, opens http://localhost:8060
    python server/serve.py        the same thing by hand

Two tabs: the karaoke chart, and Chimera (what was **New player**).

Making a song, after writing `songs/<id>/output/vocals.song` and `songs/<id>/output/chords.txt`:

    python tools/song-to-songbook.py <id>                   the karaoke chart, and the library again
    python tools/make-lyrics.py <id>                        the scrolling words
    python tools/make-standalone.py --out "<somewhere>/Karaoke.html"    the chart as one file

**A single local file can only ever be the chart.** The 3D singer, the voice and the falling notes
load as modules and wasm over http, and a browser refuses both from a `file://` page. That is a
rule of the browser, not something that can be coded around. `tools/make-standalone.py` gives you the
chart with the songs baked in, and that is the limit.

**Web MIDI asks permission once per address.** Click Allow rather than dismissing it, or add
`http://localhost:8060` under Allowed at `chrome://settings/content/midiDevices`. Keep the port at
8060 and it will be remembered.

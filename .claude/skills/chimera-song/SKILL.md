---
name: chimera-song
description: Write a Chimera song file from a song's vocals PDF and "lyrics chords" PDF, and turn it into an entry in the karaoke songbook. Use when the user asks to add, transcribe, prepare or convert a song, to write a chord file, or asks why a song will not load in the Chimera tab or the karaoke player.
argument-hint: "<song-folder> | <song-id>"
---

Two pages read the same songs, and a song file feeds both:

- the **Chimera tab** (`chimera.html`) reads `chimera/songs/<id>.song` through `serve.py` and sings it;
- the **karaoke player** (`KaraokePlayer.html`) reads `karaoke-songs.txt`, which `song-to-songbook.py`
  writes from a song file plus a chord file.

`mp3-to-karaoke.py` and `song-to-karaoke.py` are the other way in: they listen to a recording instead.
They reach only the karaoke player, they hear 40-88 % of the words, and they write whole words with no
syllables, so they can never feed Chimera. Use them only when there is no sheet.

**Timing comes only from the sheet, never from a recording** — the user's rule.

## The song's folder

One folder per song under `songs/`, named by the user (`frank`, `gorillaz`, `civilpolis`). The song **id**
is separate: it is the song file's name, lowercase with dashes (`my-way`, `dare`).

| File | What it is | Needed |
|---|---|---|
| `info.txt` | `artist:` and `title:`, one per line | yes |
| `vocals.pdf` | the sung melody in notes, lyrics underneath (Ultimate Guitar "chords vocals") | to write the song file |
| `lyrics chords.pdf` | chord names above the words, in typewriter text (Ultimate Guitar "karaoke" page) | to write the chord file |
| `<anything>.mp3` | the recording | optional, and only for listening by ear |

**Check what each PDF really is before trusting its name.** The user's downloads are often labelled the
wrong way round — in `songs/gorillaz/` the file called "(chords)" was the notation and "(karaoke)" was the
lyrics page. Go by what is inside, rename to the names above, and tell the user what was renamed.

## Reading the sheets

The PDFs are scans: pictures, with no fonts and no text inside. Nothing can be extracted; they have to be
looked at. `sheet.py` beside this file renders any part of a page as big as needed:

    python .claude/skills/chimera-song/sheet.py songs/frank/vocals.pdf 0 --y .15 .27 --zoom 4.5 --out sys1.png
    python .claude/skills/chimera-song/sheet.py songs/frank/vocals.pdf 0 --x .25 .46 --y .16 .26 --zoom 18 --out bar2.png

One staff system at `--zoom 4.5` shows the bar numbers, the lyrics and the rhythm. A pitch, or an eighth
rest (one hook) against a sixteenth rest (two), needs one bar at `--zoom 12` or more. Expect two or three
crops per bar. Write the picture into the scratchpad, not the repo.

Read the lyrics by their **x position**, not by their order: a note with no syllable above it is a hold
(`~`), and a syllable can belong to the bar after the one it looks nearest to.

## 1. Write the song file

`chimera/songs/<id>.song`, note by note from `vocals.pdf`.

- Head first: `title`, `artist`, `bpm` (the sheet's tempo mark), `time`, `bars` (the sheet's own bar count).
  Then sections in `[ ]`.
- `word/beats/note` is a syllable, its length in quarter notes, and its note: `Take/.5/D#3`.
- `cur-/.5/D4` joins to the next syllable. `~/.5/B3` holds the syllable before on a new note. `_/1` is a
  rest. `|` ends **every** bar. `{3/4}` changes the time signature from that bar on.
- **Ultimate Guitar vocal sheets are guitar notation: they sound an octave lower than written.** Write every
  note an octave down, and say so in a `#` comment on the first line, as the other songs do. Checked on
  2026-12-30 against Dare: bar 1 is written on the middle line, B flat 4, and the song file that was made
  from that sheet has it as B flat 3. Still worth a sanity check against the recording on a new sheet —
  a whole song an octave out is an easy mistake and a quiet one.
- Words the sheet hides or cuts off come from `lyrics chords.pdf`, and are spelled the way that page spells
  them. Say what was done in `#` comments.
- `track:`, `track vocals:` and `sheet:` only if those files are there. `track start:` is the second in the
  recording where bar 1 falls: work it out and write it in, and say how it was arrived at. The user corrects
  it by ear only if something sounds off, so an estimate that is close is better than leaving it out.

It is refused unless every bar adds up, which catches arithmetic but not a wrong pitch:

    python -c "import sys; sys.path.insert(0,'chimera'); import song; print(song.load('chimera/songs/<id>.song')['beats'])"

Pitch feeds only Chimera's singing and its falling-note guide. `song-to-songbook.py` never reads it — the
songbook entry depends on the words, their syllable splits and their beats, and on nothing else.

## 2. Write the chord file

`chords/<id>.txt`, from `lyrics chords.pdf`, bar by bar, as many bars as the song file has:

    # My Way, from lyrics chords.pdf
    [Verse 1] | D | D | Dmaj7 | D/C |
              | B7 | Em | Em A7 | - |     two chords share a bar; - carries the one before on

`[sections]` and `#` comments are ignored and are only there to read by. `N.C.` is a bar meant to have no
chord. The reader says which bar is wrong and how many it counted, so fix the count against the sheet's
bar numbers rather than guessing.

## 3. Into the songbook, and into the browser

    python song-to-songbook.py chimera/songs/<id>.song --chords chords/<id>.txt
    python serve.py

`serve.py` opens the page: the karaoke player for the songbook (Open songbook, then Add new songs), and the
Chimera tab for the song file itself. `--again` replaces a song already in the songbook. The key is worked
out from the chords; pass `--key` if it comes out wrong.

## What it refuses, and why

- **"N bars, but the song file has M"** — the chord file's `|` count. Every bar needs one, even an empty
  bar written `| - |`.
- **"bar N has X beats, not Y"** — the song file's arithmetic, with the line number.
- **"The bars are not all the same length"** — `song-to-songbook.py` needs one time signature for the whole
  song. A song with a `{2/4}` bar in it (Dare has one at bar 78) cannot go through as it is; the user has to
  decide what to do about that bar.

Nothing is committed unless the user asks.

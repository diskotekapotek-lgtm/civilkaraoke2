# My Way: how the song file was made (2026-12-30)

How My Way's song file was written from its PDFs: what was needed, the steps, and what was hard.
Preparing the voices and the lyrics picture afterwards is a separate step and not covered here.

> The paths in these notes are the ones that were true when they were written — the `vision` repo's, and
> this repo's own before everything was moved on 2026-12-30. Here, My Way's sheets are
> `songs/my-way/input/`, its song file would be `songs/my-way/output/vocals.song`, and Dare, the song that
> was used as the template, is `songs/dare/output/vocals.song`.

## What was needed

**Skill and context**
- The `chimera-song` skill (`~/.claude/skills/chimera-song/SKILL.md`): where song files live, the rule that timing
  comes only from the sheet, never from a recording, and the octave rule for Ultimate Guitar vocal sheets.
- `~/vision/chimera/README.md`, section "Song format": `word/beats/note`, `-` joins syllables, `~` holds, `_` is a
  rest, `|` ends a bar.
- An existing song as a template: `chimera/songs/dare.song` (head lines, comments, how a line may end mid-bar).
- `chimera/song.py`: how bars are checked (0.01 beat tolerance, so triplets as `.3333`), one tempo per song, and that
  a hold `~` must be on the same text line as its word.
- `agony.song` as the example of how triplets are written.

**Source files (in this folder)**
- `vocals.pdf`: 2 pages, lead vocal melody in notation with lyrics, D major, 4/4, quarter note = 76, 84 bars.
- `lyrics chords.pdf`: 3 pages, chords above lyrics; used for the hidden words and for spelling.
- `backtrack no vocals.mp3`: not used, as the user asked.

**Tools**
- `pdfinfo` (page counts), `pdftoppm` (PDF pages to PNG, at 75 dpi for overview and 200 dpi for reading notes).
- Python with Pillow and NumPy: cutting the pages into one image per staff system, and zoomed halves of each.
- OpenCV: finding filled noteheads and measuring their height against the staff lines, to name each pitch exactly.
- Reading the images by eye for rhythm, rests, ties, hollow notes and accidentals.
- `song.load()` as the final check that every bar adds up.

## Steps

1. Listed the folder and checked that `vocals.pdf` really is the vocal melody (the user's old file names were
   sometimes wrong). It is: the official Ultimate Guitar vocal line, with lyrics under the notes.
2. Read the frame of the song from the first page: key D major (two sharps), 4/4, quarter note = 76, 84 bars, sections
   Intro, Verse 1, Verse 2, Chorus, Verse 3, Chorus, Outro, and tempo changes near the end.
3. Cut both pages into 16 staff systems at 200 dpi, then into zoomed halves, so every note was big enough to read.
4. Ran notehead detection on each system: find the five staff lines, keep only round filled blobs the size of a
   notehead, and turn each blob's height into a pitch name. Ultimate Guitar writes vocals in guitar notation, an
   octave above how they sound, so every pitch was written an octave lower.
5. Went bar by bar through the zoomed images: matched each detected pitch to its note, read the rhythm (dots, beams,
   flags, triplet brackets, rests), applied the key signature and the accidentals within the bar, and put the
   syllable from the lyric line under it. Counted every bar to 4 beats before moving on.
6. Took the words hidden on the sheet from `lyrics chords.pdf`, and spelled all words as that PDF does.
7. Wrote the file: the head, the sections, one text line per sung phrase, and `#` comments on every choice that
   differs from the sheet.
8. Loaded it with `song.load()`: 84 bars, 32 lines, about 4 min 25 s, no errors on the first try.

## Struggles and how they were solved

- **Reading pitches by eye at page size was unreliable.** The first look at the whole page put notes up to a third
  off. Fix: measure instead of guess. Staff lines were found as the rows that are dark across most of the width, and
  noteheads with a morphological opening (an oval shape that removes thin stems, beams and staff lines) plus a size
  filter. Each notehead's height, in half steps of the staff, gave its pitch.
- **Staff-line detection failed at first.** The lines are thin and grey, so a dark threshold found none. Lowering
  the threshold (pixels under 200 out of 255, rows over 60% dark) found all five lines on 15 of 16 systems.
- **Some crops were cut off.** Fixed page positions cut the top of the last system on page 1, and lost the lyric
  lines on several others. Fix: re-crop those systems with more room, and crop the lyric rows separately.
- **A pitch guide overlay was too crowded to read.** Labelled lines drawn on every staff step covered the notes.
  Dropped it for zoomed halves plus the measured pitches.
- **Hollow notes (half and whole notes) are not found by the detector**, because they aren't filled. These were read
  by eye on extra-zoomed crops against the staff lines: e.g. "blows" in bar 72 is C#4, and "my way" in bars 73-74 is
  E4 then D4.
- **Accidentals needed care.** Two notes with a sharp looked odd: "My" (bar 6) and "I've" (bar 10). Zooming in showed
  A#2 sliding up to B2, and B#2 (sounds as C3) sliding up to D3, each into a note in brackets at the start of the next
  bar. They are written as the first note held on into the second. C natural in bars 37 and 65 ("more than",
  "then he") was kept as C, not the key's C#.
- **Triplets and dotted 16ths don't divide evenly.** Eighth-note triplets are written `.3333/.3333/.3334`, quarter
  triplets `.6667/.6667/.6666`, and the "spit it out" / "did it" figures (an eighth, a dotted eighth and a 16th inside a
  triplet) as `.3333/.5/.1667`, so each bar still adds to exactly 4 beats.
- **The lyrics of bars 51-55 are missing on the sheet** (hidden under the staff). The skill says to take hidden words
  from `lyrics chords.pdf`: "now, as tears subside, I find it all so amusing. To think I did all". They fit the notes
  one syllable each.
- **Odd syllable placement on the sheet.** In bar 2 "And" sits under two notes (an eighth and a 16th, both A2): written
  as "And" held on. "I trav-el-ed" has four syllables under three notes: written as "I / trav- / eled".
- **What the format can't hold.** The sheet slows to 67 in bar 72, returns to 76 in bar 73 and drops to 60 from bar 82.
  A song file has one tempo, so the whole song is at 76 and the comments say so. Small grace notes (quick slides after
  "friend", "lived", "did", "planned", "now", "think") take no time on the sheet and were left out.
- **Ties across text lines.** A hold `~` must be on the same text line as its word, so lines were broken at the start
  of each phrase, never between a word and its held continuation (e.g. "My | ~", "Oh, | ~", "all, | ~").

## Not checked

- The song file has not been compared with a recording, on purpose: timing comes from the sheet only.
- Nobody has listened to the result yet. Pitches were measured; rhythms were read by eye and checked by the bar
  count, which catches a wrong length in a bar but not two errors that cancel out.

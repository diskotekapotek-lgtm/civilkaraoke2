# karaoke-mac

A live karaoke night: the audience plays a synth, a guitar and an autotuned mic, and nobody
can play a wrong note. One MacBook runs it all — this player in Chrome, and Logic Pro for the
sound. The full description is in **[docs/How the karaoke setup works.pdf](docs/How%20the%20karaoke%20setup%20works.pdf)**;
this README only says how to start it and what works where.

## Start it

    python serve.py        # Windows
    python3 serve.py       # macOS

It opens http://localhost:8060/KaraokePlayer.html in your browser. Ctrl-C stops it.
Use **Chrome** — Safari cannot send MIDI without an add-on.

Double-clicking `KaraokePlayer.html` works too. The server is better because the songbook then
belongs to one address, and *Get new songs* can reach the band form.

## What you get without Logic

The player makes its own sound, so the whole thing can be tried on a laptop with nothing else
installed. In **Settings**, turn on **Sound**: the drums and the chord pads then come out of the
page itself (a synthesised kick, snare, hats and a soft triangle pad).

Working with no Logic, no MIDI and no audio interface:

- picking a song, changing key and tempo, the count-in
- lyrics colouring in one word at a time, chords above them
- the bar-by-bar chord strip the synth players read
- the drum beat and the chord pads, as sound from the page
- adding songs: *Add song* → paste a chord sheet → *Convert pasted chord sheet*
- *Tap lyric timing*: hold space on each syllable
- *Save songbook* / *Open songbook* (songs otherwise live only in the browser that added them)

Needing Logic, and therefore a Mac:

- the real instruments, and note correction on the audience synth and guitar
- the autotuned mic
- anything the Scripter script does — it only runs inside Logic

## MIDI out

The player sends the key, the chords and the drum beat to Logic over a virtual MIDI port.

| | Mac | Windows |
|---|---|---|
| Virtual port | IAC Driver, switched on in **Audio MIDI Setup** | [loopMIDI](https://www.tobias-erichsen.de/software/loopmidi.html), a named port |
| Picked in | Settings → the port list | the same list |

Pick it under Settings, then press **Send test** — a kick and a snare should reach Logic once
the drum track is armed. With no port at all the player still runs; only the MIDI goes nowhere.

Channels, so nothing collides: **1** topline synth, **2–7** guitar (one per string), **8** chord
synth, **9** bass and rhythm, **10** drums, **15** chords and **16** key for the script. Keep
instruments off 15 and 16.

## Setting up Logic

In short, from the PDF:

1. Switch on the IAC Driver in Audio MIDI Setup.
2. Open the player in Chrome, allow MIDI, choose IAC Driver under Settings.
3. On the topline, guitar and mic tracks: add **Scripter**, paste in `KaraokeKeyFollow.js`,
   click **Run Script**, and set *Track role* and *Play channel* per the PDF's table.
   Leave MIDI In Channel on **All** for those three.
4. Chord, bass and drum tracks: no script, MIDI In Channel 8, 9 and 10.
5. Arm (**R**) every track that should sound.

The mic track also needs Logic's **Pitch Correction** with Scale set to Major — even for minor
songs — linked to the script with *Learn Plug-in Parameter*.

## The files

| File | What it is | Runs where |
|---|---|---|
| `KaraokePlayer.html` | the player | Chrome, Mac or Windows |
| `KaraokeKeyFollow.js` | the note-correcting script | Logic's Scripter, Mac only |
| `serve.py` | serves this folder, opens the player | Python 3, either system |
| `song-to-karaoke.py` | turns recordings into songs | needs [uv](https://docs.astral.sh/uv/); `uv run song-to-karaoke.py song.mp3` |
| `karaoke-form.js` | the web form bands enter songs in | the civilpolis.org server |
| `karaoke-radio-setup.sh` | runs a server through Civil Radio at night | a Linux server; untested |

`song-to-karaoke.py` downloads a few gigabytes of models the first time (demucs, beat-this,
faster-whisper). Always check what it produces: on three English songs it got 40–88 % of the
words right on its own, and much better when given the lyrics as a text file beside the mp3.

## Changed from the kit as delivered

Only the player, only its MIDI messages, so Windows is covered as well as the Mac:

- the port is auto-picked by `/iac|loopmidi/i`, not `/iac/i` alone
- the three "no port" messages name loopMIDI and Audio MIDI Setup, and point at Settings → Sound
  as the way to hear the drums with no MIDI at all

Nothing else was touched — no timing, no note handling, no layout.

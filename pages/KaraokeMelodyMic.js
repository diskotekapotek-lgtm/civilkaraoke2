/*
  KARAOKE MELODY MIC  -  Logic Pro Scripter (MIDI FX)
  For a second mic track, with Waves Tune Real-Time in the INSTRUMENT slot
  (AU MIDI-controlled Effects) and Target Pitch on.

  The karaoke player sends the written vocal melody on channel 14, one note per
  syllable, and the song key on channel 16. This script lets only the melody
  through to Waves Tune, one note at a time. Leave MIDI In Channel on All.

  Songs without a melody send no notes. Waves Tune then has only its scale to
  go by, so the script also keeps its Root on the song's key.
*/

var MELODY_CH = 14, KEY_CH = 16;

var NAMES = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"], KEYS = [];
for (var k = 0; k < 24; k++) KEYS.push(NAMES[k % 12] + (k < 12 ? " major" : " minor"));

var PluginParameters = [
  { name: "Tune to", type: "menu", valueStrings: ["Written melody", "Song key only"], defaultValue: 0 },
  { name: "Octave", type: "menu", valueStrings: ["-2", "-1", "As written", "+1", "+2"], defaultValue: 2 },
  { name: "Song key", type: "menu", valueStrings: KEYS, defaultValue: 0 },
  { name: "Waves Tune Root", type: "target" },
  { name: "Root menu offset", type: "lin", minValue: 0, maxValue: 11, numberOfSteps: 11, defaultValue: 0 }
];

var melodyOn = true, octave = 0, songKey = 0, rootOffset = 0;
var rootDirty = true, showDirty = false;
var played = null, sounding = null;   // the written note, and the note sent to Waves Tune

function letGo() {
  if (sounding === null) return;
  var off = new NoteOff();
  off.pitch = sounding;
  off.velocity = 0;
  off.channel = 1;
  off.send();
  played = sounding = null;
}

function setKey(key) {
  if (key === songKey) return;
  songKey = key;
  rootDirty = showDirty = true;
}

function HandleMIDI(event) {
  var isOn = event instanceof NoteOn && event.velocity > 0;
  var isOff = event instanceof NoteOff || (event instanceof NoteOn && event.velocity === 0);

  if (event.channel === KEY_CH) {
    if (isOn) { letGo(); setKey(event.pitch % 12 + (event.pitch >= 60 ? 12 : 0)); }
    return;
  }
  if (event.channel !== MELODY_CH) return;
  if (event instanceof ControlChange && event.number === 123) { letGo(); return; }
  if (isOff) { if (event.pitch === played) letGo(); return; }
  if (!isOn || !melodyOn) return;

  var written = event.pitch, out = written + 12 * octave;
  if (out < 1 || out > 127) return;
  letGo();
  played = written;
  sounding = out;
  event.pitch = out;
  event.channel = 1;
  event.send();
}

function ProcessMIDI() {
  if (showDirty) { showDirty = false; SetParameter("Song key", songKey); }
  if (rootDirty) {
    rootDirty = false;
    var major = songKey < 12 ? songKey : (songKey - 12 + 3) % 12;   // A minor uses the notes of C major
    var t = new TargetEvent();
    t.target = "Waves Tune Root";
    // a hair above the exact step, so it can't be rounded down to the note below
    t.value = Math.min(1, ((major + rootOffset) % 12 + 0.05) / 11);
    t.send();
  }
}

function ParameterChanged(index, value) {
  switch (index) {
    case 0: melodyOn = value === 0; if (!melodyOn) letGo(); break;
    case 1: letGo(); octave = value - 2; break;
    case 2: setKey(value); break;
    case 4: rootOffset = Math.round(value); rootDirty = true; break;
  }
}

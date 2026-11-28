# sketch

Browser instruments for hearing a song section or an idea on any device: a phone, a
tablet, a laptop, with nothing installed and with or without Ableton open. Two uses:
starting a song from nothing while away from the desk, and, alongside any existing song,
playing a proposed part against the real ones before anyone commits to it (`/sketch`). One page synthesizes every sound in the browser's own audio engine,
holds a song as sections and tracks, and lets notes be tapped into a grid. A sketch goes
home as part files `/push` reads, or as MIDI files for the Arrangement.

No song content lives here. The loop built into the page is a test pattern. A real sketch
lives in the published page's cloud document and in the song's own repo.

## Files

- `index.html` is the whole kit, publishable as it stands: engine, editor and the test loop.
- `sketch.py` moves notes both ways: `section` builds a sketch section from part files,
  `info`, `parts` and `midi` take a sketch home, `wire` makes the stored form. Standard
  library only.
- `check.js` drives the page in headless Chromium and renders it offline for measuring.

## The song

```
tempo, swing, beats_per_bar, key {root 0-11, scale}
tape {wobble cents, tone_hz, crackle dBFS}        playback only, never exported
tracks   [{id, name, instrument, preset, level dB, reverb dB, delay dB, mute}]
sections [{id, name, bars, notes: {track id: [[pitch, start, duration, velocity], ...]}}]
arrangement [section id, ...]                      the song order
rev      time of the last change, ms since 1970; the newest rev wins
```

A note is the same four numbers as a row of a `/push` part file: pitch as a MIDI number
with C3 = 60, start and duration in beats from the start of the section, velocity 1 to 127.
A section is a clip per track. Swing is a playback setting, not in the notes.

Instruments: `drums` (kick 36, rim 37, snare 38, clap 39, hat 42, tom 45, open hat 46,
shaker 70), `bass`, `keys`, `pad`, `lead`, `pluck`, `tape` (a detuned, drifting
vintage polysynth with chorus: lead, pad and keys), `fx` (riser 60, fall 62, impact 64,
noise hit 65; a riser or fall lasts as long as its note). Each preset shows its settings
in real units under the note grid, as the starting brief for sound design in Live.

## Where a sketch is kept

1. In the browser's own storage on the device, on every change.
2. In the published page's cloud document `sketch/song`, when the viewer offers one.
   The page writes it about 1.5 s after a change, and loads a newer one when it arrives.
   This is how Claude reads what was tapped in (`db_get`) and writes a part back
   (`db_write` with a newer `rev`): notes are stored flat there, `sketch.py wire` makes
   that form.
3. As text in the page's Song data box, to copy out or paste in by hand when 2 is down.

The cloud document belongs to one published page. A new song gets its own page.

## Bringing a song in

```
python3 sketch/sketch.py section song.json --tempo 92 --name Verse --bars 8 --from-bar 17 \
    --drum-map "40=38,41=36" Drums:drums=parts/drums/clip.md Bass:bass=parts/bass/clip.md
python3 sketch/sketch.py section song.json --name "Verse idea 1" --copy Verse Bass=idea.md
```

The first line loads eight bars of the song, from bar 17, out of pulled part files. The
second adds an idea as its own section, a copy of the verse with only the bass replaced,
so the two can be played against each other. `section` prints what it kept and what it
dropped: muted notes, notes outside the window, and drum pitches the kit has no voice for.

## Taking it home

```
python3 sketch/sketch.py info  song.json            # section map, order, note counts
python3 sketch/sketch.py parts song.json parts/     # then /push each file
python3 sketch/sketch.py midi  song.json midi/      # or drag these into the Arrangement
```

`info` first: it prints what the sketch holds, including notes that sit past a shortened
section's end and are not played. Part files carry `track_index` as the position in the
sketch, so set it to the Live track before `/push`.

## Checking

```
NODE_PATH=<playwright's node_modules> node sketch/check.js /tmp/sketch-render
bin/analysis-python bridge/measure.py /tmp/sketch-render/song.wav
```

The check says the page runs in Chromium and gives renders to measure: the built-in song,
and one note of every sound. It does not say how anything sounds, it does not cover Safari
on iOS (audio there starts only after a tap, and the silent switch can mute a web page),
and it cannot reach the cloud save, which exists only inside the published page. Those
are checked on the device. The page's own Sound check (output meter, a raw test tone, the
song rendered to a file player) tells a muted device from an engine that is not running.

Timbre here is an ear call like anywhere else in this repo. The measurements are for
level and placement: the first render of the first version had the bass 6 LU over the
drums with almost nothing above 150 Hz, which a phone speaker would have played as silence.

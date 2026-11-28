# /sketch

Put a section of the song, or an idea for one, on a page the user can play on a phone,
a tablet or a laptop, with or without Ableton open.

## Usage

```
/sketch                       report the song's sketch page, or make one
/sketch <section>             load that section's parts from the song into the page
/sketch idea <what to try>    add the idea as its own section beside the original
```

## What it is for

A proposal in words ("try the bass on the off-beats in the verse") costs a round trip to
the desk to hear. A sketch costs a tap. Use it whenever a note-level idea is on the table:
a bass line, a chord change, a drum variation, a counter-melody, a different section
length. It is for the notes. The page's sounds are stand-ins, and a guitar or a voice is
played by a synth: say which one.

## How it works

Each song has one private page: a published copy of `sketch/index.html` with its own
cloud document at `sketch/song`. The song's `sketch.md` records the page link, its slug,
and the maps below. The sketch itself is also kept as `sketch/song.json` in the song repo.

1. **Read the page's document first** (`db_get`, path `sketch/song`). The user may have
   tapped changes in since the last time. Save what comes back as `sketch/song.json`,
   run `sketch.py info` on it, and report anything changed. Do not put anything back.
2. **Load real parts** with `sketch.py section`: `--from-bar` takes the section's bar
   range out of the pulled part files, so the idea is heard against the bass and drums
   the song has, not against a guess.
3. **Add the idea as its own section**, copied from the original with only the changed
   part replaced: `--name "Verse idea 1" --copy Verse Bass=idea.md`. Never overwrite the
   section it is compared with. One idea per section, so each can be played against the
   original by tapping between them.
4. **Write it back** (`sketch.py wire`, then `db_write` set with the document's current
   version). The file's `rev` is newer than the page's, so an open page takes it within
   seconds. Tell the user the section's name and what changed in it, in one line.
5. **When an idea is taken**, `sketch.py parts` writes it as a part file for `/push`, and
   the decision goes in the song's `log.md`.

```bash
python3 <scaffold>/sketch/sketch.py section sketch/song.json --name Verse --bars 8 --from-bar 17 \
    --drum-map "<from sketch.md>" Drums=parts/drums/<clip>.md Bass=parts/bass/<clip>.md
python3 <scaffold>/sketch/sketch.py section sketch/song.json --name "Verse idea 1" --copy Verse Bass=idea-bass.md
python3 <scaffold>/sketch/sketch.py wire sketch/song.json
```

## No page yet

Publish `sketch/index.html` as a new private page named for the song, declare the `db`
capability with read and write both set to `owner`, and write the link and slug into the
song's `sketch.md`. A published page keeps the kit it was published with: republish it to
pick up new instruments.

## Things that go wrong

- **Drums.** The kit has eight voices at fixed pitches (kick 36, rim 37, snare 38,
  clap 39, hat 42, tom 45, open hat 46, shaker 70). A drum part written for a real drum
  instrument uses that instrument's keymap. Build the `--drum-map` from the vendor keymap,
  record it in `sketch.md`, and read out what `section` says it dropped.
- **Converted audio.** A part file marked `likely_converted` is pitch detection output.
  `section` says so. Do not present it as the part.
- **Tempo and meter.** A sketch has one tempo and one meter. A song that changes either
  is sketched one region at a time, and say so.
- **Clip positions.** `--from-bar` relies on `clip_start_beats` in the part file. A
  hand-written part file has none and is read from its own start.
- **The cloud save is down.** The page's Song data box gives the same sketch as text to
  copy out, and takes one pasted in.

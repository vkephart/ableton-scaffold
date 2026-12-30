# Setup guide

One-time steps. Skip any you have already done.

---

## 1. Lay out the two repos

This repo holds tooling and method. Song content lives in separate track repos, one per
song, and those stay private. The layout the scripts expect:

```
~/music-studio/
  ableton-scaffold/     this repo: bridge, agents, commands, setup
  <song-name>/          a track repo: brief, structure, harmony, lyrics, log, parts, chain
  <another-song>/
```

```bash
git clone <this-repo> ~/music-studio/ableton-scaffold
cd ~/music-studio/ableton-scaffold
```

Point the scripts at the songs root once, in your shell profile:

```bash
export ABLETON_SONGS_DIR=~/music-studio
```

Every script also takes `--songs-dir` if you want to override it per invocation. Nothing
here assumes song folders sit inside this checkout.

**Never create a track repo inside this one.** Nested git repos cause trouble later, and
the whole point of the split is that song content and history stay out of the public repo.

---

## 2. Install AbletonOSC

AbletonOSC is a MIDI Remote Script. It coexists with AbletonMCP: separate folders,
separate control surface slots, separate transports (MCP is TCP 9877, OSC is UDP 11000 in
and 11001 out). Live allows multiple control surfaces at once.

**Install:**

```bash
cd ~/Music/Ableton/User\ Library/Remote\ Scripts
git clone https://github.com/ideoforms/AbletonOSC.git AbletonOSC
```

That is the User Library Remote Scripts path, which Live 11 scans. Note it is *not*
`~/Library/Preferences/Ableton/<version>/`. If AbletonOSC is already present but was
dropped in as a source archive rather than cloned, `git pull` will not update it.

**Live imports every directory in `Remote Scripts/` as a Python module.** A backup folder
named `AbletonOSC.bak-2026-08-22` sitting next to the real one throws a SyntaxError at
every launch. Keep backups somewhere else entirely.

**Enable in Ableton:**

1. Preferences, then Link, Tempo & MIDI
2. Under MIDI, find a free Control Surface slot
3. Set it to **AbletonOSC**
4. Leave Input and Output as None. It uses OSC, not MIDI ports.
5. Restart Ableton

**Confirm it loaded.** `~/Library/Preferences/Ableton/Live <version>/Log.txt` lists every
occupied Control Surface slot at launch, and `AbletonOSC/logs/abletonosc.log` records
`Started AbletonOSC on address ('0.0.0.0', 11000)`.

**Verify:**

```bash
python3 bridge/osc_client.py --check
```

Expected: `AbletonOSC connected — tempo: 120.0 BPM`, showing the open set's tempo.

---

## 3. Apply the extension handlers

Stock AbletonOSC reads and writes notes only in Session clip slots, and cannot see return
tracks at all. `abletonosc-ext/` closes both gaps. See `abletonosc-ext/README.md` for what
each handler exposes.

**There is no `AbletonOSC.py` and no `AbletonOSC` class.** The real layout is a package of
per-domain handler classes in `abletonosc/` (`clip.py`, `track.py`, `song.py`, `device.py`),
each subclassing `AbletonOSCHandler` and registering handlers inside `init_api()`,
assembled into a list in `manager.py`.

**Check the syntax first, every time:**

```bash
python3 bridge/check_py37.py abletonosc-ext/
```

**Copy the modules in:**

```bash
OSC=~/Music/Ableton/User\ Library/Remote\ Scripts/AbletonOSC
cp abletonosc-ext/arrangement_clip.py abletonosc-ext/return_track.py "$OSC/abletonosc/"
```

**Register them, two one-line edits to stock files:**

In `abletonosc/__init__.py`, alongside the other handler imports:

```python
from .arrangement_clip import ArrangementClipHandler
from .return_track import ReturnTrackHandler
```

In `manager.py`, add both to the `self.handlers` list in `init_api()`, and to
`reload_imports()`.

Keeping each handler in its own module means no stock file is rewritten, so an upstream
update can only ever conflict on those two registrations.

**Updating a module that is already registered** needs no restart: copy the new file over
the installed one and send `/live/api/reload`. The manager reloads every module and re-runs
`init_api()`, so new addresses appear immediately. Verify with one read before relying on
it.

### Live 11 embeds CPython 3.7

Any 3.8+ syntax (walrus, positional-only parameters, builtin generics like `list[int]`,
`match`, `X | Y` unions) makes the control surface fail to load, with no useful error.
There is no 3.7 interpreter on a current Mac to test against, which is why
`bridge/check_py37.py` exists. Use `typing.Tuple` and `typing.Any` and `%` formatting,
matching the stock modules.

### Reloading has three levels, and the difference matters

| Change | What is needed |
|---|---|
| Edit inside an existing `abletonosc/*.py` | `/live/api/reload`. No restart. |
| Add a **new handler class** (new module plus `manager.py` registration) | **Full Ableton restart.** |

`/live/api/reload` reloads module bodies but never reloads `manager.py`, so the running
Manager keeps its old `init_api`. **A control surface toggle does not fix this either.**
Toggling re-runs the script object but does not drop `manager` from the process's imported
modules, so Python never recompiles it and the stale
`__pycache__/manager.cpython-37.pyc` keeps being used. Only quitting Ableton clears
`sys.modules`.

The failure is silent and misleading. The reload logs success, the new class imports
without error, every other handler keeps working, and the new address just answers
"Unknown OSC address". Diagnose it by timestamp: a `manager.py` whose source is newer than
its `.pyc` is the tell.

```bash
cd ~/Music/Ableton/User\ Library/Remote\ Scripts/AbletonOSC
stat -f "%Sm %N" -t "%H:%M:%S" manager.py __pycache__/manager.cpython-37.pyc
```

Clear the caches before restarting so the recompile is guaranteed:

```bash
find . -name __pycache__ -type d -not -path "./pythonosc/*" -exec rm -rf {} +
```

### Reply format

Every handler echoes its addressing arguments at the head of its reply. Track-scoped
handlers prepend `track_index`, device-scoped handlers prepend
`(track_index, device_index)`, and the arrangement handlers prepend
`(track_index, clip_start_time)`. `bridge/osc_client.py` strips these in `_track_query`
and `_device_query`. Forgetting to strip does not raise, it shifts every field and yields
data that looks plausible and is wrong.

### One more trap

`get_notes_extended` takes `(from_pitch, pitch_span, from_time, time_span)`. Written as
`(0, 0, clip.length, 128)` it reads as `pitch_span=0` and returns nothing, with no error.
The correct call is `(0, 128, 0, clip.length)`. `remove_notes_extended` takes the same
order.

---

## 4. Install bridge Python dependencies

```bash
pip3 install --break-system-packages -r bridge/requirements.txt
```

Check which interpreter `python3` resolves to before a session: `python3 -c "import
pythonosc, yaml"`. More than one Python on a machine means the packages can be in one and
not the other, and the bridge fails on import with nothing wrong in Live.

Anything that reads audio (`sample.py`, `measure.py`, `spectrum.py`) runs in the scaffold's
own environment, built once per machine with `bin/setup-analysis` into `.venv` (gitignored)
from `requirements-analysis.txt`. Call those scripts through `bin/analysis-python`, which
builds the environment if it is missing. Do not build a throwaway environment per session.
`spectrum.py` also needs `numpy scipy soundfile matplotlib`, listed as optional. Install
them into a venv that outlives the session. A venv built in a temporary directory is gone
the next time, and can go mid-session.

---

## 5. Connect AbletonMCP

`push.py` writes notes through AbletonMCP rather than AbletonOSC, because its note-write
interface is the more reliable of the two. It is a separate MIDI Remote Script listening
on TCP 9877.

In your Claude Code config:

```json
{
  "mcpServers": {
    "AbletonMCP": {
      "command": "uvx",
      "args": ["ableton-mcp"]
    }
  }
}
```

---

## 6. Symlink your manuals folder

The mix-chain agent reads vendor documentation before advising on parameters. Point
`reference/manuals/` at wherever you keep the PDFs. The symlink is gitignored, so nothing
large or vendor-owned lands in the repo.

```bash
rm -rf reference/manuals
ln -s ~/Manuals ~/music-studio/ableton-scaffold/reference/manuals
```

**Reading a manual without a PDF renderer.** If page reads fail because poppler is not
installed, macOS can still give the text through its own PDFKit, with nothing to install:

```bash
osascript -l JavaScript bin/pdf-text.js "reference/manuals/<manual>.pdf" /tmp/manual.txt
```

It writes every page's text with `=====PAGE n=====` markers, so the contents page leads to
the right lines. It gives no pictures: for a panel's layout, ask for a screenshot. Do not
quote control names from memory when this takes ten seconds. A hand-rolled regex over the
PDF's compressed streams does not finish on a 10 MB manual.

`reference/manuals` is gitignored as a symlink, so nothing about your local manuals folder
is committed. What belongs in it, and why the agents insist on it, is in
`reference/README.md`.

---

## 7. Start a track repo

```bash
bin/new-song <song-name>
```

That creates `$ABLETON_SONGS_DIR/<song-name>` as its own git repo, fills it with the
documents from `templates/song/`, writes a `CLAUDE.md` into it, and symlinks this repo's
agents and slash commands into its `.claude/` so a Claude Code session started there picks
them up. Without that last step a track repo gets no agents, no commands and no
conventions.

Pass `--songs-dir` to put it somewhere other than this repo's parent. The script refuses
to create a track repo inside this one, and is safe to re-run: it creates only missing
files and never overwrites work you have edited.

Fill in `brief.md` and `structure.md` before doing musical work. Every agent reads them
first.

Then confirm the round trip with Ableton open:

```bash
python3 bridge/pull.py --song <song-name>
```

After cloning a track repo on another machine, rebuild its symlinks:

```bash
<scaffold>/bin/new-song <song-name> --relink
```

The same line gives an older song the commands added since it was made. From then on `/start`
keeps them up to date.

---

### Gear library

Optional. A private repo of your own that says what you own and how you have used it, so
that an agent suggests from your gear and a chain that worked can be found again.

Clone it beside the songs. `bin/new-song` knows it by its layout, whatever it is called:

```
<gear library>/
  data/gear.json      what you own
  data/setups/        signal chains with their settings, one file each
  scripts/atlas.py    answers: list, show <name>, genre <name>
```

If it is somewhere else, pass `--gear DIR` or `export GEAR_LIBRARY=DIR`. A song made before
the library existed is connected by running `bin/new-song <song-name>` again: it adds the
link and an empty `gear.md`, and leaves every file you have written alone. Its `CLAUDE.md`
is one of those, so copy "The gear library" into it from `templates/track-repo/CLAUDE.md`.

Keep it private, and keep serial numbers out of it. This repo never refers to what is in it.

---

## 8. Outboard synths

A hardware synth has two routes from the bridge, and a third thing that is not a route.

- **Through the vendor's editor plugin**, preferred. After a Configure pass with a hand on
  the editor's controls, the bridge sets those parameters as 0 to 1 fractions and the
  editor sends them to the box. Values come back as fractions; read seconds and levels off
  the editor window.
- **Direct CC to the synth's MIDI port**, for what is not configured. Take CC numbers from
  the manual for the exact model, and say which manual. List the machine's MIDI
  destinations before promising this route; with the synth off or unplugged there are
  none.
- **Notes do not pass through an editor plugin.** A clip on the editor's track plays
  nothing. Notes reach the box only from a MIDI track whose output is the synth's port.
  Clip envelopes on the editor's configured parameters do reach it.

Verify a write on the box's own panel, not on the plugin window. The edit buffer is not
saved until it is stored on the hardware, and an undo in Live sends the old values back
(see `bridge/README.md`), so read the editor back and quote the values before anything is
stored.

### A pedal on MIDI behind a synth's DIN jack

A synth with a USB MIDI port wired to its rear MIDI OUT can carry Live's clock and CCs to a
MIDI-controlled effect pedal, with no separate interface. Four things went wrong on one rig
before it held, and each looked like a dead pedal.

- **The pedal's MIDI channel.** Nothing on the wrong channel does anything. Before blaming
  cables or clock, send the CC that changes a light (bypass is the usual one) and watch the
  panel. If the pedal has a channel-set message, set the channel once on purpose and write
  it down; one such pedal kept it through power-off.
- **The synth's own MIDI routing.** A global setting can send the synth's knob and key
  messages out the same DIN jack as well as over USB. The pedal then receives them, and a
  knob whose CC number is one of the pedal's (bypass, in that case) switches the pedal mid-
  take. Set the synth to keep its own messages on USB only, and write that to its global
  memory.
- **Clock sync can drop.** Touching the pedal's rate knob dropped sync, and Live's stop and
  start did not bring it back; the sync-on CC did. A clip that resends that CC on every beat
  through the whole song keeps it locked (the pedal ignores it while synced). While synced the
  rate knob picks a clock division, so a slow pulse after locking is the knob, not the
  clock: set the division by CC from the same clip and leave the knob alone.
- **Notes into the pedal.** Some pedals treat note ranges as commands (trigger a step, stop
  the clock, restart the pattern). A restart note at a section start lines the pattern up;
  a stray note in the wrong range stops it.

`bin/midi-send.swift` sends raw bytes to one destination by name, for these tests.

### Printing through a hardware loop

- A vocoder sounds only while it gets carrier notes. Give the carrier clip the whole length
  of the voice, including any hold at the end, or the print stops where the clip does.
- With solos on, a track whose own output drives the hardware send must be soloed too, or the
  hardware gets silence. A print track that takes another track's output Post FX does not
  need a solo.
- Each path through hardware is late by its own amount. Measure every print against its dry
  source (waveform match on consonants) and set that Track Delay; one trip out and back was
  about 25 ms on one rig, two trips about 50.
- A loose input cable reads as a quiet device, not a missing one. Check the plug before
  turning up gain.

### Vocal synth plugins (Synthesizer V)

A vocal synth makes a fast sketch voice: write the proposed line as a MIDI file with one lyric
meta event per note, in the singer's own timing, and let the singer hear it before singing
it. Notes from one install of Synthesizer V Studio 2 Pro in Live 11:

- The plugin exposes nothing to Live but Device On, so the bridge cannot read or set its
  voice, notes or settings. Whatever it holds is known only from the user.
- Live 11 has no ARA, so its transport is separate: the space bar drives whichever window
  has focus.
- Import the MIDI with new tracks and without automatic clean-up, which stretches notes into
  the gaps. The import can land off position; give the first note's bar.beat so it can be
  dragged.
- "+" as a lyric continues the previous word onto the next note.
- Its Duplicate makes linked groups: notes, mode and pitch are shared. Unlink before editing
  a copy as a separate part.
- It names MIDI 60 "C4", where Live says C3.
- Trial installs end. A part kept from one lives only in the plugin until it is printed to
  audio or exported.

## Plugins that go quiet after an operating system upgrade

A plugin that cannot load shows in Live as a disabled device, with no error dialog, and the
set keeps its saved state. Over OSC it still lists its Configure-mode parameters, so nothing
looks wrong from the bridge. Three checks, in this order:

1. Live's log (`~/Library/Preferences/Ableton/Live <version>/Log.txt`): search for
   `Restore 1 failed` followed by the plugin's name. A plugin that loads logs `Restored:`.
   The dates show when it started, and the `Init: OS:` line at each start shows which system
   version Live was running on.
2. The plugin binary's architecture: `lipo -archs` on the file inside the component's
   `Contents/MacOS`. An `x86_64`-only binary on an Apple silicon Mac needs Rosetta even when
   the host runs native.
3. Whether Intel code runs at all: `arch -x86_64 /usr/bin/true`. "Bad CPU type in executable"
   means Rosetta is not installed. A major macOS upgrade can leave it uninstalled, and no
   prompt appears when a plugin, as opposed to an application, needs it.

The fix is the user's to run: reinstall Rosetta, or better, update the plugin to a native
build, since Rosetta is being withdrawn. Then say what in the mix has been silent since the
date in the log, because everything balanced after it was balanced without that plugin.

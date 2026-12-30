# /gear

Look something up in the user's gear library, or save a chain from this song to it.

## Usage

```
/gear                          # every piece and every setup, by id
/gear <piece or setup>         # one of them: its quirks, or its settings in order
/gear plugins <type or maker>  # the plugins the user owns of that kind, favorites first
/gear genre <genre>            # what the user owns that shaped a genre, and setups used in it
/gear save <track or part>     # keep a chain from this song as a reusable setup
```

## Script

```bash
python3 .claude/gear/scripts/atlas.py list
python3 .claude/gear/scripts/atlas.py show <id, or part of a name>
python3 .claude/gear/scripts/atlas.py genre <id or name>
python3 .claude/gear/scripts/atlas.py plugins <type, maker or part of a name>
```

`.claude/gear` is a link to the library, made by `bin/new-song`. If it is missing there is
no library on this machine, or it was cloned after the song was made. `SETUP.md`, "Gear
library", says how to connect one. Carry on without it; do not guess what the user owns.

## When to use

- Before suggesting an instrument, a box or a chain: suggest from what is there.
- Before suggesting a plugin: a favorite first, then another the user owns. Installed is not
  owned: a maker's installer may put every plugin it sells on the machine, as demos.
- Before a recording: start from a setup that worked, then change it by ear.
- When a genre is named in `brief.md` and the question is what to play it on.

## Saving a setup

Only when the user says a chain is worth keeping.

1. Take the settings from the song's `gear.md`, `returns.md` and `log.md`. Ask for what is
   missing, or list it as not written down. Never fill in a knob from what is usual.
2. Fetch the library first and bring it up to date: another session may have pushed to it,
   and its steps may have changed. Then follow its own `CLAUDE.md` for the format, and run
   its check.
3. Replace the chain in the song's `gear.md` with the setup's id and what this song does
   differently.
4. Commit both repos.

## Notes

- **The library is private, like the song.** Nothing from it goes into the scaffold: no
  list of gear, no settings, no names of songs that used them.
- A setup is a starting point, not a rule. What the song ended up with is in the song.
- The genre answer says what shaped a style. It is a place to look for ideas, not a list
  of what the song has to use.

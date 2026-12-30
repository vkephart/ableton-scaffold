# /start

Open a session on this song: get the latest of every repo, then say where things stand.

## Usage

```
/start
```

## What to do

1. Run the script. It fast-forwards the song, the scaffold and the gear library, and links
   any new agents or commands.

   ```bash
   .claude/scaffold/bin/session-repos --pull
   ```

2. If it says a repo is not in step, tell the user which one and why, in a sentence, before
   anything else. Uncommitted or unpushed work is usually the last session's. Ask before
   committing or pushing it, and never discard it. In the scaffold, which is public, show it
   first. Where both sides moved, stop and ask.
3. Read `brief.md`, `structure.md`, the end of `log.md` and `conflicts.md`. Read `gear.md`,
   if the song has one, when the plan is to record, and `harmony.md` and `lyrics.md` when the
   session touches them.
4. If Ableton is open with this song's set, run `/pull` and report where the set and the
   documents disagree. If it is not open, say so and go on without it.
5. Answer in a few lines: what happened last time, what is open, and what to do first.

## Notes

- The script only fast-forwards. It never stashes, switches branch, commits or pushes.
- "On branch X, not main" is worth a mention: work done elsewhere usually arrives on `main`.
- If the scaffold's `CLAUDE.md` changed in the pull, read it again.

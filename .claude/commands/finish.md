# /finish

Close a session on this song: write down what happened, then commit and push every repo that
changed. The scaffold is public, so nothing goes into it without a yes.

## Usage

```
/finish
```

## What to do

1. **The log.** Append the `/log` entry: what changed, what was decided, what is still open.
   Put new contradictions in `conflicts.md`.
2. **The gear.** If something was recorded, bring `gear.md` up to date: the setup, what was
   different, where the knobs stood. Ask for what is missing while the gear is still set up.
   What nobody remembers goes under "Not written down yet". Never fill it in from what is
   usual.
3. **Worth keeping?** If a chain worked and is not in the gear library, ask whether to save
   it. On a yes, follow `/gear save`. A quirk or repair that holds for every song goes in the
   library too. Then do what the library's own `CLAUDE.md` asks for after a change, and tell
   the user about any step in it that cannot be done from here.
4. **Method.** If something was learned that is not about this song, write it into the
   scaffold, where its `CLAUDE.md`, "Ending a session", says. The scaffold is public: no
   song, no lyrics, no track, clip or file names, nothing about what the user owns. Show
   the user the text and wait for a yes **before committing it**: a commit that is turned
   down later still goes out with the next push. On a no, take the text out again.
5. **See what changed.**

   ```bash
   .claude/scaffold/bin/session-repos
   ```

   Commit and push the song and the gear library, where they changed, with messages that say
   what changed. Commit only what belongs to this session. If there is something else, name
   it and ask.

   The scaffold only after the yes in step 4. A push sends every commit that is waiting, not
   only today's, so read them all first, and ask about any the user has not seen:

   ```bash
   git -C .claude/scaffold log -p '@{upstream}..HEAD'
   ```
6. **Check.** Run the script again. The session is closed when it says that all are committed
   and match their remotes. If it does not, or it notes a stash or another branch, say what
   is left and why.

Answer in a few lines: what was written down, what was pushed where, what comes next.

## Notes

- Running `/finish` is the go-ahead to commit and push the song and the gear library. It is
  not the go-ahead for the scaffold: that takes the yes in step 4.
- If a push is refused because the remote moved, stop and say so. Never force it.
- Ask whether the Ableton set is saved. Git does not hold it.

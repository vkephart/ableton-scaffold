#!/usr/bin/env python3
"""
Move notes between a Sketch Kit song and Ableton's part files, both ways.

  python3 sketch/sketch.py info  <song.json>
  python3 sketch/sketch.py parts <song.json> <out-dir>
  python3 sketch/sketch.py midi  <song.json> <out-dir> [--bake-swing]
  python3 sketch/sketch.py wire  <song.json>
  python3 sketch/sketch.py section <song.json> --name NAME [options] [Track=part.md ...]

<song.json> is the sketch as the page's Song data box gives it, or as it is stored in
the page's cloud document. Notes may be rows ([[pitch, start, duration, velocity], ...])
or flat ([pitch, start, duration, velocity, pitch, ...]); both are read.

  info    section map, song order, tracks and note counts. Read this before trusting
          a file: it is what the sketch holds, not what anyone remembers writing.
  parts   one part file per track per section, in the format /push reads
          (bridge/push.py). Start times are relative to the section, as /push expects
          them relative to the clip. track_index is the track's position in the sketch:
          change it to the Live track before pushing. slot is the section's position.
  midi    standard MIDI files of the whole song order: one file per track, plus one
          multi-track file. Drag them into the Arrangement.
  wire    the flat form, for writing into the page's cloud document.
  section the way in: make or update one section from part files, so an idea can be
          heard next to a song's real parts. Creates <song.json> if it is missing
          (give --tempo). Each Track=part.md replaces that track's notes in the
          section; a track the sketch does not have yet is written
          Track:instrument=part.md (drums, bass, keys, pad, lead, pluck, tape, fx).
            --bars N       length of a new section
            --copy NAME    start a new section as a copy of an existing one
            --from-bar B   take the window starting at song bar B (1-based) from each
                           part file, using the file's clip_start_beats; without it
                           each file is read from its own start
            --drum-map     "40=38,41=36": source pitch to kit pitch, for drum parts
                           written for another drum instrument's keymap
            --append       also add the section to the end of the song order
          It prints what it kept and what it dropped, and why. Read that.

Pitch is MIDI number throughout, C3 = 60. Swing is a playback setting in the sketch,
not in the notes: files are written on the straight grid unless --bake-swing is given.
The page's tape wobble, tone and crackle are not exported; they are not part of the song.

Standard library only, so it runs wherever Python does.
"""

import argparse
import json
import os
import re
import struct
import sys

PPQ = 480
NOTE_NAMES = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]


def note_name(m):
    return f"{NOTE_NAMES[m % 12]}{m // 12 - 2}"   # C3 = MIDI 60


def slug(text):
    s = re.sub(r"[^a-z0-9]+", "-", str(text).lower()).strip("-")
    return s or "untitled"


def load(path):
    with open(path) as f:
        song = json.load(f)
    if not isinstance(song, dict) or not song.get("tracks") or not song.get("sections"):
        sys.exit(f"{path}: not a Sketch Kit song (no tracks or no sections)")
    for sec in song["sections"]:
        notes = sec.setdefault("notes", {})
        for t in song["tracks"]:
            raw = notes.get(t["id"]) or []
            if raw and isinstance(raw[0], (int, float)):
                raw = [raw[i:i + 4] for i in range(0, len(raw) - 3, 4)]
            notes[t["id"]] = sorted(
                ([int(n[0]), float(n[1]), float(n[2]), int(n[3])] for n in raw),
                key=lambda n: (n[1], n[0]))
    ids = {s["id"] for s in song["sections"]}
    song["arrangement"] = [x for x in song.get("arrangement", []) if x in ids] or [song["sections"][0]["id"]]
    song.setdefault("beats_per_bar", 4)
    song.setdefault("tempo", 120)
    song.setdefault("swing", 50)
    return song


def section_beats(song, sec):
    return sec["bars"] * song["beats_per_bar"]


def playable(song, sec, track_id):
    """Notes the page plays: those that start inside the section's length."""
    length = section_beats(song, sec)
    return [n for n in sec["notes"].get(track_id, []) if n[1] < length - 1e-6]


def swung(beat, swing_pct):
    f = beat % 0.5
    return beat + (swing_pct / 100 - 0.5) * 0.5 if abs(f - 0.25) < 0.02 else beat


# ---------------------------------------------------------------- info

def cmd_info(song, args):
    by_id = {s["id"]: s for s in song["sections"]}
    key = song.get("key", {})
    print(f"{song.get('title', 'Untitled sketch')}")
    print(f"  tempo {song['tempo']} BPM, {song['beats_per_bar']} beats per bar, swing {song['swing']}%"
          f", key {NOTE_NAMES[int(key.get('root', 0)) % 12]} {key.get('scale', 'major')}")
    print("\nSong order (bar numbers start at 1):")
    bar = 1
    for sid in song["arrangement"]:
        sec = by_id[sid]
        print(f"  bars {bar:3d} to {bar + sec['bars'] - 1:3d}   {sec['name']}")
        bar += sec["bars"]
    total_beats = sum(section_beats(song, by_id[s]) for s in song["arrangement"])
    secs = total_beats * 60 / song["tempo"]
    print(f"  {bar - 1} bars, {int(secs // 60)}:{int(round(secs % 60)):02d}")
    print("\nTracks:")
    for t in song["tracks"]:
        print(f"  {t['name']:16s} {t['instrument']}/{t.get('preset', '')}"
              f"  level {t.get('level', 0)} dB{'  muted' if t.get('mute') else ''}")
    print("\nNotes per section:")
    for sec in song["sections"]:
        used = "" if sec["id"] in song["arrangement"] else "   (not in the song order)"
        print(f"  {sec['name']} ({sec['bars']} bars){used}")
        for t in song["tracks"]:
            notes = playable(song, sec, t["id"])
            hidden = len(sec["notes"].get(t["id"], [])) - len(notes)
            if not notes and not hidden:
                continue
            ps = [n[0] for n in notes]
            rng = f"{min(ps)} to {max(ps)} ({note_name(min(ps))} to {note_name(max(ps))})" if ps else "none"
            off = sum(1 for n in notes if abs(n[1] * 4 - round(n[1] * 4)) > 1e-3)
            extra = (f", {off} off the 16th grid" if off else "") + \
                    (f", {hidden} past the section's end and not played" if hidden else "")
            print(f"    {t['name']:16s} {len(notes):4d} notes, MIDI {rng}{extra}")


# ---------------------------------------------------------------- parts

def cmd_parts(song, args):
    written = 0
    for si, sec in enumerate(song["sections"]):
        for ti, t in enumerate(song["tracks"]):
            notes = playable(song, sec, t["id"])
            if not notes:
                continue
            d = os.path.join(args.out, slug(t["name"]))
            os.makedirs(d, exist_ok=True)
            path = os.path.join(d, f"{slug(sec['name'])}-{slug(t['name'])}.md")
            lines = [
                "---",
                f"track: {json.dumps(t['name'])}",
                f"track_index: {ti}    # 0-based position in the sketch; set to the Live track",
                f"slot: {si}",
                f"clip_length_beats: {section_beats(song, sec)}",
                f"section: {json.dumps(sec['name'])}",
                f"sketch_sound: {t['instrument']}/{t.get('preset', '')}",
                "---",
                "",
                "| pitch | start_time | duration | velocity | mute |",
                "|-------|-----------|---------|---------|------|",
            ]
            for p, s, dur, v in notes:
                lines.append(f"| {p:<5d} | {s:<9g} | {dur:<7g} | {v:<7d} | 0    |")
            with open(path, "w") as f:
                f.write("\n".join(lines) + "\n")
            written += 1
            print(f"  {path}   {len(notes)} notes")
    print(f"{written} part files. Start times are relative to the section.")


# ---------------------------------------------------------------- midi

def vlq(n):
    out = [n & 0x7F]
    n >>= 7
    while n:
        out.append((n & 0x7F) | 0x80)
        n >>= 7
    return bytes(reversed(out))


def meta(kind, data):
    return bytes([0xFF, kind]) + vlq(len(data)) + data


def track_chunk(events):
    """events: (tick, order, bytes). Note-offs sort before note-ons at the same tick."""
    events = sorted(events, key=lambda e: (e[0], e[1]))
    body, last = b"", 0
    for tick, _, data in events:
        body += vlq(tick - last) + data
        last = tick
    body += vlq(0) + meta(0x2F, b"")
    return b"MTrk" + struct.pack(">I", len(body)) + body


def conductor_events(song):
    bpb = song["beats_per_bar"]
    return [
        (0, 0, meta(0x03, song.get("title", "Sketch").encode("utf-8")[:120])),
        (0, 0, meta(0x51, struct.pack(">I", round(60_000_000 / song["tempo"]))[1:])),
        (0, 0, meta(0x58, bytes([bpb, 2, 24, 8]))),
    ]


def track_events(song, track, bake_swing):
    by_id = {s["id"]: s for s in song["sections"]}
    ch = 9 if track["instrument"] == "drums" else 0
    ev = [(0, 0, meta(0x03, track["name"].encode("utf-8")[:120]))]
    offset, count = 0.0, 0
    for sid in song["arrangement"]:
        sec = by_id[sid]
        for p, s, dur, v in playable(song, sec, track["id"]):
            start = swung(s, song["swing"]) if bake_swing else s
            on = round((offset + start) * PPQ)
            off = max(on + 1, round((offset + start + dur) * PPQ))
            ev.append((on, 1, bytes([0x90 | ch, p, v])))
            ev.append((off, 0, bytes([0x80 | ch, p, 0])))
            count += 1
        offset += section_beats(song, sec)
    return ev, count


def smf(fmt, chunks):
    return b"MThd" + struct.pack(">IHHH", 6, fmt, len(chunks), PPQ) + b"".join(chunks)


def cmd_midi(song, args):
    os.makedirs(args.out, exist_ok=True)
    base = slug(song.get("title", "sketch"))
    chunks = [track_chunk(conductor_events(song))]
    for t in song["tracks"]:
        ev, count = track_events(song, t, args.bake_swing)
        if not count:
            continue
        chunks.append(track_chunk(ev))
        path = os.path.join(args.out, f"{base}-{slug(t['name'])}.mid")
        with open(path, "wb") as f:
            f.write(smf(0, [track_chunk(conductor_events(song)[1:] + ev)]))
        print(f"  {path}   {count} notes")
    path = os.path.join(args.out, f"{base}-all-tracks.mid")
    with open(path, "wb") as f:
        f.write(smf(1, chunks))
    print(f"  {path}   {len(chunks) - 1} tracks")
    grid = f"swing {song['swing']}% baked into the note starts" if args.bake_swing else \
           (f"straight grid; the sketch played with {song['swing']}% swing" if song["swing"] != 50 else "straight grid")
    print(f"Whole song order from bar 1, {song['tempo']} BPM, {grid}. C3 = MIDI 60.")


# ---------------------------------------------------------------- wire

def cmd_wire(song, args):
    out = json.loads(json.dumps(song))
    for sec in out["sections"]:
        sec["notes"] = {k: [x for n in v for x in n] for k, v in sec["notes"].items()}
    json.dump(out, sys.stdout, separators=(",", ":"))
    sys.stdout.write("\n")


# ---------------------------------------------------------------- section

KIT = {36: "kick", 37: "rim", 38: "snare", 39: "clap", 42: "hat", 45: "tom", 46: "open hat", 70: "shaker"}
INSTRUMENTS = ("drums", "bass", "keys", "pad", "lead", "pluck", "tape", "fx")


def read_part(path):
    """A /push or /pull part file: optional front matter, then the note table."""
    with open(path) as f:
        text = f.read()
    head = {}
    m = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                head[k.strip()] = v.split("#")[0].strip().strip('"')
        text = text[m.end():]
    notes, muted = [], 0
    for line in text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) < 4:
            continue
        try:
            p, s, d, v = int(float(cells[0])), float(cells[1]), float(cells[2]), int(float(cells[3]))
        except ValueError:
            continue                      # header or rule row
        if len(cells) > 4 and cells[4] not in ("", "0", "0.0", "false", "False"):
            muted += 1
            continue
        notes.append([p, s, d, v])
    return head, notes, muted


def save(path, song):
    text = json.dumps(song, indent=1)
    # one note per line: fold each row of four numbers back onto a single line
    text = re.sub(r"\[\s*(-?[\d.e+-]+),\s*(-?[\d.e+-]+),\s*(-?[\d.e+-]+),\s*(-?[\d.e+-]+)\s*\]", r"[\1, \2, \3, \4]", text)
    with open(path, "w") as f:
        f.write(text + "\n")


def fresh_id(prefix, items):
    n = 1
    while any(x["id"] == f"{prefix}{n}" for x in items):
        n += 1
    return f"{prefix}{n}"


def cmd_section(args):
    import time
    if os.path.exists(args.song):
        song = load(args.song)
    else:
        if not args.tempo:
            sys.exit(f"{args.song} does not exist yet: give --tempo to create it")
        song = {"format": "sketch-kit/1", "title": args.title or "Untitled sketch", "tempo": args.tempo,
                "swing": 50, "beats_per_bar": args.beats_per_bar or 4, "key": {"root": 0, "scale": "major"},
                "tracks": [], "sections": [], "arrangement": []}
        print(f"new sketch: {song['tempo']} BPM, {song['beats_per_bar']} beats per bar")
    bpb = song["beats_per_bar"]
    drum_map = {}
    for pair in filter(None, (args.drum_map or "").split(",")):
        a, b = pair.split("=")
        drum_map[int(a)] = int(b)

    sec = next((s for s in song["sections"] if s["name"].lower() == args.name.lower()), None)
    if sec is None:
        if args.copy:
            src = next((s for s in song["sections"] if s["name"].lower() == args.copy.lower()), None)
            if src is None:
                sys.exit(f"no section named {args.copy!r} to copy")
            sec = json.loads(json.dumps(src))
            if args.bars:
                sec["bars"] = args.bars
        elif args.bars:
            sec = {"bars": args.bars, "notes": {}}
        else:
            sys.exit("a new section needs --bars or --copy")
        sec["id"], sec["name"] = fresh_id("s", song["sections"]), args.name
        song["sections"].append(sec)
        print(f"new section {sec['name']!r}, {sec['bars']} bars" + (f", copied from {args.copy!r}" if args.copy else ""))
    else:
        if args.bars:
            sec["bars"] = args.bars
        print(f"updating section {sec['name']!r}, {sec['bars']} bars")
    length = sec["bars"] * bpb

    replaced = set()
    for spec in args.parts:
        if "=" not in spec:
            sys.exit(f"{spec!r}: write Track=part.md or Track:instrument=part.md")
        left, path = spec.split("=", 1)
        name, _, inst = left.partition(":")
        inst, _, preset = inst.partition("/")
        track = next((t for t in song["tracks"] if t["name"].lower() == name.lower()), None)
        if track is None:
            if inst not in INSTRUMENTS:
                sys.exit(f"the sketch has no track {name!r}: write {name}:instrument=..., one of {', '.join(INSTRUMENTS)}")
            track = {"id": fresh_id("t", song["tracks"]), "name": name[:16], "instrument": inst}
            if preset:
                track["preset"] = preset
            song["tracks"].append(track)
            print(f"  new track {track['name']!r} ({inst})")
        head, notes, muted = read_part(path)
        clip_start = float(head.get("clip_start_beats", 0) or 0)
        window = (args.from_bar - 1) * bpb - clip_start if args.from_bar else 0.0
        kept, outside, unmapped = [], 0, {}
        for p, s, d, v in notes:
            s -= window
            if s < -1e-6 or s >= length - 1e-6:
                outside += 1
                continue
            if track["instrument"] == "drums":
                p = drum_map.get(p, p)
                if p not in KIT:
                    unmapped[p] = unmapped.get(p, 0) + 1
                    continue
            kept.append([p, round(max(s, 0.0), 4), round(d, 4), max(1, min(127, v))])
        if track["id"] not in replaced:
            sec["notes"][track["id"]] = []
            replaced.add(track["id"])
        sec["notes"][track["id"]] = sorted(sec["notes"][track["id"]] + kept, key=lambda n: (n[1], n[0]))
        print(f"  {track['name']}: {len(kept)} of {len(notes) + muted} notes from {path}")
        if head.get("likely_converted") == "true":
            print("    this file is marked as audio-to-MIDI conversion output: not a performance, do not judge the part by it")
        if muted:
            print(f"    {muted} muted notes left out")
        if outside:
            print(f"    {outside} outside the window (section is {sec['bars']} bars"
                  + (f" from song bar {args.from_bar}" if args.from_bar else "") + ")")
        if unmapped:
            print("    dropped, no kit voice at these pitches (give --drum-map): "
                  + ", ".join(f"{p} x{n}" for p, n in sorted(unmapped.items())))
    for every in song["sections"]:
        for t in song["tracks"]:
            every["notes"].setdefault(t["id"], [])
    if args.append or not song["arrangement"]:
        song["arrangement"].append(sec["id"])
    song["rev"] = int(time.time() * 1000)
    save(args.song, song)
    print(f"wrote {args.song}, rev {song['rev']}. Kit voices: " + ", ".join(f"{v} {k}" for k, v in KIT.items()))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name, fn, needs_out in (("info", cmd_info, False), ("parts", cmd_parts, True),
                                ("midi", cmd_midi, True), ("wire", cmd_wire, False)):
        p = sub.add_parser(name)
        p.add_argument("song")
        if needs_out:
            p.add_argument("out")
        if name == "midi":
            p.add_argument("--bake-swing", action="store_true")
        p.set_defaults(fn=fn)
    p = sub.add_parser("section")
    p.add_argument("song")
    p.add_argument("--name", required=True)
    p.add_argument("--bars", type=int)
    p.add_argument("--copy")
    p.add_argument("--from-bar", type=int)
    p.add_argument("--tempo", type=float)
    p.add_argument("--beats-per-bar", type=int)
    p.add_argument("--title")
    p.add_argument("--drum-map")
    p.add_argument("--append", action="store_true")
    p.add_argument("parts", nargs="*")
    p.set_defaults(fn=None)
    args = ap.parse_args()
    if args.cmd == "section":
        cmd_section(args)
    else:
        args.fn(load(args.song), args)


if __name__ == "__main__":
    main()

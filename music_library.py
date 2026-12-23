"""Catalogue music files and pick playlists that fit a target length.

Scan a music folder (and its subfolders) into a CSV:
    python music_library.py scan "C:\\Music"

Pick songs that add up to about a given length:
    python music_library.py playlist --library "C:\\Music\\music_library.csv" --length 16:40

...or to about the right length for a folder of photos:
    python music_library.py playlist --library "C:\\Music\\music_library.csv" --photos "C:\\Photos\\Holiday" --seconds 5
"""
import argparse
import csv
import math
import os
import random
import sys

MUSIC_EXTENSIONS = {".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".wav", ".flac"}
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp"}
LIBRARY_NAME = "music_library.csv"
FIELDS = ["path", "file_name", "title", "artist", "album", "seconds", "length"]


# ---------------------------------------------------------------------------
# Times
# ---------------------------------------------------------------------------

def format_length(seconds):
    s = int(round(seconds))
    h, m = s // 3600, s // 60 % 60
    return f"{h}:{m:02d}:{s % 60:02d}" if h else f"{m}:{s % 60:02d}"


def parse_length(text):
    """Parse 'ss', 'mm:ss' or 'hh:mm:ss' into seconds."""
    pieces = text.strip().split(":")
    if not 1 <= len(pieces) <= 3:
        raise ValueError(f"'{text}' is not a length; use mm:ss or hh:mm:ss")
    seconds = 0.0
    for piece in pieces:
        try:
            value = float(piece)
        except ValueError:
            raise ValueError(f"'{text}' is not a length; use mm:ss or hh:mm:ss")
        seconds = seconds * 60 + value
    if seconds <= 0:
        raise ValueError("the length must be more than 0")
    return seconds


# ---------------------------------------------------------------------------
# Scanning
# ---------------------------------------------------------------------------

def read_song(path):
    """Return the length and tags of one music file."""
    try:
        import mutagen
    except ImportError:
        raise SystemExit("Error: reading music needs the mutagen library. Install it with: pip install mutagen")

    audio = mutagen.File(path, easy=True)
    if audio is None or not getattr(audio, "info", None) or not audio.info.length:
        raise ValueError("not a recognised music file")

    def tag(name):
        try:
            values = (audio.tags or {}).get(name)
        except (KeyError, ValueError, TypeError):
            return ""
        if isinstance(values, (list, tuple)):
            return str(values[0]).strip() if values else ""
        return str(values).strip() if values else ""

    return {
        "seconds": audio.info.length,
        "title": tag("title"),
        "artist": tag("artist"),
        "album": tag("album"),
    }


def scan(folder, output):
    rows, skipped = [], 0
    for root, dirs, files in os.walk(folder):
        dirs.sort(key=str.lower)
        for name in sorted(files, key=str.lower):
            if os.path.splitext(name)[1].lower() not in MUSIC_EXTENSIONS:
                continue
            path = os.path.abspath(os.path.join(root, name))
            try:
                song = read_song(path)
            except SystemExit:
                raise
            except Exception as e:  # one bad file shouldn't stop the scan
                print(f"Skipped {path}: {e}")
                skipped += 1
                continue
            rows.append({
                "path": path,
                "file_name": name,
                "title": song["title"] or os.path.splitext(name)[0],
                "artist": song["artist"],
                "album": song["album"],
                "seconds": f"{song['seconds']:.2f}",
                "length": format_length(song["seconds"]),
            })
            print(f"{rows[-1]['length']:>8}  {name}")

    # utf-8-sig so Excel shows accented names correctly
    with open(output, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(rows)

    total = sum(float(r["seconds"]) for r in rows)
    print()
    print(f"Saved {len(rows)} songs ({format_length(total)} in all) to {os.path.abspath(output)}")
    if skipped:
        print(f"Skipped {skipped} file{'s' if skipped != 1 else ''} that couldn't be read.")


# ---------------------------------------------------------------------------
# Playlists
# ---------------------------------------------------------------------------

def load_library(path):
    """Read a library CSV. Songs whose files no longer exist are left out."""
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        if not reader.fieldnames or not {"path", "seconds"} <= set(reader.fieldnames):
            raise SystemExit(f"Error: {path} isn't a music library (it needs 'path' and 'seconds' columns).")
        songs, gone = [], 0
        for row in reader:
            try:
                row["seconds"] = float(row["seconds"])
            except (TypeError, ValueError):
                continue
            if row["seconds"] <= 0:
                continue
            if not os.path.isfile(row["path"]):
                gone += 1
                continue
            songs.append(row)
    if gone:
        print(f"Note: {gone} songs in the library no longer exist and were left out. "
              f"Run 'music_library.py scan' again to refresh it.")
    return songs


def pick_songs(songs, target, attempts=300):
    """Pick a random set of different songs whose total length is as close as possible to target.

    Returns (songs in play order, total seconds). If all the songs together are
    shorter than the target, all of them are returned in a random order.
    """
    if sum(s["seconds"] for s in songs) <= target:
        chosen = random.sample(songs, len(songs))
        return chosen, sum(s["seconds"] for s in chosen)

    best, best_total = [], 0.0
    for _ in range(attempts):
        order = random.sample(songs, len(songs))
        chosen, total = [], 0.0
        for song in order:
            if total >= target:
                break
            chosen.append(song)
            total += song["seconds"]

        # Would leaving out the last song get closer?
        if len(chosen) > 1 and abs(total - chosen[-1]["seconds"] - target) < abs(total - target):
            total -= chosen.pop()["seconds"]

        # Try swapping the last song for an unused one that gets closer
        base = total - chosen[-1]["seconds"]
        for song in order[len(chosen):]:
            if abs(base + song["seconds"] - target) < abs(total - target):
                total = base + song["seconds"]
                chosen[-1] = song

        if not best or abs(total - target) < abs(best_total - target):
            best, best_total = chosen, total
            if abs(best_total - target) < 1:
                break
    return best, best_total


def describe(song):
    title = song.get("title") or os.path.splitext(song.get("file_name") or os.path.basename(song["path"]))[0]
    return f"{song['artist']} - {title}" if song.get("artist") else title


def print_playlist(chosen, total, target):
    for i, song in enumerate(chosen, 1):
        print(f"{i:>3}. {format_length(song['seconds']):>7}  {describe(song)}")
    diff = total - target
    if abs(diff) < 1:
        closeness = "spot on"
    else:
        closeness = f"{format_length(abs(diff))} {'longer' if diff > 0 else 'shorter'}"
    print(f"{len(chosen)} songs, {format_length(total)} in all "
          f"(target {format_length(target)}, {closeness})")


def write_m3u(chosen, path):
    with open(path, "w", encoding="utf-8-sig") as f:  # the BOM tells players it's UTF-8
        f.write("#EXTM3U\n")
        for song in chosen:
            f.write(f"#EXTINF:{int(round(song['seconds']))},{describe(song)}\n{song['path']}\n")


def count_photos(folder):
    return sum(
        1 for name in os.listdir(folder)
        if os.path.isfile(os.path.join(folder, name))
        and os.path.splitext(name)[1].lower() in IMAGE_EXTENSIONS
    )


# ---------------------------------------------------------------------------
# Command line
# ---------------------------------------------------------------------------

def safe_console():
    """Don't crash printing song names the console's character set can't show."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")


def main():
    safe_console()
    parser = argparse.ArgumentParser(description="Catalogue music and pick playlists of about the right length.")
    commands = parser.add_subparsers(dest="command", required=True)

    scan_cmd = commands.add_parser("scan", help="Scan a music folder, including subfolders, into a CSV file")
    scan_cmd.add_argument("folder", help="Music folder")
    scan_cmd.add_argument("--output", help=f"CSV file to write (default: {LIBRARY_NAME} inside the music folder)")

    pl = commands.add_parser("playlist", help="Pick songs that add up to about a given length")
    pl.add_argument("--library", required=True, help="Library CSV made by 'scan'")
    target = pl.add_mutually_exclusive_group(required=True)
    target.add_argument("--length", help="Target length as mm:ss or hh:mm:ss")
    target.add_argument("--photos", help="Folder of photos; the target is the number of photos x --seconds")
    pl.add_argument("--seconds", type=float, default=5, help="Seconds per photo, with --photos (default: 5)")
    pl.add_argument("--m3u", help="Also save the playlist as an .m3u file for a music player")

    args = parser.parse_args()

    if args.command == "scan":
        if not os.path.isdir(args.folder):
            raise SystemExit(f"Error: '{args.folder}' is not a folder")
        scan(args.folder, args.output or os.path.join(args.folder, LIBRARY_NAME))
        return

    if args.length:
        try:
            target_seconds = parse_length(args.length)
        except ValueError as e:
            raise SystemExit(f"Error: {e}")
    else:
        if not os.path.isdir(args.photos):
            raise SystemExit(f"Error: '{args.photos}' is not a folder")
        if args.seconds <= 0:
            raise SystemExit("Error: --seconds must be more than 0")
        photos = count_photos(args.photos)
        if not photos:
            raise SystemExit(f"Error: no photos found in {args.photos}")
        target_seconds = photos * args.seconds
        print(f"{photos} photos x {args.seconds:g} seconds = {format_length(target_seconds)}")

    songs = load_library(args.library)
    if not songs:
        raise SystemExit("Error: the library has no songs in it.")
    chosen, total = pick_songs(songs, target_seconds)
    print_playlist(chosen, total, target_seconds)
    if args.m3u:
        write_m3u(chosen, args.m3u)
        print(f"Saved playlist to {os.path.abspath(args.m3u)}")


if __name__ == "__main__":
    main()

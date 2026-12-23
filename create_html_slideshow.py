"""Build an HTML slideshow, with music, from a folder of photos.

Any option not given on the command line is asked for interactively.
Use -y to skip the questions and accept the defaults instead.
"""
import argparse
import html
import json
import os
import re
import shutil
import sys

from PIL import Image, ImageColor, ImageOps, UnidentifiedImageError

import music_library

IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp"}
MUSIC_EXTENSIONS = {".mp3", ".m4a", ".aac", ".ogg", ".oga", ".opus", ".wav", ".flac"}
TRANSITIONS = ("crossfade", "fade", "none")
GENERATOR_MARK = "create_html_slideshow.py"

DEFAULTS = {
    "output": "./slideshow",
    "seconds": 5.0,
    "fit_to_music": False,
    "transition": "crossfade",
    "transition_seconds": 1.0,
    "shuffle_images": False,
    "shuffle_music": False,
    "loop": True,
    "resolution": (1920, 1080),
    "background": "#000000",
    "quality": 85,
}


# ---------------------------------------------------------------------------
# Value parsers, shared by argparse and the interactive questions
# ---------------------------------------------------------------------------

def existing_dir(text):
    path = text.strip().strip('"')
    if not os.path.isdir(path):
        raise argparse.ArgumentTypeError(f"'{path}' is not a folder")
    return path


def music_source(text):
    """A music folder, or a library CSV made by music_library.py."""
    path = text.strip().strip('"')
    if os.path.isdir(path):
        return path
    if os.path.isfile(path) and path.lower().endswith(".csv"):
        return path
    raise argparse.ArgumentTypeError(f"'{path}' is not a folder or a .csv music library")


def is_library(music):
    return bool(music) and os.path.isfile(music)


def positive_float(text):
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}' is not a number")
    if value <= 0:
        raise argparse.ArgumentTypeError("must be more than 0")
    return value


def non_negative_float(text):
    try:
        value = float(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}' is not a number")
    if value < 0:
        raise argparse.ArgumentTypeError("can't be negative")
    return value


def transition_name(text):
    value = text.strip().lower()
    if value not in TRANSITIONS:
        raise argparse.ArgumentTypeError(f"choose one of: {', '.join(TRANSITIONS)}")
    return value


def resolution(text):
    match = re.fullmatch(r"\s*(\d+)\s*[xX×]\s*(\d+)\s*", text)
    if not match or int(match[1]) < 16 or int(match[2]) < 16:
        raise argparse.ArgumentTypeError("use WIDTHxHEIGHT, for example 1920x1080")
    return int(match[1]), int(match[2])


def color(text):
    value = text.strip()
    try:
        ImageColor.getrgb(value)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{value}' is not a colour; try black or #202020")
    return value


def quality(text):
    try:
        value = int(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"'{text}' is not a whole number")
    if not 1 <= value <= 100:
        raise argparse.ArgumentTypeError("must be between 1 and 100")
    return value


# ---------------------------------------------------------------------------
# Interactive questions
# ---------------------------------------------------------------------------

def ask(question, default=None, convert=str, required=False, show_default=None):
    """Ask until a valid answer is given. Enter accepts the default."""
    shown = show_default if show_default is not None else default
    hint = f" [{shown}]" if shown not in (None, "") else ""
    while True:
        raw = input(f"{question}{hint}: ").strip()
        if not raw:
            if default is not None:
                return default
            if required:
                print("  Please enter a value.")
                continue
            return None
        try:
            return convert(raw)
        except argparse.ArgumentTypeError as e:
            print(f"  {e}")


def ask_yes_no(question, default):
    hint = "Y/n" if default else "y/N"
    while True:
        raw = input(f"{question} [{hint}]: ").strip().lower()
        if not raw:
            return default
        if raw in ("y", "yes"):
            return True
        if raw in ("n", "no"):
            return False
        print("  Please answer y or n.")


def fill_in_options(args, interactive):
    """Ask for (or default) every option that wasn't given on the command line."""

    def missing(name):
        return getattr(args, name) is None

    def fill(name, question, convert=None, yes_no=False, show_default=None, default=None):
        if not missing(name):
            return
        if default is None:
            default = DEFAULTS[name]
        if not interactive:
            setattr(args, name, default)
        elif yes_no:
            setattr(args, name, ask_yes_no(question, default))
        else:
            setattr(args, name, ask(question, default, convert, show_default=show_default))

    if missing("images"):
        if not interactive:
            raise SystemExit("Error: --images is required (or run without -y to be asked).")
        args.images = ask("Folder of photos", convert=existing_dir, required=True)

    if missing("music"):
        if interactive:
            args.music = ask("Music folder, or music library .csv (leave blank for none)",
                             convert=music_source) or ""
        else:
            args.music = ""
    library = is_library(args.music)

    fill("output", "Output folder", str)
    if missing("title"):
        default_title = os.path.basename(os.path.normpath(args.images)) or "Slideshow"
        args.title = ask("Slideshow title", default_title) if interactive else default_title

    if library:
        # Songs are chosen to match photos x seconds, so ask for the seconds first
        fill("seconds", "Seconds per photo (songs are picked to match)", positive_float)
        fill("fit_to_music", "Then adjust the photo timing so it ends exactly with the music?",
             yes_no=True, default=True)
    else:
        if args.music:
            fill("fit_to_music", "Fit the photos to the length of the music?", yes_no=True)
        elif missing("fit_to_music"):
            args.fit_to_music = False
        if args.fit_to_music and missing("seconds"):
            args.seconds = DEFAULTS["seconds"]  # only a fallback if the music lengths can't be read
        fill("seconds", "Seconds per photo", positive_float)

    fill("transition", f"Transition ({' / '.join(TRANSITIONS)})", transition_name)
    if args.transition == "none" and missing("transition_seconds"):
        args.transition_seconds = 0.0
    fill("transition_seconds", "Transition length in seconds", non_negative_float)

    fill("shuffle_images", "Shuffle the photos?", yes_no=True)
    if args.music:
        fill("shuffle_music", "Shuffle the music?", yes_no=True)
    elif missing("shuffle_music"):
        args.shuffle_music = False
    fill("loop", "Start again from the beginning when it ends?", yes_no=True)

    fill("resolution", "Largest photo size (WIDTHxHEIGHT)", resolution,
         show_default="{}x{}".format(*DEFAULTS["resolution"]))
    fill("background", "Background colour", color)
    fill("quality", "JPEG quality (1-100)", quality)


# ---------------------------------------------------------------------------
# Building the slideshow
# ---------------------------------------------------------------------------

def list_files(folder, extensions):
    return [
        os.path.join(folder, name)
        for name in sorted(os.listdir(folder), key=str.lower)
        if os.path.isfile(os.path.join(folder, name))
        and os.path.splitext(name)[1].lower() in extensions
    ]


def remove_old_output(folder, pattern):
    """Delete files a previous run generated (numbered names only), so none are left over."""
    for name in os.listdir(folder):
        if re.fullmatch(pattern, name):
            os.remove(os.path.join(folder, name))


def save_photo(src, dst, max_size, background, jpeg_quality):
    with Image.open(src) as img:
        img = ImageOps.exif_transpose(img)
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            img = img.convert("RGBA")
            flat = Image.new("RGB", img.size, ImageColor.getrgb(background))
            flat.paste(img, mask=img.getchannel("A"))
            img = flat
        else:
            img = img.convert("RGB")
        img.thumbnail(max_size, Image.LANCZOS)  # shrinks to fit; never enlarges
        img.save(dst, "JPEG", quality=jpeg_quality, optimize=True)


def check_output_folder(args):
    output = os.path.abspath(args.output)
    if os.path.abspath(args.images) in (output, os.path.join(output, "images")):
        raise SystemExit("Error: the output folder can't be the photos folder.")
    if args.music and os.path.abspath(args.music) in (output, os.path.join(output, "music")):
        raise SystemExit("Error: the output folder can't be the music folder.")

    index_path = os.path.join(output, "index.html")
    if os.path.exists(index_path):
        with open(index_path, encoding="utf-8", errors="ignore") as f:
            if GENERATOR_MARK not in f.read():
                raise SystemExit(
                    f"Error: {index_path} already exists and wasn't made by this script. "
                    "Choose a different output folder."
                )


def choose_songs(songs, photo_count, seconds, interactive):
    """Pick songs from the library that last about photo_count x seconds."""
    target = photo_count * seconds
    print()
    print(f"Picking music for {photo_count} photos x {seconds:g} seconds = "
          f"{music_library.format_length(target)}")
    while True:
        chosen, total = music_library.pick_songs(songs, target)
        music_library.print_playlist(chosen, total, target)
        if total < target - 1:
            print("  The whole library is shorter than the slideshow, so all of it is used.")
        if not interactive or len(chosen) == len(songs):
            break
        if ask_yes_no("Use these songs? (n picks a different set)", True):
            break
        print()
    print()
    return [song["path"] for song in chosen]


def build(args):
    check_output_folder(args)

    photos = list_files(args.images, IMAGE_EXTENSIONS)
    if not photos:
        raise SystemExit(f"Error: no photos found in {args.images}")
    library = is_library(args.music)
    if library:
        songs = music_library.load_library(args.music)
        if not songs:
            print(f"Warning: no usable songs in {args.music}; the slideshow will be silent.")
    else:
        tracks = list_files(args.music, MUSIC_EXTENSIONS) if args.music else []
        if args.music and not tracks:
            print(f"Warning: no music files found in {args.music}; the slideshow will be silent.")

    images_dir = os.path.join(args.output, "images")
    music_dir = os.path.join(args.output, "music")
    os.makedirs(images_dir, exist_ok=True)
    os.makedirs(music_dir, exist_ok=True)
    remove_old_output(images_dir, r"\d{4,}\.jpg")
    remove_old_output(music_dir, r"\d{3,}\.\w+")

    digits = max(4, len(str(len(photos))))
    image_urls = []
    for i, src in enumerate(photos, 1):
        name = f"{len(image_urls) + 1:0{digits}d}.jpg"
        print(f"Photo {i}/{len(photos)}: {os.path.basename(src)}")
        try:
            save_photo(src, os.path.join(images_dir, name), args.resolution,
                       args.background, args.quality)
        except (UnidentifiedImageError, OSError) as e:
            print(f"  Skipped, can't read it: {e}")
            continue
        image_urls.append(f"images/{name}")

    if not image_urls:
        raise SystemExit("Error: none of the photos could be read.")

    if library:
        tracks = choose_songs(songs, len(image_urls), args.seconds, args.interactive) if songs else []

    music_urls = []
    for i, src in enumerate(tracks, 1):
        name = f"{i:03d}{os.path.splitext(src)[1].lower()}"
        print(f"Music {i}/{len(tracks)}: {os.path.basename(src)}")
        shutil.copy2(src, os.path.join(music_dir, name))
        music_urls.append(f"music/{name}")

    config = {
        "title": args.title,
        "images": image_urls,
        "music": music_urls,
        "seconds": args.seconds,
        "fitToMusic": bool(args.fit_to_music and music_urls),
        "transition": args.transition,
        "transitionSeconds": args.transition_seconds,
        "shuffleImages": args.shuffle_images,
        "shuffleMusic": args.shuffle_music,
        "loop": args.loop,
        "background": args.background,
    }
    page = (HTML_TEMPLATE
            .replace("__TITLE__", html.escape(args.title))
            .replace("__CONFIG__", json.dumps(config, indent=2).replace("</", "<\\/")))
    index_path = os.path.join(args.output, "index.html")
    with open(index_path, "w", encoding="utf-8") as f:
        f.write(page)

    print()
    print(f"Slideshow ready: {os.path.abspath(index_path)}")
    print(f"  {len(image_urls)} photos, {len(music_urls)} music tracks")
    if config["fitToMusic"]:
        print("  Photo timing is fitted to the music length when the page opens.")
    else:
        total = len(image_urls) * args.seconds
        print(f"  {args.seconds:g} seconds per photo, about {int(total // 60)} min {int(total % 60)} s in all")
    print("Open index.html in a web browser to play it. To share it, send the whole folder.")


def main(argv=None, interactive=None):
    music_library.safe_console()
    parser = argparse.ArgumentParser(
        description="Build an HTML slideshow with music from a folder of photos. "
                    "Anything you leave out is asked for; use -y to accept the defaults instead.")
    parser.add_argument("--images", type=existing_dir, help="Folder of photos")
    music = parser.add_mutually_exclusive_group()
    music.add_argument("--music", type=music_source,
                       help="Folder of music files, or a music library .csv from music_library.py "
                            "(songs are then picked to fit the slideshow)")
    music.add_argument("--no-music", dest="music", action="store_const", const="",
                       help="Make a silent slideshow")
    parser.add_argument("--output", help=f"Output folder (default: {DEFAULTS['output']})")
    parser.add_argument("--title", help="Title shown on the start screen (default: photos folder name)")
    parser.add_argument("--seconds", type=positive_float,
                        help=f"Seconds per photo (default: {DEFAULTS['seconds']:g})")
    parser.add_argument("--fit-to-music", action=argparse.BooleanOptionalAction,
                        help="Spread the photos across the total music length so both end together")
    parser.add_argument("--transition", type=transition_name,
                        help="crossfade, fade (through the background colour) or none (default: crossfade)")
    parser.add_argument("--transition-seconds", type=non_negative_float,
                        help=f"Length of each transition (default: {DEFAULTS['transition_seconds']:g})")
    parser.add_argument("--shuffle-images", action=argparse.BooleanOptionalAction,
                        help="Play the photos in a random order each time")
    parser.add_argument("--shuffle-music", action=argparse.BooleanOptionalAction,
                        help="Play the music in a random order each time")
    parser.add_argument("--loop", action=argparse.BooleanOptionalAction,
                        help="Start again when the slideshow ends (default: on)")
    parser.add_argument("--resolution", type=resolution,
                        help="Largest photo size, WIDTHxHEIGHT (default: 1920x1080)")
    parser.add_argument("--background", type=color, help="Background colour (default: #000000)")
    parser.add_argument("--quality", type=quality, help="JPEG quality, 1-100 (default: 85)")
    parser.add_argument("-y", "--yes", action="store_true",
                        help="Don't ask questions; use defaults for anything not given")
    args = parser.parse_args(argv)

    if interactive is None:
        interactive = not args.yes and sys.stdin.isatty()
    args.interactive = interactive
    try:
        fill_in_options(args, interactive)
    except (KeyboardInterrupt, EOFError):
        print("\nCancelled.")
        sys.exit(1)
    build(args)


HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="generator" content="create_html_slideshow.py">
<title>__TITLE__</title>
<style>
  html, body { margin: 0; height: 100%; overflow: hidden; background: #000; color: #fff;
    font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
  .slide { position: absolute; inset: 0; width: 100%; height: 100%; object-fit: contain;
    opacity: 0; transition-property: opacity; transition-timing-function: ease-in-out; }
  .slide.visible { opacity: 1; }
  #start { position: absolute; inset: 0; z-index: 3; display: flex; flex-direction: column;
    align-items: center; justify-content: center; gap: 20px; padding: 24px; text-align: center;
    background: rgba(0, 0, 0, .6); cursor: pointer; }
  #start h1 { margin: 0; font-size: clamp(24px, 5vw, 48px); font-weight: 600; }
  #start p { margin: 0; opacity: .85; }
  #play-big { width: 96px; height: 96px; border-radius: 50%; border: 2px solid #fff;
    background: rgba(255, 255, 255, .1); color: #fff; font-size: 40px; cursor: pointer; }
  #play-big:disabled { opacity: .4; cursor: wait; }
  #controls { position: absolute; left: 0; right: 0; bottom: 0; z-index: 2; display: flex;
    gap: 8px; justify-content: center; align-items: center; padding: 20px 16px;
    background: linear-gradient(transparent, rgba(0, 0, 0, .65)); transition: opacity .3s; }
  #controls button { min-width: 44px; height: 44px; padding: 0 12px; border: none; border-radius: 22px;
    background: rgba(255, 255, 255, .15); color: #fff; font-size: 18px; cursor: pointer; }
  #controls button:hover, #controls button:focus-visible { background: rgba(255, 255, 255, .3); }
  #counter { min-width: 72px; text-align: center; font-size: 14px; opacity: .85;
    font-variant-numeric: tabular-nums; }
  body.idle #controls { opacity: 0; pointer-events: none; }
  body.idle { cursor: none; }
  #toast { position: absolute; top: 24px; left: 50%; transform: translateX(-50%); z-index: 2;
    padding: 8px 18px; border-radius: 18px; background: rgba(0, 0, 0, .65); font-size: 15px;
    opacity: 0; transition: opacity .3s; pointer-events: none; }
  #toast.show { opacity: 1; }
  [hidden] { display: none !important; }
</style>
</head>
<body>
<img id="a" class="slide" alt="">
<img id="b" class="slide" alt="">

<div id="start">
  <h1 id="title"></h1>
  <button id="play-big" aria-label="Start slideshow" disabled>&#9654;</button>
  <p id="info">Loading&hellip;</p>
</div>

<div id="controls" hidden>
  <button id="prev" title="Previous (&larr;)" aria-label="Previous photo">&#9198;</button>
  <button id="pause" title="Pause (Space)" aria-label="Pause">&#9208;</button>
  <button id="next" title="Next (&rarr;)" aria-label="Next photo">&#9197;</button>
  <span id="counter"></span>
  <button id="mute" title="Mute (M)" aria-label="Mute">&#128266;</button>
  <button id="fullscreen" title="Fullscreen (F)" aria-label="Fullscreen">&#x26F6;</button>
</div>
<div id="toast" aria-live="polite"></div>

<script>
(() => {
  const CONFIG = __CONFIG__;

  const $ = id => document.getElementById(id);
  const layers = [$('a'), $('b')];
  const audio = new Audio();
  const images = CONFIG.shuffleImages ? shuffle(CONFIG.images.slice()) : CONFIG.images.slice();
  const tracks = CONFIG.shuffleMusic ? shuffle(CONFIG.music.slice()) : CONFIG.music.slice();

  let front = 0, index = 0, trackIndex = 0;
  let slideMs = CONFIG.seconds * 1000, transitionMs = 0;
  let timer = null, timerStart = 0, remainingMs = 0;
  let started = false, paused = false, finished = false, showToken = 0;
  let idleTimer = null, toastTimer = null, fadeTimer = null;

  function shuffle(list) {
    for (let i = list.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [list[i], list[j]] = [list[j], list[i]];
    }
    return list;
  }
  const wait = ms => new Promise(resolve => setTimeout(resolve, ms));
  const plural = (n, word) => n + ' ' + word + (n === 1 ? '' : 's');

  function formatTime(seconds) {
    const s = Math.round(seconds), h = Math.floor(s / 3600), m = Math.floor(s / 60) % 60;
    const ss = String(s % 60).padStart(2, '0');
    return h ? h + ':' + String(m).padStart(2, '0') + ':' + ss : m + ':' + ss;
  }

  // ---- Timing --------------------------------------------------------------

  function trackDuration(src) {
    return new Promise(resolve => {
      const probe = new Audio();
      const done = d => { clearTimeout(giveUp); resolve(d); };
      const giveUp = setTimeout(() => done(0), 8000);
      probe.preload = 'metadata';
      probe.onloadedmetadata = () => done(isFinite(probe.duration) ? probe.duration : 0);
      probe.onerror = () => done(0);
      probe.src = src;
    });
  }

  async function prepare() {
    let note = '';
    if (CONFIG.fitToMusic && tracks.length) {
      const total = (await Promise.all(tracks.map(trackDuration))).reduce((a, b) => a + b, 0);
      if (total > 0) slideMs = total * 1000 / images.length;
      else note = ' (couldn\u2019t read the music lengths, so each photo shows for ' + CONFIG.seconds + ' s)';
    }
    transitionMs = CONFIG.transition === 'none' ? 0
      : Math.min(CONFIG.transitionSeconds * 1000, slideMs / 2);

    const parts = [plural(images.length, 'photo')];
    if (tracks.length) parts.push(plural(tracks.length, 'song'));
    parts.push(formatTime(images.length * slideMs / 1000));
    $('info').textContent = parts.join(' \u00b7 ') + note;
    $('play-big').disabled = false;
  }

  function startTimer(ms) {
    clearTimeout(timer);
    remainingMs = ms;
    timerStart = performance.now();
    if (!paused) timer = setTimeout(advance, ms);
  }

  function advance() {
    if (index < images.length - 1) return show(index + 1);
    if (!CONFIG.loop) return finish();
    // Keep the music in step with the photos when they are fitted to it
    if (CONFIG.fitToMusic && tracks.length && (trackIndex !== 0 || audio.currentTime > 5)) playTrack(0);
    show(0);
  }

  // ---- Photos --------------------------------------------------------------

  function setLayer(el, visible, durationMs, delayMs = 0) {
    el.style.transitionDuration = durationMs + 'ms';
    el.style.transitionDelay = delayMs + 'ms';
    el.classList.toggle('visible', visible);
  }

  async function show(i) {
    const token = ++showToken;
    index = (i + images.length) % images.length;
    updateCounter();
    startTimer(slideMs);

    const current = layers[front], next = layers[1 - front];
    next.src = images[index];
    try { await next.decode(); } catch (e) { /* show it anyway */ }
    if (token !== showToken) return;

    if (CONFIG.transition === 'fade') {
      setLayer(current, false, transitionMs / 2);
      await wait(transitionMs / 2);
      if (token !== showToken) return;
      next.style.zIndex = 1; current.style.zIndex = 0;
      setLayer(next, true, transitionMs / 2);
    } else {
      // New photo fades in on top; the old one fades out in the second half,
      // so the picture never dips towards the background in the middle.
      next.style.zIndex = 1; current.style.zIndex = 0;
      setLayer(next, true, transitionMs);
      setLayer(current, false, transitionMs / 2, transitionMs / 2);
    }
    front = 1 - front;
  }

  function updateCounter() { $('counter').textContent = (index + 1) + ' / ' + images.length; }

  // ---- Music ---------------------------------------------------------------

  function playTrack(i) {
    if (!tracks.length) return;
    trackIndex = i;
    clearInterval(fadeTimer);
    audio.src = tracks[i];
    audio.volume = 1;
    if (!paused) audio.play().catch(() => {});
  }

  audio.addEventListener('ended', () => {
    if (finished) return;
    if (trackIndex + 1 < tracks.length) playTrack(trackIndex + 1);
    else if (!(CONFIG.fitToMusic && !CONFIG.loop)) playTrack(0);  // keep music going under the photos
  });

  function fadeOutMusic() {
    if (!tracks.length) return;
    clearInterval(fadeTimer);
    let steps = 20;
    const start = audio.volume;
    fadeTimer = setInterval(() => {
      steps--;
      audio.volume = Math.max(0, start * steps / 20);
      if (steps <= 0) { clearInterval(fadeTimer); audio.pause(); }
    }, 100);
  }

  // ---- Playback ------------------------------------------------------------

  function start() {
    if ($('play-big').disabled) return;
    $('start').hidden = true;
    $('controls').hidden = false;
    paused = false;
    updatePauseButton();
    if (!started) {
      started = true;
      playTrack(0);
      startTimer(slideMs);  // the first photo is already on screen
    } else {
      finished = false;
      playTrack(0);
      show(0);
    }
    bumpIdle();
  }

  function finish() {
    finished = true;
    clearTimeout(timer);
    fadeOutMusic();
    $('controls').hidden = true;
    document.body.classList.remove('idle');
    $('play-big').innerHTML = '&#8635;';
    $('play-big').setAttribute('aria-label', 'Play again');
    $('info').textContent = 'The end. Click to play again.';
    $('start').hidden = false;
  }

  function setPaused(value) {
    if (!started || finished || value === paused) return;
    paused = value;
    if (paused) {
      clearTimeout(timer);
      remainingMs -= performance.now() - timerStart;
      audio.pause();
    } else {
      timerStart = performance.now();
      timer = setTimeout(advance, Math.max(0, remainingMs));
      if (tracks.length) audio.play().catch(() => {});
    }
    updatePauseButton();
    toast(paused ? 'Paused' : 'Playing', paused);
  }

  function updatePauseButton() {
    const b = $('pause');
    b.innerHTML = paused ? '&#9654;' : '&#9208;';
    b.setAttribute('aria-label', paused ? 'Play' : 'Pause');
    b.title = (paused ? 'Play' : 'Pause') + ' (Space)';
  }

  function toggleMute() {
    if (!tracks.length) return;
    audio.muted = !audio.muted;
    $('mute').innerHTML = audio.muted ? '&#128263;' : '&#128266;';
    $('mute').setAttribute('aria-label', audio.muted ? 'Unmute' : 'Mute');
    toast(audio.muted ? 'Muted' : 'Sound on');
  }

  function toggleFullscreen() {
    if (!document.fullscreenEnabled) return;
    if (document.fullscreenElement) document.exitFullscreen();
    else document.documentElement.requestFullscreen().catch(() => {});
  }

  function toast(text, sticky = false) {
    const t = $('toast');
    t.textContent = text;
    t.classList.add('show');
    clearTimeout(toastTimer);
    if (!sticky) toastTimer = setTimeout(() => t.classList.remove('show'), 1200);
  }

  function bumpIdle() {
    document.body.classList.remove('idle');
    clearTimeout(idleTimer);
    if (started && !finished) idleTimer = setTimeout(() => document.body.classList.add('idle'), 2500);
  }

  // ---- Wiring --------------------------------------------------------------

  function onClick(id, action) {
    $(id).addEventListener('click', e => { e.stopPropagation(); e.currentTarget.blur(); action(); bumpIdle(); });
  }
  onClick('prev', () => show(index - 1));
  onClick('next', () => show(index + 1));
  onClick('pause', () => setPaused(!paused));
  onClick('mute', toggleMute);
  onClick('fullscreen', toggleFullscreen);
  $('start').addEventListener('click', start);

  document.addEventListener('keydown', e => {
    if (e.ctrlKey || e.metaKey || e.altKey) return;
    if (!$('start').hidden) {
      if (e.key === ' ' || e.key === 'Enter') { e.preventDefault(); start(); }
      return;
    }
    switch (e.key) {
      case ' ': case 'k': case 'K': e.preventDefault(); setPaused(!paused); break;
      case 'ArrowRight': show(index + 1); break;
      case 'ArrowLeft': show(index - 1); break;
      case 'm': case 'M': toggleMute(); break;
      case 'f': case 'F': toggleFullscreen(); break;
      default: return;
    }
    bumpIdle();
  });
  document.addEventListener('mousemove', bumpIdle);
  document.addEventListener('touchstart', bumpIdle, { passive: true });

  // ---- Start-up ------------------------------------------------------------

  document.body.style.background = CONFIG.background;
  $('title').textContent = CONFIG.title;
  if (!tracks.length) $('mute').hidden = true;
  if (!document.fullscreenEnabled) $('fullscreen').hidden = true;

  // Show the first photo behind the start screen
  setLayer(layers[0], true, 0);
  layers[0].src = images[0];
  updateCounter();
  prepare();
})();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    main()

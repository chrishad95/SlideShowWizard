# SlideShowWizard

Turn a folder of photos into a slideshow. There are three tools:

- **[`create_html_slideshow.py`](#html-slideshow-with-music)** makes a slideshow web page with music that plays in any browser.
- **[`music_library.py`](#music-library-and-playlists)** catalogues your music and picks songs that add up to the length of a slideshow.
- **[`create_slideshow.py`](#video-slideshow-avisynth)** makes an AviSynth script that you encode into a video file.

## HTML slideshow with music

`create_html_slideshow.py` takes a folder of photos and, optionally, a folder of music. It builds a folder containing `index.html`, resized copies of the photos and the music. Double-click `index.html` to play the slideshow in your browser; no web server or internet connection is needed. To share it, zip the whole folder.

It needs Python 3.9 or later and [Pillow](https://pypi.org/project/Pillow/) (`pip install Pillow`).

### Quick start

Run it with no options and it asks for everything, with a suggested default for each question. Press Enter to accept the default.

```
python create_html_slideshow.py
```

```
Folder of photos: C:\Photos\Holiday
Music folder, or music library .csv (leave blank for none): C:\Music\Holiday
Output folder [./slideshow]:
Slideshow title [Holiday]:
Fit the photos to the length of the music? [y/N]:
Seconds per photo [5.0]:
...
```

You can also give any of the options on the command line, and it only asks about the ones you left out. Add `-y` to skip the questions and use the defaults for anything not given:

```
python create_html_slideshow.py --images "C:\Photos\Holiday" --music "C:\Music\Holiday" --fit-to-music -y
```

### Options

| Option | Default | What it does |
|---|---|---|
| `--images` | *(asked)* | Folder of photos. Subfolders are not included. |
| `--music` / `--no-music` | *(asked)* | Folder of music files, a [music library](#music-library-and-playlists) `.csv` to pick songs from, or no music. |
| `--output` | `./slideshow` | Folder the slideshow is written to. |
| `--title` | photos folder name | Title on the start screen and browser tab. |
| `--seconds` | `5` | Seconds each photo is shown. |
| `--fit-to-music` / `--no-fit-to-music` | off | Spread the photos across the total length of the music, so both end together. |
| `--transition` | `crossfade` | `crossfade`, `fade` (out to the background colour, then in) or `none`. |
| `--transition-seconds` | `1` | Length of each transition. |
| `--shuffle-images` / `--no-shuffle-images` | off | Play the photos in a different random order each time the page is opened. |
| `--shuffle-music` / `--no-shuffle-music` | off | Play the music in a different random order each time. |
| `--loop` / `--no-loop` | on | Start again from the first photo when the slideshow ends. |
| `--resolution` | `1920x1080` | Largest size the photos are resized to. Smaller photos are never enlarged. |
| `--background` | `#000000` | Background colour behind the photos, as a name or `#rrggbb`. |
| `--quality` | `85` | JPEG quality of the resized photos, from 1 to 100. |
| `-y`, `--yes` | | Don't ask; use the defaults for anything not given. |

### Watching the slideshow

Browsers don't let music start on its own, so the page opens on a start screen. It shows the number of photos and songs and the running time. Click it, or press Space or Enter, to begin.

While it plays:

| Key | Action |
|---|---|
| Space or K | Pause or resume, photos and music together |
| ← / → | Previous or next photo |
| M | Mute or unmute |
| F | Fullscreen |

The on-screen buttons do the same things. The buttons and the mouse pointer hide after a couple of seconds without mouse movement.

### Music

- MP3 works everywhere. M4A, AAC, OGG, Opus, WAV and FLAC are copied too, but support varies by browser.
- Songs play in file-name order, one after another, unless you shuffle them.
- With a fixed time per photo, the music repeats if it's shorter than the photos. If the slideshow doesn't loop, the music fades out at the end.
- With `--fit-to-music`, the time per photo is worked out when the page opens, from the music lengths. When the slideshow loops, the music starts again with the photos.

### Things to know

- Photos are turned the right way up using the rotation stored in the photo, and transparent images are placed on the background colour.
- Files that aren't photos or music are ignored, and photos that can't be read are skipped with a message.
- The script won't write into a folder whose `index.html` it didn't create, so it can't overwrite another website.
- Running it again into the same folder replaces the photos and music it made before. Any other files you put there are left alone.

## Music library and playlists

`music_library.py` scans your music collection once and saves each song's length and tags in a CSV file. You can then have songs picked automatically to fill the right amount of time for a slideshow.

It needs [mutagen](https://pypi.org/project/mutagen/) to read the music files (`pip install mutagen`).

### 1. Scan your music

```
python music_library.py scan "C:\Music"
```

This reads every music file in the folder and its subfolders and writes `music_library.csv` into the music folder. Use `--output` to save it somewhere else. Each row holds the file's path and name, its title, artist and album, and its length in seconds and as `m:ss`. The file opens in Excel, so you can sort it, or delete songs you never want picked.

Run the scan again whenever you add or remove music. Songs whose files have since been moved or deleted are left out of playlists, with a note.

### 2. Use it in a slideshow

Give the CSV instead of a music folder:

```
python create_html_slideshow.py --images "C:\Photos\Holiday" --music "C:\Music\music_library.csv"
```

The script counts the photos, multiplies by the seconds per photo, and picks a random set of different songs that adds up as close as possible to that length:

```
Picking music for 200 photos x 5 seconds = 16:40
  1.    3:09  Artist B - Song 15
  2.    2:23  Artist A - Song 3
  3.    4:50  Artist B - Song 12
  4.    4:08  Artist B - Song 9
  5.    2:09  Artist B - Song 11
5 songs, 16:39 in all (target 16:40, spot on)
Use these songs? (n picks a different set) [Y/n]:
```

Answer `n` to get a different selection. Only the chosen songs are copied into the slideshow.

With a music library, fit-to-music is on by default. The songs are picked to be close to the target, and fit-to-music then adjusts each photo's time slightly so the slideshow ends exactly with the last song. If your whole library is shorter than the slideshow, every song is used.

### Picking a playlist on its own

You can also pick songs without making a slideshow, for a target length or for a folder of photos:

```
python music_library.py playlist --library "C:\Music\music_library.csv" --length 16:40
python music_library.py playlist --library "C:\Music\music_library.csv" --photos "C:\Photos\Holiday" --seconds 5
```

Add `--m3u playlist.m3u` to save the list as a playlist file that music players such as VLC can open.

## Video slideshow (AviSynth)

`create_slideshow.py` makes a video instead of a web page. It resizes every image in a folder to the same 16:9 frame size and adds black bars where the shape doesn't match. It saves the frames as numbered PNGs and writes an [AviSynth](https://avs-plus.net/) script that plays them in order, with a one-second crossfade between images. Open the script in any AviSynth-capable tool to preview it or encode it to a video file.

### Requirements

- Python 3.9 or later
- [Pillow](https://pypi.org/project/Pillow/)
- AviSynth or AviSynth+, plus a tool that can open `.avs` files, such as VirtualDub2 or an FFmpeg build with AviSynth support

Install Pillow with:

```
pip install Pillow
```

### Quick start

```
python create_slideshow.py --inputDir "C:\Photos\Holiday" --outputDir "C:\Slideshows\Holiday" --avs-filename holiday.avs
```

This writes `0000.png`, `0001.png`, … and `holiday.avs` into the output folder. Each image is shown for 5 seconds, with crossfades between them.

To turn the script into an MP4 with an AviSynth-enabled FFmpeg:

```
ffmpeg -i "C:\Slideshows\Holiday\holiday.avs" -c:v libx264 -pix_fmt yuv420p holiday.mp4
```

### Options

| Option | Default | What it does |
|---|---|---|
| `--inputDir` | *(required)* | Folder containing the photos. Subfolders are not included. |
| `--avs-filename` | *(required)* | Name of the AviSynth script to write, for example `slideshow.avs`. |
| `--outputDir` | `./output` | Where the PNGs and the script are written. Created if it doesn't exist. |
| `--delay-seconds` | `5` | How long each image is shown, in seconds. Decimals are allowed, such as `2.5`. |
| `--length` | *(none)* | Total length of the slideshow, as `ss`, `mm:ss` or `hh:mm:ss`. The time per image is worked out to fit, and this overrides `--delay-seconds`. |
| `--max-height` | *(none)* | Output height in pixels; the width is set to 16:9. For example, `1080` gives 1920×1080. Without it, the size is based on the average width of your photos. |
| `--randomize` | off | Shuffle the images instead of using file-name order. |
| `--crossfade` / `--no-crossfade` | on | Fade between images, or use hard cuts with `--no-crossfade`. |

### Examples

A 1080p slideshow that lasts exactly 3 minutes, in random order:

```
python create_slideshow.py --inputDir photos --avs-filename show.avs --max-height 1080 --length 3:00 --randomize
```

Quick hard cuts, 2.5 seconds per photo:

```
python create_slideshow.py --inputDir photos --avs-filename show.avs --no-crossfade --delay-seconds 2.5
```

### How it works

- **Image order.** Images play in file-name order unless you use `--randomize`. To control the order, rename the files, for example `01-arrival.jpg`, `02-beach.jpg`.
- **Supported files.** JPG, PNG, BMP, GIF, TIFF and WebP. Other files, and images that can't be read, are skipped with a message.
- **Rotation.** Phone photos are turned the right way up using the rotation stored in the photo.
- **Fitting.** Each image is scaled to fit inside the frame without cropping and centred on black. Portrait photos get bars at the sides; wide panoramas get bars at the top and bottom.
- **Timing.** The video runs at 24 frames per second, and each crossfade lasts 1 second. With `--length`, the overlap from the crossfades is taken into account, so the finished video matches the length you asked for. When the script finishes, it prints the estimated total runtime.

### Things to know

- **Keep the output folder together.** The script refers to the PNGs by file name only, so keep the `.avs` file and the PNGs in the same folder.
- **Use an empty or new output folder.** PNGs from an earlier run aren't deleted, so a folder that held a longer slideshow keeps its extra files. They aren't used by the new script, but they take up space.
- **Very short timings are refused.** With crossfades on, each image must be shown for longer than the 1-second fade. If `--length` is too short for the number of photos, the script stops with an error that tells you so.

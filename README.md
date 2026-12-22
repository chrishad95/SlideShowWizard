# SlideShowWizard

Turn a folder of photos into a video slideshow.

`create_slideshow.py` resizes every image in a folder to the same 16:9 frame size and adds black bars where the shape doesn't match. It saves the frames as numbered PNGs and writes an [AviSynth](https://avs-plus.net/) script that plays them in order, with a one-second crossfade between images. Open the script in any AviSynth-capable tool to preview it or encode it to a video file.

## Requirements

- Python 3.9 or later
- [Pillow](https://pypi.org/project/Pillow/)
- AviSynth or AviSynth+, plus a tool that can open `.avs` files, such as VirtualDub2 or an FFmpeg build with AviSynth support

Install Pillow with:

```
pip install Pillow
```

## Quick start

```
python create_slideshow.py --inputDir "C:\Photos\Holiday" --outputDir "C:\Slideshows\Holiday" --avs-filename holiday.avs
```

This writes `0000.png`, `0001.png`, … and `holiday.avs` into the output folder. Each image is shown for 5 seconds, with crossfades between them.

To turn the script into an MP4 with an AviSynth-enabled FFmpeg:

```
ffmpeg -i "C:\Slideshows\Holiday\holiday.avs" -c:v libx264 -pix_fmt yuv420p holiday.mp4
```

## Options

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

## Examples

A 1080p slideshow that lasts exactly 3 minutes, in random order:

```
python create_slideshow.py --inputDir photos --avs-filename show.avs --max-height 1080 --length 3:00 --randomize
```

Quick hard cuts, 2.5 seconds per photo:

```
python create_slideshow.py --inputDir photos --avs-filename show.avs --no-crossfade --delay-seconds 2.5
```

## How it works

- **Image order.** Images play in file-name order unless you use `--randomize`. To control the order, rename the files, for example `01-arrival.jpg`, `02-beach.jpg`.
- **Supported files.** JPG, PNG, BMP, GIF, TIFF and WebP. Other files, and images that can't be read, are skipped with a message.
- **Rotation.** Phone photos are turned the right way up using the rotation stored in the photo.
- **Fitting.** Each image is scaled to fit inside the frame without cropping and centred on black. Portrait photos get bars at the sides; wide panoramas get bars at the top and bottom.
- **Timing.** The video runs at 24 frames per second, and each crossfade lasts 1 second. With `--length`, the overlap from the crossfades is taken into account, so the finished video matches the length you asked for. When the script finishes, it prints the estimated total runtime.

## Things to know

- **Keep the output folder together.** The script refers to the PNGs by file name only, so keep the `.avs` file and the PNGs in the same folder.
- **Use an empty or new output folder.** PNGs from an earlier run aren't deleted, so a folder that held a longer slideshow keeps its extra files. They aren't used by the new script, but they take up space.
- **Very short timings are refused.** With crossfades on, each image must be shown for longer than the 1-second fade. If `--length` is too short for the number of photos, the script stops with an error that tells you so.

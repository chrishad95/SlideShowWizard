import os
import sys
import random
from PIL import Image, ImageOps, UnidentifiedImageError
import argparse

FPS = 24
CROSSFADE_FRAMES = 24  # 1 second at 24fps
IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".bmp", ".gif", ".tif", ".tiff", ".webp"}


def parse_length(text):
    """Parse 'ss', 'mm:ss' or 'hh:mm:ss' into seconds."""
    seconds = 0
    for piece in text.split(":"):
        seconds = seconds * 60 + float(piece)
    return seconds


def round_to_multiple(value, multiple=4):
    """Round to the nearest multiple (encoders often need mod-2/mod-4 dimensions)."""
    return max(multiple, int(round(value / multiple)) * multiple)


def open_image(path):
    """Open an image, apply its EXIF orientation and return an RGB copy."""
    with Image.open(path) as img:
        img = ImageOps.exif_transpose(img)
        return img.convert("RGB")


class ResizeImagesForSlideshow:
    def __init__(self, args):
        self.input_directory = args.inputDir
        self.output_directory = args.outputDir
        self.avs_filename = args.avs_filename
        self.max_height = args.max_height
        self.randomize = args.randomize
        self.delay_seconds = args.delay_seconds
        self.crossfade = args.crossfade
        self.desired_length = args.length

    def collect_images(self):
        """Return (path, width, height) for every readable image in the input directory."""
        if not os.path.isdir(self.input_directory):
            raise ValueError(f"{self.input_directory} is not a directory")

        images = []
        for file_name in sorted(os.listdir(self.input_directory)):
            full_file_path = os.path.join(self.input_directory, file_name)
            if not os.path.isfile(full_file_path):
                continue
            if os.path.splitext(file_name)[1].lower() not in IMAGE_EXTENSIONS:
                print(f"Skipping non-image file: {full_file_path}")
                continue
            try:
                with Image.open(full_file_path) as img:
                    # exif_transpose so portrait phone photos are measured the right way up
                    width, height = ImageOps.exif_transpose(img).size
            except (UnidentifiedImageError, OSError) as e:
                print(f"Skipping unreadable image {full_file_path}: {e}")
                continue
            print(f"Collecting size data for file: {full_file_path} ...")
            images.append((full_file_path, width, height))
        return images

    def output_size(self, images):
        if self.max_height:
            height = round_to_multiple(self.max_height)
        else:
            avg_width = sum(w for _, w, _ in images) / len(images)
            height = round_to_multiple(avg_width * 9 / 16)
        width = round_to_multiple(height * 16 / 9)
        return width, height

    def frames_per_image(self, num_files):
        overlap = CROSSFADE_FRAMES if self.crossfade else 0

        if self.desired_length:
            total_frames = parse_length(self.desired_length) * FPS
            # Total = n * F - (n - 1) * overlap, solved for F
            frames = round((total_frames + (num_files - 1) * overlap) / num_files)
        else:
            frames = round(self.delay_seconds * FPS)

        if frames <= overlap:
            raise ValueError(
                f"Each image would show for only {frames} frames, which is not longer than "
                f"the {overlap}-frame crossfade. Use a longer --length or --delay-seconds."
            )
        if frames < 1:
            raise ValueError("Each image must show for at least one frame.")
        return frames

    def run(self):
        os.makedirs(self.output_directory, exist_ok=True)
        avs_path = os.path.join(self.output_directory, self.avs_filename)
        print(f"Writing avs file into: {avs_path}")

        images = self.collect_images()
        num_files = len(images)
        if num_files == 0:
            raise ValueError(f"No images found in {self.input_directory}")
        print(f"Total No of Files: {num_files}")

        if self.randomize:
            random.shuffle(images)
            print("Randomly shuffled files")

        width, height = self.output_size(images)
        print(f"Output size: {width}x{height}")

        frames = self.frames_per_image(num_files)
        print(f"Using length per image: {frames / FPS:.2f} seconds ({frames} frames)")

        with open(avs_path, "w") as avs_file:
            for i, (full_file_path, _, _) in enumerate(images):
                print(f"File {full_file_path}")
                resized_img = self.resize_image(open_image(full_file_path), width, height)
                resized_img.save(os.path.join(self.output_directory, f"{i:04d}.png"), "PNG")

                # ImageSource's end is inclusive, so end = frames - 1 gives exactly `frames` frames
                avs_file.write(
                    f"c{i:04d} = ImageSource(\"{i:04d}.png\", end = {frames - 1}, fps = {FPS})\n"
                )

            if num_files == 1:
                avs_file.write("c0000\n")
            else:
                for i in range(1, num_files):
                    previous = "c0000" if i == 1 else "last"
                    if self.crossfade:
                        avs_file.write(f"Dissolve({previous}, c{i:04d}, {CROSSFADE_FRAMES})\n")
                    else:
                        avs_file.write(f"{previous} ++ c{i:04d}\n")

        overlap = CROSSFADE_FRAMES if self.crossfade else 0
        total_seconds = (num_files * frames - (num_files - 1) * overlap) / FPS
        print(f"Number of images: {num_files}")
        print(f"Display time per image: {frames / FPS:.2f} seconds")
        print(f"Estimated slideshow runtime: {int(total_seconds // 60)} minutes and "
              f"{total_seconds % 60:.1f} seconds.")
        print("DONE")

    @staticmethod
    def resize_image(image, width, height):
        """Scale the image to fit inside width x height and centre it on a black canvas."""
        img_width, img_height = image.size
        scale = min(width / img_width, height / img_height)

        draw_width = max(1, int(img_width * scale))
        draw_height = max(1, int(img_height * scale))
        loc_x = (width - draw_width) // 2
        loc_y = (height - draw_height) // 2

        canvas = Image.new("RGB", (width, height), (0, 0, 0))
        resized_image = image.resize((draw_width, draw_height), Image.LANCZOS)
        canvas.paste(resized_image, (loc_x, loc_y))
        return canvas


def main():
    parser = argparse.ArgumentParser(description="Resize images for slideshow")
    parser.add_argument('--inputDir', type=str, required=True, help='Input directory')
    parser.add_argument('--outputDir', type=str, default="./output",
                        help='Output directory (default: ./output)')
    parser.add_argument('--avs-filename', type=str, required=True, help='AVS filename')
    parser.add_argument('--max-height', type=int, default=0,
                        help='Output height in pixels (width is 16:9). '
                             'Default: based on the average image width')
    parser.add_argument('--randomize', action='store_true', help='Randomize image order')
    parser.add_argument('--crossfade', action=argparse.BooleanOptionalAction, default=True,
                        help='Crossfade between images (default: on; use --no-crossfade for hard cuts)')
    parser.add_argument('--delay-seconds', type=float, default=5, help='Seconds per image')
    parser.add_argument('--length', type=str,
                        help='Desired total length as ss, mm:ss or hh:mm:ss (overrides --delay-seconds)')

    args = parser.parse_args()
    try:
        ResizeImagesForSlideshow(args).run()
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

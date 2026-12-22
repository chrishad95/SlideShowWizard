import os
import random
from PIL import Image
import argparse

class ResizeImagesForSlideshow:
    def __init__(self, args):
        self.input_directory = args.inputDir
        self.output_directory = args.outputDir
        self.avs_filename = args.avs_filename
        self.max_height = args.max_height
        self.randomize = args.randomize
        self.delay_seconds = args.delay_seconds
        self.crossfade = args.crossfade
        self.input_directory_list = [self.input_directory]
        self.desired_length = args.length

    def run(self):
        try:
            if not self.output_directory:
                self.output_directory = "./output"
            if not os.path.exists(self.output_directory):
                os.makedirs(self.output_directory)
                print(f"Directory: {self.output_directory} created")

            print(f"Writing avs file into: {os.path.join(self.output_directory, self.avs_filename)}")

            num_files = 0
            sum_width, sum_height = 0, 0
            min_width, min_height = float('inf'), float('inf')
            shuffle_list = []

            for input_dir in self.input_directory_list:
                if os.path.isdir(input_dir):
                    for file_name in os.listdir(input_dir):
                        full_file_path = os.path.join(input_dir, file_name)
                        if os.path.isfile(full_file_path):
                            print(f"Collecting size data for file: {full_file_path} ...")
                            shuffle_list.append(full_file_path)

                            img = Image.open(full_file_path)
                            width, height = img.size
                            sum_width += width
                            sum_height += height

                            min_width = min(min_width, width)
                            min_height = min(min_height, height)

                            num_files += 1
                else:
                    print(f"{input_dir} is not a directory. Skipping...")

            avg_width = sum_width // num_files
            avg_height = sum_height // num_files

            print(f"Total No of Files: {num_files}")

            if self.randomize:
                random.shuffle(shuffle_list)
                print("Randomly shuffled files")

            time_seconds = 0

            if self.desired_length:
                print(f"Desired length: {self.desired_length}")
                time_pieces = self.desired_length.split(":")
                time_seconds = int(time_pieces[-1])
                if (len(time_pieces) > 1):
                    time_seconds = time_seconds + (60 * int(time_pieces[0]))

            if (time_seconds > 0):
                cross_fade_seconds = num_files - 2
                delay_time = (time_seconds + cross_fade_seconds) / num_files
                print(f"Using adjusted length per image: {delay_time} seconds")
            else:
                delay_time = self.delay_seconds
                print(f"Using length per image: {delay_time} seconds")
                

            with open(os.path.join(self.output_directory, self.avs_filename), "w") as avs_file:
                for i, full_file_path in enumerate(shuffle_list):
                    print(f"File {full_file_path}")
                    img = Image.open(full_file_path)
                    original_width, original_height = img.size
                    print(f"Original width: {original_width}")
                    print(f"Original height: {original_height}")

                    if not self.max_height:
                        new_width = avg_width
                        new_height = int(avg_width / (16 / 9))

                        print(f"Resizing image: width: {new_width}")
                        print(f"Resizing image: height: {new_height}")

                        resized_img = self.resize_image(img, avg_width, int(avg_width / (16 / 9)))
                    else:
                        print(f"Resizing image: width: 1920")
                        print(f"Resizing image: height: 1080")

                        resized_img = self.resize_image(img, 1920, 1080)

                    output_png_path = os.path.join(self.output_directory, f"{i:04d}.png")
                    resized_img.save(output_png_path, "PNG")

                    avs_file.write(f"c{i:04d} = ImageSource(\"{i:04d}.png\", end = {round(24 * delay_time)} )\n")

                for i in range(len(shuffle_list) - 1):
                    if i == 0:
                        avs_file.write(f"Dissolve(c{i:04d}, c{i + 1:04d}, 24)\n")
                    else:
                        avs_file.write(f"Dissolve(last, c{i + 1:04d}, 24)\n")

            print(f"Number of images: {num_files} ")
            print(f"Estimated display time: {delay_time} ")
            print(f"Estimated Slideshow runtime: {(num_files * delay_time ) // 60} minutes and {(num_files * delay_time) % 60} seconds.")
            print("DONE")

        except Exception as e:
            print(f"Error: {e}")

    @staticmethod
    def resize_image(image, width, height):

        aspect_ratio = width / height
        img_width, img_height = image.size


        # determine smallest change (aspect ratio)
        hFactor = height / img_height 
        wFactor = width / img_width 

        # resize down if possible
        if hFactor < wFactor:
            aspect_ratio = hFactor
        else:
            aspect_ratio = wFactor

        draw_width = img_width * aspect_ratio
        draw_height = img_height * aspect_ratio
        loc_x = (width - draw_width) / 2
        loc_y = (height - draw_height) / 2

        #blank_image = Image.new("RGBA", (width,height), (255,255,255,0))
        blank_image = Image.new("RGBA", (width,height), (0,0,0,0))
        resized_image = image.resize((int(draw_width), int(draw_height)), Image.LANCZOS)
        blank_image.paste(resized_image,(int(loc_x),int(loc_y)))

        return blank_image


def main():
    parser = argparse.ArgumentParser(description="Resize images for slideshow")
    parser.add_argument('--inputDir', type=str, required=True, help='Input directory')
    parser.add_argument('--outputDir', type=str, required=True, help='Output directory')
    parser.add_argument('--avs-filename', type=str, required=True, help='AVS filename')
    parser.add_argument('--max-height', type=int, default=0, help='Max height of resized images')
    parser.add_argument('--randomize', action='store_true', help='Randomize image order')
    parser.add_argument('--crossfade', action='store_true', help='Enable crossfade')
    parser.add_argument('--delay-seconds', type=int, default=5, help='Seconds per image')
    parser.add_argument('--length', type=str, help='Desired Length 00:00')

    args = parser.parse_args()
    slideshow = ResizeImagesForSlideshow(args)
    slideshow.run()

if __name__ == "__main__":
    main()


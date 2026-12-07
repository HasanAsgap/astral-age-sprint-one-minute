"""Entry point for the Astral Age Sprint video entry.

Copies the sheet of eight stills (keyframes.jpg) to the output path
make.fun grades, then prints that path.
"""

import os
import shutil

ENTRY_IMAGE = "keyframes.jpg"
OUTPUT_NAME = "entry.png"


def main():
    repo_root = os.path.dirname(os.path.abspath(__file__))
    source = os.path.join(repo_root, ENTRY_IMAGE)
    destination_dir = os.environ.get("MAKEFUN_OUTPUT_DIR", "/output")
    destination = os.path.join(destination_dir, OUTPUT_NAME)
    shutil.copyfile(source, destination)
    print(destination)


if __name__ == "__main__":
    main()

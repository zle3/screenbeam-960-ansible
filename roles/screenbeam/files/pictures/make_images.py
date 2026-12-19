"""Make background.png (1280x720) and screensaver.png (300x60) from a logo.

Usage (needs Pillow):
    python make_images.py <logo.png> [--background '#rrggbb']
                          [--screensaver-background '#rrggbb'] [--out <dir>]

The logo is scaled to fit and centred, a little above the middle of the
background (the receiver writes its own text at the lower left). Transparent
parts of the logo show the background colour. Files go to --out, by default
the folder this script is in.
"""
import argparse
import os
from PIL import Image


def colour(text):
    text = text.lstrip("#")
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def place(logo, size, box, bg, centre_y):
    out = Image.new("RGBA", size, bg + (255,))
    l = logo.copy()
    l.thumbnail(box, Image.LANCZOS)
    out.paste(l, ((size[0] - l.width) // 2, int(centre_y - l.height / 2)), l)
    return out.convert("RGB")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logo")
    ap.add_argument("--background", default="#ffffff")
    ap.add_argument("--screensaver-background", default="#000000")
    ap.add_argument("--out", default=os.path.dirname(os.path.abspath(__file__)))
    a = ap.parse_args()
    logo = Image.open(a.logo).convert("RGBA")
    logo = logo.crop(logo.getbbox() or (0, 0, logo.width, logo.height))
    bg = place(logo, (1280, 720), (760, 360), colour(a.background), 320)
    ss = place(logo, (300, 60), (280, 52), colour(a.screensaver_background), 30)
    bg.save(os.path.join(a.out, "background.png"), optimize=True)
    ss.save(os.path.join(a.out, "screensaver.png"), optimize=True)
    for name, limit in (("background.png", 2621440), ("screensaver.png", 204800)):
        size = os.path.getsize(os.path.join(a.out, name))
        print(f"{name}: {size} bytes{'  TOO BIG' if size > limit else ''}")


if __name__ == "__main__":
    main()

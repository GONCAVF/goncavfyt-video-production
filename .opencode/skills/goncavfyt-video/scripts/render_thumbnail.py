#!/usr/bin/env python3
"""Doodle Cap Dude's locked cover card, based on the published COLD TILES? Short.

Usage: python render_thumbnail.py artwork.jpg output.png "SHOWER" "ARGUMENTS?"
Requires Pillow and Liberation Sans Bold. Only the artwork and words vary.
"""
import argparse
import os
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageOps

SIZE = (1080, 1920)
CARD = (72, 421, 1008, 624)
BORDER = 6
FILL = "#fdfff8"
INK = "#10100e"
FONT_SIZE = 106
LINE_CENTERS = (480, 563)
FONT_LOCATIONS = (
    "/usr/share/fonts/truetype/liberation2/LiberationSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
)

def render(background, output, lines):
    lines = [line.strip() for line in lines]
    if len(lines) != 2 or any(not line or line != line.upper() for line in lines):
        raise ValueError("Provide two uppercase lines; keep the card and typography fixed.")
    if not 2 <= sum(len(line.split()) for line in lines) <= 4:
        raise ValueError("Use 2–4 recognizable words.")
    font_path = os.environ.get("DUDE_THUMBNAIL_FONT") or next(
        (p for p in FONT_LOCATIONS if Path(p).is_file()), None
    )
    if not font_path or Path(font_path).name != "LiberationSans-Bold.ttf":
        raise RuntimeError("Liberation Sans Bold is required; do not substitute a font.")
    font = ImageFont.truetype(font_path, FONT_SIZE)
    if any(font.getlength(line) > 864 for line in lines):
        raise ValueError("Title exceeds the fixed text box. Shorten it; don't shrink the font.")
    with Image.open(background) as raw:
        art = ImageOps.exif_transpose(raw).convert("RGB")
    if min(art.width / art.height / (9 / 16), (9 / 16) / (art.width / art.height)) < .95:
        raise ValueError("Artwork would require more than 5% crop; use vertical full-bleed art.")
    im = ImageOps.fit(art, SIZE, Image.Resampling.LANCZOS)
    draw = ImageDraw.Draw(im)
    draw.rectangle(CARD, fill=FILL, outline=INK, width=BORDER)
    for line, cy in zip(lines, LINE_CENTERS):
        l, t, r, b = font.getbbox(line)
        draw.text((540 - (l + r) / 2, cy - (t + b) / 2), line, font=font, fill=INK)
    im.save(output)

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("artwork")
    parser.add_argument("output")
    parser.add_argument("first_line")
    parser.add_argument("second_line")
    args = parser.parse_args()
    render(args.artwork, args.output, [args.first_line, args.second_line])

"""Typeset manifest thumbnail titles over locally selected backgrounds."""
import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

WORKSPACE = Path(__file__).resolve().parents[1]
FONT_PATHS = [Path(r"C:\Windows\Fonts\ariblk.ttf"), Path(r"C:\Windows\Fonts\arialbd.ttf")]
WIDTH, HEIGHT = 1080, 1920
PAPER, INK = (250, 246, 236), (28, 26, 22)
MARGIN = 70
TITLE_INSET = 28
T001_TITLE_TOP = 420
T001_BACKGROUND_SCALE = 0.88


def workspace_path(path: str | Path) -> Path:
    path = Path(path)
    resolved = (path if path.is_absolute() else WORKSPACE / path).resolve()
    if not resolved.is_relative_to(WORKSPACE.resolve()):
        raise ValueError(f"path is outside this video's workspace: {path}")
    return resolved


def title_for(thumbnail_id: str) -> str:
    manifest = json.loads((WORKSPACE / "manifest/video.json").read_text(encoding="utf-8"))
    title = next((item["title_text"] for item in manifest["thumbnails"]
                  if item["id"] == thumbnail_id), None)
    if title is None:
        raise ValueError(f"thumbnail id is not in manifest: {thumbnail_id}")
    if not 3 <= len(title.split()) <= 6:
        raise ValueError(f"thumbnail title must contain 3-6 words: {title!r}")
    return title


def fit_title(title: str):
    words = title.split()
    for font_path in FONT_PATHS:
        if not font_path.is_file():
            continue
        for size in range(124, 59, -2):
            font = ImageFont.truetype(str(font_path), size)
            splits = sorted(range(1, len(words)),
                            key=lambda split: (abs(len(words) - 2 * split), -split))
            for split in splits:
                lines = [" ".join(words[:split]), " ".join(words[split:])]
                if all(font.getlength(line) <= WIDTH - 2 * (MARGIN + TITLE_INSET)
                       for line in lines):
                    return font, lines
    raise FileNotFoundError("No installed Windows bold font can fit the manifest title")


def typeset(thumbnail_id: str, background: str | Path, output: str | Path) -> dict:
    background = workspace_path(background)
    output = workspace_path(output)
    if not background.is_file():
        raise FileNotFoundError(background)
    if output.exists():
        raise FileExistsError(output)

    title = title_for(thumbnail_id)
    font, lines = fit_title(title)
    with Image.open(background) as source:
        source = source.convert("RGB")
        scale = min(WIDTH / source.width, HEIGHT / source.height)
        if thumbnail_id == "T001":
            scale *= T001_BACKGROUND_SCALE
        size = (round(source.width * scale), round(source.height * scale))
        source = source.resize(size, Image.Resampling.LANCZOS)
        image = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
        image.paste(source, ((WIDTH - size[0]) // 2, (HEIGHT - size[1]) // 2))

    draw = ImageDraw.Draw(image)
    line_height = max(font.getbbox(line)[3] - font.getbbox(line)[1] for line in lines)
    gap = 10
    box_height = line_height * len(lines) + gap * (len(lines) - 1) + 44
    left, top = MARGIN, MARGIN
    if thumbnail_id == "T001":
        top = T001_TITLE_TOP
    elif thumbnail_id == "T002":
        top = HEIGHT - MARGIN - box_height
    right = WIDTH - MARGIN
    draw.rounded_rectangle((left, top, right, top + box_height), radius=16,
                           fill=PAPER, outline=(104, 91, 69), width=2)
    y = top + 22
    for line in lines:
        draw.text((WIDTH // 2, y), line, font=font, fill=INK, anchor="mt")
        y += line_height + gap

    output.parent.mkdir(parents=True, exist_ok=True)
    image.save(output, format="PNG")
    with Image.open(output) as saved:
        assert saved.size == (WIDTH, HEIGHT) and saved.mode == "RGB"
    return {"thumbnail_id": thumbnail_id, "title": title, "lines": lines,
            "background": str(background), "output": str(output), "font": font.path,
            "title_bounds": (left, top, right, top + box_height)}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("thumbnail_id", choices=("T001", "T002"))
    parser.add_argument("background", help="workspace-relative or absolute selected candidate")
    parser.add_argument("output", help="new workspace-relative or absolute PNG path")
    args = parser.parse_args()
    print(json.dumps(typeset(args.thumbnail_id, args.background, args.output), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

#!/usr/bin/env python3
"""Build a 3x2 before/after contact sheet for README."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).parent.parent
BEFORE = ROOT / "samples" / "before"
AFTER = ROOT / "samples" / "after"
OUT = ROOT / "samples" / "contact_sheet.jpg"

PAIRS = [("gear.jpg", "lightbulb"), ("motor.jpg", "wrench pair"), ("tool.jpg", "tool board")]
CELL_W, CELL_H = 480, 320
PAD = 24
LABEL_H = 32

def fit(img: Image.Image) -> Image.Image:
    img.thumbnail((CELL_W, CELL_H), Image.LANCZOS)
    canvas = Image.new("RGB", (CELL_W, CELL_H), (240, 240, 240))
    canvas.paste(img, ((CELL_W - img.width) // 2, (CELL_H - img.height) // 2))
    return canvas

def main() -> None:
    cols = 2
    rows = len(PAIRS)
    sheet_w = cols * CELL_W + (cols + 1) * PAD
    sheet_h = rows * (CELL_H + LABEL_H) + (rows + 1) * PAD + 40
    sheet = Image.new("RGB", (sheet_w, sheet_h), (255, 255, 255))
    draw = ImageDraw.Draw(sheet)
    try:
        font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 20)
        small = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 14)
    except Exception:
        font = small = ImageFont.load_default()

    draw.text((PAD, 10), "before  ->  after  (BiRefNet + composite + enhance)",
              fill=(40, 40, 40), font=font)

    for r, (fname, label) in enumerate(PAIRS):
        before_img = fit(Image.open(BEFORE / fname).convert("RGB"))
        after_img = fit(Image.open(AFTER / fname).convert("RGB"))
        y = 40 + PAD + r * (CELL_H + LABEL_H + PAD)
        sheet.paste(before_img, (PAD, y))
        sheet.paste(after_img, (PAD * 2 + CELL_W, y))
        draw.text((PAD, y + CELL_H + 6), f"before — {label}", fill=(80, 80, 80), font=small)
        draw.text((PAD * 2 + CELL_W, y + CELL_H + 6), f"after — {label}", fill=(80, 80, 80), font=small)

    sheet.save(OUT, quality=92, optimize=True)
    print(f"wrote {OUT}")

if __name__ == "__main__":
    main()

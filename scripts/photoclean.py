#!/usr/bin/env python3
"""photoclean — batch product-photo cleaner for e-commerce catalogs.

For each image in INPUT_DIR:
  1. Remove background with BiRefNet (transparent-background lib)
  2. Composite onto pure white #FFFFFF
  3. Light enhance: unsharp mask + 1.05x contrast
  4. Write to OUTPUT_DIR with same filename
  5. Append per-image timing + alpha-edge sharpness score to log.json

Designed for batch (no manual work per image). Skips files already present
in OUTPUT_DIR for resumable runs.

Usage:
    python photoclean.py INPUT_DIR OUTPUT_DIR
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter
from transparent_background import Remover

EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".bmp"}


def alpha_edge_score(alpha: np.ndarray) -> float:
    """Sharpness of the alpha edge — higher = cleaner cutout, lower = soft/fuzzy.

    Computes mean gradient magnitude on transition pixels (10 < a < 245).
    """
    a = alpha.astype(np.float32)
    gx = np.abs(np.diff(a, axis=1, prepend=a[:, :1]))
    gy = np.abs(np.diff(a, axis=0, prepend=a[:1, :]))
    grad = (gx + gy) / 2.0
    transition = (a > 10) & (a < 245)
    if transition.sum() == 0:
        return 1.0
    return float(grad[transition].mean() / 255.0)


def composite_white(rgba: Image.Image) -> Image.Image:
    bg = Image.new("RGB", rgba.size, (255, 255, 255))
    bg.paste(rgba, mask=rgba.split()[-1])
    return bg


def enhance(img: Image.Image) -> Image.Image:
    img = img.filter(ImageFilter.UnsharpMask(radius=1.2, percent=120, threshold=2))
    img = ImageEnhance.Contrast(img).enhance(1.05)
    return img


def process_one(path: Path, out_path: Path, remover: Remover) -> dict:
    t0 = time.perf_counter()
    src = Image.open(path).convert("RGB")
    cutout = remover.process(src, type="rgba")
    alpha = np.asarray(cutout)[:, :, 3]
    edge = alpha_edge_score(alpha)
    composed = composite_white(cutout)
    final = enhance(composed)
    final.save(out_path, quality=95, optimize=True)
    return {
        "file": path.name,
        "input_size": src.size,
        "output_size": final.size,
        "edge_sharpness": round(edge, 4),
        "needs_review": edge < 0.05,
        "elapsed_sec": round(time.perf_counter() - t0, 2),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("input_dir", type=Path)
    ap.add_argument("output_dir", type=Path)
    ap.add_argument("--mode", default="base", choices=["base", "fast"],
                    help="BiRefNet variant. base = SOTA quality, fast = ~3x faster")
    args = ap.parse_args()

    if not args.input_dir.is_dir():
        print(f"input_dir not found: {args.input_dir}", file=sys.stderr)
        return 1
    args.output_dir.mkdir(parents=True, exist_ok=True)

    images = sorted(p for p in args.input_dir.iterdir() if p.suffix.lower() in EXTENSIONS)
    if not images:
        print(f"no images in {args.input_dir}", file=sys.stderr)
        return 1

    print(f"loading BiRefNet ({args.mode})...", flush=True)
    remover = Remover(mode=args.mode)

    log = []
    for i, path in enumerate(images, 1):
        out = args.output_dir / (path.stem + ".jpg")
        if out.exists():
            print(f"[{i}/{len(images)}] skip (exists): {path.name}")
            continue
        try:
            result = process_one(path, out, remover)
            log.append(result)
            tag = " [REVIEW]" if result["needs_review"] else ""
            print(f"[{i}/{len(images)}] {path.name} "
                  f"edge={result['edge_sharpness']:.3f} "
                  f"{result['elapsed_sec']}s{tag}")
        except Exception as e:
            log.append({"file": path.name, "error": str(e)})
            print(f"[{i}/{len(images)}] FAIL {path.name}: {e}", file=sys.stderr)

    (args.output_dir / "log.json").write_text(json.dumps(log, indent=2))
    review_count = sum(1 for r in log if r.get("needs_review"))
    print(f"\ndone. {len(log)} processed, {review_count} flagged for review.")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env python3
"""
Post-process SeedVR2 results by blending each original input image with its matching
SeedVR2 output image.

What it does for each matching pair:
1. Loads the original input image.
2. Resizes it so the longest side is 2048 px.
3. Loads the matching SeedVR2 output image.
4. Resizes/crops the SeedVR2 image to exactly match the resized input dimensions.
5. Overlays the SeedVR2 image on top of the resized input at 75% opacity.
6. Saves the blended result.

Typical usage:
  python seedvr2_overlay_blend.py "C:\\Apps\\SeedVR2Batch\\Input" ^
      "C:\\Apps\\SeedVR2Batch\\Output" ^
      "C:\\Apps\\SeedVR2Batch\\Blended"

Defaults assume the first batch script used suffix "_upscaled".

Examples:
  python seedvr2_overlay_blend.py input output blended
  python seedvr2_overlay_blend.py input output blended --opacity 0.75 --longest-side 2048
  python seedvr2_overlay_blend.py input output blended --recursive --overwrite
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Iterable

from PIL import Image, ImageOps

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Blend resized input images with matching SeedVR2 outputs."
    )
    parser.add_argument("input_dir", help="Directory containing the original input images.")
    parser.add_argument("seedvr2_output_dir", help="Directory containing SeedVR2 output images.")
    parser.add_argument("blended_output_dir", help="Directory to save blended images.")

    parser.add_argument(
        "--longest-side",
        type=int,
        default=2048,
        help="Resize the original input so its longest side is this many pixels. Default: 2048",
    )
    parser.add_argument(
        "--opacity",
        type=float,
        default=0.75,
        help="Opacity of the SeedVR2 image over the resized original, from 0.0 to 1.0. Default: 0.75",
    )
    parser.add_argument(
        "--seedvr2-suffix",
        default="_upscaled",
        help="Suffix used by SeedVR2 outputs before .png. Default: _upscaled",
    )
    parser.add_argument(
        "--output-suffix",
        default="_blend",
        help="Suffix for the saved blended output. Default: _blend",
    )
    parser.add_argument(
        "--output-format",
        default="jpg",
        choices=["png", "jpg", "jpeg", "webp"],
        help="Output format for blended images. Default: jpg",
    )
    parser.add_argument(
        "--jpg-quality",
        type=int,
        default=95,
        help="JPEG quality if using jpg/jpeg output. Default: 95",
    )
    parser.add_argument("--recursive", action="store_true", help="Process images in subfolders too.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing blended outputs.")
    parser.add_argument("--resize", action="store_true", help="Resize images.")
    return parser.parse_args()


def iter_images(input_dir: Path, recursive: bool) -> list[Path]:
    globber: Iterable[Path] = input_dir.rglob("*") if recursive else input_dir.iterdir()
    return sorted(
        p for p in globber
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def resize_longest_side(img: Image.Image, longest_side: int) -> Image.Image:
    w, h = img.size
    current_longest = max(w, h)
    if current_longest == longest_side:
        return img.copy()
    scale = longest_side / current_longest
    new_w = max(1, round(w * scale))
    new_h = max(1, round(h * scale))
    return img.resize((new_w, new_h), Image.Resampling.LANCZOS)


def build_seedvr2_output_path(
    input_image: Path,
    input_root: Path,
    seedvr2_output_root: Path,
    seedvr2_suffix: str,
) -> Path:
    # Match the naming used by seedvr2_batch_images.py:
    # rel.with_suffix("").as_posix().replace("/", "__") + f"{suffix}.png"
    rel = input_image.relative_to(input_root)
    output_name = rel.with_suffix("").as_posix().replace("/", "__") + f"{seedvr2_suffix}.png"
    return seedvr2_output_root / output_name


def build_blend_output_path(
    input_image: Path,
    blended_output_root: Path,
    output_suffix: str,
    output_format: str,
    recursive: bool,
    input_root: Path,
) -> Path:
    ext = ".jpg" if output_format == "jpeg" else f".{output_format}"
    if recursive:
        rel = input_image.relative_to(input_root)
        out_path = blended_output_root / rel.parent / f"{rel.stem}{output_suffix}{ext}"
    else:
        out_path = blended_output_root / f"{input_image.stem}{output_suffix}{ext}"
    return out_path


def main() -> int:
    args = parse_args()

    if not (0.0 <= args.opacity <= 1.0):
        raise ValueError("--opacity must be between 0.0 and 1.0")

    input_dir = Path(args.input_dir).resolve()
    seedvr2_output_dir = Path(args.seedvr2_output_dir).resolve()
    blended_output_dir = Path(args.blended_output_dir).resolve()

    if not input_dir.is_dir():
        raise NotADirectoryError(f"Input directory not found: {input_dir}")
    if not seedvr2_output_dir.is_dir():
        raise NotADirectoryError(f"SeedVR2 output directory not found: {seedvr2_output_dir}")

    blended_output_dir.mkdir(parents=True, exist_ok=True)

    images = iter_images(input_dir, args.recursive)
    if not images:
        print(f"No images found in: {input_dir}")
        return 1

    processed = 0
    skipped = 0
    missing = 0
    failed = 0

    for idx, input_path in enumerate(images, 1):
        seedvr2_path = build_seedvr2_output_path(
            input_image=input_path,
            input_root=input_dir,
            seedvr2_output_root=seedvr2_output_dir,
            seedvr2_suffix=args.seedvr2_suffix,
        )

        blend_output_path = build_blend_output_path(
            input_image=input_path,
            blended_output_root=blended_output_dir,
            output_suffix=args.output_suffix,
            output_format=args.output_format,
            recursive=args.recursive,
            input_root=input_dir,
        )

        if not seedvr2_path.exists():
            print(f"[{idx}/{len(images)}] MISSING match: {input_path.name} -> {seedvr2_path.name}")
            missing += 1
            continue

        if blend_output_path.exists() and not args.overwrite:
            print(f"[{idx}/{len(images)}] SKIP existing: {blend_output_path.name}")
            skipped += 1
            continue

        blend_output_path.parent.mkdir(parents=True, exist_ok=True)

        try:
            with Image.open(input_path) as base_im, Image.open(seedvr2_path) as seedvr_im:
                if args.resize:
                    base_rgba = resize_longest_side(ImageOps.exif_transpose(base_im).convert("RGBA"), args.longest_side)
                else:
                    base_rgba = ImageOps.exif_transpose(base_im).convert("RGBA")
                # Ensure SeedVR2 image exactly matches the resized base dimensions.
                # fit() preserves aspect ratio and center-crops if needed.
                overlay_rgba = ImageOps.fit(
                    ImageOps.exif_transpose(seedvr_im).convert("RGBA"),
                    base_rgba.size,
                    method=Image.Resampling.LANCZOS,
                    centering=(0.5, 0.5),
                )

                # Apply requested opacity to overlay.
                alpha = overlay_rgba.getchannel("A")
                alpha = alpha.point(lambda p: round(p * args.opacity))
                overlay_rgba.putalpha(alpha)

                blended = Image.alpha_composite(base_rgba, overlay_rgba)

                # Save in requested format.
                save_format = args.output_format.upper()
                if save_format == "JPG":
                    save_format = "JPEG"

                if save_format in {"JPEG"}:
                    blended = blended.convert("RGB")
                    blended.save(blend_output_path, format=save_format, quality=args.jpg_quality)
                else:
                    blended.save(blend_output_path, format=save_format)

            print(f"[{idx}/{len(images)}] SAVED: {blend_output_path.name} (With opacity: {args.opacity})")
            processed += 1

        except Exception as exc:
            print(f"[{idx}/{len(images)}] ERROC: {input_path.name} -> {exc}")
            failed += 1

    print()
    print("Done.")
    print(f"Processed: {processed}")
    print(f"Skipped:   {skipped}")
    print(f"Missing:   {missing}")
    print(f"Failed:    {failed}")

    return 0 if failed == 0 else 2


if __name__ == "__main__":
    raise SystemExit(main())

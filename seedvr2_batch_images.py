#!/usr/bin/env python3

from __future__ import annotations

import argparse
import gc
import importlib.util
import os
import sys
import time
from pathlib import Path
from types import ModuleType

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Batch upscale images with SeedVR2 without ComfyUI API/server."
    )

    parser.add_argument("input_dir", help="Directory containing input images.")
    parser.add_argument("output_dir", help="Directory for upscaled PNG outputs.")

    parser.add_argument(
        "--seedvr2-dir",
        default=".",
        help=(
            "Path to the SeedVR2 repo/custom-node folder containing inference_cli.py. "
            "Example: ComfyUI\\custom_nodes\\seedvr2_videoupscaler"
        ),
    )
    parser.add_argument(
        "--model-dir",
        default=None,
        help=(
            "Path to the folder containing SeedVR2 model files. "
            "Example: ComfyUI\\models\\SEEDVR2. If omitted, the SeedVR2 code uses its default."
        ),
    )

    # Screenshot-equivalent settings
    parser.add_argument("--dit-model", default="seedvr2_ema_7b_sharp_fp16.safetensors")
    parser.add_argument("--cuda-device", default="0", help="Physical CUDA device to expose, default: 0.")
    parser.add_argument("--resolution", type=int, default=4096)
    parser.add_argument("--max-resolution", type=int, default=4096)
    parser.add_argument("--batch-size", type=int, default=1)
    parser.add_argument("--seed", type=int, default=42)

    parser.add_argument(
        "--color-correction",
        default="lab",
        choices=["lab", "wavelet", "wavelet_adaptive", "hsv", "adain", "none"],
    )
    parser.add_argument("--temporal-overlap", type=int, default=0)
    parser.add_argument("--prepend-frames", type=int, default=0)
    parser.add_argument("--input-noise-scale", type=float, default=0.0)
    parser.add_argument("--latent-noise-scale", type=float, default=0.0)

    parser.add_argument("--dit-offload-device", default="cpu")
    parser.add_argument("--vae-offload-device", default="cpu")
    parser.add_argument("--tensor-offload-device", default="cpu")
    parser.add_argument("--blocks-to-swap", type=int, default=36)
    parser.add_argument("--swap-io-components", action="store_true", default=False)

    parser.add_argument("--attention-mode", default="sdpa")
    parser.add_argument("--vae-encode-tiled", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--vae-encode-tile-size", type=int, default=1024)
    parser.add_argument("--vae-encode-tile-overlap", type=int, default=128)
    parser.add_argument("--vae-decode-tiled", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--vae-decode-tile-size", type=int, default=1024)
    parser.add_argument("--vae-decode-tile-overlap", type=int, default=128)
    parser.add_argument("--tile-debug", default="false", choices=["false", "encode", "decode"])

    # Batch behaviour
    parser.add_argument("--recursive", action="store_true", help="Process images in subfolders too.")
    parser.add_argument("--overwrite", action="store_true", help="Overwrite existing output PNGs.")
    parser.add_argument("--suffix", default="_upscaled", help="Output filename suffix before .png.")
    parser.add_argument(
        "--cache-models",
        action=argparse.BooleanOptionalAction,
        default=True,
        help=(
            "Keep DiT/VAE loaded between images. This is recommended for batch processing. "
            "Use --no-cache-models to mimic cache_model=false exactly."
        ),
    )

    # Performance options, off by default to match the screenshot.
    parser.add_argument("--compile-dit", action="store_true")
    parser.add_argument("--compile-vae", action="store_true")
    parser.add_argument("--compile-backend", default="inductor", choices=["inductor", "cudagraphs"])
    parser.add_argument(
        "--compile-mode",
        default="default",
        choices=["default", "reduce-overhead", "max-autotune", "max-autotune-no-cudagraphs"],
    )
    parser.add_argument("--compile-fullgraph", action="store_true")
    parser.add_argument("--compile-dynamic", action="store_true")
    parser.add_argument("--debug", action="store_true")

    return parser.parse_args()


def iter_images(input_dir: Path, recursive: bool) -> list[Path]:
    globber = input_dir.rglob("*") if recursive else input_dir.iterdir()
    return sorted(
        p for p in globber
        if p.is_file() and p.suffix.lower() in IMAGE_EXTS
    )


def import_seedvr2(seedvr2_dir: Path) -> ModuleType:
    inference_cli = seedvr2_dir / "inference_cli.py"
    if not inference_cli.exists():
        raise FileNotFoundError(
            f"Could not find inference_cli.py at: {inference_cli}\n"
            "Point --seedvr2-dir at the ComfyUI-SeedVR2_VideoUpscaler folder."
        )

    # The SeedVR2 code imports from ./src, so its root must be importable.
    sys.path.insert(0, str(seedvr2_dir))

    # Avoid letting inference_cli.py parse this wrapper's command line during import.
    saved_argv = sys.argv[:]
    sys.argv = [sys.argv[0]]
    try:
        spec = importlib.util.spec_from_file_location("seedvr2_inference_cli", inference_cli)
        if spec is None or spec.loader is None:
            raise RuntimeError(f"Could not load import spec for {inference_cli}")
        module = importlib.util.module_from_spec(spec)
        sys.modules["seedvr2_inference_cli"] = module
        spec.loader.exec_module(module)
        return module
    finally:
        sys.argv = saved_argv


def build_seedvr2_namespace(args: argparse.Namespace) -> argparse.Namespace:
    # These field names intentionally match inference_cli.py's argparse fields.
    return argparse.Namespace(
        input=str(Path(args.input_dir).resolve()),
        output=str(Path(args.output_dir).resolve()),
        output_format="png",
        video_backend="opencv",
        use_10bit=False,
        model_dir=str(Path(args.model_dir).resolve()) if args.model_dir else None,

        dit_model=args.dit_model,

        resolution=args.resolution,
        max_resolution=args.max_resolution,
        batch_size=args.batch_size,
        uniform_batch_size=False,
        seed=args.seed,
        skip_first_frames=0,
        load_cap=0,
        chunk_size=0,
        prepend_frames=args.prepend_frames,
        temporal_overlap=args.temporal_overlap,

        color_correction=args.color_correction,
        input_noise_scale=args.input_noise_scale,
        latent_noise_scale=args.latent_noise_scale,

        cuda_device="0",  # We expose the chosen physical GPU as cuda:0 before importing torch.
        dit_offload_device=args.dit_offload_device,
        vae_offload_device=args.vae_offload_device,
        tensor_offload_device=args.tensor_offload_device,

        blocks_to_swap=args.blocks_to_swap,
        swap_io_components=args.swap_io_components,

        vae_encode_tiled=args.vae_encode_tiled,
        vae_encode_tile_size=args.vae_encode_tile_size,
        vae_encode_tile_overlap=args.vae_encode_tile_overlap,
        vae_decode_tiled=args.vae_decode_tiled,
        vae_decode_tile_size=args.vae_decode_tile_size,
        vae_decode_tile_overlap=args.vae_decode_tile_overlap,
        tile_debug=args.tile_debug,

        attention_mode=args.attention_mode,

        compile_dit=args.compile_dit,
        compile_vae=args.compile_vae,
        compile_backend=args.compile_backend,
        compile_mode=args.compile_mode,
        compile_fullgraph=args.compile_fullgraph,
        compile_dynamic=args.compile_dynamic,
        compile_dynamo_cache_size_limit=64,
        compile_dynamo_recompile_limit=128,

        cache_dit=args.cache_models,
        cache_vae=args.cache_models,

        debug=args.debug,
    )


def main() -> int:
    args = parse_args()

    input_dir = Path(args.input_dir).resolve()
    output_dir = Path(args.output_dir).resolve()
    seedvr2_dir = Path(args.seedvr2_dir).resolve()

    if not input_dir.exists() or not input_dir.is_dir():
        raise NotADirectoryError(f"Input directory does not exist: {input_dir}")

    images = iter_images(input_dir, args.recursive)
    if not images:
        print(f"No supported images found in: {input_dir}")
        return 1

    output_dir.mkdir(parents=True, exist_ok=True)

    # Set before importing torch via SeedVR2.
    if args.cuda_device and args.cuda_device.lower() not in {"none", "cpu"}:
        if "," in args.cuda_device:
            raise ValueError("This wrapper is intended for single-GPU image batching. Use one CUDA device, e.g. --cuda-device 0.")
        os.environ["CUDA_VISIBLE_DEVICES"] = args.cuda_device

    os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "backend:cudaMallocAsync")

    seedvr2 = import_seedvr2(seedvr2_dir)
    seedvr2.debug.enabled = args.debug

    sv2_args = build_seedvr2_namespace(args)

    if sv2_args.vae_encode_tiled and sv2_args.vae_encode_tile_overlap >= sv2_args.vae_encode_tile_size:
        raise ValueError("VAE encode tile overlap must be smaller than tile size.")
    if sv2_args.vae_decode_tiled and sv2_args.vae_decode_tile_overlap >= sv2_args.vae_decode_tile_size:
        raise ValueError("VAE decode tile overlap must be smaller than tile size.")

    print(f"Found {len(images)} image(s).")
    print(f"SeedVR2 dir: {seedvr2_dir}")
    print(f"Output dir:  {output_dir}")
    print(f"Model:       {args.dit_model}")
    print(f"Resolution:  {args.resolution}, max edge: {args.max_resolution}")
    print(f"CUDA device: physical {args.cuda_device} exposed as cuda:0")
    print()

    # Download or validate model files once.
    ok = seedvr2.download_weight(
        dit_model=sv2_args.dit_model,
        vae_model=seedvr2.DEFAULT_VAE,
        model_dir=sv2_args.model_dir,
        debug=seedvr2.debug,
    )
    if not ok:
        raise RuntimeError("SeedVR2 model download/validation failed. Check the console output above.")

    # Keep the models alive across the whole folder when requested.
    runner_cache = {} if args.cache_models else None
    device_list = ["0"]

    start = time.time()
    done = 0
    skipped = 0
    failed: list[tuple[Path, str]] = []

    for idx, image_path in enumerate(images, 1):
        rel = image_path.relative_to(input_dir) if args.recursive else Path(image_path.name)
        out_name = rel.with_suffix("").as_posix().replace("/", "__") + f"{args.suffix}.png"
        out_path = output_dir / out_name

        if out_path.exists() and not args.overwrite:
            print(f"[{idx}/{len(images)}] SKIP existing: {out_path.name}")
            skipped += 1
            continue

        print(f"[{idx}/{len(images)}] Upscaling: {image_path.name}")
        try:
            seedvr2.process_single_file(
                input_path=str(image_path),
                args=sv2_args,
                device_list=device_list,
                output_path=str(out_path),
                format_auto_detected=False,
                runner_cache=runner_cache,
            )
            done += 1
        except Exception as exc:
            failed.append((image_path, str(exc)))
            print(f"  ERROR: {exc}")
        finally:
            gc.collect()

    # Final cleanup. Do not do this between images when cache_models=True.
    try:
        seedvr2.clear_memory(debug=seedvr2.debug, deep=True, force=True, timer_name="final_cleanup")
    except Exception:
        pass

    elapsed = time.time() - start
    print()
    print(f"Complete. Upscaled: {done}, skipped: {skipped}, failed: {len(failed)}, elapsed: {elapsed:.1f}s")

    if failed:
        print("\nFailures:")
        for path, err in failed:
            print(f"  - {path}: {err}")
        return 2

    return 0


if __name__ == "__main__":
    raise SystemExit(main())

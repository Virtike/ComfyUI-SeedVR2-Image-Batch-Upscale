# SeedVR2 Batch Image Upscaler

Simple Windows scripts for batch upscaling images with SeedVR2 using the Python environment included with ComfyUI.

This runs SeedVR2 **directly** from its ComfyUI custom node installation, so you do **not** need to start the ComfyUI server or create a workflow.

## Requirements

- Windows
- ComfyUI installed
- **ComfyUI-SeedVR2_VideoUpscaler** installed in ComfyUI
- SeedVR2 model files installed/downloaded
- NVIDIA GPU with enough VRAM for your chosen settings (tested/used personally with a RTX 3090 24GB)

The supplied `.bat` files assume the portable ComfyUI installation and use its `python_embeded\python.exe`.

## Files

- `seedvr2_batch_images.py` — batch processes images through SeedVR2
- `seedvr2_overlay_blend.py` — optional post-processing to blend the SeedVR2 result with the original image
- `1. run.bat` — normal batch upscale settings
- `1. run_lessconservative.bat` — higher-VRAM settings with larger VAE tiles and less model swapping
- `2. postprocess.bat` — blend results with the originals and resize to a chosen longest-side resolution
- `2. postprocess (dontresize).bat` — blend results with the originals without resizing the originals first

## Setup

Edit the paths inside the `.bat` files to match your system.

For example:

```bat
"C:\Apps\ComfyUI_windows_portable\python_embeded\python.exe"
```

SeedVR2 custom node path:

```text
C:\Apps\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-SeedVR2_VideoUpscaler
```

SeedVR2 model path:

```text
C:\Apps\ComfyUI_windows_portable\ComfyUI\models\SEEDVR2
```

Also update/add the working folders if required - "Input" at a minimum:

```text
Input\
Output\
Blended\
```

Keep the Python scripts and batch files together, or update the script paths in the batch files accordingly.

## Basic Usage

### 1. Add images

Place the images you want to upscale in:

```text
Input\
```

Supported formats include PNG, JPG/JPEG, WebP, BMP and TIFF.

### 2. Run SeedVR2

Run:

```text
1. run.bat
```

Upscaled images will be saved into:

```text
Output\
```

The default output filename is:

```text
originalname_upscaled.png
```

Existing outputs are skipped unless `--overwrite` is used.

### Less conservative settings

You can instead run:

```text
1. run_lessconservative.bat
```

This uses larger VAE tiles and swaps fewer model blocks to CPU. It may run faster, but uses more VRAM.

This batch file also uses `--overwrite`, so existing results will be replaced.

## Optional Post-Processing

SeedVR2 can sometimes change fine detail or texture more than desired. The included post-processing script can blend the upscaled result back over the original image.

### Resize and blend

Run:

```text
2. postprocess.bat
```

Enter:

- **Opacity** — amount of SeedVR2 result to use, from `0.0` to `1.0`
- **Longest Side Size** — output resolution for the longest edge, for example `2048`

Example:

```text
Opacity: 0.75
Longest Side Size: 2048
```

This gives approximately 75% SeedVR2 output + 25% original image.

If unsure about the size prompt, enter `2048` explicitly.

### Blend without resizing

Run:

```text
2. postprocess (dontresize).bat
```

This keeps the original image dimensions and only asks for the SeedVR2 overlay opacity.

Blended images are saved into:

```text
Blended\
```

By default they are saved as high-quality JPEG files with `_blend` added to the filename.

## Useful Command-Line Options

Python scripts can also be run directly if you want to change settings.

Example:

```bat
python seedvr2_batch_images.py Input Output ^
  --seedvr2-dir "C:\Apps\ComfyUI\custom_nodes\ComfyUI-SeedVR2_VideoUpscaler" ^
  --model-dir "C:\Apps\ComfyUI\models\SEEDVR2"
```

Some useful options are:

```text
--resolution 4096
--max-resolution 4096
--blocks-to-swap 36
--vae-encode-tile-size 1024
--vae-decode-tile-size 1024
--overwrite
--recursive
--cuda-device 0
```

Run the script with `--help` to see all available options:

```bat
python seedvr2_batch_images.py --help
```

## Notes

- The first run may need to download or validate SeedVR2 model files.
- VRAM usage depends heavily on tile size and model swapping settings.
- If you run out of VRAM, use the normal `1. run.bat` settings rather than the less-conservative version.
- You do not need to have ComfyUI running while the batch script is processing images.

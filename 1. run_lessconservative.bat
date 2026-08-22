@echo off
"C:\Apps\ComfyUI_windows_portable\python_embeded\python.exe" seedvr2_batch_images.py ^
  "C:\Apps\SeedVR2Batch\Input" ^
  "C:\Apps\SeedVR2Batch\Output" ^
  --seedvr2-dir "C:\Apps\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-SeedVR2_VideoUpscaler" ^
  --model-dir "C:\Apps\ComfyUI_windows_portable\ComfyUI\models\SEEDVR2" ^
  --blocks-to-swap 16 ^
  --vae-encode-tile-size 1536 ^
  --vae-decode-tile-size 1536 ^
  --overwrite
pause
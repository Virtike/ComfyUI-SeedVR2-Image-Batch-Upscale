@echo off

echo (Overlay is opacity of UPSCALED image over original)
set /p opacity="Opacity (Decimal 0.0-1.0)? "
set /p size="Longest Side Size (Default: 2048)? "
if size=="" (
	set size="2048"
)

"C:\Apps\ComfyUI_windows_portable\python_embeded\python.exe" seedvr2_overlay_blend.py ^
  "C:\Apps\SeedVR2Batch\Input" ^
  "C:\Apps\SeedVR2Batch\Output" ^
  "C:\Apps\SeedVR2Batch\Blended" ^
  --resize ^
  --longest-side %size% ^
  --opacity %opacity%
pause
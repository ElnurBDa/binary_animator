Binary Animator — silent explainer generator 
Generates an MP4 (or WebM/GIF fallback) showing conversion steps for:
  1) decimal → binary (value < 128)
  2) binary → decimal (≤ 8 bits)

Outputs:
  - MP4 video (libx264) if ffmpeg/x264 is available; else WebM (vp9); else GIF
  - PNG frames in a subfolder

Dependencies: pillow, imageio, numpy, and ideally ffmpeg on PATH.

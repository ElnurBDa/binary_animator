
#!/usr/bin/env python3
"""
Binary Animator — silent explainer generator 
Generates an MP4 (or WebM/GIF fallback) showing conversion steps for:
  1) decimal → binary (value < 128)
  2) binary → decimal (≤ 8 bits)

Outputs:
  - MP4 video (libx264) if ffmpeg/x264 is available; else WebM (vp9); else GIF
  - PNG frames in a subfolder

Dependencies: pillow, imageio, numpy, and ideally ffmpeg on PATH.
"""

import os, sys, math
from typing import List, Tuple, Optional
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import imageio.v2 as imageio

# ---------- Styling ----------
W, H   = 1280, 720
BG     = (18, 18, 20)
FG     = (240, 240, 250)
ACCENT = (109, 200, 236)   # highlight 1
ACCENT2= (120, 220, 170)   # highlight used
MUTED  = (160, 160, 170)

def get_font(size: int):
    # Try DejaVuSans then fallback
    try:
        return ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", size)
    except Exception:
        return ImageFont.load_default()

TITLE    = get_font(72)
SUBTITLE = get_font(44)
BODY     = get_font(36)
SMALL    = get_font(28)

def base_canvas() -> Image.Image:
    return Image.new("RGB", (W, H), BG)

def measure(draw: ImageDraw.ImageDraw, text: str, font) -> Tuple[int,int]:
    # Pillow 10+ removed textsize; use textbbox when available
    if hasattr(draw, "textbbox"):
        l,t,r,b = draw.textbbox((0,0), text, font=font)
        return int(r-l), int(b-t)
    else:
        return draw.textsize(text, font=font)

def center_text(draw: ImageDraw.ImageDraw, text: str, y: int, font, fill=FG):
    w, h = measure(draw, text, font)
    draw.text(((W - w) // 2, y), text, font=font, fill=fill)

def bullet_list(draw, lines: List[str], y: int, font=BODY, gap=12, left_margin=120, dot_color=ACCENT):
    cur_y = y
    for line in lines:
        draw.ellipse((left_margin-30, cur_y+10, left_margin-10, cur_y+30), fill=dot_color)
        draw.text((left_margin, cur_y), line, font=font, fill=FG)
        cur_y += font.size + gap

def rounded_rect(draw, xy, radius: int, fill):
    try:
        draw.rounded_rectangle(xy, radius=radius, fill=fill)
    except Exception:
        draw.rectangle(xy, fill=fill)

def place_values_row(draw, values: List[int], y: int, highlight_idx: Optional[int]=None, used_idxs: Optional[List[int]]=None):
    n = len(values)
    margin = 80
    box_w = (W - 2*margin) // n
    box_h = 120
    x = margin
    for i, val in enumerate(values):
        color = (60, 60, 70)
        if highlight_idx is not None and i == highlight_idx:
            color = ACCENT
        elif used_idxs and i in used_idxs:
            color = ACCENT2
        rounded_rect(draw, (x, y, x+box_w-10, y+box_h), radius=18, fill=color)
        txt = f"{val}"
        tw, th = measure(draw, txt, BODY)
        draw.text((x + (box_w-10 - tw)//2, y + (box_h - th)//2), txt, font=BODY, fill=(0,0,0) if color!= (60,60,70) else FG)
        x += box_w
    # label 2^k row
    x = margin
    for i in range(n):
        btxt = f"2^{n-1-i}"
        tw, th = measure(draw, btxt, SMALL)
        draw.text((x + (box_w-10 - tw)//2, y + box_h + 10), btxt, font=SMALL, fill=MUTED)
        x += box_w

def binary_row(draw, bits: List[int], y: int, highlight_idx: Optional[int]=None, used_idxs: Optional[List[int]]=None):
    n = len(bits)
    margin = 80
    box_w = (W - 2*margin) // n
    box_h = 90
    x = margin
    for i, bit in enumerate(bits):
        color = (45, 45, 55)
        if highlight_idx is not None and i == highlight_idx:
            color = ACCENT
        elif used_idxs and i in used_idxs:
            color = ACCENT2
        rounded_rect(draw, (x, y, x+box_w-10, y+box_h), radius=18, fill=color)
        txt = f"{bit}"
        tw, th = measure(draw, txt, TITLE)
        draw.text((x + (box_w-10 - tw)//2, y + (box_h - th)//2 - 10), txt, font=TITLE, fill=(0,0,0) if color!= (45,45,55) else FG)
        x += box_w

def make_slide(title: Optional[str]=None, subtitle: Optional[str]=None, bullets: Optional[List[str]]=None, custom_draw=None) -> Image.Image:
    img = base_canvas()
    draw = ImageDraw.Draw(img)
    if title:
        center_text(draw, title, 60, TITLE, fill=FG)
    if subtitle:
        center_text(draw, subtitle, 150, SUBTITLE, fill=MUTED)
    if bullets:
        bullet_list(draw, bullets, 250, font=BODY)
    if custom_draw:
        custom_draw(draw)
    return img

# ---------- Logic: conversions ----------

def values_8bit() -> List[int]:
    return [128,64,32,16,8,4,2,1]

def bits_from_decimal(n: int, width: int=8) -> List[int]:
    if n < 0 or n >= 2**width:
        raise ValueError(f"Number out of range for width {width}")
    bits = [0]*width
    rem = n
    vals = values_8bit()[:width]
    for i,v in enumerate(vals):
        if v <= rem:
            bits[i] = 1
            rem -= v
    return bits

def decimal_from_bits(bits: List[int]) -> int:
    vals = values_8bit()[-len(bits):]  # align right
    return sum(b*v for b,v in zip(bits, vals))

# ---------- Slides builders ----------

def build_slides_dec2bin(n: int, width: int=8) -> List[Image.Image]:
    vals = values_8bit()[:width]
    slides = []
    slides.append(make_slide("Decimal → Binary", f"{n} in {width}-bit"))
    def intro(d):
        center_text(d, f"Place values ({width}-bit)", 210, SUBTITLE)
        place_values_row(d, vals, 320)
    slides.append(make_slide(None, None, None, intro))

    rem = n
    used_idx: List[int] = []
    for idx, v in enumerate(vals):
        def step_draw(d, idx=idx, rem_val=rem, used=used_idx.copy()):
            center_text(d, f"Pick largest value ≤ remainder", 120, SUBTITLE)
            place_values_row(d, vals, 240, highlight_idx=idx, used_idxs=used)
            center_text(d, f"Remainder: {rem_val}", 460, BODY)
        slides.append(make_slide(None, None, None, step_draw))
        if v <= rem:
            used_idx.append(idx)
            rem -= v

    bits = bits_from_decimal(n, width=width)
    def final_draw(d):
        center_text(d, f"Result: {n} = {''.join(map(str,bits))}₂", 120, SUBTITLE)
        binary_row(d, bits, 240, used_idxs=[i for i,b in enumerate(bits) if b==1])
        used_vals = [str(vals[i]) for i,b in enumerate(bits) if b==1]
        center_text(d, "Used: " + " + ".join(used_vals) if used_vals else "Used: 0", 430, BODY)
    slides.append(make_slide(None, None, None, final_draw))
    slides.append(make_slide("Done.", None))
    return slides

def build_slides_bin2dec(bit_str: str) -> List[Image.Image]:
    if not all(c in "01" for c in bit_str):
        raise ValueError("Binary must contain only 0 or 1")
    if len(bit_str) > 8:
        raise ValueError("Maximum 8 bits supported")
    width = 8
    padded = bit_str.zfill(width)
    bits = [int(c) for c in padded]
    slides = []
    slides.append(make_slide("Binary → Decimal", f"{bit_str} (8-bit display)"))
    def intro(d):
        center_text(d, "Bits and place values", 120, SUBTITLE)
        binary_row(d, bits, 220)
        place_values_row(d, values_8bit(), 360)
    slides.append(make_slide(None, None, None, intro))

    running = 0
    used = []
    for i in range(width):
        def step(d, idx=i, run=running, used_idx=used.copy()):
            center_text(d, "Multiply bit × place value, add if bit=1", 100, SUBTITLE)
            binary_row(d, bits, 220, highlight_idx=idx, used_idxs=used_idx)
            place_values_row(d, values_8bit(), 360, highlight_idx=idx, used_idxs=used_idx)
            center_text(d, f"Running total: {run}", 540, BODY)
        slides.append(make_slide(None, None, None, step))
        b = bits[i]
        v = values_8bit()[i]
        if b == 1:
            running += v
            used.append(i)

    total = running
    def final_draw(d):
        center_text(d, f"Result: {bit_str}₂ = {total}", 160, SUBTITLE)
        parts = [str(values_8bit()[i]) for i in range(width) if bits[i]==1]
        if parts:
            center_text(d, " + ".join(parts) + f" = {total}", 260, BODY)
    slides.append(make_slide(None, None, None, final_draw))
    slides.append(make_slide("Done.", None))
    return slides

# ---------- Renderer with fallbacks ----------

def render(slides: List[Image.Image], out_basename: str, total_seconds: float=120.0, fps: int=8, fade_sec: float=0.5, export_png: bool=True) -> str:
    n = len(slides)
    if n == 0:
        raise ValueError("No slides to render")

    hold_sec = (total_seconds - (n-1)*fade_sec) / n
    hold_sec = max(3.5, hold_sec)

    out_dir = os.getcwd()
    if export_png:
        png_dir = os.path.join(out_dir, f"{out_basename}_frames")
        os.makedirs(png_dir, exist_ok=True)
        for i, slide in enumerate(slides):
            slide.save(os.path.join(png_dir, f"slide_{i+1:02d}.png"))

    # Try MP4, then WebM, then GIF
    def try_video(path, codec):
        writer = imageio.get_writer(path, fps=fps, codec=codec)
        try:
            for i, slide in enumerate(slides):
                a = np.array(slide)
                hold_frames = int(round(hold_sec * fps))
                for _ in range(hold_frames):
                    writer.append_data(a)
                if i < n-1:
                    b = np.array(slides[i+1]).astype(np.float32)
                    a_f = a.astype(np.float32)
                    fade_frames = int(round(fade_sec * fps))
                    fade_frames = max(3, fade_frames)
                    for f in range(1, fade_frames+1):
                        alpha = f / (fade_frames+1)
                        blended = (a_f*(1-alpha) + b*alpha).astype(np.uint8)
                        writer.append_data(blended)
            writer.close()
            return path
        except Exception:
            try:
                writer.close()
            except Exception:
                pass
            return ""

    mp4 = try_video(os.path.join(out_dir, f"{out_basename}.mp4"), "libx264")
    if mp4:
        return mp4
    webm = try_video(os.path.join(out_dir, f"{out_basename}.webm"), "libvpx-vp9")
    if webm:
        return webm

    # Fallback GIF
    gif_path = os.path.join(out_dir, f"{out_basename}.gif")
    frames = []
    durations = []
    for i, slide in enumerate(slides):
        frames.append(np.array(slide))
        durations.append(hold_sec)
        if i < n-1:
            a = np.array(slides[i]).astype(np.float32)
            b = np.array(slides[i+1]).astype(np.float32)
            fade_frames = 6
            for f in range(1, fade_frames+1):
                alpha = f / (fade_frames+1)
                blended = (a*(1-alpha) + b*alpha).astype(np.uint8)
                frames.append(blended)
                durations.append(0.5/fade_frames)
    imageio.mimsave(gif_path, frames, duration=durations, loop=0)
    return gif_path

# ---------- CLI / Interactive ----------

def ask(prompt: str, default: Optional[str]=None) -> str:
    sfx = f" [{default}]" if default else ""
    resp = input(prompt + sfx + ": ").strip()
    return resp if resp else (default or "")

def main():
    print("Binary Animator — silent explainer generator (fixed for Pillow 10+)\n")
    print("Choose mode:")
    print("  1) dec2bin  (decimal → binary, value < 128)")
    print("  2) bin2dec  (binary → decimal, up to 8 bits)")
    mode = ask("Enter 1 or 2", "1")
    if mode not in ("1","2"):
        print("Invalid mode."); sys.exit(1)

    if mode == "1":
        sval = ask("Enter decimal value (<128)", "13")
        try:
            n = int(sval)
        except:
            print("Not an integer."); sys.exit(1)
        if not (0 <= n < 128):
            print("Out of range. Must be 0..127."); sys.exit(1)
        slides = build_slides_dec2bin(n, width=8)
        out_base = f"dec2bin_{n}"
    else:
        bstr = ask("Enter binary string (≤8 bits, only 0/1)", "1101")
        if not bstr or any(c not in "01" for c in bstr) or len(bstr) > 8:
            print("Invalid binary input."); sys.exit(1)
        slides = build_slides_bin2dec(bstr)
        out_base = f"bin2dec_{bstr}"

    tsec = ask("Target video length in seconds", "120")
    try:
        tsec = float(tsec)
    except:
        tsec = 120.0

    print("Rendering...")
    path = render(slides, out_base, total_seconds=tsec, fps=8, fade_sec=0.5, export_png=True)
    print(f"Done. Wrote: {path}")
    print(f"Frames folder: {out_base}_frames/")

if __name__ == "__main__":
    main()

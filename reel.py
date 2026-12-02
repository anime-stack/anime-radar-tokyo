"""Turn a post JSON into a seamless-loop Instagram Reel (1080x1920 MP4) + the 4:5 still.

Usage:
    python reel.py post.json out.mp4 [--still out.png] [--seconds 8]

Motion is loop-safe: everything stays readable on every frame.
  - products float gently (sine, different phase per item)
  - a soft light sweep crosses each glass panel
The last frame flows into the first, so the Reel loops without a jump.
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

import render as R

RW, RH = 1080, 1920
FPS = 30
SCALE = 0.88            # post size inside the reel (keeps clear of Reels UI on the right/bottom)
POST_Y = 230            # below the Reels top bar


def sweep_mask(w, h, radius, phase):
    """Diagonal light band across a rounded panel; phase 0..1 (visible during first ~45%)."""
    band = Image.new("L", (w * 3, h), 0)
    bd = ImageDraw.Draw(band)
    bw = max(60, w // 6)
    cx = int(w * 0.2 + phase / 0.45 * (w * 2.6)) if phase < 0.45 else -10 ** 6
    for i in range(bw):
        a = int(46 * math.sin(math.pi * i / bw))
        bd.line([(cx + i, 0), (cx + i - h // 2, h)], fill=a)
    m = band.crop((w, 0, 2 * w, h))
    rm = Image.new("L", (w, h), 0)
    ImageDraw.Draw(rm).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    from PIL import ImageChops
    return ImageChops.multiply(m, rm)


def build(post, out_mp4, still=None, seconds=8):
    tmp = Path(tempfile.mkdtemp())
    layers = []
    base_path = tmp / "base.png"
    R.render(post, base_path, collect=layers)
    base = Image.open(base_path).convert("RGB")
    if still:  # full still (with products) for feed / fallback
        R.render(post, still)

    # 9:16 background: the post itself, blurred and darkened
    bg = base.resize((int(RH * base.width / base.height), RH)).filter(ImageFilter.GaussianBlur(40))
    left = (bg.width - RW) // 2
    bg = bg.crop((left, 0, left + RW, RH))
    bg = Image.blend(bg, Image.new("RGB", (RW, RH), R.NIGHT), 0.45)

    pw, ph = int(base.width * SCALE), int(base.height * SCALE)
    px0 = (RW - pw) // 2
    n = FPS * seconds
    frames = tmp / "f"
    frames.mkdir()
    white = None
    for f in range(n):
        t = f / n
        post_img = base.copy()
        for k, (layer, sh, (x, y), box) in enumerate(layers):
            bw, bh = box[2] - box[0], box[3] - box[1]
            phase = (t + k * 0.13) % 1.0
            m = sweep_mask(bw, bh, 22, phase)
            if white is None or white.size != (bw, bh):
                white = Image.new("RGB", (bw, bh), (255, 255, 255))
            post_img.paste(white, box[:2], m)
            dy = int(round(6 * math.sin(2 * math.pi * (t + k * 0.17))))
            if sh is not None:
                post_img.paste(Image.new("RGB", layer.size, (0, 0, 0)), (x + 6, y + 8 - dy // 2), sh)
            post_img.paste(layer, (x, y + dy), layer)
        frame = bg.copy()
        frame.paste(post_img.resize((pw, ph), Image.LANCZOS), (px0, POST_Y))
        frame.save(frames / f"{f:04d}.png")

    out_mp4 = Path(out_mp4)
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS), "-i", str(frames / "%04d.png"),
           "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
           "-shortest", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "64k", "-movflags", "+faststart", str(out_mp4)]
    subprocess.run(cmd, check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    return out_mp4


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("post")
    ap.add_argument("out")
    ap.add_argument("--still")
    ap.add_argument("--seconds", type=int, default=8)
    a = ap.parse_args()
    try:
        print(build(json.loads(Path(a.post).read_text()), a.out, a.still, a.seconds))
    except R.QAError as e:
        print(f"QA_FAIL: {e}", file=sys.stderr)
        sys.exit(2)

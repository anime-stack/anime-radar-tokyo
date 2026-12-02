"""Anime Radar Tokyo - grid post renderer (Instagram 4:5, 1080x1350).

Usage:
    python render.py post.json out.png

post.json:
{
  "pillar": "drops" | "value" | "discover",
  "kicker": "March 2027 preorders",
  "title": "New One Piece Figures",
  "items": [
    {"image": "work/img1.jpg", "name": "...", "maker": "...",
     "price": "¥15,800", "date": "2027-03",
     "source_url": "https://...", "image_license": "official", "credit": "Good Smile Company"}
  ],
  "footer": "JP retail, tax incl. · checked 2026-12-02"
}

Exit code 2 + "QA_FAIL: ..." on stderr when a quality check fails.
No image is written in that case, so the daily run never drafts a broken post.
"""
import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

W, H = 1080, 1350
FONT_DIR = Path(__file__).parent / "fonts"
F = {
    "display": FONT_DIR / "InterDisplay-Black.otf",
    "bold": FONT_DIR / "Inter-Bold.otf",
    "semi": FONT_DIR / "Inter-SemiBold.otf",
    "reg": FONT_DIR / "Inter-Regular.otf",
}

# Brand: Tokyo night neon (matches profile icon)
NIGHT = (14, 10, 40)
PINK = (255, 60, 170)
CYAN = (0, 224, 255)
YELLOW = (255, 214, 0)
CARD = (255, 255, 255)
INK = (20, 22, 31)
MUTED = (110, 112, 122)
SOFT = (190, 186, 220)

THEMES = {
    "drops": {"accent": PINK, "label": "NEW DROPS"},
    "value": {"accent": CYAN, "label": "BEST VALUE"},
    "discover": {"accent": YELLOW, "label": "DISCOVER"},
}

ALLOWED_LICENSES = {"own-photo", "press-permitted", "licensed-api", "official", "retailer"}
NEEDS_CREDIT = {"official", "retailer"}  # owner decision 2026-12-02: allowed with credit
LAYOUTS = {4: (2, 2), 6: (2, 3), 9: (3, 3)}
HANDLE = "@anime.radar.tokyo"


class QAError(Exception):
    pass


def font(key, size):
    return ImageFont.truetype(str(F[key]), size)


def tw(draw, text, fnt):
    return draw.textlength(text, font=fnt)


def fit_one_line(draw, text, key, max_w, start, minimum):
    size = start
    while size >= minimum:
        f = font(key, size)
        if tw(draw, text, f) <= max_w:
            return f
        size -= 2
    raise QAError(f"title does not fit: {text!r}")


def wrap_two_lines(draw, text, fnt, max_w):
    words, lines, cur = text.split(), [], ""
    for w in words:
        trial = (cur + " " + w).strip()
        if tw(draw, trial, fnt) <= max_w:
            cur = trial
        else:
            if cur:
                lines.append(cur)
            cur = w
    lines.append(cur)
    if len(lines) > 2:
        second = lines[1]
        while second and tw(draw, second + "…", fnt) > max_w:
            second = second[:-1]
        lines = [lines[0], second.rstrip() + "…"]
    return lines


def contain(img, w, h):
    img = ImageOps.exif_transpose(img).convert("RGB")
    img.thumbnail((w, h), Image.LANCZOS)
    canvas = Image.new("RGB", (w, h), CARD)
    canvas.paste(img, ((w - img.width) // 2, (h - img.height) // 2))
    return canvas


def validate(post):
    if post.get("pillar") not in THEMES:
        raise QAError(f"unknown pillar {post.get('pillar')!r}")
    n = len(post["items"])
    if n not in LAYOUTS:
        raise QAError(f"item count {n} not in {sorted(LAYOUTS)}")
    for i, it in enumerate(post["items"]):
        for k in ("image", "name", "price", "source_url", "image_license"):
            if not it.get(k):
                raise QAError(f"item {i}: missing {k}")
        if it["image_license"] not in ALLOWED_LICENSES:
            raise QAError(f"item {i}: image license {it['image_license']!r} not allowed")
        if it["image_license"] in NEEDS_CREDIT and not it.get("credit"):
            raise QAError(f"item {i}: credit required for {it['image_license']}")
        p = Path(it["image"])
        if not p.exists():
            raise QAError(f"item {i}: image file not found: {p}")
        with Image.open(p) as im:
            if min(im.size) < 200:
                raise QAError(f"item {i}: image too small {im.size}")


def neon_text(base, xy, text, fnt, color, anchor="lm", glow=14):
    layer = Image.new("RGB", base.size, (0, 0, 0))
    ImageDraw.Draw(layer).text(xy, text, font=fnt, fill=color, anchor=anchor)
    blur = layer.filter(ImageFilter.GaussianBlur(glow))
    from PIL import ImageChops
    out = ImageChops.add(base, blur)
    ImageDraw.Draw(out).text(xy, text, font=fnt, fill=(255, 255, 255), anchor=anchor)
    return out


def render(post, out):
    validate(post)
    theme = THEMES[post["pillar"]]
    acc = theme["accent"]
    im = Image.new("RGB", (W, H), NIGHT)
    d = ImageDraw.Draw(im)
    M = 48

    # header: neon label + title
    tag = font("bold", 26)
    label = theme["label"]
    lw = tw(d, label, tag)
    d.rounded_rectangle([M, 44, M + lw + 36, 88], radius=22, outline=acc, width=3)
    d.text((M + 18, 66), label, font=tag, fill=acc, anchor="lm")
    if post.get("kicker"):
        d.text((M + lw + 56, 66), post["kicker"].upper(), font=font("semi", 26), fill=SOFT, anchor="lm")
    title = post["title"].upper()
    tf = fit_one_line(d, title, "display", W - 2 * M, 84, 52)
    im = neon_text(im, (M, 180), title, tf, acc)
    d = ImageDraw.Draw(im)
    d.line([M, 252, W - M, 252], fill=acc, width=3)

    cols, rows = LAYOUTS[len(post["items"])]
    gap = 20
    top, bottom = 280, H - 100
    cw = (W - 2 * M - gap * (cols - 1)) // cols
    ch = (bottom - top - gap * (rows - 1)) // rows
    text_h = 118 if cols == 3 else 132
    name_f = font("semi", 22 if cols == 3 else 26)
    meta_f = font("reg", 18 if cols == 3 else 21)
    price_f = font("bold", 26 if cols == 3 else 32)

    for idx, it in enumerate(post["items"]):
        r, c = divmod(idx, cols)
        x = M + c * (cw + gap)
        y = top + r * (ch + gap)
        d.rounded_rectangle([x, y, x + cw, y + ch], radius=18, fill=CARD)
        ih = ch - text_h
        photo = contain(Image.open(it["image"]), cw - 24, ih - 20)
        im.paste(photo, (x + 12, y + 12))
        d.ellipse([x + 14, y + 14, x + 54, y + 54], fill=NIGHT)
        d.text((x + 34, y + 34), str(idx + 1), font=font("bold", 20), fill=acc, anchor="mm")
        pad = 16
        ty = y + ih
        for li, line in enumerate(wrap_two_lines(d, it["name"], name_f, cw - 2 * pad)):
            d.text((x + pad, ty + li * (name_f.size + 4)), line, font=name_f, fill=INK)
        py = y + ch - pad
        d.text((x + pad, py), it["price"], font=price_f, fill=INK, anchor="ls")
        meta = " · ".join(v for v in (it.get("maker"), it.get("date")) if v)
        if meta and tw(d, meta, meta_f) > cw - 2 * pad - tw(d, it["price"], price_f) - 12:
            meta = it.get("date") or ""
        if meta:
            d.text((x + cw - pad, py - 3), meta, font=meta_f, fill=MUTED, anchor="rs")

    credits = sorted({it["credit"] for it in post["items"] if it.get("credit")})
    if credits:
        line = "Images: " + ", ".join(credits)
        cf = font("reg", 16)
        while tw(d, line, cf) > W - 2 * M and len(line) > 10:
            line = line[:-2]
        d.text((M, H - 80), line, font=cf, fill=SOFT, anchor="lm")
    d.text((M, H - 48), post.get("footer", ""), font=font("reg", 20), fill=SOFT, anchor="lm")
    d.text((W - M, H - 48), HANDLE, font=font("bold", 22), fill=acc, anchor="rm")

    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    im.save(out, "PNG", optimize=True)
    return out


if __name__ == "__main__":
    post = json.loads(Path(sys.argv[1]).read_text())
    try:
        print(render(post, sys.argv[2]))
    except QAError as e:
        print(f"QA_FAIL: {e}", file=sys.stderr)
        sys.exit(2)

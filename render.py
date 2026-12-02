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

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont, ImageOps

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


def remove_background(img):
    """Return RGBA cut-out, or None if the background can't be removed cleanly.

    1) rembg (AI cut-out) when installed  2) flood-fill of a plain studio background.
    """
    img = ImageOps.exif_transpose(img)
    if img.mode in ("RGBA", "LA") and img.getextrema()[-1][0] < 250:
        return img.convert("RGBA")  # already transparent
    rgb = img.convert("RGB")
    try:
        from rembg import remove  # optional dependency
        out = remove(rgb)
        # drop faint residual alpha so no ghost box/shadow of the studio background remains
        a = out.getchannel("A").point(lambda v: 0 if v < 24 else v)
        out.putalpha(a)
        if 0.05 < sum(a.point(lambda v: 255 if v > 128 else 0).histogram()[255:]) / (a.width * a.height) < 0.95:
            return out
    except Exception:
        pass
    w, h = rgb.size
    work = rgb.copy()
    SENT = (255, 0, 254)
    step = max(1, min(w, h) // 60)
    seeds = [(x, 0) for x in range(0, w, step)] + [(x, h - 1) for x in range(0, w, step)] + \
            [(0, y) for y in range(0, h, step)] + [(w - 1, y) for y in range(0, h, step)]
    for s in seeds:
        if work.getpixel(s) != SENT:
            ImageDraw.floodfill(work, s, SENT, thresh=28)
    bg = Image.new("RGB", (w, h), SENT)
    diff = ImageChops.difference(work, bg).convert("L")
    alpha = diff.point(lambda v: 255 if v > 8 else 0)
    kept = alpha.histogram()[255] / (w * h)
    if not 0.05 < kept < 0.95:
        return None
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def product_layer(path, w, h):
    """Cut-out product scaled to fit w x h (RGBA). Falls back to a rounded photo."""
    src = Image.open(path)
    cut = remove_background(src)
    if cut is not None:
        bbox = cut.getchannel("A").point(lambda v: 255 if v > 20 else 0).getbbox()
        if bbox:
            cut = cut.crop(bbox)
        cut.thumbnail((w, h), Image.LANCZOS)
        return cut, True
    photo = ImageOps.exif_transpose(src).convert("RGB")
    photo.thumbnail((w, h), Image.LANCZOS)
    mask = Image.new("L", photo.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, photo.width, photo.height], radius=16, fill=255)
    photo = photo.convert("RGBA")
    photo.putalpha(mask)
    return photo, False


def validate(post):
    if post.get("pillar") not in THEMES:
        raise QAError(f"unknown pillar {post.get('pillar')!r}")
    n = len(post["items"])
    if n not in LAYOUTS:
        raise QAError(f"item count {n} not in {sorted(LAYOUTS)}")
    if n == 9 and post.get("purpose") != "overview":
        raise QAError("9 items is only for overview posts (set purpose: overview); use 4 or 6 to showcase products")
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
    # soft colour blobs behind the glass panels
    blobs = Image.new("RGB", (W, H), NIGHT)
    bd = ImageDraw.Draw(blobs)
    for (cx, cy, r, col) in [(180, 520, 330, acc), (930, 860, 360, (110, 60, 220)),
                             (300, 1180, 300, (0, 120, 200)), (900, 380, 260, (150, 40, 160))]:
        bd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    blobs = blobs.filter(ImageFilter.GaussianBlur(160))
    im = Image.blend(im, blobs, 0.55)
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
    d.line([M, 250, W - M, 250], fill=acc, width=3)

    cols, rows = LAYOUTS[len(post["items"])]
    gap = 16
    top, bottom = 276, H - 96
    cw = (W - 2 * M - gap * (cols - 1)) // cols
    ch = (bottom - top - gap * (rows - 1)) // rows
    PANEL = (30, 24, 66)
    side = cols == 2 and rows == 3          # 6 items: text beside the product
    price_f = font("display", 46 if cols == 2 else 34)
    name_f = font("semi", 22 if cols == 2 else 19)
    badge_f = font("bold", 16)

    for idx, it in enumerate(post["items"]):
        r, c = divmod(idx, cols)
        x = M + c * (cw + gap)
        y = top + r * (ch + gap)
        # glass panel: blurred backdrop + white frost + thin light border
        box = (x, y, x + cw, y + ch)
        frost = im.crop(box).filter(ImageFilter.GaussianBlur(24))
        frost = Image.blend(frost, Image.new("RGB", frost.size, (255, 255, 255)), 0.10)
        rmask = Image.new("L", (cw, ch), 0)
        ImageDraw.Draw(rmask).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=22, fill=255)
        im.paste(frost, box[:2], rmask)
        hl = Image.new("L", (cw, ch), 0)   # top highlight
        ImageDraw.Draw(hl).rounded_rectangle([0, 0, cw - 1, ch // 2], radius=22, fill=22)
        hl = Image.composite(hl, Image.new("L", (cw, ch), 0), rmask).filter(ImageFilter.GaussianBlur(6))
        im.paste(Image.new("RGB", (cw, ch), (255, 255, 255)), box[:2], hl)
        border = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
        ImageDraw.Draw(border).rounded_rectangle([0, 0, cw - 1, ch - 1], radius=22,
                                                 outline=(255, 255, 255, 70), width=2)
        im.paste(border, box[:2], border)
        d = ImageDraw.Draw(im)
        pad = 14
        if side:
            iw, ih = int(cw * 0.56), ch - 2 * pad
            ix, iy = x + pad, y + pad
            tx, tw_max = ix + iw + 12, x + cw - pad - (ix + iw + 12)
        else:
            text_h = 118 if cols == 2 else 92
            iw, ih = cw - 2 * pad, ch - text_h - pad
            ix, iy = x + pad, y + pad
            tx, tw_max = x + pad + 4, cw - 2 * pad - 8
        layer, cut = product_layer(it["image"], iw, ih)
        px = ix + (iw - layer.width) // 2
        py = iy + (ih - layer.height) // 2 if side else iy + ih - layer.height
        if cut:
            shadow = Image.new("RGBA", layer.size, (0, 0, 0, 0))
            shadow.putalpha(layer.getchannel("A").point(lambda v: v // 2))
            im.paste(Image.new("RGB", layer.size, (0, 0, 0)), (px + 6, py + 8),
                     shadow.getchannel("A").filter(ImageFilter.GaussianBlur(8)))
        im.paste(layer, (px, py), layer)
        d = ImageDraw.Draw(im)
        if it.get("badge"):
            b = it["badge"].upper()
            bw = tw(d, b, badge_f)
            d.rounded_rectangle([x + pad, y + pad, x + pad + bw + 20, y + pad + 28], radius=14, fill=acc)
            d.text((x + pad + 10, y + pad + 14), b, font=badge_f, fill=NIGHT, anchor="lm")
        pf = price_f
        while tw(d, it["price"], pf) > tw_max and pf.size > 22:
            pf = font("display", pf.size - 2)
        if side:
            ty = y + ch // 2 - 40
            d.text((tx, ty), it["price"], font=pf, fill=acc, anchor="ls")
            lines = wrap_two_lines(d, it["name"], name_f, tw_max)
            for li, line in enumerate(lines):
                d.text((tx, ty + 14 + li * (name_f.size + 6)), line, font=name_f, fill=(235, 232, 250), anchor="lt")
        else:
            ty = y + ch - (118 if cols == 2 else 92) + 4
            d.text((tx, ty + price_f.size), it["price"], font=pf, fill=acc, anchor="ls")
            lines = wrap_two_lines(d, it["name"], name_f, tw_max)
            if cols == 3:
                lines = lines[:1] if len(lines) == 1 else [lines[0].rstrip() + "…"] if tw(d, lines[0] + "…", name_f) <= tw_max else lines[:1]
            for li, line in enumerate(lines):
                d.text((tx, ty + price_f.size + 10 + li * (name_f.size + 4)), line, font=name_f, fill=(235, 232, 250), anchor="lt")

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

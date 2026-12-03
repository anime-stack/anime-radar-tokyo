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
    try:  # light, low-saturation studio background connected to the border (handles gradients)
        import numpy as np
        from scipy import ndimage
        arr = np.asarray(rgb).astype("int16")
        mx, mn = arr.max(axis=2), arr.min(axis=2)
        cand = ((mx - mn) < 22) & (mx > 165)
        lab, _ = ndimage.label(cand)
        border = np.unique(np.concatenate([lab[0], lab[-1], lab[:, 0], lab[:, -1]]))
        bgmask = np.isin(lab, border[border > 0])
        bgmask = ndimage.binary_opening(bgmask, iterations=1)
        alpha = Image.fromarray(np.where(bgmask, 0, 255).astype("uint8"))
    except Exception:
        work = rgb.copy()
        SENT = (255, 0, 254)
        step = max(1, min(w, h) // 60)
        seeds = [(x, 0) for x in range(0, w, step)] + [(x, h - 1) for x in range(0, w, step)] + \
                [(0, y) for y in range(0, h, step)] + [(w - 1, y) for y in range(0, h, step)]
        for s in seeds:
            if work.getpixel(s) != SENT:
                ImageDraw.floodfill(work, s, SENT, thresh=28)
        diff = ImageChops.difference(work, Image.new("RGB", (w, h), SENT)).convert("L")
        alpha = diff.point(lambda v: 255 if v > 8 else 0)
    kept = alpha.histogram()[255] / (w * h)
    if not 0.05 < kept < 0.95:
        return None
    alpha = alpha.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(1.2))
    out = rgb.convert("RGBA")
    out.putalpha(alpha)
    return out


def drop_specks(rgba, keep_ratio=0.04):
    """Remove small islands (copyright lines, logos, dust) left after background removal."""
    try:
        import numpy as np
        from scipy import ndimage
    except Exception:
        return rgba
    a = np.array(rgba.getchannel("A"))
    lab, n = ndimage.label(a > 40)
    if n <= 1:
        return rgba
    sizes = ndimage.sum(np.ones_like(a), lab, range(1, n + 1))
    keep = np.isin(lab, [i + 1 for i, s in enumerate(sizes) if s >= sizes.max() * keep_ratio])
    keep = ndimage.binary_dilation(keep, iterations=3)
    a = np.where(keep, a, 0).astype("uint8")
    out = rgba.copy()
    out.putalpha(Image.fromarray(a))
    return out


def product_layer(path, w, h):
    """Cut-out product scaled to fit w x h (RGBA). Falls back to a rounded photo."""
    src = Image.open(path)
    cache = Path(path).with_name(Path(path).stem + ".cut.png")   # reuse cut-outs across days (rembg is slow)
    if cache.exists():
        cut = Image.open(cache).convert("RGBA")
    else:
        cut = remove_background(src)
        if cut is not None:
            cut = drop_specks(cut)
            try:
                cut.save(cache)
            except OSError:
                pass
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
        need = ("image", "name", "source_url", "image_license") + (("prize",) if post.get("format") == "kuji" else ("price",))
        for k in need:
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


FORMATS = {   # format -> default stamp text
    "lineup": "NEW LINEUP",
    "preorder": "PREORDERS OPEN",
    "kuji": "ICHIBAN KUJI",
    "restock": "BACK IN STOCK",
    "budget": "BUDGET PICKS",
    "list": "COLLECTION",
}


def yen_value(price):
    digits = "".join(ch for ch in str(price).split("/")[0] if ch.isdigit())
    return int(digits) if digits and "¥" in str(price) else None


def glass_panel(im, box, radius=22, frost=0.10, border_alpha=70):
    x0, y0, x1, y1 = box
    w, h = x1 - x0, y1 - y0
    f = im.crop(box).filter(ImageFilter.GaussianBlur(24))
    f = Image.blend(f, Image.new("RGB", f.size, (255, 255, 255)), frost)
    m = Image.new("L", (w, h), 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius, fill=255)
    im.paste(f, (x0, y0), m)
    hl = Image.new("L", (w, h), 0)
    ImageDraw.Draw(hl).rounded_rectangle([0, 0, w - 1, h // 2], radius=radius, fill=22)
    hl = Image.composite(hl, Image.new("L", (w, h), 0), m).filter(ImageFilter.GaussianBlur(6))
    im.paste(Image.new("RGB", (w, h), (255, 255, 255)), (x0, y0), hl)
    b = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    ImageDraw.Draw(b).rounded_rectangle([0, 0, w - 1, h - 1], radius=radius,
                                        outline=(255, 255, 255, border_alpha), width=2)
    im.paste(b, (x0, y0), b)


def render(post, out, collect=None, canvas="feed"):
    """collect: optional list; when given, products are NOT drawn but appended as
    (layer, shadow_alpha, (px, py), panel_box) for animation (reel.py)."""
    validate(post)
    theme = THEMES[post["pillar"]]
    acc = theme["accent"]
    fmt = post.get("format", "lineup")
    items = list(post["items"])
    fx = post.get("fx")  # {"jpy_per_usd": 157, "date": "2026-12-02"}
    if fmt == "budget":
        items.sort(key=lambda it: yen_value(it.get("price")) or 10**9)

    reel = canvas == "reel"
    W_, H_ = (1080, 1920) if reel else (W, H)
    ML, MR = (48, 96) if reel else (48, 48)      # reel: keep clear of the right-hand Reels buttons
    Y0 = 210 if reel else 0                       # reel: below the Reels top bar
    ys = H_ / H
    im = Image.new("RGB", (W_, H_), NIGHT)
    blobs = Image.new("RGB", (W_, H_), NIGHT)
    bd = ImageDraw.Draw(blobs)
    for (cx, cy, r, col) in [(180, 560, 330, acc), (930, 900, 360, (110, 60, 220)),
                             (300, 1200, 300, (0, 120, 200)), (900, 420, 260, (150, 40, 160))]:
        cy = int(cy * ys)
        bd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=col)
    im = Image.blend(im, blobs.filter(ImageFilter.GaussianBlur(160)), 0.55)
    d = ImageDraw.Draw(im)
    M = ML

    # 1) stamp: what kind of news this is
    stamp = (post.get("stamp") or FORMATS.get(fmt, theme["label"])).upper()
    sf = font("display", 30)
    sw = tw(d, stamp, sf)
    d.rounded_rectangle([M, Y0 + 36, M + sw + 40, Y0 + 88], radius=26, fill=acc)
    d.text((M + 20, Y0 + 62), stamp, font=sf, fill=NIGHT, anchor="lm")
    if post.get("kicker"):
        kf = font("semi", 26)
        k = post["kicker"].upper()
        while tw(d, k, kf) > W_ - MR - (M + sw + 60) and kf.size > 16:
            kf = font("semi", kf.size - 2)
        d.text((M + sw + 60, Y0 + 62), k, font=kf, fill=SOFT, anchor="lm")
    # 2) title
    title = post["title"].upper()
    title_h = 0
    if reel:  # up to two big lines
        size = 92
        while True:
            tf = font("display", size)
            lines = wrap_two_lines(d, title, tf, W_ - M - MR)
            if not lines[-1].endswith("…") or size <= 52:
                break
            size -= 4
        for i, line in enumerate(lines):
            im = neon_text(im, (M, Y0 + 150 + i * (tf.size + 8)), line, tf, acc)
        title_h = (len(lines) - 1) * (tf.size + 8) + max(0, tf.size - 78)
    else:
        tf = fit_one_line(d, title, "display", W_ - M - MR, 78, 48)
        im = neon_text(im, (M, 150), title, tf, acc)
    d = ImageDraw.Draw(im)
    Y1 = Y0 + title_h
    # 3) key facts strip
    facts = post.get("facts", [])[:4]
    top = Y1 + 222
    if facts:
        bar = (M, Y1 + 204, W_ - MR, Y1 + 290)
        glass_panel(im, bar, radius=20, frost=0.08, border_alpha=60)
        d = ImageDraw.Draw(im)
        seg = (bar[2] - bar[0]) / len(facts)
        lf, vf = font("bold", 16), font("display", 28)
        for i, fct in enumerate(facts):
            cx = bar[0] + seg * i + 22
            if i:
                d.line([bar[0] + seg * i, bar[1] + 18, bar[0] + seg * i, bar[3] - 18], fill=(255, 255, 255, 60), width=1)
            d.text((cx, bar[1] + 28), fct["label"].upper(), font=lf, fill=acc, anchor="lm")
            v = fct["value"]
            vff = vf
            while tw(d, v, vff) > seg - 36 and vff.size > 18:
                vff = font("display", vff.size - 2)
            d.text((cx, bar[1] + 60), v, font=vff, fill=(255, 255, 255), anchor="lm")
        top = Y1 + 306

    # 4) grid
    cols, rows = LAYOUTS[len(items)]
    gap = 16
    bottom = (H_ - 330) if reel else (H_ - 96)
    cw = (W_ - M - MR - gap * (cols - 1)) // cols
    ch = (bottom - top - gap * (rows - 1)) // rows
    side = cols == 2 and rows == 3
    price_f = font("display", 46 if cols == 2 else 34)
    name_f = font("semi", 22 if cols == 2 else 19)
    badge_f = font("bold", 16)
    ov = Image.new("RGBA", (W_, H_), (0, 0, 0, 0)) if collect is not None else None
    for idx, it in enumerate(items):
        r, c = divmod(idx, cols)
        x = M + c * (cw + gap)
        y = top + r * (ch + gap)
        glass_panel(im, (x, y, x + cw, y + ch))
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
        sh = layer.getchannel("A").point(lambda v: v // 2).filter(ImageFilter.GaussianBlur(8)) if cut else None
        if collect is not None:
            collect.append((layer, sh, (px, py), (x, y, x + cw, y + ch)))
        else:
            if sh is not None:
                im.paste(Image.new("RGB", layer.size, (0, 0, 0)), (px + 6, py + 8), sh)
            im.paste(layer, (px, py), layer)
        d = ImageDraw.Draw(im)

        if fmt == "kuji" and it.get("prize"):
            # big prize letter, then name + spec
            pr = str(it["prize"]).upper()
            big = len(pr) <= 2
            lf = font("display", 40 if big else 18)
            lw = 64 if big else tw(d, pr, lf) + 28
            od = ImageDraw.Draw(ov) if ov is not None else d
            od.rounded_rectangle([x + pad, y + pad, x + pad + lw, y + pad + 64 if big else y + pad + 34],
                                 radius=32 if big else 17, fill=acc)
            od.text((x + pad + lw / 2, y + pad + (32 if big else 17)), pr, font=lf, fill=NIGHT, anchor="mm")
            nf = font("display", 34 if cols == 2 else 24)
            name = it.get("label") or it["name"]
            while tw(d, name, nf) > tw_max and nf.size > 18:
                nf = font("display", nf.size - 2)
            ty = (y + ch // 2 - 30) if side else (y + ch - 104)
            d.text((tx, ty), name, font=nf, fill=(255, 255, 255), anchor="lt")
            sub = it.get("sub", "")
            for li, line in enumerate(wrap_two_lines(d, sub, name_f, tw_max) if sub else []):
                d.text((tx, ty + nf.size + 10 + li * (name_f.size + 4)), line, font=name_f, fill=SOFT, anchor="lt")
            continue

        if it.get("badge"):
            b = it["badge"].upper()
            bw = tw(d, b, badge_f)
            od = ImageDraw.Draw(ov) if ov is not None else d
            od.rounded_rectangle([x + pad, y + pad, x + pad + bw + 20, y + pad + 28], radius=14, fill=acc)
            od.text((x + pad + 10, y + pad + 14), b, font=badge_f, fill=NIGHT, anchor="lm")
        pf = price_f
        while tw(d, it["price"], pf) > tw_max and pf.size > 22:
            pf = font("display", pf.size - 2)
        usd = ""
        if fx and yen_value(it["price"]):
            usd = f"≈ ${yen_value(it['price']) / fx['jpy_per_usd']:.0f}"
        uf = font("bold", 20 if cols == 2 else 16)
        if side:
            ty = y + ch // 2 - 40
            d.text((tx, ty), it["price"], font=pf, fill=acc, anchor="ls")
            off = 14
            if usd:
                d.text((tx, ty + 8), usd, font=uf, fill=(255, 255, 255), anchor="lt")
                off = 40
            for li, line in enumerate(wrap_two_lines(d, it["name"], name_f, tw_max)):
                d.text((tx, ty + off + li * (name_f.size + 6)), line, font=name_f, fill=(235, 232, 250), anchor="lt")
        else:
            ty = y + ch - (118 if cols == 2 else 92) + 4
            d.text((tx, ty + price_f.size), it["price"], font=pf, fill=acc, anchor="ls")
            if usd:
                d.text((tx + tw(d, it["price"], pf) + 12, ty + price_f.size - 4), usd, font=uf, fill=(255, 255, 255), anchor="ls")
            lines = wrap_two_lines(d, it["name"], name_f, tw_max)
            if cols == 3:
                lines = lines[:1]
            for li, line in enumerate(lines):
                d.text((tx, ty + price_f.size + 10 + li * (name_f.size + 4)), line, font=name_f, fill=(235, 232, 250), anchor="lt")

    if collect is not None:
        collect.append(("__overlay__", ov, None, None))   # badges drawn above the floating products
    credits = sorted({it["credit"] for it in items if it.get("credit")})
    if credits:
        line = "Images: " + ", ".join(credits)
        cf = font("reg", 16)
        while tw(d, line, cf) > W_ - M - MR and len(line) > 10:
            line = line[:-2]
        d.text((M, bottom + 28), line, font=cf, fill=SOFT, anchor="lm")
    foot = post.get("footer", "")
    if fx:
        foot += f" · USD ≈ at ¥{fx['jpy_per_usd']}/$"
    d.text((M, bottom + 60), foot, font=font("reg", 20), fill=SOFT, anchor="lm")
    d.text((W_ - MR, bottom + 60), HANDLE, font=font("bold", 22), fill=acc, anchor="rm")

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

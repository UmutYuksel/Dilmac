"""Dilmaç's logo, drawn in one place: a violet-to-pink rounded square with a white speech bubble holding two
subtitle bars. Every icon comes from here:

  build_exe.py   pc\\icon.ico (exe, installer, Tk window)
  lg_tv.py       the LG and Samsung TV apps' icons (tv-web)
  tv\\res\\       the Android TV app's icon and home screen banner (committed; tv\\build.ps1 copies them)

py pc\\logo.py writes pc\\icon.ico, tv\\res\\icon.png and tv\\res\\banner.png; with --preview FILE also a sheet of all
sizes side by side. The page's own logo (pc\\ui\\app.js ICONS.logo) is the same drawing as SVG.
"""
from __future__ import annotations

import io
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = Path(__file__).resolve().parent
STOPS = [(0.0, (157, 92, 255)), (0.45, (208, 98, 255)), (1.0, (255, 95, 162))]  # --grad in pc\ui\style.css
VIOLET, PINK = (138, 72, 255), (255, 79, 150)
SS = 4  # drawn this many times larger, then scaled down: smooth edges


def _mix(t: float) -> tuple[int, int, int]:
    for (t0, c0), (t1, c1) in zip(STOPS, STOPS[1:]):
        if t <= t1:
            k = (t - t0) / (t1 - t0) if t1 > t0 else 0
            return tuple(round(a + (b - a) * k) for a, b in zip(c0, c1))
    return STOPS[-1][1]


def _gradient(w: int, h: int) -> Image.Image:
    """Diagonal gradient, top left to bottom right."""
    line = Image.new("RGB", (256, 1))
    line.putdata([_mix(i / 255) for i in range(256)])
    # A horizontal ramp, rotated 45 degrees and cropped, is the diagonal one.
    side = int((w * w + h * h) ** 0.5) + 2
    ramp = line.resize((side, side), Image.BILINEAR).rotate(-45 if w == h else -30, resample=Image.BILINEAR, expand=False)
    left, top = (side - w) // 2, (side - h) // 2
    return ramp.crop((left, top, left + w, top + h))


def _bubble(d: ImageDraw.ImageDraw, x: float, y: float, s: float) -> None:
    """The white bubble with its tail and the two bars, in a box of side s at (x, y)."""
    bx0, by0, bx1, by1 = x + 0.17 * s, y + 0.22 * s, x + 0.83 * s, y + 0.70 * s
    d.rounded_rectangle([bx0, by0, bx1, by1], radius=0.14 * s, fill=(255, 255, 255))
    d.polygon([(x + 0.28 * s, by1 - 0.02 * s), (x + 0.46 * s, by1 - 0.02 * s), (x + 0.27 * s, y + 0.84 * s)],
              fill=(255, 255, 255))
    h = 0.075 * s
    d.rounded_rectangle([x + 0.29 * s, y + 0.355 * s, x + 0.71 * s, y + 0.355 * s + h], radius=h / 2, fill=VIOLET)
    d.rounded_rectangle([x + 0.36 * s, y + 0.50 * s, x + 0.64 * s, y + 0.50 * s + h], radius=h / 2, fill=PINK)


def icon(size: int, rounded: bool = True) -> Image.Image:
    """The square icon (transparent corners when rounded)."""
    n = size * SS
    im = _gradient(n, n).convert("RGBA")
    # A soft light from the top left.
    glow = Image.new("L", (n, n), 0)
    ImageDraw.Draw(glow).ellipse([-0.4 * n, -0.6 * n, 0.9 * n, 0.55 * n], fill=60)
    im = Image.composite(Image.new("RGBA", (n, n), (255, 255, 255, 255)), im, glow.filter(ImageFilter.GaussianBlur(n / 10)))
    shadow = Image.new("RGBA", (n, n), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    _bubble(sd, 0, 0.025 * n, n)
    shadow = shadow.filter(ImageFilter.GaussianBlur(n / 40))
    shadow.putalpha(shadow.getchannel("A").point(lambda a: a * 0.22))
    sd2 = Image.new("RGBA", (n, n), (60, 10, 90, 0))
    sd2.putalpha(shadow.getchannel("A"))
    im = Image.alpha_composite(im, sd2)
    _bubble(ImageDraw.Draw(im), 0, 0, n)
    if rounded:
        mask = Image.new("L", (n, n), 0)
        ImageDraw.Draw(mask).rounded_rectangle([0, 0, n - 1, n - 1], radius=0.23 * n, fill=255)
        im.putalpha(mask)
    return im.resize((size, size), Image.LANCZOS)


def banner(w: int = 320, h: int = 180) -> Image.Image:
    """Android TV home screen banner: the gradient, the bubble and the name."""
    W, H = w * SS, h * SS
    im = _gradient(W, H).convert("RGBA")
    d = ImageDraw.Draw(im)
    s = H * 0.62
    _bubble(d, W * 0.06, (H - s) / 2 + s * 0.04, s)
    try:
        font = ImageFont.truetype(r"C:\Windows\Fonts\segoeuib.ttf", round(H * 0.24))
    except OSError:
        font = ImageFont.load_default()
    d.text((W * 0.06 + s * 0.92, H / 2), "Dilmaç", font=font, fill=(255, 255, 255), anchor="lm")
    return im.resize((w, h), Image.LANCZOS)


def png(img: Image.Image) -> bytes:
    out = io.BytesIO()
    img.save(out, "PNG", optimize=True)
    return out.getvalue()


def save_ico(dest: Path) -> None:
    sizes = [16, 20, 24, 32, 40, 48, 64, 128, 256]
    big = icon(256)
    big.save(dest, sizes=[(s, s) for s in sizes], append_images=[icon(s) for s in sizes if s != 256])


def main() -> None:
    import sys

    save_ico(HERE / "icon.ico")
    res = HERE.parent / "tv" / "res"
    res.mkdir(exist_ok=True)
    (res / "icon.png").write_bytes(png(icon(192, rounded=False)))
    (res / "banner.png").write_bytes(png(banner()))
    print("pc\\icon.ico, tv\\res\\icon.png, tv\\res\\banner.png")
    if "--preview" not in sys.argv:
        return
    sizes = [16, 24, 32, 48, 64, 128, 256]
    sheet = Image.new("RGBA", (sum(sizes) + 20 * len(sizes) + 360, 300), (18, 13, 28, 255))
    x = 20
    for s in sizes:
        sheet.alpha_composite(icon(s), (x, 150 - s // 2))
        x += s + 20
    sheet.alpha_composite(banner(), (x, 60))
    sheet.save(sys.argv[sys.argv.index("--preview") + 1])


if __name__ == "__main__":
    main()

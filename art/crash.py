#!/usr/bin/env python3
#
# Render the crash screen in Inter, with two sizes per language.
# The plain 1-bit PBMs are read by the kernel's logo tool.
#
#   art/crash.py                    writes all crash PBMs
#   art/crash.py --preview x.png    also writes x-<lang>.png at 1:1
#   art/crash.py --check            fails if any committed file is stale
#
# Needs python3-pil, Inter, and the theme repo next to this one for the
# logo (../theme/assets/logo/raye-logo.png). RAYE_FONTS can point to a
# directory with InterVariable.ttf or the two static Inter faces.
#
# No antialiasing on a 1-bit screen, so the text is rendered with
# FreeType's monochrome hinting at its real size, never scaled.

import argparse
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
DEFAULT_LOGO = os.path.normpath(
    os.path.join(REPO, "..", "theme", "assets", "logo", "raye-logo.png"))
DEFAULT_OUT = os.path.join(REPO, "assets", "raye-crash.pbm")

FONT_DIRS = [
    "/usr/share/fonts/opentype/inter",
    "/usr/share/fonts/truetype/inter",
]

# the crash screen colours (config/raye.config), only for the preview
BACKGROUND = (0x2a, 0x10, 0x52)
FOREGROUND = (0xf3, 0xea, 0xff)

WIDTH = 760          # fits 1024x768 with room on both sides
LOGO_WIDTH = 120
SMALL_SCALE = 0.6
LOGO_GAP = 28         # logo to the first sentence
LINE_GAP = 8         # a sentence to the line under it

STYLES = {
    "title": ("Inter-Medium", 28),
    "body": ("Inter-Regular", 20),
}

MESSAGES = {
    "en": (
        "Raye ran into a problem and needs to restart.",
        "Your files are safe. It restarts by itself.",
    ),
    "fr": (
        "Raye a rencontré un problème et doit redémarrer.",
        "Vos fichiers sont en sécurité. L'ordinateur redémarre tout seul.",
    ),
    "es": (
        "Raye tuvo un problema y necesita reiniciarse.",
        "Tus archivos están a salvo. Se reinicia solo.",
    ),
    "de": (
        "Raye hat ein Problem festgestellt und muss neu starten.",
        "Deine Dateien sind sicher. Der PC startet von selbst neu.",
    ),
    "pt": (
        "O Raye encontrou um problema e precisa reiniciar.",
        "Seus arquivos estão seguros. Ele reinicia sozinho.",
    ),
    "it": (
        "Raye ha riscontrato un problema e deve riavviarsi.",
        "I tuoi file sono al sicuro. Si riavvia da solo.",
    ),
}


def find_fonts(scale=1):
    """The two Inter faces, as {style: FreeTypeFont}."""
    dirs = list(FONT_DIRS)
    if os.environ.get("RAYE_FONTS"):
        dirs.insert(0, os.environ["RAYE_FONTS"])
    fonts = {}
    for style, (name, size) in STYLES.items():
        size = round(size * scale)
        for d in dirs:
            variable = os.path.join(d, "InterVariable.ttf")
            if os.path.exists(variable):
                font = ImageFont.truetype(variable, size)
                font.set_variation_by_axes([14, 500 if style == "title" else 400])
                fonts[style] = font
                break
            for ext in (".otf", ".ttf"):
                path = os.path.join(d, name + ext)
                if os.path.exists(path):
                    fonts[style] = ImageFont.truetype(path, size)
                    break
            if style in fonts:
                break
        else:
            raise FileNotFoundError(
                f"{name} not found in {', '.join(dirs)} (fonts-inter)")
    return fonts


def _mono_draw(img):
    d = ImageDraw.Draw(img)
    d.fontmode = "1"        # FreeType monochrome rendering, hinted
    return d


def text_box(text, font):
    """Ink box of the text drawn at the origin, baseline at y = 0."""
    return _mono_draw(Image.new("1", (1, 1))).textbbox(
        (0, 0), text, font=font, anchor="ls")


def logo_mask(path, width):
    """Crop the transparent margin and turn the logo alpha into a 1-bit mask."""
    with Image.open(path) as src:
        alpha = src.convert("RGBA").getchannel("A")
    box = alpha.point(lambda v: 255 if v >= 128 else 0).getbbox()
    if box is None:
        raise ValueError(f"{path} has no visible logo")
    alpha = alpha.crop(box)
    height = round(alpha.height * width / alpha.width)
    alpha = alpha.resize((width, height), Image.Resampling.LANCZOS)
    return alpha.point(lambda v: 255 if v >= 128 else 0, mode="1")


def render(logo_path=DEFAULT_LOGO, scale=1, lang="en"):
    """The whole 1-bit picture with Inter rendered at the target size."""
    fonts = find_fonts(scale)
    width = round(WIDTH * scale)
    logo = logo_mask(logo_path, round(LOGO_WIDTH * scale))

    canvas = Image.new("1", (width, round(600 * scale)), 0)
    canvas.paste(1, ((width - logo.width) // 2, 0), logo)
    d = _mono_draw(canvas)

    y = logo.height + round(LOGO_GAP * scale)
    for text, style in zip(MESSAGES[lang], STYLES):
        font = fonts[style]
        ascent, descent = font.getmetrics()
        baseline = y + ascent
        left, _, right, _ = text_box(text, font)
        if right - left > width:
            raise ValueError(f"{lang} {style} does not fit at width {width}")
        x = (width - (right - left)) // 2 - left
        d.text((x, baseline), text, font=font, fill=1, anchor="ls")
        y = baseline + descent + round(LINE_GAP * scale)

    bottom = canvas.getbbox()[3]
    return canvas.crop((0, 0, width, bottom))


def to_pbm(img):
    """Plain (ASCII) PBM, the only kind the kernel's logo tool reads.
    The kernel draws the white pixels, so a drawn pixel is a '0'."""
    img = img.convert("1")
    w, h = img.size
    px = img.load()
    out = [f"P1\n# Raye crash screen, made by art/crash.py\n{w} {h}\n"]
    line = []
    for y in range(h):
        for x in range(w):
            line.append("0" if px[x, y] else "1")
            if len(line) == 70:
                out.append("".join(line) + "\n")
                line = []
    if line:
        out.append("".join(line) + "\n")
    return "".join(out).encode("ascii")


def preview(img):
    """The picture in the crash screen colours, 1:1."""
    out = Image.new("RGB", img.size, BACKGROUND)
    out.paste(FOREGROUND, (0, 0), img.convert("L"))
    return out


def with_suffix(path, suffix):
    stem, ext = os.path.splitext(path)
    return stem + suffix + ext


def picture_paths(path, lang):
    large = path if lang == "en" else with_suffix(path, "-" + lang)
    return large, with_suffix(large, "-small")


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--logo", "--eye", default=DEFAULT_LOGO, help="the Raye logo PNG")
    p.add_argument("--out", default=DEFAULT_OUT, help="the English large PBM path")
    p.add_argument("--preview", help="base path for the large colour previews")
    p.add_argument("--check", action="store_true",
                   help="compare all PBMs and exit 1 if any differs")
    args = p.parse_args(argv)

    stale = False
    for lang in MESSAGES:
        paths = picture_paths(args.out, lang)
        for scale, out in zip((1, SMALL_SCALE), paths):
            img = render(args.logo, scale, lang)
            data = to_pbm(img)
            if args.check:
                try:
                    with open(out, "rb") as f:
                        same = f.read() == data
                except FileNotFoundError:
                    same = False
                if not same:
                    print(f"{out} is out of date, run art/crash.py", file=sys.stderr)
                    stale = True
                continue

            os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
            tmp = out + ".tmp"
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, out)
            if args.preview and scale == 1:
                preview(img).save(with_suffix(args.preview, "-" + lang))
            print(f"{out}: {img.width}x{img.height}")
    return int(stale)


if __name__ == "__main__":
    sys.exit(main())

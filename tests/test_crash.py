from pathlib import Path
import sys

import pytest
from PIL import Image

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "art"))

import crash


LANGUAGES = ("en", "fr", "es", "de", "pt", "it")
PICTURES = {
    lang: tuple(Path(path) for path in crash.picture_paths(crash.DEFAULT_OUT, lang))
    for lang in LANGUAGES
}


def test_each_language_has_two_lines():
    assert tuple(crash.MESSAGES) == LANGUAGES
    assert all(len(lines) == 2 for lines in crash.MESSAGES.values())


def test_titles_are_medium_and_the_rest_regular():
    assert list(crash.STYLES.items()) == [
        ("title", ("Inter-Medium", 28)),
        ("body", ("Inter-Regular", 20)),
    ]


# -- the PBM writer ------------------------------------------------------

def test_pbm_is_plain_and_white_means_drawn():
    img = Image.new("1", (10, 3), 0)
    img.putpixel((0, 0), 1)
    img.putpixel((9, 2), 1)
    data = crash.to_pbm(img)
    assert data.startswith(b"P1\n")
    w, h, rows = parse_pbm(data)
    assert (w, h) == (10, 3)
    assert rows[0][0] == 1 and rows[2][9] == 1
    assert sum(map(sum, rows)) == 2


def test_pbm_lines_stay_short_and_ascii():
    img = Image.new("1", (333, 7), 1)
    data = crash.to_pbm(img)
    for line in data.split(b"\n"):
        assert len(line) <= 70
        assert set(line) <= set(b"P0123456789 #abcdefghijklmnopqrstuvwxyz"
                                b"ABCDEFGHIJKLMNOPQRSTUVWXYZ.,:/-_()'")


def test_pbm_round_trip_keeps_every_pixel():
    img = Image.new("1", (17, 5), 0)
    for x, y in ((0, 0), (16, 4), (8, 2), (3, 1)):
        img.putpixel((x, y), 1)
    w, h, rows = parse_pbm(crash.to_pbm(img))
    for y in range(h):
        for x in range(w):
            assert rows[y][x] == (1 if img.getpixel((x, y)) else 0)


def parse_pbm(data):
    lines = [line.split(b"#", 1)[0] for line in data.splitlines()]
    magic, width, height, *chunks = b" ".join(lines).split()
    assert magic == b"P1"
    w, h = int(width), int(height)
    raster = b"".join(chunks)
    assert len(raster) == w * h
    assert set(raster) == set(b"01")
    return w, h, [[pixel == ord("0") for pixel in raster[i:i + w]]
                  for i in range(0, len(raster), w)]


@pytest.mark.parametrize("lang", LANGUAGES)
@pytest.mark.parametrize(("index", "width", "logo_width"), [(0, 760, 120), (1, 456, 72)])
def test_picture_contains_logo_and_two_lines(lang, index, width, logo_width):
    path = PICTURES[lang][index]
    w, h, rows = parse_pbm(path.read_bytes())
    assert w == width
    bands = []
    previous_ink = False
    for row in rows:
        if any(row):
            if not previous_ink:
                bands.append([])
            bands[-1].append(row)
        previous_ink = any(row)
    assert len(bands) == 3
    logo = bands[0]
    ink = [x for row in logo for x, pixel in enumerate(row) if pixel]
    assert max(ink) - min(ink) + 1 == logo_width
    assert abs(min(ink) - (w - 1 - max(ink))) <= 1
    assert sum(map(sum, logo)) > logo_width ** 2 * 0.35
    assert len(logo) + sum(map(len, bands[1:])) < h


def test_logo_uses_alpha_independently_of_colour(tmp_path):
    path = tmp_path / "gradient.png"
    logo = Image.new("RGBA", (8, 8))
    logo.paste((0, 0, 0, 255), (2, 2, 4, 6))
    logo.paste((255, 255, 255, 255), (4, 2, 6, 6))
    logo.save(path)
    mask = crash.logo_mask(path, 4)
    assert mask.mode == "1"
    assert mask.size == (4, 4)
    assert mask.getbbox() == (0, 0, 4, 4)
    assert set(mask.getdata()) == {255}


def test_generated_pictures_are_current(tmp_path, capsys):
    if not Path(crash.DEFAULT_LOGO).is_file():
        pytest.skip("theme checkout is needed to regenerate the crash pictures")
    try:
        crash.find_fonts(1)
    except FileNotFoundError as error:
        pytest.skip(str(error))

    for lang in LANGUAGES:
        for scale, screen in ((1, (1024, 768)), (crash.SMALL_SCALE, (640, 480))):
            img = crash.render(scale=scale, lang=lang)
            assert img.width <= screen[0] - 2 * 64
            assert img.height + 5 * 16 <= screen[1]
            left, top, right, bottom = img.getbbox()
            assert abs(left - (img.width - right)) <= 2
            assert top <= 2 and bottom == img.height

    assert crash.main(["--check"]) == 0

    out = tmp_path / "raye-crash.pbm"
    for sizes in PICTURES.values():
        for picture in sizes:
            (tmp_path / picture.name).write_bytes(picture.read_bytes())
    small = tmp_path / PICTURES["it"][1].name
    small.write_bytes(b"stale")
    assert crash.main(["--check", "--out", str(out)]) == 1
    assert str(small) in capsys.readouterr().err

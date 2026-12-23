#!/usr/bin/env python3
# Raye's first rule: no code, config or patch taken from another
# distribution. Every patch of the 7.3 series either is Raye's or comes
# from its original author; none may name a distribution as its source.

import os
import re
from email.header import decode_header, make_header

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
UPSTREAM = os.path.join(REPO, "upstream")
DISTROS = re.compile(r"cachyos|xanmod|bazzite|nobara|clear ?linux|ptr1337|pf-kernel", re.I)


def series(path=os.path.join(UPSTREAM, "series")):
    with open(path, encoding="utf-8") as f:
        return [os.path.normpath(os.path.join(os.path.dirname(path), l.strip()))
                for l in f if l.strip()]


def distro_lines(patch):
    """Lines outside the code (commit messages, trailers) that name a
    distribution. A patch file can hold several commits, so every header
    counts, not only the first."""
    out, in_code = [], False
    with open(patch, encoding="utf-8", errors="replace") as f:
        for line in f:
            if line.startswith(("diff --git ", "--- ")):
                in_code = True
            elif line.startswith("From ") and re.match(r"From [0-9a-f]{40} ", line):
                in_code = False
            if in_code and line[:1] in "+- @\\":
                continue
            if DISTROS.search(line):
                out.append(line.strip())
    return out


@pytest.mark.parametrize("patch", series(), ids=os.path.basename)
def test_no_patch_comes_from_a_distribution(patch):
    assert os.path.isfile(patch), "listed in upstream/series but missing"
    assert distro_lines(patch) == []


def test_the_check_catches_a_distribution_trailer(tmp_path):
    p = tmp_path / "x.patch"
    p.write_text("Subject: tweak\n\nSigned-off-by: Someone <a@xanmod.org>\n"
                 "--- a/f\n+++ b/f\n@@ -1 +1 @@\n-a\n+b\n")
    assert distro_lines(str(p))


def authors(patch):
    with open(patch, encoding="utf-8", errors="replace") as f:
        text = f.read()
    found = re.findall(r"^From [0-9a-f]{40} .*\nFrom: (.*(?:\n[ \t].*)*)", text, re.M)
    joined = [str(make_header(decode_header(re.sub(r"\n\s+", " ", a)))) for a in found]
    return {a.split(" <")[0].strip().strip('"') for a in joined}


@pytest.mark.parametrize("patch", series(), ids=os.path.basename)
def test_credits_names_every_patch_and_author(patch):
    with open(os.path.join(REPO, "CREDITS"), encoding="utf-8") as f:
        credits = " ".join(f.read().split())
    name = os.path.basename(patch)
    short = "backports-*" if name.startswith("backports-") else name.removesuffix(".patch")
    short = short[:4] if re.match(r"\d{4}-", short) else short
    aliases = {"Masahito S": "Masahito Suzuki"}
    assert short in credits
    assert [a for a in authors(patch) if aliases.get(a, a) not in credits] == []


def test_no_patch_from_cachyos_tree():
    folder = os.path.join(REPO, "patches")
    named = [f for f in sorted(os.listdir(folder))
             if any(re.search("cachyos", l, re.I) for l in distro_lines(os.path.join(folder, f)))]
    assert named == []


def test_the_7_0_build_takes_v4l2loopback_from_its_authors():
    with open(os.path.join(REPO, "build.sh"), encoding="utf-8") as f:
        assert '"$here/upstream/patches/v4l2loopback.patch"' in f.read()

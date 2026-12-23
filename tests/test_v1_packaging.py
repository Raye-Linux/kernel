#!/usr/bin/env python3
# V1: the kernel is the only one on an installed Raye (Ubuntu's goes),
# so every build must install next to the previous one, and the package
# must satisfy raye-system's dependency in place of Ubuntu's kernel.

import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILD = os.path.join(REPO, "build.sh")


def text():
    return open(BUILD, encoding="utf-8").read()


def test_every_build_has_a_kernel_release_of_its_own():
    # REV is in uname -r, so an upgrade never overwrites the only kernel
    # that boots
    with open(os.path.join(REPO, "upstream", "prepare.sh"), encoding="utf-8") as f:
        prepare = f.read()
    assert "v3) localversion=-r${rev}v3-$flavour ;;" in prepare
    assert "*) localversion=-r$rev-$flavour ;;" in prepare
    assert 'LOCALVERSION="$localversion"' in text()
    assert 'KDEB_PKGVERSION="$version+$flavour$rev"' in text()


def test_the_image_provides_raye_kernel_image(tmp_path):
    # run the two control edits of build.sh on a control file without,
    # then with, a Provides line
    s = text()
    start = s.index('    if [ "${TUNING:-raye}" != raye ]; then')
    end = s.index("    fi", start) + len("    fi")
    snippet = s[start:end]
    for before, want in (
            ("Package: linux-image-7.0.15-44r4-raye\nVersion: 1\n",
             "Provides: raye-kernel-image"),
            ("Package: linux-image-x\nProvides: linux-image\nVersion: 1\n",
             "Provides: linux-image, raye-kernel-image")):
        d = tmp_path / "pkg" / "DEBIAN"
        d.mkdir(parents=True, exist_ok=True)
        (d / "control").write_text(before)
        subprocess.run(["sh", "-c", snippet], cwd=tmp_path, check=True)
        got = (d / "control").read_text()
        assert want in got, got
        assert got.count("Provides:") == 1
        # the shipped 7.3 build provides it too; the A/B baseline never does
        (d / "control").write_text(before)
        subprocess.run(["sh", "-c", "TUNING=raye\n" + snippet], cwd=tmp_path, check=True)
        assert want in (d / "control").read_text()
        (d / "control").write_text(before)
        subprocess.run(["sh", "-c", "TUNING=baseline\n" + snippet], cwd=tmp_path, check=True)
        assert (d / "control").read_text() == before

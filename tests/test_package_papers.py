# tools/deb-papers: every Raye kernel package says its licence and the commit
# of this repository it was built from.
import os
import subprocess

import pytest
from test_meta import KVER, NVVER, REL, deb, field

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TOOL = os.path.join(ROOT, "tools", "deb-papers")
COMMIT = "0123456789abcdef0123456789abcdef01234567"


def tree(tmp_path, name="linux-modules-x"):
    (tmp_path / name / "DEBIAN").mkdir(parents=True)
    (tmp_path / name / "DEBIAN/control").write_text(f"Package: {name}\nVersion: 1\nDescription: x\n y\n")
    return tmp_path / name


def papers(*args, **env):
    return subprocess.run(["sh", TOOL, *map(str, args)], capture_output=True, text=True,
                          env={**os.environ, "RAYE_COMMIT": COMMIT, **env})


def test_the_source_packages_licence_goes_with_the_modules(tmp_path):
    (tmp_path / "copyright").write_text("their licence\n")
    root = tree(tmp_path)
    assert papers(root, tmp_path / "copyright").returncode == 0
    assert (root / "usr/share/doc/linux-modules-x/copyright").read_text() == "their licence\n"
    control = (root / "DEBIAN/control").read_text()
    assert control.index(f"Raye-Commit: {COMMIT}\n") < control.index("Description:")


def test_a_missing_licence_stops_the_build(tmp_path):
    root = tree(tmp_path)
    assert papers(root, tmp_path / "none").returncode != 0
    (tmp_path / "link").symlink_to("../elsewhere/copyright")
    assert papers(root, tmp_path / "link").returncode != 0


def test_without_a_known_commit_the_build_stops(tmp_path):
    (tmp_path / "copyright").write_text("x\n")
    for bad in ("", "main"):
        run = papers(tree(tmp_path, "p" + bad), tmp_path / "copyright", RAYE_COMMIT=bad, GIT_DIR="/nonexistent")
        assert run.returncode != 0


def test_every_metapackage_has_both(tmp_path):
    out = tmp_path / "out"
    debs = [deb(tmp_path, f"linux-image-{REL}", KVER), deb(tmp_path, f"linux-headers-{REL}", KVER),
            deb(tmp_path, f"linux-modules-nvidia-580-{REL}", f"{NVVER}+raye1"),
            deb(tmp_path, f"linux-modules-broadcom-sta-{REL}", "6.30+raye1")]
    subprocess.run(["sh", os.path.join(ROOT, "meta/build-meta.sh"), str(out), *debs], check=True,
                   env={**os.environ, "RAYE_COMMIT": COMMIT})
    made = os.listdir(out)
    assert len(made) == 5
    for f in made:
        name = f.split("_")[0]
        assert field(str(out / f), "Raye-Commit") == COMMIT
        text = subprocess.run(f"dpkg-deb --fsys-tarfile {out / f} | tar -xO ./usr/share/doc/{name}/copyright",
                              shell=True, capture_output=True, text=True, check=True).stdout
        assert "GPL-2.0" in text


@pytest.mark.parametrize("script, licence", [
    ("nvidia/build-nvidia-modules.sh", '"$work/s/usr/share/doc/$pkg/copyright"'),
    ("oot/build-oot-module.sh", '"$work/s/usr/share/doc/$spkg/copyright"')])
def test_modules_take_the_licence_of_their_source(script, licence):
    text = open(os.path.join(ROOT, script)).read()
    assert f'tools/deb-papers" "$root" {licence}' in text
    # before the checksums are written
    assert text.index("tools/deb-papers") < text.index("DEBIAN/md5sums")


def test_the_image_and_the_headers_carry_the_commit():
    text = open(os.path.join(ROOT, "build.sh")).read()
    assert '"$here/tools/deb-papers" pkg' in text
    assert "linux-headers-*-\"$flavour\"_*.deb; do" in text
    # known before hours of building
    assert text.index("deb-papers\" --commit") < text.index("bindeb-pkg LOCALVERSION")

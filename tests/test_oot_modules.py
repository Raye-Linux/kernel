#!/usr/bin/env python3
# oot/: out-of-tree drivers (Broadcom STA Wi-Fi first) built for the Raye
# kernel and signed with the Raye module key, their metapackage that
# follows the newest kernel, and the device index raye-base installs
# them from. Never DKMS: a module signed by a key made on the computer is
# refused by Easy Anti-Cheat Linux v2.

import fnmatch
import os
import subprocess

from test_meta import KVER, REL, SCRIPT as META, deb, field

HERE = os.path.dirname(os.path.abspath(__file__))
OOT = os.path.join(os.path.dirname(HERE), "oot")
BUILD = os.path.join(OOT, "build-oot-module.sh")
INDEX = os.path.join(OOT, "make-index.sh")
BSTA = "6.30.223.271-29ubuntu1"


def text():
    return open(BUILD, encoding="utf-8").read()


def test_scripts_are_valid_sh():
    for s in (BUILD, INDEX):
        assert subprocess.run(["sh", "-n", s]).returncode == 0


def test_signs_with_the_raye_module_key_and_checks_every_module():
    s = text()
    assert '"$keys/raye-mok.key" "$keys/raye-mok.pem"' in s
    assert 'die "$m.ko: not signed"' in s
    assert 'shred -u "$work/signing.pem"' in s
    assert 'die "$m.ko is not built for $rel"' in s


def test_builds_with_the_kernels_clang_and_only_known_sources():
    s = text()
    assert 'LLVM="-$clang"' in s and 'CC="clang-$clang"' in s
    assert 'die "$spkg: no recipe, Raye does not build it"' in s
    assert "broadcom-sta-dkms)" in s


def test_the_package_stands_in_for_the_dkms_source_and_loads_before_the_tree():
    s = text()
    # not Provides: a second kernel's modules would conflict with the first's
    assert "Conflicts: $spkg" in s and "Provides:" not in s
    # updates/ wins over kernel/ in depmod's default search order
    assert "dest=$root/lib/modules/$rel/updates/raye/$name" in s
    # two kernels side by side must not ship the same file
    assert '"$root/usr/lib/modprobe.d/raye-$name-$rel.conf"' in s


def test_the_metapackage_follows_the_kernel_and_never_provides_the_dkms_source(tmp_path):
    image = deb(tmp_path, f"linux-image-{REL}", KVER)
    headers = deb(tmp_path, f"linux-headers-{REL}", KVER)
    wl = deb(tmp_path, f"linux-modules-broadcom-sta-{REL}", f"{BSTA}+raye1",
             provides=f"broadcom-sta-dkms (= {BSTA})")
    out = tmp_path / "out"
    subprocess.run(["sh", META, str(out), image, headers, wl], check=True)
    built = {p.split("_")[0]: str(out / p) for p in os.listdir(out)}
    p = built["linux-modules-broadcom-sta-raye"]
    assert field(p, "Depends") == f"linux-modules-broadcom-sta-{REL} (= {BSTA}+raye1)"
    assert field(p, "Provides") == ""
    assert field(p, "Version") == f"{KVER}+6.30.223.271+raye2"
    assert "closed driver" in field(p, "Description")
    assert "closed driver" not in field(built.get("linux-raye", image), "Description")


def test_the_index_names_the_metapackage_and_matches_a_real_card(tmp_path):
    (tmp_path / f"linux-modules-broadcom-sta-{REL}.modaliases").write_text(
        "pci:v000014E4d000043A0sv*sd*bc*sc*i*\twl\n")
    r = subprocess.run(["sh", INDEX, str(tmp_path)], capture_output=True, text=True, check=True)
    rows = [l.split("\t") for l in r.stdout.splitlines() if not l.startswith("#")]
    assert rows == [["pci:v000014E4d000043A0sv*sd*bc*sc*i*", "linux-modules-broadcom-sta-raye", "wl"]]
    # a BCM4360 as sysfs shows it
    card = "pci:v000014E4d000043A0sv0000106Bsd00000117bc02sc80i00"
    assert fnmatch.fnmatchcase(card, rows[0][0])


def test_a_card_the_kernel_tree_drives_is_not_in_the_list(tmp_path):
    """brcmsmac runs the BCM4313: the closed driver never replaces it by itself"""
    s = text()
    free = s.split('free="', 1)[1].split('"', 1)[0].split()
    assert free == ["14E44313", "14E44727"]
    start = s.index("    sed 's/#.*//' \"$work/s/$ids\"")
    pipe = s[start:s.index('> "$patterns"', start)]
    (tmp_path / "s").mkdir()
    (tmp_path / "s" / "ids").write_text("14e44313 # x\n14e443a0\n14e44727\n")
    r = subprocess.run(["sh", "-euc", pipe], capture_output=True, text=True, check=True,
                       env={"PATH": os.environ["PATH"], "work": str(tmp_path), "ids": "ids",
                            "free": " ".join(free), "modules": "wl"}, cwd=tmp_path)
    assert r.stdout == "pci:v000014E4d000043A0sv*sd*bc*sc*i*\twl\n"


def test_raye_patches_go_on_after_the_dkms_ones():
    script = open(BUILD, encoding="utf-8").read()
    dkms = script.index('"$src/patches/$p"')
    raye = script.index('"$here"/patches/"$name"/*.patch')
    assert raye > dkms
    assert "--fuzz=0" in script[raye:raye + 300]
    assert os.path.isfile(os.path.join(OOT, "patches", "broadcom-sta",
                                       "0001-build-on-linux-7.3.patch"))

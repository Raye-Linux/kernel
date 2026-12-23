#!/usr/bin/env python3
# Old PCs: the Raye kernel is built for the plain x86-64 baseline (level 1,
# a Core 2 Duo or an Athlon 64 included). tools/x86-64-baseline-check
# refuses a .config that asks the compiler for more, build.sh runs it on
# every build, and neither the fragment, the build nor a patch adds -march.

import glob
import os
import re
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHECK = os.path.join(REPO, "tools", "x86-64-baseline-check")
CONFIG = os.path.join(REPO, "config", "raye.config")
BUILD = os.path.join(REPO, "build.sh")

# what the V1 kernel's /boot/config says (7.0.14-44r4-raye, measured)
GOOD = """\
CONFIG_64BIT=y
CONFIG_X86_64=y
CONFIG_CC_HAS_MARCH_NATIVE=y
# CONFIG_X86_NATIVE_CPU is not set
CONFIG_X86_INTERNODE_CACHE_SHIFT=6
CONFIG_X86_L1_CACHE_SHIFT=6
CONFIG_X86_MINIMUM_CPU_FAMILY=64
"""


def run(text, tmp_path):
    path = tmp_path / "config"
    path.write_text(text)
    r = subprocess.run(["python3", CHECK, str(path)], capture_output=True, text=True)
    return r.returncode, r.stderr


def test_the_v1_kernel_config_passes(tmp_path):
    assert run(GOOD, tmp_path) == (0, "")


@pytest.mark.parametrize("line", [
    "CONFIG_X86_NATIVE_CPU=y",       # upstream -march=native: the build host's processor
    "CONFIG_X86_64_VERSION=3",       # XanMod and CachyOS: AVX2, nothing before Haswell
    "CONFIG_X86_64_VERSION=2",       # SSE4.2 and POPCNT: no Core 2, no Athlon 64
    "CONFIG_GENERIC_CPU3=y",         # the older CachyOS spelling of v3
    "CONFIG_MZEN4=y",
    "CONFIG_MHASWELL=y",
    "CONFIG_MNATIVE_AMD=y",
])
def test_a_newer_processor_is_refused(tmp_path, line):
    rc, err = run(GOOD + line + "\n", tmp_path)
    assert rc == 1
    assert line.split("=")[0] in err


def test_level_1_spelled_out_is_the_baseline(tmp_path):
    assert run(GOOD + "CONFIG_X86_64_VERSION=1\n", tmp_path)[0] == 0


def test_a_32_bit_minimum_family_is_refused(tmp_path):
    rc, err = run(GOOD.replace("FAMILY=64", "FAMILY=6"), tmp_path)
    assert rc == 1 and "MINIMUM_CPU_FAMILY" in err


def test_build_runs_the_check_after_the_configuration():
    text = open(BUILD).read()
    check = text.index('"$here/tools/x86-64-baseline-check" .config || die')
    assert check > text.index('make -s "$llvm" olddefconfig')
    assert check < text.index("HAVE_XXHASH=n bindeb-pkg")


def test_nothing_adds_a_march_to_the_build():
    text = open(BUILD).read()
    assert not re.search(r"-march=|-mtune=|KCFLAGS|KCPPFLAGS|x86-64-v[234]", text)
    fragment = open(CONFIG).read()
    for name in ("X86_NATIVE_CPU", "X86_64_VERSION", "GENERIC_CPU2", "GENERIC_CPU3", "GENERIC_CPU4"):
        assert not re.search(r"^CONFIG_%s=" % name, fragment, re.M)


def test_no_patch_adds_a_march():
    for patch in sorted(glob.glob(os.path.join(REPO, "upstream", "patches", "0*.patch"))):
        added = [l for l in open(patch, errors="replace") if l.startswith("+") and not l.startswith("+++")]
        bad = [l for l in added if re.search(r"-march=|x86-64-v[234]|-mavx|-msse4", l)]
        assert not bad, (os.path.basename(patch), bad[:3])

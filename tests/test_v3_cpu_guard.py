#!/usr/bin/env python3
# A kernel built for x86-64-v3 does not start on an older processor. Its
# package refuses to install there (tools/cpu-v3-check, run by the
# package's preinst), so a PC can never be left with only a kernel it
# cannot boot; the generic kernel stays its kernel.

import os
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHECK = os.path.join(REPO, "tools", "cpu-v3-check")
BUILD = os.path.join(REPO, "build.sh")

V3 = ("fpu cx8 cmov mmx fxsr sse sse2 cx16 lahf_lm popcnt sse4_1 sse4_2 ssse3 "
      "avx avx2 bmi1 bmi2 f16c fma abm movbe xsave")


def run(tmp_path, flags):
    f = tmp_path / "cpuinfo"
    f.write_text(f"processor\t: 0\nflags\t\t: {flags}\n\nprocessor\t: 1\nflags\t\t: {flags}\n")
    return subprocess.run([CHECK], env={"CPUINFO": str(f), "PATH": os.environ["PATH"]},
                          capture_output=True, text=True)


def test_a_v3_processor_passes(tmp_path):
    assert run(tmp_path, V3).returncode == 0
    assert run(tmp_path, V3.replace(" abm ", " lzcnt ")).returncode == 0


@pytest.mark.parametrize("missing", ["avx2", "bmi2", "fma", "movbe", "abm", "sse4_2"])
def test_a_processor_missing_one_v3_feature_is_refused(tmp_path, missing):
    flags = " ".join(f for f in V3.split() if f != missing)
    r = run(tmp_path, flags)
    assert r.returncode == 1
    assert missing in r.stderr


def test_a_core2_duo_is_refused(tmp_path):
    assert run(tmp_path, "fpu cx8 cmov mmx fxsr sse sse2 ssse3 lahf_lm").returncode == 1


def test_no_flags_line_is_refused(tmp_path):
    assert run(tmp_path, "").returncode == 1


def test_the_v3_package_runs_the_check_before_install():
    with open(BUILD, encoding="utf-8") as f:
        s = f.read()
    assert 'tools/cpu-v3-check" pkg/DEBIAN/preinst' in s


@pytest.mark.parametrize("flags,code", [(V3, 0), ("fpu sse sse2 ssse3 lahf_lm", 1)])
def test_the_preinst_it_writes_refuses_an_older_processor(tmp_path, flags, code):
    pre = tmp_path / "preinst"
    pre.write_text("#!/bin/sh\nset -e\necho kernel-hooks-ran\n")
    subprocess.run([CHECK, str(pre)], check=True)
    cpu = tmp_path / "cpuinfo"
    cpu.write_text(f"flags\t\t: {flags}\n")
    r = subprocess.run(["sh", str(pre), "install"], capture_output=True, text=True,
                       env={"CPUINFO": str(cpu), "PATH": os.environ["PATH"]})
    assert r.returncode == code
    assert ("kernel-hooks-ran" in r.stdout) == (code == 0)
    # upgrades are checked too; a removal never is
    r = subprocess.run(["sh", str(pre), "abort-upgrade"], capture_output=True, text=True,
                       env={"CPUINFO": str(cpu), "PATH": os.environ["PATH"]})
    assert r.returncode == 0

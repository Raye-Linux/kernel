#!/usr/bin/env python3
# The kernel is built with Clang and LLD (ThinLTO) and carries BORE.
# These read build.sh and the config fragment; nothing is built.
#
#   python3 -m pytest tests/test_clang_bore.py

import os
import re
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
BUILD = os.path.join(REPO, "build.sh")
CONFIG = os.path.join(REPO, "config", "raye.config")

with open(BUILD, encoding="utf-8") as f:
    BUILD_SH = f.read()


def one_liner(name):
    for line in BUILD_SH.splitlines():
        if line.startswith(name + "() {"):
            return line
    raise AssertionError(name + "() not found in build.sh")


def case_block(first_line):
    lines = [line.strip() for line in BUILD_SH.splitlines()]
    i = lines.index(first_line)
    j = next(k for k in range(i, len(lines)) if lines[k] == "esac")
    return "\n".join(lines[i:j + 1])


def run(script, cwd):
    return subprocess.run(["sh", "-c", script], cwd=cwd,
                          capture_output=True, text=True)


def test_config_asks_for_bore_and_thinlto():
    with open(CONFIG, encoding="utf-8") as f:
        text = f.read()
    for line in ("CONFIG_SCHED_BORE=y", "CONFIG_CC_IS_CLANG=y",
                 "CONFIG_LD_IS_LLD=y", "CONFIG_LTO_CLANG_THIN=y",
                 "# CONFIG_LTO_NONE is not set"):
        assert line in text.splitlines(), line


def makes_without_llvm(text):
    """make lines that do not pass "$llvm", directly or through the
    last `set --` before them when they run make "$@"."""
    missing, args = [], ""
    for line in text.splitlines():
        if re.match(r"\s*set -- ", line):
            args = line
        elif re.match(r"\s*make\s", line):
            via_args = '"$@"' in line and '"$llvm"' in args
            if '"$llvm"' not in line and not via_args:
                missing.append(line)
    return missing


def test_every_make_gets_llvm():
    makes = [l for l in BUILD_SH.splitlines()
             if re.match(r"\s*make\s", l)]
    assert len(makes) >= 2, makes
    assert makes_without_llvm(BUILD_SH) == []


def test_make_through_set_args_needs_llvm_in_them():
    assert makes_without_llvm('set -- -s "$llvm"\nmake "$@" bindeb-pkg') == []
    assert makes_without_llvm('set -- -s -j4\nmake "$@" bindeb-pkg') == ['make "$@" bindeb-pkg']
    assert makes_without_llvm('make -s olddefconfig') == ['make -s olddefconfig']


def compiler_check(tmp_path, compiler):
    gen = tmp_path / "include" / "generated"
    gen.mkdir(parents=True)
    (gen / "compile.h").write_text(
        '#define UTS_MACHINE\t\t"x86_64"\n'
        '#define LINUX_COMPILER\t\t"%s"\n' % compiler)
    lines = BUILD_SH.splitlines()
    first = next(l for l in lines if l.startswith("compiler=$("))
    script = "%s\n%s\nclang=21\n%s\n%s\necho ok" % (
        one_liner("say"), one_liner("die"), first,
        case_block("case $compiler in"))
    return run(script, tmp_path)


def test_clang_build_passes(tmp_path):
    r = compiler_check(tmp_path, "Ubuntu clang version 21.1.8 (6ubuntu1),"
                                 " Ubuntu LLD 21.1.8")
    assert r.returncode == 0, r.stderr
    assert "ok" in r.stdout


def test_gcc_build_stops(tmp_path):
    r = compiler_check(tmp_path, "x86_64-linux-gnu-gcc (Ubuntu 15.2.0) 15.2.0,"
                                 " GNU ld (GNU Binutils for Ubuntu) 2.45")
    assert r.returncode != 0
    assert "not built with clang" in r.stderr

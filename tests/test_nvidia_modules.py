#!/usr/bin/env python3
# nvidia/build-nvidia-modules.sh: NVIDIA's modules for the Raye kernel,
# signed with the Raye module key (EAC Linux v2 refuses a computer-made
# DKMS key), under the name raye-kernel-setup looks for next to the kernel.

import fnmatch
import os
import subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "nvidia", "build-nvidia-modules.sh")


def text():
    return open(SCRIPT, encoding="utf-8").read()


def test_script_is_valid_sh():
    assert subprocess.run(["sh", "-n", SCRIPT]).returncode == 0


def test_signs_every_module_with_the_raye_module_key_and_checks_it():
    s = text()
    assert '"$keys/raye-mok.key" "$keys/raye-mok.pem"' in s
    assert "Module signature appended" in s
    assert 'die "$m: not signed"' in s


def test_builds_with_the_kernels_clang():
    s = text()
    assert "CONFIG_CLANG_VERSION" in s
    assert 'LLVM="-$clang"' in s and 'CC="clang-$clang"' in s


def test_package_name_is_what_raye_kernel_setup_looks_for():
    # raye-kernel-setup: "$debs"/linux-modules-nvidia-"$1"-*-raye_*.deb
    s = text()
    assert "pkgname=linux-modules-nvidia-$branch-$rel" in s
    assert "deb=$out/${pkgname}_$nvver+raye${rev}_amd64.deb" in s
    name = "linux-modules-nvidia-580-open-7.0.14-44r4-raye_580.178.04-0ubuntu0.26.04.1+raye1_amd64.deb"
    assert fnmatch.fnmatch(name, "linux-modules-nvidia-580-open-*-raye_*.deb")


def test_the_signing_key_does_not_stay_behind():
    assert 'shred -u "$work/signing.pem"' in text()

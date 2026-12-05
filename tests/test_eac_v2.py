#!/usr/bin/env python3
# Easy Anti-Cheat Linux v2 (docs/eac-v2.md): the kernel half of the
# requirements is pinned in config/raye.config, checked by
# tools/eac-v2-check, and build.sh runs that check on every build.

import os
import shutil
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHECK = os.path.join(REPO, "tools", "eac-v2-check")
CONFIG = os.path.join(REPO, "config", "raye.config")
BUILD = os.path.join(REPO, "build.sh")

# a .config that meets every requirement: Ubuntu 7.0's values
GOOD = """\
CONFIG_MODULE_SIG=y
CONFIG_MODULE_SIG_ALL=y
CONFIG_EFI_STUB=y
CONFIG_LOAD_UEFI_KEYS=y
CONFIG_INTEGRITY_PLATFORM_KEYRING=y
CONFIG_TCG_TPM=y
CONFIG_TCG_TIS=y
CONFIG_TCG_CRB=y
CONFIG_AMD_IOMMU=y
CONFIG_INTEL_IOMMU=y
CONFIG_INTEL_IOMMU_DEFAULT_ON=y
CONFIG_IOMMU_DEFAULT_DMA_LAZY=y
# CONFIG_IOMMU_DEFAULT_PASSTHROUGH is not set
CONFIG_SECURITY_LOCKDOWN_LSM=y
CONFIG_SECURITY_LOCKDOWN_LSM_EARLY=y
CONFIG_LOCK_DOWN_IN_SECURE_BOOT=y
CONFIG_KEXEC_SIG=y
CONFIG_BPF_SYSCALL=y
CONFIG_BPF_LSM=y
CONFIG_LSM="landlock,lockdown,yama,integrity,apparmor,bpf"
"""


def run(tmp_path, text):
    cfg = tmp_path / ".config"
    cfg.write_text(text)
    return subprocess.run([CHECK, str(cfg)], capture_output=True, text=True)


def test_a_config_that_meets_everything_passes(tmp_path):
    r = run(tmp_path, GOOD)
    assert r.returncode == 0, r.stderr


@pytest.mark.parametrize("drop,expect", [
    ('CONFIG_LSM="landlock,lockdown,yama,integrity,apparmor,bpf"', "bpf missing"),
    ("CONFIG_BPF_LSM=y", "CONFIG_BPF_LSM"),
    ("CONFIG_TCG_TPM=y", "CONFIG_TCG_TPM"),
    ("CONFIG_SECURITY_LOCKDOWN_LSM=y", "CONFIG_SECURITY_LOCKDOWN_LSM"),
    ("CONFIG_MODULE_SIG=y", "CONFIG_MODULE_SIG "),
    ("CONFIG_INTEL_IOMMU_DEFAULT_ON=y", "CONFIG_INTEL_IOMMU_DEFAULT_ON"),
    ("CONFIG_KEXEC_SIG=y", "CONFIG_KEXEC_SIG"),
])
def test_each_missing_requirement_stops(tmp_path, drop, expect):
    text = GOOD.replace(drop + "\n", "")
    if drop.startswith("CONFIG_LSM"):
        text += 'CONFIG_LSM="landlock,lockdown,yama,integrity,apparmor"\n'
    r = run(tmp_path, text)
    assert r.returncode == 1
    assert expect in r.stderr


def test_iommu_passthrough_stops(tmp_path):
    text = GOOD.replace("# CONFIG_IOMMU_DEFAULT_PASSTHROUGH is not set",
                        "CONFIG_IOMMU_DEFAULT_PASSTHROUGH=y")
    r = run(tmp_path, text)
    assert r.returncode == 1 and "PASSTHROUGH" in r.stderr


def test_the_fragment_pins_every_requirement(tmp_path):
    # the options the check wants, as the fragment writes them: a later
    # Ubuntu kernel that drops one makes build.sh stop at the config step
    lines = {l.strip() for l in open(CONFIG, encoding="utf-8")}
    for want in GOOD.splitlines():
        if want.startswith("CONFIG_IOMMU_DEFAULT_DMA_LAZY"):
            continue
        assert want in lines, want
    # and what the fragment alone says passes the check
    r = run(tmp_path, "\n".join(l for l in lines if l.startswith(("CONFIG_", "# CONFIG_"))) + "\n")
    assert r.returncode == 0, r.stderr


def test_build_runs_the_check_on_the_merged_config():
    text = open(BUILD, encoding="utf-8").read()
    i_check = text.find('"$here/tools/eac-v2-check" .config')
    assert i_check != -1, "build.sh does not run tools/eac-v2-check on .config"
    # after the configuration is final, before the long compile
    assert text.find("olddefconfig") < i_check < text.find("bindeb-pkg LOCALVERSION")
    # and its failure stops the build
    line = text[i_check:text.find("\n", i_check)]
    assert "die" in line


def test_build_checks_the_image_signature():
    text = open(BUILD, encoding="utf-8").read()
    assert 'sbverify --cert "$keys/raye-boot.pem"' in text


def test_conflicting_duplicate_entries_stop(tmp_path):
    cfg = tmp_path / ".config"
    cfg.write_text(GOOD + 'CONFIG_TCG_TPM=n\n')
    r = run(tmp_path, cfg.read_text())
    assert r.returncode == 1
    assert "conflicting entries" in r.stderr
    assert "CONFIG_TCG_TPM" in r.stderr


def test_set_then_unset_entry_stops(tmp_path):
    cfg = tmp_path / ".config"
    cfg.write_text(GOOD + '# CONFIG_TCG_CRB is not set\n')
    r = run(tmp_path, cfg.read_text())
    assert r.returncode == 1
    assert "conflicting entries" in r.stderr
    assert "CONFIG_TCG_CRB" in r.stderr


def test_repeated_unset_entries_are_not_conflicts(tmp_path):
    text = GOOD.replace("# CONFIG_IOMMU_DEFAULT_PASSTHROUGH is not set\n", "")
    text += "# CONFIG_IOMMU_DEFAULT_PASSTHROUGH is not set\n"
    text += "# CONFIG_IOMMU_DEFAULT_PASSTHROUGH is not set\n"
    r = run(tmp_path, text)
    assert r.returncode == 0, r.stderr


def test_missing_config_file_is_reported(tmp_path):
    missing = tmp_path / "missing.config"
    r = subprocess.run([CHECK, str(missing)], capture_output=True, text=True)
    assert r.returncode == 1
    assert "cannot read configuration" in r.stderr


@pytest.mark.skipif(not shutil.which("python3"), reason="python3")
def test_check_reads_a_real_ubuntu_style_config(tmp_path):
    # comments and blank lines are not options
    r = run(tmp_path, "# comment\n\n" + GOOD)
    assert r.returncode == 0


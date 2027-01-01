"""Linux 7.3 candidate source and compatibility guards."""
import os
from pathlib import Path
import re
import shutil
import subprocess

import pytest


ROOT = Path(__file__).resolve().parent.parent
UPSTREAM = ROOT / "upstream"
SOURCE = os.environ.get("RAYE_UPSTREAM_TREE")
PATCH_HEADER = re.compile(r"^--- a/(\S+)", re.MULTILINE)


def test_changed_archive_stops_before_gpg(tmp_path):
    for name in ("archive", "config"):
        (tmp_path / name).write_text("unexpected contents")
    result = subprocess.run(
        ["sh", "-ec", '. "$1"; archive=archive; base_config=config; verify_upstream_source',
         "test", str(UPSTREAM / "sources.sh")],
        cwd=tmp_path, text=True, capture_output=True,
    )
    assert result.returncode == 1
    assert "archive: FAILED" in result.stdout
    assert "config: FAILED" in result.stdout
    assert "gpgv" not in result.stderr


def test_generic_guard_rejects_the_v3_config(tmp_path):
    cfg = tmp_path / ".config"
    cfg.write_text("CONFIG_X86_MINIMUM_CPU_FAMILY=64\n" + (UPSTREAM / "v3.config").read_text())
    result = subprocess.run([ROOT / "tools/x86-64-baseline-check", cfg],
                            text=True, capture_output=True)
    assert result.returncode == 1
    assert "CONFIG_RAYE_X86_64_V3" in result.stderr


@pytest.mark.skipif(not SOURCE, reason="set RAYE_UPSTREAM_TREE to pristine Linux 7.3.10")
@pytest.mark.parametrize("additional", [
    (),
    ("fair-default-slice.patch", "poc-selector.patch", "adios.patch"),
    ("bbr3.patch", "bbr3-name.patch"),
], ids=["baseline", "desktop", "network"])
def test_series_applies_in_order(tmp_path, additional):
    series = [UPSTREAM / name for name in (UPSTREAM / "series").read_text().splitlines()]
    series.extend(UPSTREAM / "patches" / name for name in additional)
    touched = {name for patch in series for name in PATCH_HEADER.findall(patch.read_text())}
    for name in touched:
        source = Path(SOURCE, name)
        if source.is_file():
            path = tmp_path / name
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, path)
    for patch in series:
        result = subprocess.run(["patch", "-p1", "--fuzz=0", "--forward", "--batch"],
                                cwd=tmp_path, input=patch.read_bytes(), capture_output=True)
        assert result.returncode == 0, f"{patch.name}\n{result.stdout.decode()}\n{result.stderr.decode()}"


def test_a_merge_never_hides_the_only_write_from_adios(tmp_path):
    # adios_has_work() reads the state without the lock. When a merge took the
    # only request out of the tree and put it back, the state said "no work"
    # for a moment, the queue did not run, and the write waited forever
    names = (UPSTREAM / "series").read_text().split()
    assert names.index("patches/adios-stuck-write.patch") == names.index("patches/adios.patch") + 1
    adios = (UPSTREAM / "patches/adios.patch").read_text()
    start = adios.index("diff --git a/block/adios.c ")
    fix = (UPSTREAM / "patches/adios-stuck-write.patch").read_text()
    for text in (adios[start:adios.index("diff --git ", start + 1)], fix):
        subprocess.run(["patch", "-p1", "--fuzz=0", "--forward", "--batch"],
                       cwd=tmp_path, input=text, text=True, check=True, capture_output=True)
    code = (tmp_path / "block/adios.c").read_text()
    body = code[code.index("static void adios_request_merged("):]
    body = body[:body.index("\n}\n")]
    assert "del_from_dl_tree(" not in body
    assert body.index("unlink_from_dl_tree(") < body.index("add_to_dl_tree(") < body.index("update_dl_state(")


def test_the_baseline_leaves_out_what_belongs_to_adios():
    left_out = re.findall(r"-e /(\S+\.patch)", (UPSTREAM / "prepare.sh").read_text())
    for name in (UPSTREAM / "series").read_text().split():
        if "+++ b/block/adios.c" in (UPSTREAM / name).read_text():
            assert Path(name).name in left_out


def test_memory_and_block_keep_their_upstream_defaults():
    # 2026-12-18: proactive compaction 0, watermark boost 0 and MGLRU
    # min_ttl 1 s let an order-3 kernel allocation end an app with 4.6 GB
    # of swap free on a 16 GB PC. 2026-12-22: rq_affinity 2, write_expire
    # 1 s, no front merges and THP defer+madvise gave no measured gain
    names = [line for line in (UPSTREAM / "series").read_text().split() if line.endswith(".patch")]
    text = "".join((UPSTREAM / name).read_text() for name in names)
    for path in ("mm/compaction.c", "mm/page_alloc.c", "mm/vmscan.c", "mm/huge_memory.c",
                 "block/mq-deadline.c", "include/linux/blkdev.h"):
        assert f"+++ b/{path}" not in text, path
    assert "RAYE_DESKTOP_DEFAULTS" not in (UPSTREAM / "sauce.config").read_text()


def test_upstream_config_pins_scheduler_scx_and_power_options():
    combined = (
        (UPSTREAM / "raye.config").read_text()
        + "\n"
        + (UPSTREAM / "sauce.config").read_text()
    )
    opts = {}
    for line in combined.splitlines():
        m = re.match(r"^(CONFIG_[A-Za-z0-9_]+)=(.*)$", line)
        if m:
            opts[m.group(1)] = m.group(2)
    expected = {
        "CONFIG_HZ_1000": "y",
        "CONFIG_PREEMPT_DYNAMIC": "y",
        "CONFIG_PREEMPT_LAZY": "y",
        "CONFIG_LTO_CLANG_THIN": "y",
        "CONFIG_SCHED_CLASS_EXT": "y",
        "CONFIG_DEBUG_INFO_BTF": "y",
        "CONFIG_BPF_JIT": "y",
        "CONFIG_BPF_JIT_ALWAYS_ON": "y",
        "CONFIG_SCHED_AUTOGROUP": "y",
        "CONFIG_SCHED_BORE": "y",
        "CONFIG_SCHED_POC_SELECTOR": "y",
        "CONFIG_MQ_IOSCHED_ADIOS": "y",
        "CONFIG_MQ_IOSCHED_DEFAULT_ADIOS": "y",
        "CONFIG_TCP_CONG_BBR3": "y",
        "CONFIG_DEFAULT_BBR3": "y",
        "CONFIG_X86_AMD_PSTATE": "y",
        "CONFIG_X86_AMD_PSTATE_DEFAULT_MODE": "3",
        "CONFIG_X86_INTEL_PSTATE": "y",
        "CONFIG_CPU_FREQ_DEFAULT_GOV_SCHEDUTIL": "y",
        "CONFIG_NTSYNC": "m",
        "CONFIG_ZRAM_BACKEND_ZSTD": "y",
        "CONFIG_TRANSPARENT_HUGEPAGE_MADVISE": "y",
        "CONFIG_TRANSPARENT_HUGEPAGE_SHMEM_HUGE_ADVISE": "y",
    }
    wrong = {k: opts.get(k) for k, v in expected.items() if opts.get(k) != v}
    assert not wrong, f"missing or changed in upstream configs: {wrong!r}"


def test_prepare_defaults_to_v3_and_build_forwards_pgo_vars():
    prep = (UPSTREAM / "prepare.sh").read_text()
    assert "cpu_target=${CPU_TARGET:-v3}" in prep
    assert "v3) localversion=-r${rev}v3-$flavour ;;" in prep
    assert "autofdo.config" in prep
    assert "propeller.config" in prep

    build = (ROOT / "build.sh").read_text()
    assert 'CLANG_AUTOFDO_PROFILE=$CLANG_AUTOFDO_PROFILE' in build
    assert 'CLANG_PROPELLER_PROFILE_PREFIX=$CLANG_PROPELLER_PROFILE_PREFIX' in build
    assert 'grep -qx \'CONFIG_RAYE_X86_64_V3=y\' .config' in build


def new_options(tmp_path, off_text):
    (tmp_path / "base").write_text("CONFIG_OLD=m\n# CONFIG_KNOWN is not set\n")
    (tmp_path / "off").write_text(off_text)
    (tmp_path / "frag").write_text("CONFIG_WANTED=m\n")
    (tmp_path / "config").write_text(
        "CONFIG_OLD=m\n# CONFIG_KNOWN is not set\nCONFIG_WANTED=m\n# CONFIG_HID_NEW is not set\n")
    return subprocess.run(
        [str(UPSTREAM.parent / "tools/new-options-check"),
         *(str(tmp_path / n) for n in ("config", "base", "off", "frag"))],
        capture_output=True, text=True)


def test_a_new_driver_left_off_stops_the_build(tmp_path):
    result = new_options(tmp_path, "# HID_NEW in a comment does not count\n")
    assert result.returncode == 1
    assert result.stderr.split("\n")[1:] == ["HID_NEW", ""]


def test_a_new_option_with_a_written_reason_passes(tmp_path):
    assert new_options(tmp_path, "# why\nHID_NEW OTHER\n").returncode == 0


def test_no_option_is_both_enabled_and_left_off():
    enabled = set(re.findall(r"^CONFIG_(\w+)=", (UPSTREAM / "drivers.config").read_text(), re.M))
    off = {n for l in (UPSTREAM / "drivers-off.list").read_text().splitlines()
           for n in l.split("#")[0].split()}
    assert enabled and off and not enabled & off

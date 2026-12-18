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


@pytest.mark.skipif(not SOURCE, reason="set RAYE_UPSTREAM_TREE to pristine Linux 7.3.8")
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


def test_desktop_defaults_keep_upstream_memory_defaults():
    # 2026-12-18: proactive compaction 0, watermark boost 0 and MGLRU
    # min_ttl 1 s let an order-3 kernel allocation end an app with 4.6 GB
    # of swap free on a 16 GB PC; raye-base sets the upstream values too
    text = (UPSTREAM / "patches" / "raye-desktop-defaults.patch").read_text()
    for path in ("mm/compaction.c", "mm/page_alloc.c", "mm/vmscan.c"):
        assert f"+++ b/{path}" not in text, path

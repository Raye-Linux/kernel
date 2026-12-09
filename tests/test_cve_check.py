#!/usr/bin/env python3
# tools/cve-check: build.sh stops when the patched tree still has a known
# hole, so a patch that drops out of the series cannot ship quietly.

import os
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
CHECK = os.path.join(REPO, "tools", "cve-check")
BUILD = os.path.join(REPO, "build.sh")
REASM = "net/ipv6/netfilter/nf_conntrack_reasm.c"
PATCH = os.path.join(
    REPO, "patches", "0023-netfilter-nf_conntrack-avoid-truncating-IPv6-nexthdr-offset.patch")


def tree(tmp_path, offset_type):
    f = tmp_path / REASM
    f.parent.mkdir(parents=True)
    f.write_text("\tconst int netoff = skb_network_offset(skb);\n"
                 f"\t{offset_type} prev_nhoff = netoff + offsetof(struct ipv6hdr, nexthdr);\n")
    return tmp_path


def run(path):
    return subprocess.run([CHECK, str(path)], capture_output=True, text=True)


@pytest.mark.parametrize("offset_type", ["u8", "u8\t", "__u8", "uint8_t", "unsigned char"])
def test_vulnerable_tree_is_refused(tmp_path, offset_type):
    r = run(tree(tmp_path, offset_type))
    assert r.returncode == 1
    assert "CVE-2026-139281" in r.stderr


def test_fixed_tree_passes(tmp_path):
    assert run(tree(tmp_path, "int")).returncode == 0


def test_missing_file_is_refused(tmp_path):
    # a check that cannot find what it checks must not pass
    assert run(tmp_path).returncode == 1


def test_the_series_carries_the_fix():
    with open(PATCH, encoding="utf-8") as f:
        text = f.read()
    assert "-\tu8 prev_nhoff" in text and "+\tint prev_nhoff" in text


def test_renamed_offset_is_refused(tmp_path):
    # nothing proves the fix is there any more: refuse rather than pass
    tree(tmp_path, "int")
    (tmp_path / REASM).write_text("\tint nhoff = 0;\n")
    assert run(tmp_path).returncode == 1


def test_build_runs_the_check_on_every_build():
    # after the block that patches only once, not inside it: a tree kept
    # from an earlier run is checked too
    with open(BUILD, encoding="utf-8") as f:
        lines = f.read().splitlines()
    call = next(i for i, l in enumerate(lines) if l.startswith('"$here/tools/cve-check" .'))
    block = next(i for i, l in enumerate(lines) if l.startswith("if [ ! -f .raye-patches ]"))
    end = next(i for i in range(block, len(lines)) if lines[i] == "fi")
    assert call > end

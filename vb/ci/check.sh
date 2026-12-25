#!/bin/sh
# Local and CI entry point for the vb component.
#
#   vb/ci/check.sh
#
# Needs no root and never touches a real boot partition: the signing tests
# build a sandbox under a TemporaryDirectory and pass it with --sysroot.
set -eu
here=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
repo=$(CDPATH= cd -- "$here/../.." && pwd)
cd "$repo"

echo "== vb selftest =="
./vb/vb selftest

echo "== vb models =="
./vb/vb models --json >/dev/null

echo "== vb status (read-only) =="
./vb/vb status --json >/dev/null

echo "== unit tests =="
python3 -m unittest discover -s tests -p 'test_vb*.py' -v

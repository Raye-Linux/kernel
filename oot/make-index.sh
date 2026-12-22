#!/bin/sh
# Turns the <package>.modaliases files of oot/build-oot-module.sh into
# raye-base's driver index (release/drivers/raye-modules.index): one line
# per device pattern,
#
#   <modalias pattern> TAB <metapackage> TAB <module>
#
# the metapackage being linux-modules-<name>-raye, which meta/build-meta.sh
# builds and which follows the newest Raye kernel. raye-hw-drivers reads
# it to install the driver of a device the kernel tree has none for.
#
#   oot/make-index.sh <folder with *.modaliases> > raye-modules.index
set -eu
dir=${1:?"usage: make-index.sh <folder with *.modaliases>"}
echo "# Raye Linux: devices whose driver is a Raye-built out-of-tree module."
echo "# Made by kernel/oot/make-index.sh; do not edit by hand."
found=
for f in "$dir"/linux-modules-*-raye.modaliases; do
    [ -e "$f" ] || continue
    pkg=${f##*/}; pkg=${pkg%.modaliases}
    # linux-modules-<name>-<x.y.z>-<abi>-raye -> linux-modules-<name>-raye
    meta=$(printf '%s\n' "$pkg" | sed -E 's/-[0-9]+\.[0-9]+\.[0-9]+-[^-]+-raye$/-raye/')
    [ "$meta" != "$pkg" ] || { echo "make-index.sh: $pkg is not named after a Raye kernel" >&2; exit 1; }
    # the name meta/build-meta.sh gives it (see apt_name there)
    [ "$meta" != linux-modules-broadcom-sta-raye ] || meta=linux-modules-broadcom-wl-raye
    awk -F '\t' -v m="$meta" 'NF == 2 && $1 != "" { print $1 "\t" m "\t" $2 }' "$f"
    found=yes
done | sort -u

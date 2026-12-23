#!/bin/sh
# Replay XanMod's LTS series on each new Ubuntu kernel, without anyone
# watching -- and stop, loudly, the moment that would mean shipping
# something nobody read.
#
#   ./xanmod-lts-update.sh            check (the DEFAULT): says what moved,
#                                     builds NOTHING
#   ./xanmod-lts-update.sh apply      refuses: see below
#
# This followed XanMod's LTS patches on Ubuntu's 7.0 kernel. build.sh builds
# Linux from kernel.org only since 2026-12-23, so apply always refuses. The
# chain that built is at the tag
# linux-image-7.0.14-44r5-raye/7.0.0-44.44+raye5.
# docs/xanmod-lts.md is the measurement; xanmod/manifest.txt is the reviewed
# verdict per patch.
#
# Environment, all with sane defaults (the tests use them to doctor a run):
#   KEYS                   the raye-mok / raye-boot pairs, as build.sh wants
#   RAYE_CHAIN_MIN_GO      free space demanded before a build (default 50)
#   RAYE_XANMOD_MANIFEST   the reviewed verdicts (default xanmod/manifest.txt)
#   RAYE_CHAIN_OFFLINE=1   skip the two network lookups and say so
#   RAYE_CHAIN_WORK        where the build would happen (default ./work)

set -eu
here=$(cd "$(dirname "$0")" && pwd)
mode=${1:-check}
keys=${KEYS:-/var/lib/raye-release}
min_go=${RAYE_CHAIN_MIN_GO:-50}
manifeste=${RAYE_XANMOD_MANIFEST:-$here/xanmod/manifest.txt}
work=${RAYE_CHAIN_WORK:-$here/work}
etat=$here/xanmod/etat.txt

case $mode in
    check|apply) ;;
    *) echo "usage: $0 [check|apply]   (check is the default)" >&2; exit 2 ;;
esac

say() { printf '==> %s\n' "$*"; }

# Every missing precondition is named, and the refusal comes at the end.
# Stopping at the first one makes a run tell you a third of what is wrong,
# so the next run tells you another third.
manques=""
manque() { manques="$manques
  - $1"; }

say "mode: $mode (check is the default; it builds nothing)"

# ---------------------------------------------------------------- what moved
etiquette=""
version_ubuntu=""
if [ "${RAYE_CHAIN_OFFLINE:-}" = 1 ]; then
    say "offline: the XanMod tag and the Ubuntu version were not looked up"
else
    etiquette=$(python3 "$here/xanmod_lts.py" tag 2>/dev/null || true)
    version_ubuntu=$(python3 "$here/xanmod_lts.py" ubuntu 2>/dev/null || true)
    [ -n "$etiquette" ] || manque "cannot read XanMod's newest LTS tag (network?)"
    [ -n "$version_ubuntu" ] || manque "cannot read Ubuntu's newest kernel (network?)"
    say "XanMod LTS: ${etiquette:-unknown}   Ubuntu kernel: ${version_ubuntu:-unknown}"
    if [ -f "$etat" ]; then
        connu=$(cat "$etat")
        if [ "$connu" = "$etiquette $version_ubuntu" ]; then
            say "unchanged since the last run ($connu): there is nothing to do"
        else
            say "MOVED: was '$connu', now '$etiquette $version_ubuntu'"
        fi
    else
        say "no $etat yet: this is the first run"
    fi
fi

# ------------------------------------------------------------- preconditions
# The series must be reviewed patch by patch. This is the central guard: a
# patch XanMod added that nobody looked at stops the chain, by name.
if ! python3 "$here/xanmod_lts.py" --have >/dev/null 2>&1; then
    manque "no usable manifest of reviewed verdicts; ./xanmod_lts.py review <tag>"
fi
[ -r "$manifeste" ] || manque "RAYE_XANMOD_MANIFEST: cannot read $manifeste"

# The modules are signed with the Raye key. Without it the build ends with a
# kernel whose modules Secure Boot refuses -- dm-crypt first, so an encrypted
# disk never opens. That has to be refused before the hour of compiling, not
# after.
for f in raye-mok.key raye-mok.pem raye-boot.key raye-boot.pem; do
    [ -r "$keys/$f" ] || manque "KEYS: $keys/$f is missing or unreadable"
done

# A kernel build wants tens of gigabytes. Started on a disk that cannot hold
# it, it fills the disk shared with everything else and then fails in the
# middle of a link, looking like a compiler bug.
libre_go=$(df -BG --output=avail "$(dirname "$work")" 2>/dev/null |
           tail -1 | tr -dc '0-9')
libre_go=${libre_go:-0}
if [ "$libre_go" -lt "$min_go" ]; then
    manque "disk: ${libre_go} GB free where the build goes, ${min_go} GB demanded"
fi

manque "build.sh: it no longer builds Ubuntu's kernel, so there is nothing to apply this to"

# -------------------------------------------------------------------- verdict
printf '\n%s\n' "these preconditions are not met:$manques"
echo
echo "nothing was built."
[ "$mode" = apply ] && exit 1
say "check only reports"

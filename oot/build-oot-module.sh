#!/bin/sh
# Builds an out-of-tree driver for the Raye kernel from its DKMS source
# package and signs it with the Raye module key, as one package:
#
#   linux-modules-<name>-<kernel release>_<source version>+raye<N>_amd64.deb
#
# Some Wi-Fi cards, webcams and sound cards have no driver in the kernel
# tree; Ubuntu ships theirs as DKMS sources, built on the computer and
# signed with a key made there. Easy Anti-Cheat Linux v2 refuses any
# enrolled key it does not know, and the Raye kernel is built with Clang,
# so these are built here, like NVIDIA's, and signed like every module of
# the kernel. Raye's driver check (raye-hw-drivers) installs them on the
# computers that have the device, never DKMS.
#
#   KEYS=<folder with raye-mok.key/.pem> oot/build-oot-module.sh \
#       <linux-headers-<rel>.deb> <name>-dkms.deb <out dir>
#
# Only sources listed in RECIPES below are built: each says which modules
# it makes and which devices Raye installs it for. Besides the .deb, it
# writes <out>/<package>.modaliases: the device patterns of those
# devices, read from the built modules (oot/make-index.sh turns them into
# raye-base's driver index).
set -eu
here=$(cd "$(dirname "$0")" && pwd)
headers=${1:?"usage: build-oot-module.sh <headers.deb> <dkms source.deb> <out>"}
source_deb=${2:?"<name>-dkms .deb"}
out=${3:?"output folder"}
keys=${KEYS:?"KEYS: folder with raye-mok.key and raye-mok.pem"}
rev=${OOT_REV:-1}
jobs=${JOBS:-$(nproc)}
work=${WORK:-$(mktemp -d)}

die() { echo "build-oot-module.sh: $*" >&2; exit 1; }
say() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }

# recipe <dkms package>: sets name (package part), modules (built .ko
# names), ids (file in the source package listing the PCI/USB ids Raye
# installs it for, "vvvvdddd" one per line, # comments; empty = every
# alias of the modules), free (ids of that list a driver of the kernel
# tree runs: never installed by itself for them), desc and limit (what
# the package description warns about)
recipe() {
    free='' limit=''
    case $1 in
        broadcom-sta-dkms)
            name=broadcom-sta modules=wl
            ids=usr/share/broadcom-sta/broadcom-sta.ids
            # BCM4313: brcmsmac, with its firmware in linux-firmware
            free="14E44313 14E44727"
            desc="Broadcom STA Wi-Fi driver (BCM4352, BCM4360, BCM43142 and more)"
            limit=" .
 This is Broadcom's own closed driver: some of the processor protections of
 the kernel do not cover it. A USB Wi-Fi adapter or a cable avoids it." ;;
        *) return 1 ;;
    esac
}

[ -r "$keys/raye-mok.key" ] && [ -r "$keys/raye-mok.pem" ] || die "missing raye-mok.key/.pem in $keys"
spkg=$(dpkg-deb -f "$source_deb" Package)
recipe "$spkg" || die "$spkg: no recipe, Raye does not build it"
sver=$(dpkg-deb -f "$source_deb" Version)
upstream=${sver%%-*}

mkdir -p "$work/h" "$work/s" "$out"
dpkg-deb -x "$headers" "$work/h"
dpkg-deb -x "$source_deb" "$work/s"
hdr=$(ls -d "$work"/h/usr/src/linux-headers-*-raye 2>/dev/null | head -n 1)
[ -n "$hdr" ] && [ -f "$hdr/.config" ] || die "$headers holds no Raye kernel headers with a .config"
rel=${hdr##*/linux-headers-}
src=$(ls -d "$work"/s/usr/src/*/ 2>/dev/null | head -n 1)
[ -n "$src" ] && [ -f "$src/dkms.conf" ] || die "no DKMS sources in $source_deb"
clang=$(sed -n 's/^CONFIG_CLANG_VERSION=\([0-9][0-9]\).*/\1/p' "$hdr/.config")
case $clang in [0-9][0-9]) ;; *) die "the kernel in $headers was not built with Clang" ;; esac
hash=$(sed -n 's/^CONFIG_MODULE_SIG_HASH="\(.*\)"$/\1/p' "$hdr/.config")
[ -n "$hash" ] || die "no CONFIG_MODULE_SIG_HASH in the headers' .config"

# the patches dkms.conf asks for, in its order
for p in $(sed -n 's/^PATCH\[[0-9]*\]="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' "$src/dkms.conf"); do
    patch -d "$src" -p1 --forward < "$src/patches/$p" >/dev/null || die "patch $p does not apply"
done
# then Raye's, for kernels newer than the source
for p in "$here"/patches/"$name"/*.patch; do
    [ -e "$p" ] || continue
    patch -d "$src" -p1 --forward --fuzz=0 < "$p" >/dev/null || die "$(basename "$p") does not apply"
done

say "$spkg $upstream for $rel, Clang $clang"
make -s -C "$hdr" M="${src%/}" -j"$jobs" KERNELRELEASE="$rel" \
    LLVM="-$clang" CC="clang-$clang" LD="ld.lld-$clang" modules

say "Signing with the Raye module key"
signer=$work/sign-file
if [ -x "$hdr/scripts/sign-file" ]; then
    signer=$hdr/scripts/sign-file
else
    cc -o "$signer" "$hdr/scripts/sign-file.c" -lcrypto
fi
cat "$keys/raye-mok.key" "$keys/raye-mok.pem" > "$work/signing.pem"
chmod 600 "$work/signing.pem"
openssl x509 -in "$keys/raye-mok.pem" -outform DER -out "$work/signing.x509"
pkgname=linux-modules-$name-$rel
root=$work/pkg
dest=$root/lib/modules/$rel/updates/raye/$name
mkdir -p "$dest" "$root/DEBIAN"
: > "$work/aliases"
for m in $modules; do
    ko=$(find "$src" -name "$m.ko" | head -n 1)
    [ -n "$ko" ] || die "$m.ko was not built"
    modinfo -F vermagic "$ko" | grep -q "^$rel " || die "$m.ko is not built for $rel"
    "$signer" "$hash" "$work/signing.pem" "$work/signing.x509" "$ko"
    tail -c 28 "$ko" | grep -q 'Module signature appended' || die "$m.ko: not signed"
    modinfo -F alias "$ko" | sed "s/\$/	$m/" >> "$work/aliases"
    cp "$ko" "$dest/"
done
shred -u "$work/signing.pem" 2>/dev/null || rm -f "$work/signing.pem"

# the devices Raye installs it for: the curated ids when the source has
# them (the module matches a whole class and sorts the cards out when it
# probes; the others work with a driver of the kernel tree), else all
patterns=$out/$pkgname.modaliases
if [ -n "$ids" ]; then
    [ -r "$work/s/$ids" ] || die "no $ids in $source_deb"
    grep -q '^pci:' "$work/aliases" || die "$modules has no PCI alias, the ids cannot be its"
    sed 's/#.*//' "$work/s/$ids" | tr 'a-f' 'A-F' | grep -E '^[0-9A-F]{8}$' |
        grep -vxF "$(printf '%s\n' ${free:-none})" |
        sed "s/^\(....\)\(....\)\$/pci:v0000\1d0000\2sv*sd*bc*sc*i*\t$modules/" > "$patterns"
else
    cp "$work/aliases" "$patterns"
fi
[ -s "$patterns" ] || die "no device pattern for $pkgname"
find "$dest" -name '*.ko' -print0 | xargs -0 zstd -q -19 --rm

# the source's modprobe.d (blacklists of the tree's drivers for the same
# cards), named per kernel so two builds side by side do not clash
if ls "$work"/s/etc/modprobe.d/*.conf >/dev/null 2>&1; then
    mkdir -p "$root/usr/lib/modprobe.d"
    cat "$work"/s/etc/modprobe.d/*.conf > "$root/usr/lib/modprobe.d/raye-$name-$rel.conf"
fi

cat > "$root/DEBIAN/control" <<CTL
Package: $pkgname
Version: $sver+raye$rev
Architecture: amd64
Section: kernel
Priority: optional
Maintainer: Raye Linux <contact@rayelinux.com>
Depends: linux-image-$rel
Conflicts: $spkg
Description: $desc for the Raye kernel $rel
 Built for the Raye kernel $rel and signed with the Raye module key, so
 it loads with Secure Boot on and no key of the computer's own has to be
 enrolled.${limit:+
$limit}
CTL
"$here/../tools/deb-papers" "$root" "$work/s/usr/share/doc/$spkg/copyright"
for s in postinst postrm; do
    printf '#!/bin/sh\nset -e\nif [ -d /lib/modules/%s ]; then depmod -a %s || true; fi\n' "$rel" "$rel" > "$root/DEBIAN/$s"
    chmod 755 "$root/DEBIAN/$s"
done
(cd "$root" && find . -path ./DEBIAN -prune -o -type f -printf '%P\0' | sort -z | xargs -0 md5sum) > "$root/DEBIAN/md5sums"
deb=$out/${pkgname}_$sver+raye${rev}_amd64.deb
dpkg-deb --root-owner-group -b "$root" "$deb" >/dev/null
say "Done: $deb ($(wc -l < "$patterns") device patterns)"

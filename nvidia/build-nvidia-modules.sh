#!/bin/sh
# Builds NVIDIA's kernel modules for the Raye kernel and signs them with
# the Raye module key, as one package:
#
#   linux-modules-nvidia-<branch>-<kernel release>_<driver version>+raye<N>_amd64.deb
#
# Ubuntu's prebuilt NVIDIA modules are linked and signed for Ubuntu's own
# kernel and never load on this one; a DKMS build on the computer would
# be signed with a key made there, which Secure Boot accepts only once it
# is enrolled, and Easy Anti-Cheat Linux v2 refuses any enrolled key it
# does not know. These are built here, with the compiler the kernel was
# built with, and signed like every other module of the kernel.
#
#   KEYS=<folder with raye-mok.key/.pem> nvidia/build-nvidia-modules.sh \
#       <linux-headers-<rel>.deb> <nvidia-kernel-source-<branch>.deb> <out dir>
#
# Runs as root (or not) in a resolute system with clang-<n> and lld-<n>
# installed, n being the Clang the kernel was built with (read from the
# headers). Nothing is installed: both packages are unpacked in WORK.
# raye-kernel-setup finds the result by its name next to the kernel.
set -eu
headers=${1:?"usage: build-nvidia-modules.sh <headers.deb> <nvidia-kernel-source.deb> <out>"}
source_deb=${2:?"nvidia-kernel-source-<branch> .deb"}
out=${3:?"output folder"}
keys=${KEYS:?"KEYS: folder with raye-mok.key and raye-mok.pem"}
rev=${NV_REV:-1}
jobs=${JOBS:-$(nproc)}
work=${WORK:-$(mktemp -d)}

here=$(cd "$(dirname "$0")" && pwd)
die() { echo "build-nvidia-modules.sh: $*" >&2; exit 1; }
say() { printf '\033[1;35m==>\033[0m %s\n' "$*"; }

[ -r "$keys/raye-mok.key" ] && [ -r "$keys/raye-mok.pem" ] || die "missing raye-mok.key/.pem in $keys"
pkg=$(dpkg-deb -f "$source_deb" Package)
case $pkg in
    nvidia-kernel-source-*) branch=${pkg#nvidia-kernel-source-} ;;
    *) die "$source_deb is not an nvidia-kernel-source package ($pkg)" ;;
esac
nvver=$(dpkg-deb -f "$source_deb" Version)
upstream=${nvver%%-*}          # 580.178.04
major=${upstream%%.*}          # 580

mkdir -p "$work/h" "$work/s" "$out"
dpkg-deb -x "$headers" "$work/h"
dpkg-deb -x "$source_deb" "$work/s"
hdr=$(ls -d "$work"/h/usr/src/linux-headers-*-raye 2>/dev/null | head -n 1)
[ -n "$hdr" ] && [ -f "$hdr/.config" ] || die "$headers holds no Raye kernel headers with a .config"
rel=${hdr##*/linux-headers-}
src=$work/s/usr/src/nvidia-$upstream
[ -f "$src/Makefile" ] || die "no NVIDIA sources in $source_deb"
clang=$(sed -n 's/^CONFIG_CLANG_VERSION=\([0-9][0-9]\).*/\1/p' "$hdr/.config")
case $clang in [0-9][0-9]) ;; *) die "the kernel in $headers was not built with Clang" ;; esac
hash=$(sed -n 's/^CONFIG_MODULE_SIG_HASH="\(.*\)"$/\1/p' "$hdr/.config")
[ -n "$hash" ] || die "no CONFIG_MODULE_SIG_HASH in the headers' .config"

say "NVIDIA $upstream ($branch) for $rel, Clang $clang"
make -s -C "$src" -j"$jobs" SYSSRC="$hdr" SYSOUT="$hdr" KERNEL_UNAME="$rel" \
    LLVM="-$clang" CC="clang-$clang" LD="ld.lld-$clang" modules

say "Signing with the Raye module key"
signer=$work/sign-file
# the headers ship the kernel's sign-file; build it from its source if not
if [ -x "$hdr/scripts/sign-file" ]; then
    signer=$hdr/scripts/sign-file
else
    cc -o "$signer" "$hdr/scripts/sign-file.c" -lcrypto
fi
cat "$keys/raye-mok.key" "$keys/raye-mok.pem" > "$work/signing.pem"
chmod 600 "$work/signing.pem"
openssl x509 -in "$keys/raye-mok.pem" -outform DER -out "$work/signing.x509"
pkgname=linux-modules-nvidia-$branch-$rel
root=$work/pkg
dest=$root/lib/modules/$rel/kernel/nvidia-$branch
mkdir -p "$dest" "$root/DEBIAN"
n=0
for m in $(find "$src" -maxdepth 1 -name '*.ko'); do
    "$signer" "$hash" "$work/signing.pem" "$work/signing.x509" "$m"
    tail -c 28 "$m" | grep -q 'Module signature appended' || die "$m: not signed"
    cp "$m" "$dest/"
    n=$((n + 1))
done
shred -u "$work/signing.pem" 2>/dev/null || rm -f "$work/signing.pem"
[ "$n" -ge 4 ] || die "only $n modules built (nvidia, -modeset, -drm, -uvm expected)"
find "$dest" -name '*.ko' -print0 | xargs -0 zstd -q -19 --rm

cat > "$root/DEBIAN/control" <<CTL
Package: $pkgname
Version: $nvver+raye$rev
Architecture: amd64
Section: kernel
Priority: optional
Maintainer: Raye Linux <contact@rayelinux.com>
Depends: linux-image-$rel, nvidia-kernel-common-$major (>= $upstream)
Provides: nvidia-dkms-$branch (= $nvver), nvidia-prebuilt-kernel
Description: NVIDIA $upstream kernel modules for the Raye kernel $rel
 NVIDIA's $branch kernel modules built for the Raye kernel $rel and
 signed with the Raye module key, so they load with Secure Boot on and
 no key of the computer's own has to be enrolled.
CTL
"$here/../tools/deb-papers" "$root" "$work/s/usr/share/doc/$pkg/copyright"
for s in postinst postrm; do
    printf '#!/bin/sh\nset -e\nif [ -d /lib/modules/%s ]; then depmod -a %s || true; fi\n' "$rel" "$rel" > "$root/DEBIAN/$s"
    chmod 755 "$root/DEBIAN/$s"
done
(cd "$root" && find . -path ./DEBIAN -prune -o -type f -printf '%P\0' | sort -z | xargs -0 md5sum) > "$root/DEBIAN/md5sums"
deb=$out/${pkgname}_$nvver+raye${rev}_amd64.deb
dpkg-deb --root-owner-group -b "$root" "$deb" >/dev/null
say "Done: $deb ($n modules)"

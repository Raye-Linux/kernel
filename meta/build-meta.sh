#!/bin/sh
# Builds the archive packages that always point at the newest Raye kernel,
# the way Ubuntu's linux-generic does for its own:
#
#   linux-raye                          image and headers
#   linux-image-raye                    linux-image-<release>
#   linux-headers-raye                  linux-headers-<release>
#   linux-modules-nvidia-<branch>-raye  NVIDIA's <branch> modules for it
#   linux-modules-<name>-raye           an out-of-tree driver for it
#                                       (oot/build-oot-module.sh)
#
# A kernel update is a new build of these: apt sees new dependencies and
# installs the new kernel next to the one in use (each build has a release
# of its own), which stays as the fallback.
#
# The NVIDIA one stands in for nvidia-dkms-<branch>, which NVIDIA's driver
# depends on: without it apt would install DKMS, which builds the modules
# on the computer and signs them with a key made there (Easy Anti-Cheat
# Linux v2 refuses any enrolled key it does not know). It also holds back
# a newer driver from Ubuntu until Raye has built the modules for it.
#
#   meta/build-meta.sh <out> <linux-image-<rel>.deb> <linux-headers-<rel>.deb> \
#       [linux-modules-nvidia-<branch>-<rel>.deb | linux-modules-<name>-<rel>.deb ...]
set -eu
here=$(cd "$(dirname "$0")" && pwd)
out=${1:?"usage: build-meta.sh <out> <image.deb> <headers.deb> [nvidia modules .deb ...]"}
image=${2:?"linux-image-<release>.deb"}
headers=${3:?"linux-headers-<release>.deb"}
shift 3

die() { echo "build-meta.sh: $*" >&2; exit 1; }

ipkg=$(dpkg-deb -f "$image" Package)
case $ipkg in linux-image-*-raye) ;; *) die "$image is not a Raye kernel ($ipkg)" ;; esac
rel=${ipkg#linux-image-}
kver=$(dpkg-deb -f "$image" Version)
[ "$(dpkg-deb -f "$headers" Package)" = "linux-headers-$rel" ] ||
    die "$headers is not the headers of $rel"
[ "$(dpkg-deb -f "$headers" Version)" = "$kver" ] || die "$headers is not version $kver"

work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
mkdir -p "$out"

# meta <package> <version> <depends> <description> [extra control lines]
# apt name of driver $1. raye-base before 1.0.48 asks for broadcom-sta by
# itself, also on cards a free driver runs: it must not find it
apt_name() { case $1 in broadcom-sta) echo broadcom-wl ;; *) echo "$1" ;; esac; }

meta() {
    p=$1 v=$2 d=$3 desc=$4 extra=${5:-}
    root=$work/$p
    mkdir -p "$root/DEBIAN" "$root/usr/share/doc/$p"
    {
        echo "Package: $p"
        echo "Version: $v"
        echo "Architecture: amd64"
        echo "Section: kernel"
        echo "Priority: optional"
        echo "Maintainer: Raye Linux <contact@rayelinux.com>"
        echo "Depends: $d"
        [ -n "$extra" ] && printf '%s\n' "$extra"
        echo "Description: $desc"
        echo " This package depends on the newest Raye kernel build, so that"
        echo " updates bring each new Raye kernel in next to the one in use."
        case $p in *-broadcom-wl*)
            echo " ."
            echo " This is Broadcom's own closed driver: some of the processor protections of"
            echo " the kernel do not cover it. A USB Wi-Fi adapter or a cable avoids it." ;;
        esac
    } > "$root/DEBIAN/control"
    "$here/../tools/deb-papers" "$root" "$here/copyright"
    printf 'Raye Linux metapackage. See /usr/share/doc/linux-raye.\n' > "$root/usr/share/doc/$p/README"
    # One package owns the GRUB setting even with several images installed.
    if [ "$p" = linux-image-raye ]; then
        cfg=/etc/default/grub.d/63-raye-crash-lang.cfg
        install -D -m 644 "$here/63-raye-crash-lang.cfg" "$root$cfg"
        printf '%s\n' "$cfg" > "$root/DEBIAN/conffiles"
        cat > "$root/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = configure ] && command -v update-grub >/dev/null 2>&1; then
    update-grub
fi
EOF
        chmod 755 "$root/DEBIAN/postinst"
    fi
    # GRUB rates r1v3 below r1, so the generic kernel would stay first: raye-kernel-v3
    # puts its kernel on top while installed (not a conffile: removing the package undoes it)
    if [ "$p" = raye-kernel-v3 ]; then
        install -d "$root/etc/default/grub.d"
        printf 'GRUB_TOP_LEVEL=/boot/vmlinuz-%s\n' "$rel" > "$root/etc/default/grub.d/64-raye-kernel-v3.cfg"
        for script in postinst postrm; do
            printf '%s\n' '#!/bin/sh' 'set -e' 'case "$1" in' \
                '    configure|remove|purge) command -v update-grub >/dev/null 2>&1 && update-grub || true ;;' \
                'esac' > "$root/DEBIAN/$script"
            chmod 755 "$root/DEBIAN/$script"
        done
    fi
    dpkg-deb --root-owner-group -b "$root" "$out/${p}_${v}_amd64.deb" >/dev/null
    echo "$out/${p}_${v}_amd64.deb"
}

# The x86-64-v3 kernel is never what linux-raye follows: those names stay on
# the generic kernel, which starts on every PC. The v3 build gets names of its
# own, installed only by "raye-apt-v3 enable" on a PC that opted in:
#   raye-kernel-v3                       image and headers
#   raye-kernel-v3-nvidia-<branch>       NVIDIA's modules for it
#   raye-kernel-v3-modules-<name>        an out-of-tree driver (broadcom-wl) for it
case $rel in
    *v3-raye)
        meta raye-kernel-v3 "$kver" "$ipkg (= $kver), linux-headers-$rel (= $kver)" \
            "Raye kernel built for x86-64-v3 processors (image and headers)"
        for nv in "$@"; do
            npkg=$(dpkg-deb -f "$nv" Package)
            case $npkg in
                linux-modules-*-"$rel") ;;
                *) die "$nv is not kernel modules for $rel ($npkg)" ;;
            esac
            name=${npkg#linux-modules-}; name=${name%-"$rel"}
            case $name in
                nvidia-*) mname=raye-kernel-v3-$name ;;
                *) mname=raye-kernel-v3-modules-$(apt_name "$name") ;;
            esac
            meta "$mname" "$kver" "$npkg (= $(dpkg-deb -f "$nv" Version))" \
                "$name kernel modules for the Raye x86-64-v3 kernel"
        done
        exit 0 ;;
esac

meta linux-image-raye "$kver" "linux-image-$rel (= $kver)" "Raye kernel (newest image)"
meta linux-headers-raye "$kver" "linux-headers-$rel (= $kver)" "Raye kernel (newest headers)"
meta linux-raye "$kver" "linux-image-raye (= $kver), linux-headers-raye (= $kver)" \
    "Raye kernel (image and headers)"

for nv in "$@"; do
    npkg=$(dpkg-deb -f "$nv" Package)
    case $npkg in
        linux-modules-nvidia-*-"$rel") branch=${npkg#linux-modules-nvidia-}; branch=${branch%-"$rel"} ;;
        linux-modules-*-"$rel")
            # an out-of-tree driver: its metapackage follows the newest
            # kernel. It must not provide the DKMS source's name: the modules
            # conflict with that name, and apt refuses the pair
            name=${npkg#linux-modules-}; name=${name%-"$rel"}
            opkgver=$(dpkg-deb -f "$nv" Version)       # 6.30.223.271-29ubuntu1+raye1
            over=${opkgver%+raye*}
            meta "linux-modules-$(apt_name "$name")-raye" "$kver+${over%%-*}" "$npkg (= $opkgver)" \
                "$name kernel modules for the newest Raye kernel"
            continue ;;
        *) die "$nv is not kernel modules for $rel ($npkg)" ;;
    esac
    nvpkgver=$(dpkg-deb -f "$nv" Version)          # 580.178.04-0ubuntu0.26.04.1+raye1
    nvver=${nvpkgver%+raye*}                         # the driver version it was built from
    upstream=${nvver%%-*}                            # 580.178.04
    major=${upstream%%.*}                            # 580
    meta "linux-modules-nvidia-$branch-raye" "$kver+nv$upstream" \
        "$npkg (= $nvpkgver), nvidia-kernel-common-$major (>= $upstream)" \
        "NVIDIA $branch kernel modules for the newest Raye kernel" \
        "Provides: nvidia-dkms-$branch (= $nvver), nvidia-prebuilt-kernel
Breaks: nvidia-kernel-common-$major (>= $upstream+1~)"
done

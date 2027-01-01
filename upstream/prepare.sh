# Sourced by build.sh before changing directory.
absolute_file() {
    [ -s "$1" ] && [ -r "$1" ] || die "missing input file: $1"
    realpath -- "$1"
}
archive=$(absolute_file "${UPSTREAM_TARBALL:?set UPSTREAM_TARBALL to the kernel.org tar.xz}")
archive_signature=$(absolute_file "${UPSTREAM_SIGNATURE:?set UPSTREAM_SIGNATURE to the kernel.org tar.sign}")
upstream_keyring=$(absolute_file "${UPSTREAM_KEYRING:?set UPSTREAM_KEYRING to the kernel.org public keyring}")
base_config=$(absolute_file "${BASE_CONFIG:?set BASE_CONFIG to the Ubuntu reference config}")

clang=${CLANG_VERSION:-21}
case $clang in *[!0-9]*|'') die "CLANG_VERSION must be a major version";; esac
llvm=LLVM=-$clang
for tool in "clang-$clang" "ld.lld-$clang" "llvm-ar-$clang" "llvm-objcopy-$clang" pahole; do
    command -v "$tool" >/dev/null || die "missing build dependency: $tool"
done

cpu_target=${CPU_TARGET:-v3}
case $cpu_target in
    v3|generic) ;;
    *) die "CPU_TARGET must be v3 or generic" ;;
esac
# the package names end in -raye like the earlier ones, so the metapackages,
# raye-kernel-setup and the NVIDIA builder take them: 7.3.10-r1-raye (any
# x86-64 PC) and 7.3.10-r1v3-raye (x86-64-v3 processors)
flavour=raye
rev=${REV:-1}
patches=$(while IFS= read -r patch_file; do
    printf '%s\n' "$here/upstream/$patch_file"
done < "$here/upstream/series")
case ${TUNING:-raye} in
    raye)
        extra_config="$extra_config $here/upstream/sauce.config" ;;
    baseline)
        # the same kernel without the Raye scheduler, I/O, TCP and default
        # changes: the other half of an A/B measurement, never shipped
        patches=$(printf '%s\n' "$patches" | grep -v -e /bore.patch -e /adios.patch \
            -e /adios-stuck-write.patch -e /poc-selector.patch -e /bbr3.patch -e /tcp-default-bbr3.patch)
        flavour=rayebase ;;
    *) die "TUNING must be raye or baseline" ;;
esac
patches=$(printf '%s\n' "$patches"; [ -z "$extra_patches" ] || printf '%s\n' "$extra_patches")
extra_config="$extra_config $here/upstream/drivers.config $here/upstream/raye.config $here/upstream/$cpu_target.config"
case $cpu_target in
    v3) localversion=-r${rev}v3-$flavour ;;
    *) localversion=-r$rev-$flavour ;;
esac
# no -dbg package (upstream build profile; the BTF stays in vmlinux)
export DEB_BUILD_PROFILES="${DEB_BUILD_PROFILES:+$DEB_BUILD_PROFILES }pkg.linux-upstream.nokerneldbg"

# 'train' builds the instrumented kernel, 'use' consumes measured profiles.
case ${PROFILE_MODE:-off} in
    off)
        [ -z "${CLANG_AUTOFDO_PROFILE:-}${CLANG_PROPELLER_PROFILE_PREFIX:-}" ] ||
            die "profiles require PROFILE_MODE=use or propeller-train"
        ;;
    autofdo-train)
        [ -z "${CLANG_AUTOFDO_PROFILE:-}${CLANG_PROPELLER_PROFILE_PREFIX:-}" ] ||
            die "AutoFDO training expects no profiles"
        extra_config="$extra_config $here/upstream/autofdo.config"
        ;;
    propeller-train|use)
        CLANG_AUTOFDO_PROFILE=$(absolute_file "${CLANG_AUTOFDO_PROFILE:?set the AutoFDO profile path}")
        export CLANG_AUTOFDO_PROFILE
        if [ "${PROFILE_MODE}" = propeller-train ]; then
            [ -z "${CLANG_PROPELLER_PROFILE_PREFIX:-}" ] || die "Propeller training expects only AutoFDO input"
            extra_config="$extra_config $here/upstream/propeller.config"
        elif [ -n "${CLANG_PROPELLER_PROFILE_PREFIX:-}" ]; then
            profile=$(absolute_file "${CLANG_PROPELLER_PROFILE_PREFIX}_cc_profile.txt")
            absolute_file "${CLANG_PROPELLER_PROFILE_PREFIX}_ld_profile.txt" >/dev/null
            export CLANG_PROPELLER_PROFILE_PREFIX=${profile%_cc_profile.txt}
            extra_config="$extra_config $here/upstream/propeller.config"
        else
            extra_config="$extra_config $here/upstream/autofdo.config"
        fi
        ;;
    *) die "PROFILE_MODE must be off, autofdo-train, propeller-train or use" ;;
esac
if [ "${PROFILE_MODE:-off}" != off ]; then
    flavour=${flavour}$(printf '%s' "$PROFILE_MODE" | tr -d '-')
    localversion=${localversion%-*}-$flavour
fi

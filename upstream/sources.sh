# Pinned release inputs for build.sh --upstream.
upstream_version=7.3.10
upstream_sha256=42d0e97a7573f377b98f372b69a71c4e7551c9694937917134f076d4961030a1
upstream_signer=647F28654894E3BD457199BE38DBBDC86092693E
ubuntu_base_config_sha256=6f3683550e44ad9fcda908f3ad5e2ab57e05906ef4a6de516a41d069cc8ba603

verify_upstream_source() {
    sha256sum -c <<SUM
$upstream_sha256  $archive
$ubuntu_base_config_sha256  $base_config
SUM
    # The kernel.org detached signature covers the uncompressed tar.
    # Check the actual signer fingerprint even if the supplied keyring has other keys.
    xz -dc "$archive" | gpgv --keyring "$upstream_keyring" --status-fd 1 "$archive_signature" - > "$work/pgp-status" ||
        die "the kernel.org signature did not verify"
    awk -v signer="$upstream_signer" '
        $1 == "[GNUPG:]" && $2 == "VALIDSIG" && $3 == signer { good = 1 }
        END { exit !good }
    ' "$work/pgp-status" || die "unexpected kernel.org signer"
}

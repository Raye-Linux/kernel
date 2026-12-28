# vb - Verified Boot helper

`vb` is the read-only-first Secure Boot helper for the Raye kernel. It
answers four questions before anything is signed:

1. Is firmware Secure Boot on, and are the keys actually enrolled?
2. Which sbctl key pairs are on this machine, and do the private key and
   certificate belong together?
3. Is this a Steam Deck LCD, a Steam Deck OLED, or neither?
4. Does the kernel configuration contain what that model needs?

Only then does it sign, and only with `--apply`, with a backup and a
signature check around every file it replaces.

**Validation status:** the tool's own logic is covered by 34 offline
tests and was run on the development host. The Steam Deck LCD and OLED
profiles are **UNVERIFIED** hardware claims: this repository has no
physical Deck test results. See `docs/steamdeck-hardware.md` and
`docs/test-results.md`.

## What it never does

- It does not generate keys.
- It does not enroll keys. `vb enroll` only prints the manual procedure;
  `vb enroll --apply` exits 2 on purpose.
- It does not sign anything unless `--apply` is given.
- It does not print private key material. It prints the key path, the
  certificate subject and the certificate SHA-256 fingerprint.
- It does not hard-code a single sbctl layout. It searches
  `/var/lib/sbctl`, `/usr/share/secureboot` and `$VB_SBCTL_DIR`, and
  pairs `*.key` with `*.pem`/`*.crt`/`*.der` wherever they are.

## Quick start (no root, no changes)

```sh
vb/vb status
vb/vb models
vb/vb doctor
vb/vb keyinfo                 # add --show-paths to see paths
vb/vb plan --sbctl-managed    # what would be signed, changes nothing
```

On a machine where `/boot` or `/var/lib/sbctl/keys` is root-only, the
status is honest about it: it says "permission denied" or "not readable"
instead of pretending the files are missing.

## Commands

| Command | Changes files? | Purpose |
|---|---|---|
| `vb status` | no | Secure Boot, keys, model, config coverage |
| `vb models` | no | LCD/OLED profiles and their IDs |
| `vb keyinfo` | no | discovered key pairs and certificate fingerprints |
| `vb plan [files]` | no | alias for `sign` without `--apply` |
| `vb sign [files]` | only with `--apply` | sign EFI images |
| `vb verify [files]` | no | check signatures with `sbverify` |
| `vb rollback <file>` | only with `--apply` | restore the last vb backup |
| `vb backups [file]` | no | list vb backups |
| `vb enroll` | no | print the manual enrollment procedure |
| `vb doctor` | no | tool and firmware checks |
| `vb selftest` | no | the offline checks CI runs |

Add `--json` to any command for machine-readable output. Add
`--sysroot DIR` to resolve every host path under `DIR`; this is how the
tests run without touching the real ESP, and a symlink that escapes the
sandbox is refused.

## Signing workflow

```sh
# 1. Look first.
sudo vb/vb keyinfo --show-paths
sudo vb/vb status
sudo vb/vb plan --sbctl-managed

# 2. Sign the files sbctl already tracks (or name files explicitly).
sudo vb/vb sign --apply --sbctl-managed
sudo vb/vb sign --apply /boot/EFI/Linux/raye.efi

# 3. Check.
sudo vb/vb verify --sbctl-managed
sudo vb/vb status

# 4. If something is wrong, go back.
sudo vb/vb backups /boot/EFI/Linux/raye.efi
sudo vb/vb rollback --apply /boot/EFI/Linux/raye.efi
```

For every file `vb` writes:

- a copy goes to `.vb-backups/` next to the file (or `--backup-dir`);
- a JSON manifest records the original hash, the signed hash, the
  certificate fingerprint and the original mode;
- `sbsign` writes to a temporary file, `sbverify --cert` checks that
  temporary file, and only then is it renamed over the original.

A file that is already signed is skipped unless `--force` is given.
Rollback refuses a file that changed after `vb` signed it unless
`--force` is given, so an unrelated change is not silently overwritten.

The key must be the one the firmware trusts. `vb` discovers a `db` key;
it cannot prove that this key is in the firmware's `db`. Compare
`vb keyinfo` with `sbctl list-enrolled-keys` before signing a release
kernel.

## Enrollment

```sh
vb/vb enroll
```

The command prints:

```text
sbctl enroll-keys -m
sbctl enroll-keys -m -c
```

`-m` keeps the Microsoft keys, which is what keeps Windows and other
signed loaders booting. `-c` additionally enrolls the custom KEK/db.
Neither command is run by `vb`. Read `docs/security-model.md` and have a
firmware recovery path before running one.

## Steam Deck profiles

`vb/profiles/steamdeck-lcd.json` and
`vb/profiles/steamdeck-oled.json` contain the real PCI/USB IDs, the
kernel symbols the repository controls, the firmware files, and the
sources for each claim. Detection uses the GPU PCI ID first:

- LCD/Jupiter: `1002:163f` (VanGogh), DMI token `Jupiter`
- OLED/Galileo: `1002:1435` (Sephiroth), DMI token `Galileo`

DMI is a fallback. If PCI and DMI disagree, PCI wins and a warning is
reported. If two profiles tie, the result is `ambiguous`, not a guess.

The OLED profile currently exposes a real gap: `config/raye.config`
enables the legacy ACP5x audio path, not the SOF path that the OLED
commit uses. The opt-in fragment `vb/config/steamdeck-oled-audio.config` is
provided as an experiment, not as a supported configuration.

## Layout

```text
vb/
  vb                         the tool (Python 3, standard library only)
  profiles/                  per-model JSON facts and sources
  docs/security-model.md     threats, guarantees, enrollment warnings
  docs/steamdeck-hardware.md LCD/OLED matrix and known gaps
  docs/test-results.md       what was actually run, and what was not
  config/                    opt-in, untested kernel fragment
  ci/check.sh                local/CI entry point
tests/test_vb.py             unittest suite (no pytest, no root)
```

## Tests

```sh
python3 -m unittest discover -s tests -p 'test_vb*.py' -v
vb/vb selftest
vb/vb models --json >/dev/null
```

The signing tests use real `openssl`, `sbsign` and `sbverify` when they
are installed, and skip themselves when they are not. They never need
root and never touch a real boot partition.

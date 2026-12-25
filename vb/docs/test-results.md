# vb test results

> This page records what was run, where, and what the result was. It is
> not a hardware compatibility claim. The LCD and OLED runtime rows stay
> **UNVERIFIED** because no physical Deck was used.

## Environment

| Item | Value |
|---|---|
| Date | 2026-12-06 |
| Host OS | CachyOS (Arch-like) |
| Kernel | `7.3.7-2-cachyos-eac` |
| Python | 3.14.10 |
| systemd / bootctl | 262.2-1-arch |
| sbctl | 0.18-2.1 |
| sbsigntools (sbsign/sbverify) | 0.9.5-5.1 |
| OpenSSL | present |
| ukify | **not installed** |
| Firmware Secure Boot | enabled (user) |
| Setup Mode | false |
| sbctl keys | `/var/lib/sbctl/keys/{PK,KEK,db}`, root-only |
| sbctl managed files | `/boot/vmlinuz-linux-cachyos`, `...-lts` |
| Model detection | `unknown` (host is an MSI desktop, not a Deck) |

The host is deliberately not a Steam Deck: it is the control case that
proves `vb` does not invent a model.

## Commands and results

### Offline unit tests

```sh
python3 -m unittest discover -s tests -p 'test_vb*.py' -v
```

Result on 2026-12-06: **34 tests, 34 passed, 0 failed, 0 skipped** in
about 2.3 seconds.

Coverage:

- profile schema, unique IDs, real `1002:163f` / `1002:1435` IDs, and the
  rule that hardware status stays `UNVERIFIED`;
- LCD/OLED detection by PCI, DMI fallback, unknown desktop, conflicting
  DMI, and ambiguous evidence;
- Secure Boot disabled and Setup Mode warnings;
- default/custom key discovery, key/certificate pairing, preference for
  the default `db` scope, missing-key failure;
- private-key material never appears in `keyinfo` output;
- `plan` does not modify a file; `sign --apply` changes it, verifies it
  with `sbverify`, and writes a manifest whose backup hash matches the
  original;
- rollback restores the original bytes; rollback refuses a file changed
  after signing unless `--force` is given;
- second signing is skipped without `--force`;
- `verify` exits 0 for a signed file and 1 for an unsigned one;
- symlink escape out of `--sysroot` is refused and the outside file is
  untouched;
- `enroll --apply` exits 2 and never runs `sbctl enroll-keys`;
- the real `config/raye.config` covers 17/17 LCD requirements and misses
  the four OLED SOF symbols;
- a merged `.config` with a missing or wrong option is reported and
  `--strict` exits 1;
- machine-readable JSON errors and the `doctor` tool table.

The signing tests used a real PE image
(`/usr/lib/systemd/boot/efi/systemd-bootx64.efi`), a generated RSA
key/certificate, and `sbsign`/`sbverify`. They skip themselves when
those tools or the PE image are absent.

### Component selftest

```sh
vb/vb selftest
```

Result: **ok**, 5 checks:

```text
ok  2 profiles, unique ids
ok  PCI ids are four hex digits; hardware status is UNVERIFIED
ok  enroll plan is manual only
ok  sysroot mapping and symlink confinement
ok  no private key material in vb/ or keys/
```

### Host status (control case)

```sh
vb/vb status
```

Result highlights:

- Secure Boot: enabled, Setup Mode: no, source: efivars.
- Bootloader: `systemd-boot 262.2-1-arch`, key enrollment feature: yes.
- sbctl: installed, 4 vendor entries, 1 firmware quirk
  (`FQ0001`, CRITICAL).
- Model: `unknown`; PCI display `10de:2d05`; DMI is an MSI desktop.
- Keys: `PK`, `KEK`, `db` discovered; root-only, so uid 1000 reports
  "not readable by this user". This is expected, not a tool failure.
- `ukify`: absent, so UKI signing was not exercised.
- Managed files: permission denied on `/boot`, reported honestly.

## Per-model results

| Check | Steam Deck LCD | Steam Deck OLED |
|---|---|---|
| Profile exists with real IDs | PASS | PASS |
| PCI detection (synthetic) | PASS `1002:163f` | PASS `1002:1435` |
| DMI fallback (synthetic) | PASS `Jupiter` | PASS `Galileo` |
| Conflict handling | PASS (PCI wins, warning) | PASS (PCI wins, warning) |
| Fragment coverage | 17/17 required symbols present | 15/19; 4 SOF symbols absent |
| Config status | CONFIG (not built here) | **GAP** in `config/raye.config` |
| Opt-in audio fragment | n/a | `vb/config/steamdeck-oled-audio.config`, **UNTESTED** |
| Audio playback | **UNVERIFIED** | **UNVERIFIED** |
| Audio after suspend | **UNVERIFIED** | **UNVERIFIED** |
| Wi-Fi / Bluetooth | **UNVERIFIED** | **UNVERIFIED** |
| Touchscreen / controls | **UNVERIFIED** | **UNVERIFIED** |
| microSD / USB-C dock | **UNVERIFIED** | **UNVERIFIED** |
| Gamescope / Steam Runtime | not in this repository | not in this repository |
| Overall hardware claim | **UNVERIFIED** | **UNVERIFIED** |

The OLED `15/19` is not a failure of `vb`; it is the finding. The four
absent symbols are:

```text
CONFIG_SND_SOC_SOF_AMD_TOPLEVEL
CONFIG_SND_SOC_SOF_AMD_VANGOGH
CONFIG_SND_SOC_SOF_PCI
CONFIG_SND_SOC_AMD_SOF_MACH
```

They are reported as `not-in-fragment`, not `missing`, because Ubuntu's
generic config may provide them. A merged `.config` is required to turn
that into a hard pass/fail.

## What was not tested

- No Steam Deck LCD or OLED was booted.
- No audio, microphone, headset, or suspend/resume test.
- No Wi-Fi association, Bluetooth pairing, or reconnect test.
- No touchscreen, controller, microSD, or USB-C/DisplayPort test.
- No UKI signing (`ukify` is absent on the host).
- No key enrollment, on purpose: `vb` refuses to enroll.
- No release build with the opt-in OLED fragment.
- No firmware update or rollback test.

## Reproduce

```sh
cd /path/to/kernel-dev
python3 -m unittest discover -s tests -p 'test_vb*.py' -v
vb/vb selftest
vb/vb models --json
vb/vb status --json
```

To reproduce the model and config checks without a Deck, the test suite
builds a fake sysfs/DMI tree and passes it through `--sysroot`; see
`tests/test_vb.py`.

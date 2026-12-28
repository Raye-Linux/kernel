# Steam Deck and SteamOS Compatibility Evidence

## Status definitions

- **VERIFIED**: source/build evidence plus executed tests or documented target-hardware evidence.
- **PARTIALLY VERIFIED**: source/configuration evidence exists, but runtime or hardware validation is incomplete.
- **UNVERIFIED**: no primary implementation or physical test evidence is available.

No component is promoted to VERIFIED solely because a patch or kernel option exists.

## Matrix

| Component | Repository evidence | Status | Required evidence |
|---|---|---|---|
| Patch application | `upstream/patches/steamdeck.patch` exists; existing tests exercise patch structure and guarded application | PARTIALLY VERIFIED | Apply against the exact Linux release and run the full build test |
| AMDGPU | `CONFIG_DRM_AMDGPU=m` in `config/raye.config` | UNVERIFIED | LCD/OLED boot, Vulkan/OpenGL, modesetting, external display and suspend/resume tests |
| Embedded controller/EC | Steam Deck MFD, sensor and LED patches plus module options | UNVERIFIED | Hardware logs and controller/LED/thermal/battery function tests |
| Audio | ACP5x/Vangogh for LCD; SOF Vangogh for OLED (the four SOF symbols are not in `config/raye.config`); CS35L41/NAU8821 options | UNVERIFIED | LCD/OLED playback, microphone, headset and volume/mute tests, including after suspend |
| Wi-Fi/Bluetooth | RTW88/Qualcomm and Bluetooth module options | UNVERIFIED | Physical adapter association, reconnect, Bluetooth HID/audio and suspend/resume tests |
| SD card | SDHCI module options | UNVERIFIED | Mount, hotplug and suspend/resume tests |
| Touchscreen | FocalTech FTS3528 over I2C-HID (`i2c_hid_acpi`); the Goodix option is not the Deck controller | UNVERIFIED | LCD touch and OLED touch response tests |
| USB-C/dock | Steam Deck extcon patch and ACPI support | UNVERIFIED | USB-C, DP/HDMI dock, MST/EDID, charging and hotplug tests |
| Suspend/resume | `CONFIG_AMD_PMC=m` and IOMMU/EAC configuration | UNVERIFIED | Repeated S0ix suspend/resume with peripherals and dock attached |
| Gamescope/Steam session | No gamescope-session implementation or unit is in this repository | UNVERIFIED | Primary SteamOS session source and Raye package/session tests |
| Steam Runtime | No Steam Runtime package or wrapper is in this repository | UNVERIFIED | Steam launch test and native/Proton game dependency tests |
| Secure Boot build | Build script signs the image and modules and verifies the kernel image with `sbverify` | PARTIALLY VERIFIED | Real sbctl/MokManager/Secure Boot boot cycle on spare hardware |
| EAC kernel policy | Static `.config` checker and build integration | PARTIALLY VERIFIED | Runtime lockdown/IOMMU/kexec/BPF/TPM verification and publisher acceptance |
| Steam Deck LCD | No DMI or physical hardware test evidence | UNVERIFIED | Exact product IDs, firmware versions, boot logs and test matrix |
| Steam Deck OLED | No DMI or physical hardware test evidence | UNVERIFIED | Exact product IDs, firmware versions, boot logs and test matrix |
| Future Steam Machine | No actual hardware specification | UNVERIFIED | Published SoC/GPU/firmware/product specification and repeated hardware testing |

## Kernel build evidence

The repository's EAC build-policy checker verifies a merged `.config` and the build script verifies the resulting kernel image against the Raye boot certificate. These are build-time checks. They do not prove:

- firmware Setup Mode or key enrollment;
- the running kernel has the intended lockdown/IOMMU/kexec/BPF state;
- every module is accepted by a publisher;
- measured boot PCR values are acceptable;
- Epic or a protected game's publisher approves Raye;
- SteamOS or Steam Deck compatibility at runtime.

## vb/ audit (2026-12-06)

The requested `vb/` component did not exist in this repository or in the
`mrmariixx/kernel` git history. A new, self-contained component
was added at `vb/`. It is read-only by default, never generates or
enrolls keys, discovers sbctl key paths instead of hard-coding them,
detects LCD/OLED from PCI `1002:163f` / `1002:1435` with DMI fallback,
and signs only with `--apply`, after a backup and an `sbverify` check.

What the audit found:

- The fragment enables the legacy ACP5x audio path but not the SOF path
  the Steam Deck OLED commit uses. `vb status` reports
  `CONFIG_SND_SOC_AMD_SOF_MACH`,
  `CONFIG_SND_SOC_SOF_AMD_TOPLEVEL`,
  `CONFIG_SND_SOC_SOF_AMD_VANGOGH` and `CONFIG_SND_SOC_SOF_PCI` as
  `not-in-fragment` for the OLED profile. An opt-in, untested fragment
  is at `vb/config/steamdeck-oled-audio.config`.
- The touchscreen is a FocalTech FTS3528 over I2C-HID, not a Goodix
  device; `CONFIG_TOUCHSCREEN_GOODIX` does not enable it.
- On the development host, `ukify` was absent, so UKI signing was not
  exercised. `bootctl` 262 supports
  `--secure-boot-auto-enroll=BOOL`; `vb` never calls it.
- The host's sbctl keys are root-only. `vb` reports them as "not
  readable by this user", not as missing.

None of this changes a hardware status. LCD and OLED remain
**UNVERIFIED** until a physical Deck report includes the fields below.
Details: `vb/docs/steamdeck-hardware.md`,
`vb/docs/test-results.md`, `vb/docs/security-model.md`.

## Adding a hardware result

Each hardware report should include:

1. LCD or OLED model and exact firmware/EC/BIOS version.
2. Kernel package version and source revision.
3. Merged `.config` hash and relevant boot command line.
4. PCI/USB/ACPI IDs and kernel logs.
5. Test commands and pass/fail/skipped status.
6. Reproducer and known failures.
7. External docks/displays used.

Reports without these fields must remain UNVERIFIED.

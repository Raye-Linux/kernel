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
| Audio | ACP5x, Vangogh, CS35L41, NAU8821 and ES8316 module options | UNVERIFIED | LCD/OLED playback, microphone, headset and volume/mute tests |
| Wi-Fi/Bluetooth | RTW88/Qualcomm and Bluetooth module options | UNVERIFIED | Physical adapter association, reconnect, Bluetooth HID/audio and suspend/resume tests |
| SD card | SDHCI module options | UNVERIFIED | Mount, hotplug and suspend/resume tests |
| Touchscreen | Goodix and I2C HID module options | UNVERIFIED | LCD touch and OLED touch response tests |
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

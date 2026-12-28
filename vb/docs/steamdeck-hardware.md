# Steam Deck hardware: LCD and OLED

> **Validation status:** every runtime row below is **UNVERIFIED** unless
> a test result says otherwise. The repository has no physical Steam Deck
> hardware evidence. This page records what the kernel sources, the
> Arch Wiki and the PCI ID database say, and what `vb` can check without
> the device.

## Status vocabulary

- **SOURCE**: the ID, driver or firmware name is backed by a primary
  source (kernel tree, linux-firmware, pci.ids, Arch Wiki).
- **CONFIG**: the option is present in `config/raye.config` or in the
  opt-in fragment.
- **TESTED (synthetic)**: covered by `tests/test_vb.py` with a fake
  sysfs/DMI tree.
- **UNVERIFIED**: no physical LCD/OLED test result is stored here.

## Identity

| | Steam Deck LCD | Steam Deck OLED |
|---|---|---|
| Codename | Jupiter | Galileo |
| GPU | `1002:163f` VanGogh [AMD Custom GPU 0405] | `1002:1435` Sephiroth [AMD Custom GPU 0405] |
| DMI token | `Jupiter` | `Galileo` |
| Wi-Fi | `10ec:c822` RTL8822CE | `17cb:1103` WCN6855 |
| Bluetooth | `13d3:3553` | `17cb:1103` (Arch Wiki; transport not confirmed) |
| Audio | `1022:15e2` ACP | `1022:15e2` ACP |
| Touchscreen | `2808:1015` FocalTech FTS3528 | `2808:1015` FocalTech FTS3528 |
| Controls | `28de:1205` Valve | `28de:1205` Valve |
| microSD | `1217:8621` O2 Micro | `1217:8621` O2 Micro |

`vb` detects the model from the GPU PCI ID first and falls back to the
DMI token. If both are present and disagree, PCI wins and a warning is
reported. A tie is reported as `ambiguous`; it is never rounded to a
supported model.

## Kernel modules and firmware

### Both models

| Function | Driver / module | Firmware |
|---|---|---|
| GPU | `amdgpu` | `amdgpu/vangogh_*.bin` (11 files in linux-firmware) |
| EC, fan, battery | `steamdeck` MFD, `steamdeck_hwmon`, `steamdeck_led`, `steamdeck_extcon` | none |
| Controls | `hid_steam` | none |
| Touchscreen | `i2c_hid_acpi` + `hid_multitouch` (FTS3528 over I2C-HID) | none |
| microSD | `sdhci_pci` | none |
| Power management | `amd_pmc` | none |

### LCD only

| Function | Driver / module | Firmware |
|---|---|---|
| Wi-Fi | `rtw88_8822ce` | `rtw88/rtw8822c_fw.bin`, `rtw88/rtw8822c_wow_fw.bin` |
| Bluetooth | `btusb` | none |
| Audio | `snd_pci_acp5x`, `snd_acp5x_i2s`, `snd_acp5x_pcm_dma`, `snd_soc_acp5x_mach`, `snd_soc_cs35l41_spi`, `snd_soc_nau8821` | `cirrus/cs35l41-dsp1-spk-prot.wmfw` and `.bin` |

The LCD's built-in audio works out of the box since Linux 6.1 (Arch
Wiki). That is a source claim, not a test result from this repository.

### OLED only

| Function | Driver / module | Firmware |
|---|---|---|
| Wi-Fi | `ath11k_pci` | `ath11k/WCN6855/hw2.0/{amss,m3,board-2,regdb}.bin` |
| Bluetooth | `btusb` (Arch Wiki lists the same `17cb:1103` ID; confirm the HCI transport on hardware) | none known |
| Audio | `snd_sof_amd_vangogh`, `snd_sof_amd_acp`, `snd_acp_sof_mach`, `snd_soc_cs35l41_spi`, `snd_soc_nau8821` | `amd/sof/sof-vangogh.ri` and `amd/sof-tplg/sof-vangogh-nau8821-max.tplg` from Valve's `steamdeck-dsp`, not mainline linux-firmware |

The OLED audio path is the important difference. The upstream commit
"ASoC: amd: acp: Add DMI quirk for Valve Steam Deck OLED"
(`b0f6f4ac7d5d`) shows the OLED probe going through:

```text
snd_sof_amd_vangogh 0000:04:00.5
sof_mach nau8821-max
```

Mainline has nominal OLED audio support since 7.0.10, but it may break
after suspend. Arch Wiki reports `cachyos-deckify` 7.1.3-2 working with
contemporary Arch. It also says `alsa-ucm-conf` and `sof-firmware` do not
yet contain compatible topology/firmware files; `steamdeck-dsp` provides
them.

## USB-C, DisplayPort and the dock

The repository carries the Steam Deck extcon driver in
`patches/0019-extcon-Add-driver-for-Steam-Deck.patch` and enables
`CONFIG_EXTCON_STEAMDECK=m`. It reports cable/accessory state; it is not
a DisplayPort test. The USB-C alt-mode, MST, EDID and hotplug paths are
provided by the Type-C/DRM stack, and `CONFIG_TYPEC` is inherited from
Ubuntu's generic config rather than pinned here.

Status: **UNVERIFIED**. Required evidence is a dock with HDMI and
DisplayPort outputs, an MST hub if available, charging while docked, and
hotplug/unplug logs on both LCD and OLED.

## Suspend and resume

`CONFIG_AMD_PMC=m` is present. That is the power-management driver, not
proof of working S0ix. The OLED audio path is specifically reported to
break after resume on mainline (Arch Wiki), and `cachyos-deckify` 7.1.3-2
was reported to work. No suspend/resume test is stored here.

Status: **UNVERIFIED** for both models.

## Gamescope and the Steam Runtime

Neither Gamescope, `gamescope-session`, Steam, nor the Steam Runtime is
in this repository. The kernel can expose DRM/KMS and the controller, but
the compositor and runtime are separate packages. Any claim about the
Steam UI, Gamescope scaling, HDR, or Proton belongs to those projects and
to a physical test, not to this kernel tree.

Status: **UNVERIFIED**; not implemented here.

## Repository patches

| Patch | What it provides |
|---|---|
| `patches/0019-extcon-Add-driver-for-Steam-Deck.patch` | USB-C cable/accessory detection |
| `patches/0020-hwmon-Add-driver-for-Steam-Deck-s-EC-sensors.patch` | EC sensors (fan, temperatures, battery) |
| `patches/0021-leds-steamdeck-Add-support-for-Steam-Deck-LED.patch` | status LED |
| `patches/0022-mfd-Add-MFD-core-driver-for-Steam-Deck.patch` | MFD core for the EC |

Applying a patch is source evidence, not a hardware result. The patch
tests in `tests/test_patches.py` check structure and guarded application
against a kernel tree, not runtime behaviour.

## What `config/raye.config` currently has

The fragment has the Linux 6.1-style LCD path:

```text
CONFIG_SND_SOC_AMD_ACP5x=m
CONFIG_SND_SOC_AMD_VANGOGH_MACH=m
CONFIG_SND_SOC_CS35L41_SPI=m
CONFIG_SND_SOC_NAU8821=m
CONFIG_SND_SOC_ES8316=m
```

It does **not** have:

```text
CONFIG_SND_SOC_SOF_AMD_TOPLEVEL
CONFIG_SND_SOC_SOF_AMD_VANGOGH
CONFIG_SND_SOC_SOF_PCI
CONFIG_SND_SOC_AMD_SOF_MACH
```

`vb status` reports these as `not-in-fragment` for the OLED profile. That
is deliberate: on a fragment they may be inherited from Ubuntu's generic
config, so they are not counted as a hard error. A merged `.config`
(`vb status --config .config`) reports them as `missing` and exits 1
with `--strict`.

The opt-in fragment `vb/config/steamdeck-oled-audio.config` adds the SOF
path for experiments. It is **not** part of the default build and has not
been booted on an OLED. Enabling both the legacy ACP5x path and the SOF
path at once may bind the same PCI function twice; that needs hardware
testing.

## Finding: the touchscreen is not Goodix

`config/raye.config` contains:

```text
CONFIG_TOUCHSCREEN_GOODIX=m
# not sure which one is it
CONFIG_I2C_HID_ACPI=m
```

Arch Wiki identifies the Deck touchscreen as `FTS3528:00 2808:1015`, a
FocalTech FTS3528, and its xinput example names it directly. It is an
I2C-HID device, so the relevant path is `i2c_hid_acpi` plus
`hid_multitouch`, not the Goodix driver. The Goodix option is harmless
but does not enable the Deck panel. `CONFIG_HID_MULTITOUCH` is not
pinned in the fragment; Ubuntu's generic config normally provides it.

## Display

| | LCD | OLED |
|---|---|---|
| Panel | LCD | Samsung or BOE OLED |
| Auto refresh | 60 Hz only | 90 Hz and 60 Hz on Samsung; BOE needs verification |
| Forced modes | 50 Hz works through KMS, e.g. `video=eDP-1:800x1280M@50` | not documented here |
| Gamut | sRGB-ish | wide gamut; mainline through 7.1.4 cannot read the EDID correctly, `cachyos-deckify`/`neptune` can |
| HDR | no | billed as HDR-capable; not verified here |

The gamut issue is not a kernel configuration option. It is an EDID/color
management gap, and `vb` does not claim to fix it.

## What `vb` can and cannot test here

`vb status` and the test suite can verify:

- the exact PCI/DMI detection logic (synthetic LCD and OLED trees);
- that the repository fragment contains or misses the symbols above;
- that the firmware files named by the profiles are in linux-firmware
  (source review, not a filesystem check on a Deck).

They cannot verify:

- that the LCD or OLED actually boots, lights the panel, or resumes;
- audio playback, microphone, headset detection, or suspend/resume;
- Wi-Fi association, Bluetooth pairing, or reconnection after suspend;
- touchscreen, controls, microSD hotplug, USB-C/DisplayPort dock, MST;
- Gamescope or the Steam Runtime. Neither is in this repository.

## Remaining work before any support claim

1. Build a merged `.config` and run `vb status --config` on it for both
   profiles.
2. Decide whether the OLED SOF fragment is safe to merge into
   `config/raye.config`, or keep it opt-in.
3. Boot on a physical LCD and a physical OLED; record DMI, PCI IDs,
   firmware/EC versions, `dmesg`, and the `vb status --json` output.
4. Test audio before and after suspend on the OLED with `steamdeck-dsp`.
5. Test Wi-Fi/Bluetooth, touchscreen, controls, microSD, and a USB-C
   dock with an external display on both models.
6. Only then change `status` in the profile files from `UNVERIFIED`.

## Sources

- Arch Wiki, Steam Deck: <https://wiki.archlinux.org/title/Steam_Deck>
  (hardware table, audio, refresh rates, gamut, controller, touchscreen)
- pci.ids: <https://pci-ids.ucw.cz/read/PC/1002/163f> and
  <https://pci-ids.ucw.cz/read/PC/1002/1435>
- Linux commit `b0f6f4ac7d5d`: ASoC: amd: acp: Add DMI quirk for Valve
  Steam Deck OLED
- `sound/soc/sof/amd/pci-vangogh.c`: `amd/sof/sof-vangogh.ri` and
  `amd/sof-tplg` defaults
- `sound/soc/sof/amd/Makefile`, `sound/soc/amd/acp/Makefile`,
  `sound/soc/codecs/Makefile`: module names
- linux-firmware `WHENCE`: `amdgpu/vangogh_*`, `rtw88/rtw8822c_*`,
  `ath11k/WCN6855/hw2.0/*`, `cirrus/cs35l41-*`
- `config/raye.config` and `patches/0019`-`0022` in this repository

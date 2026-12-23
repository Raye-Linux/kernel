# Raye kernel

Ubuntu's kernel, same version and configuration, with a few changes for
desktops and laptops: the BORE scheduler, a build with Clang and ThinLTO
(`docs/bore-clang.md`), a short list of desktop defaults
(`docs/raye-kernel-patches-v1.md`), what Easy Anti-Cheat Linux v2 asks
of a kernel (`docs/eac-v2.md`), and the Raye crash screen: when the kernel panics, the
screen turns night violet and shows the Raye logo and a short message in
the system language. The `linux-image-raye` metapackage installs a GRUB
snippet that reads `LANG` from `/etc/default/locale` when GRUB regenerates
its menu. The kernel uses `raye.lang=` to select English, French, Spanish,
German, Portuguese or Italian, with English as the default.

- `patches/` and `upstream/` Raye's kernel patches: the set Raye maintains. Most
  of them were written by other people; `CREDITS` names the author, the origin
  and the licence of each one
- `config/` configuration fragments
- `xanmod/` and `xanmod_lts.py` a survey of XanMod's patch series, compared with Raye's
- `tools/eac-v2-check` the EAC Linux v2 check `build.sh` runs
- `nvidia/` NVIDIA's modules built and signed for the Raye kernel
- `meta/` the archive packages that follow the newest Raye kernel (`linux-raye`,
  `linux-image-raye`, `linux-modules-nvidia-<branch>-raye`)
- `art/` the crash screen picture generator
- `docs/` what was measured, and why each change is in

## Steam Deck compatibility status

The source tree includes Steam Deck-specific patches and kernel configuration entries. That is source-level hardware enablement, not a verified compatibility claim.

- Steam Deck LCD: **UNVERIFIED** — no physical LCD test evidence is stored in this repository.
- Steam Deck OLED: **UNVERIFIED** — no physical OLED test evidence is stored in this repository.
- Steam Machines/future hardware: **UNVERIFIED** — no vendor hardware specification or test matrix is stored here.
- AMDGPU, audio, wireless, controllers and suspend/resume: theoretical until built and tested on the target hardware.
- Raye EAC Linux v2 build-policy checks: verified only at the `.config` and build-script level; runtime behavior and Epic/publisher acceptance remain UNVERIFIED.

See `docs/steamdeck-compatibility.md` for the component matrix and required hardware evidence.

## Build

As root, in an Ubuntu resolute system with deb-src enabled:

    KEYS=/path/to/keys ./build.sh 7.0.0-48.48

It installs the Clang, LLD and LLVM version Ubuntu's source asks for.

`KEYS` is the folder with the signing keys; they are never in this
repository.

## Test

    python3 -m pytest tests/test_crash.py
    ./fetch-sources.sh 7.0.0-42.42     # a few small files from the kernel source
    python3 -m pytest tests/

## Packages and help

Packages: `linux-raye`, the kernel images it installs, and the NVIDIA and Broadcom modules built for them.
Every published file is also in [package-files](https://github.com/Raye-Linux/package-files/releases).

- Where everything is: [the map of Raye's repositories](https://github.com/Raye-Linux)
- Send a change: [CONTRIBUTING.md](CONTRIBUTING.md)
- Ask a question: `#development` on [Discord](https://discord.gg/rayelinux)
- Report a bug: [an issue here](https://github.com/Raye-Linux/kernel/issues)

## License

GPL-2.0, like Linux (`LICENSE`). Authors and origins: `CREDITS`.

## Links

- Website: https://rayelinux.com
- Discord: https://discord.gg/rayelinux (questions, bug reports, news)

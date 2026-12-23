# Easy Anti-Cheat Linux v2

> **Validation status:** this document describes Raye's build-policy and kernel configuration. It is not a claim that Epic or a game publisher has approved Raye, and the repository has no verified Steam Deck hardware test results. Epic or game-publisher acceptance remains UNVERIFIED.

Epic announced EAC Linux v2 on 2026-10-14
(https://onlineservices.epicgames.com/news/introducing-easy-anti-cheat-linux-v2).
A protected game checks eight things when it starts. This is where each
one stands on Raye, and which part of Raye provides it.

| # | Requirement | Raye | Where |
|---|---|---|---|
| 1 | kernel and every module signed with a well-known key | kernel image signed with the Raye Secure Boot key, every module (NVIDIA's included, `nvidia/`) with the Raye module key built into the kernel | `build.sh`, `nvidia/build-nvidia-modules.sh` |
| 2 | TPM 2.0 | driver built in (`TCG_TPM`, `TCG_TIS`, `TCG_CRB` =y); the TPM itself is the computer's | `config/raye.config` |
| 3 | Secure Boot, only well-known keys | shim (Microsoft) -> GRUB (Canonical) -> Raye kernel (Raye key, enrolled with MokManager) | raye-base `raye-kernel-setup` |
| 4 | measured boot | GRUB measures the kernel, the initrd and the command line into PCRs 8-9; the EFI stub measures the initrd and command line too (`upstream/patches/0009` only quiets a full event log) | shim/GRUB, `EFI_STUB` |
| 5 | IOMMU on, passthrough off | `AMD_IOMMU`, `INTEL_IOMMU`, `INTEL_IOMMU_DEFAULT_ON`, `IOMMU_DEFAULT_DMA_LAZY`; boot line `iommu.passthrough=0` | config, raye-base |
| 6 | lockdown, integrity mode, explicitly at boot | `SECURITY_LOCKDOWN_LSM(_EARLY)`, `LOCK_DOWN_IN_SECURE_BOOT`; boot line `lockdown=integrity` | config, raye-base |
| 7 | kexec explicitly off at boot | boot line `sysctl.kernel.kexec_load_disabled=1` (one way: it cannot be turned back on before the next boot) | raye-base |
| 8 | BPF LSM loaded and active | `BPF_LSM=y`, `bpf` in `CONFIG_LSM` | config |

`tools/eac-v2-check` checks the kernel half on every build: `build.sh`
stops before compiling when the merged `.config` misses one. On a
running computer `raye-eac-status` (raye-base) reads the result:
`/sys/kernel/security/lockdown`, `/sys/kernel/security/lsm`,
`kernel.kexec_load_disabled`, the IOMMU groups, `/sys/class/tpm`, the
Secure Boot state and the signer of the running kernel.

## The boot line only goes on with Secure Boot

`/etc/default/grub.d/62-raye-eac.cfg` adds the three options when
Secure Boot is on, and nothing when it is off. With Secure Boot on, the
kernel is already locked down in integrity mode and the IOMMU already
translates; the options make it explicit and add kexec. With Secure Boot
off, EAC v2 refuses to start anyway, and `lockdown=integrity` would
refuse every unsigned module (VirtualBox, a DKMS driver) and hibernation
for nothing.

## Well-known keys

Epic key-allowlist status must be verified against Epic/publisher records at release time. The repository does not establish or infer approval by Epic.
Until a protected game's publisher and Epic accept the Raye signing key, a protected game may refuse the Raye kernel. Note what the
list means for any other key: EAC v2 wants every enrolled MOK to be
well known, because the kernel trusts all of them for modules. A DKMS
module signed with a key made on the computer (and that key enrolled)
is exactly that. Hence v4l2loopback in the tree (`upstream/patches/v4l2loopback.patch`) and the
NVIDIA modules built and signed here.

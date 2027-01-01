# Linux 7.3

The candidate uses the signed Linux **7.3.10** release and the Ubuntu
26.04 generic configuration from `linux-modules-7.0.0-44-generic_7.0.0-44.44_amd64.deb`.
Linux 7.3.10 includes the upstream fixes for CVE-2026-139281 (stable 7.3.6) and
CVE-2026-98276 (7.3); `tools/cve-check` stops a build whose tree lacks the first.
The Ubuntu build remains the comparison baseline. Each candidate has a
distinct package name and installs beside the current kernel.

## Build inputs

Install Clang, LLD and LLVM 21 (resolute's; build in a resolute root), pahole,
the usual Linux kernel and Debian package build dependencies, zstd, kmod,
sbsigntool and GnuPG. Run this on a dedicated build machine with enough
disk space for the kernel tree, modules and .deb files.

Fetch the `.tar.xz` and `.tar.sign` for 7.3.10 from [kernel.org](https://www.kernel.org/pub/linux/kernel/v7.x/).
Export the stable release public key into a dedicated GPG keyring and
verify its fingerprint against [kernel.org's signing guide](https://kernel.org/category/signatures.html).
Obtain the Ubuntu package through a trusted Ubuntu archive. Extract its
reference configuration with:

```sh
dpkg-deb --fsys-tarfile linux-modules-7.0.0-44-generic_7.0.0-44.44_amd64.deb |
    tar -xO ./boot/config-7.0.0-44-generic > ubuntu.config
```

```sh
export UPSTREAM_TARBALL="$PWD/linux-7.3.10.tar.xz"
export UPSTREAM_SIGNATURE="$PWD/linux-7.3.10.tar.sign"
export UPSTREAM_KEYRING="$PWD/kernel-stable.gpg"
export BASE_CONFIG="$PWD/ubuntu.config"
PREPARE_ONLY=1 CPU_TARGET=v3 TUNING=raye WORK="$PWD/work/v3" ./build.sh --upstream
```

`upstream/drivers.config` turns on the drivers added since the Ubuntu
configuration. A new option that is off stops the build until it is there
or in `upstream/drivers-off.list` with a reason.

Preparation verifies both input hashes and the upstream signer, applies
the patch series with zero fuzz and checks the generated `.config`.
For a signed package build, drop `PREPARE_ONLY` and set `KEYS` to the
existing signing directory. Use a different `WORK` for each patch series.
Use a new `REV` when changing inputs for the same package flavour.
Test builds should use a separate signing identity enrolled only on test devices.

- `CPU_TARGET=v3` is the candidate default. Boot it only on a CPU that supports x86-64-v3. Build `CPU_TARGET=generic` for older PCs and as the fallback.
- `EXTRA_CONFIG=upstream/kcfi.config` selects Clang kCFI for a security trial. Test prebuilt NVIDIA and other external modules against that exact kernel before enabling it in a release.
- `PROFILE_MODE=autofdo-train` creates the training build. `propeller-train` takes `CLANG_AUTOFDO_PROFILE` and adds Propeller's instrumentation. `use` takes the AutoFDO file and optionally the two files named by `CLANG_PROPELLER_PROFILE_PREFIX`. Follow the upstream [AutoFDO](https://docs.kernel.org/dev-tools/autofdo.html) and [Propeller](https://docs.kernel.org/dev-tools/propeller.html) instructions. Record the source version, patch series, LLVM version, configuration and workload with each profile. Collect kernel profiles on a test machine using the corresponding training build.

## The Raye series (upstream/series)

These are Raye's kernel patches: Raye maintains the set. Each patch belongs
to its author; `CREDITS` names them all, with origin and licence.
`tests/test_provenance.py` refuses a patch file that came through a
distribution, and one that `CREDITS` does not name.

| Patch | From | Turned off at run time with |
|---|---|---|
| `bore.patch` BORE 7.0.0 | Masahito Suzuki (github.com/firelzrd/bore-scheduler); three lines fitted to 7.3.10 | `kernel.sched_bore=0` |
| `poc-selector.patch` POC Selector 3.0.2 | Masahito Suzuki (firelzrd/poc-selector), as published for 7.3.10 | `kernel.sched_poc_selector=0` |
| `adios.patch` ADIOS 3.3.0r3, default on SSD/NVMe | Masahito Suzuki (firelzrd/adios), as published | `echo none > /sys/block/<dev>/queue/scheduler` |
| `adios-stuck-write.patch` | Raye's | no; mends `adios.patch`, where a write could wait forever |
| `bbr3.patch` BBRv3, default congestion control | Google (github.com/google/bbr, bbr-v3-2026-09-16-01, 13 commits; one tcp.c context line moved) | `sysctl net.ipv4.tcp_congestion_control=cubic` |
| `tcp-default-bbr3.patch` | Raye's | makes BBR3 the default when `bbr3.patch` is in |
| `backports-*.patch` laptop fixes from Linux 7.4, 7.5 and the maintainers' for-next trees | their authors on kernel.org; each header names the commit and the tree | no |
| `v4l2loopback.patch` 0.15.4 | the v4l2loopback authors; Kconfig/Makefile lines Raye's | module not loaded unless used |
| `steamdeck.patch` | Andrey Smirnov (Valve), Valve's kernel tree; Kconfig/Makefile lines Raye's | modules bind only on a Steam Deck |
| `secure-boot-lockdown`, `module-signing-key`, `x86-64-v3`, `raye-headers-config` | Raye | - |

`TUNING=baseline` builds the same kernel without BORE, POC, ADIOS, BBRv3
and the Raye defaults: the other half of an A/B measurement, never shipped.
`CPU_TARGET=v3` packages refuse to install on a processor without the
x86-64-v3 instructions (`tools/cpu-v3-check` in their preinst); the
generic kernel runs on every x86-64 PC.

Left out on purpose: ACS override (breaks IOMMU isolation, and EAC v2),
mitigations off by default, anything that weakens Secure Boot, lockdown
or module signing.

## Comparison on real hardware

Keep the firmware, GPU driver, OS image, Mesa, Proton and game settings
fixed. Save the kernel release, `.config`, boot options and raw logs.
Test the shipped Raye kernel, 7.3.10 baseline, each candidate, and
CachyOS/XanMod kernels on the same hardware and comparable userspace.
Alternate kernels over at least five runs per scenario. Include an AMD
desktop, a hybrid Intel laptop and a generic CPU where available.

| Scenario | Measure |
|---|---|
| Idle desktop, 10 minutes after login | CPU and wakeups with `mpstat 1 600` and PowerTOP; `MemAvailable`, slab and PSI; average package watts from RAPL or discharge watts from `power_now`. Keep display brightness and power mode fixed. |
| Desktop with CPU and I/O load | Use `tests/bench/game-bench` and record `cyclictest` histograms for idle, 1x and 2x CPU load. Compare p99, p99.9 and maximum wakeup latency. |
| NVMe | Run `fio` on a disposable file with `io_uring`, `direct=1`, 60 seconds plus 10 seconds ramp. Test 4 KiB random reads and mixed read/write at QD1 and QD32 and 1 MiB sequential reads/writes. Save JSON, IOPS, throughput and p99 and p99.9 completion latency. Compare none, mq-deadline and ADIOS with the same file system and thermals. |
| Networking | Run `iperf3` in both directions on a separate peer and record idle and loaded RTT with ping or Flent RRUL. Measure bandwidth, retransmits, per-flow fairness, CPU time and p99 RTT. Repeat on Ethernet and Wi-Fi. |
| Games | Use the fixed scene in `game-bench.md`. Save MangoHud frametimes after a warmup. Compare p99/p99.9 frametime, 1% and 0.1% lows, stutter counts and average watts with and without background load. |
| Release checks | Boot with Secure Boot, verify the signer, lockdown, TPM measurements, IOMMU and prebuilt module loading. Verify an older supported kernel still boots. Test suspend, storage, Wi-Fi, output and NVIDIA separately. EAC acceptance requires a protected title and publisher support for the signing identity. |

Prioritize repeatable reductions in frametime spikes, wakeup latency and
idle power. Report throughput and joules per workload as well. Attribute
a gain to a patch only when it survives toggling that patch or comparing
against an otherwise identical build. VM smoke tests establish build and
boot behavior. The hardware protocol establishes performance.

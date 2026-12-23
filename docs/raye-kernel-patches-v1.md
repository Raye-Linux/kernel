# Raye's kernel patches, V1

Raye maintains this set: it chooses the patches, moves them to each new
kernel and tests them. Most were written by other people. `CREDITS` names
the author, the origin and the licence of each one.

This page describes the 7.0 packages. On 2026-12-23 the 7.0 series was
removed: `patches/` and the build from Ubuntu's source are only at the tag
`linux-image-7.0.14-44r5-raye/7.0.0-44.44+raye5`. `0001`, `0002` and `0009`
are now in `upstream/patches/`. Raye now ships 7.3 (`kernel-7.3.md`).

The V1 kernel is still Ubuntu's (7.0.0-44.44, the newest in resolute on
2026-11-25) with Ubuntu's configuration. On top of the Raye patches
(crash screen, evdev, packaging, RGBA8888, quiet EFI stub) it carries
BORE and a short list of desktop changes. Their authors published them in
the CachyOS and XanMod kernels.
Each one applies to Ubuntu's tree with `patch --fuzz=0 --forward`, the
flags `build.sh` uses (`tests/test_patches.py` checks it against the
files `fetch-sources.sh 7.0.0-44.44` fetches). All are GPL-2.0, like
Linux; `CREDITS` names the commit and the author.

## The scheduler: one

BORE stays (`patches/0005`, BORE 7.0.0 by Masahito Suzuki). CachyOS's
default scheduler patch is also BORE (`7.0/sched/0001-bore-cachy.patch`,
an older 6.6 release), so taking it would be the same scheduler twice.
Their other choices for the scheduler are refused for the same reason:
PDS/BMQ (`prjc`, a whole other scheduler), "POC selector", "Prefer the
previous cpu for wakeup" and "Tweak EEVDF for interactivity" all change
the same decisions BORE makes, and two sets of rules on one decision
give numbers nobody can explain. sched_ext (scx_lavd in game mode) still
replaces all of it while a game runs.

## In the set

| Patch | Author and origin | What it changes |
|---|---|---|
| `0010` block: complete I/O on the submitting CPU | Alexandre Frade, XanMod 30db2fc23e6c | `rq_affinity` 2 by default (`/sys/block/*/queue/rq_affinity`) |
| `0011` mq-deadline: writes wait 1 s, not 5 | Alexandre Frade, XanMod 9864e47792e5 | SATA SSDs; `iosched/write_expire` |
| `0012` mq-deadline: no front merges | Alexandre Frade, XanMod 4ada45465ab3 | `iosched/front_merges` 0 |
| `0013` no proactive compaction | Sultan Alsawaf, CachyOS 360610559d54 | `vm.compaction_proactiveness` 20 -> 0 |
| `0014` no watermark boosting | Sultan Alsawaf, CachyOS c21d3834d324 | `vm.watermark_boost_factor` 15000 -> 0 |
| `0015` THP defrag defer+madvise | Jan Alexander Steffens (heftig), CachyOS 99c7d3b3ffc8 | `transparent_hugepage/defrag` madvise -> defer+madvise |
| `0016` MGLRU protects the last 100 ms | Eric Naim, CachyOS 98978ed26646 | `lru_gen/min_ttl_ms` 0 -> 100 from the first instant; raye-base's `raye-mglru.conf` then sets 1000 on an installed Raye (measured in a VM: 1000) |
| `0017` no bus master check on AMD | Sultan Alsawaf and Eric Naim, CachyOS 352361a1cc01 + 6febf5851693 | AMD idle power, as `processor.bm_check_disable=1` |
| `0018` v4l2loopback in the tree | the v4l2loopback authors; put in the tree by Peter Jung, CachyOS 93ff52708be5 | OBS virtual camera, signed with the kernel |

Every one of them is a default that a sysctl, a sysfs file or a module
parameter sets back, without a rebuild:

    sysctl vm.compaction_proactiveness=20 vm.watermark_boost_factor=15000
    echo madvise > /sys/kernel/mm/transparent_hugepage/defrag
    echo 0 > /sys/kernel/mm/lru_gen/min_ttl_ms
    echo 1 > /sys/block/sda/queue/rq_affinity

The three block patches were `experiments/` until V1. `0010` acts on
every disk; `0011` and `0012` only where mq-deadline runs, which on Raye
means SATA SSDs (NVMe keeps `none`, and raye-base's `60-raye-iosched.rules`
gives hard disks bfq). The CachyOS ones are written without CachyOS's
`CONFIG_CACHY` switch: Raye has no such option, the change is simply the
new default.

`0018` is the one that is not a default. v4l2loopback as Ubuntu ships it
is a DKMS module, compiled on the computer and signed with a key made
there; under Secure Boot that key has to be enrolled, and Easy Anti-Cheat
Linux v2 refuses any enrolled key it does not know (`eac-v2.md`).

## Looked at and left out

| | Why |
|---|---|
| BBRv3 | CachyOS and XanMod both carry it, ~1700 lines; Raye sets BBR (v1) by sysctl, and v3 is not upstream |
| ADIOS I/O scheduler (2000 lines) | a third I/O scheduler to carry for no measured gain over none/mq-deadline/bfq |
| ACS override | breaks IOMMU isolation, and EAC v2 relies on the IOMMU |
| -O3, x86-64-v3/Zen 4 `-march`, Polly, machine pipeliner | leave the binary Ubuntu validated; v3 does not start on old CPUs |
| Disable split lock mitigation | already done by raye-base's sysctl (`kernel.split_lock_mitigate = 0`) |
| Disable swap-in readahead | already done by raye-base's sysctl (`vm.page-cluster = 0`) |
| `vm.swappiness` 100 | raye-base sets 150 for zram |
| accept() in LIFO order, CLONE_NEWUSER sysctl, evdev call_rcu, ata before graphics | server feature / already in Ubuntu / already `0002` |
| rwsem spin faster | CachyOS reverted it themselves |
| blk-wbt 2 ms | harms hard disks (`xanmod.md`) |
| VHBA, handheld, MSI Claw, Steam Deck, Lenovo WMI | hardware enablement for devices Raye does not target yet |
| amdgpu ignore_min_pcap, intel_pstate "enable" | parameters nobody sets by default |
| HZ options, PREEMPT_RT, timer slack | Ubuntu's 1000 Hz and lazy preemption were measured (`bench.md`) |

## Not measured yet

Nothing here was measured on real hardware for V1. `tests/bench/game-bench`
is the protocol; every change above can be undone at run time with the
commands listed, so a regression is found and undone without a rebuild.

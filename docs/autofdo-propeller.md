# Raye Linux 3.0 Kernel: x86-64-v3, AutoFDO, and Propeller Guide

The default Raye 7.3.10 kernel build is offline and reproducible (`PROFILE_MODE=off`)
using Clang 21, LLD, and ThinLTO (`CONFIG_LTO_CLANG_THIN=y`).

---

## 1. `x86-64-v3` vs `generic` Targets

`build.sh --upstream` supports two CPU targets (see `upstream/prepare.sh`):

| Target | Config fragment | Package release | Preinst guard | Use case |
|---|---|---|---|---|
| `CPU_TARGET=v3` *(default)* | `upstream/v3.config` (`CONFIG_RAYE_X86_64_V3=y`) | `7.3.10-r<REV>v3-raye` | Injects `tools/cpu-v3-check` into `DEBIAN/preinst` | Modern x86-64-v3 CPUs (AVX2/BMI2/FMA) |
| `CPU_TARGET=generic` | `upstream/generic.config` (`CONFIG_RAYE_X86_64_V3` off) | `7.3.10-r<REV>-raye` | Verified by `tools/x86-64-baseline-check` | Older x86-64 baseline CPUs and fallback |

### Build commands (default reproducible build, no profiles)
```sh
export UPSTREAM_TARBALL="$PWD/linux-7.3.10.tar.xz"
export UPSTREAM_SIGNATURE="$PWD/linux-7.3.10.tar.sign"
export UPSTREAM_KEYRING="$PWD/kernel-stable.gpg"
export BASE_CONFIG="$PWD/ubuntu.config"
export KEYS="/var/lib/raye-release"

# Primary x86-64-v3 kernel (refuses to install on non-v3 CPUs):
CPU_TARGET=v3 TUNING=raye REV=1 WORK="$PWD/work/v3" ./build.sh --upstream

# Baseline x86-64 fallback kernel:
CPU_TARGET=generic TUNING=raye REV=1 WORK="$PWD/work/generic" ./build.sh --upstream
```

Verify `.config` preparation only without compiling:
```sh
PREPARE_ONLY=1 CPU_TARGET=v3 TUNING=raye WORK="$PWD/work/v3-prep" ./build.sh --upstream
```

---

## 2. Optional AutoFDO + Propeller Profile-Guided Builds

AutoFDO (`CONFIG_AUTOFDO_CLANG=y`) and Propeller (`CONFIG_PROPELLER_CLANG=y`)
layer profile-guided optimization and basic-block layout on top of Clang ThinLTO
without affecting the default `PROFILE_MODE=off` build.

### Prerequisites
- Clang/LLD/LLVM 21 (`clang-21`, `lld-21`, `llvm-21`, `llvm-profgen-21`)
- `linux-tools-common` (`perf`) on a physical machine with Intel LBR or AMD BRS
  hardware branch sampling (never collect profiles inside a VM)
- `create_llvm_prof` (from upstream `google/autofdo`) for converting `perf.data`
  into Clang AutoFDO / Propeller profiles

### Step A — Build the AutoFDO training kernel
```sh
CPU_TARGET=v3 TUNING=raye PROFILE_MODE=autofdo-train \
  WORK="$PWD/work/autofdo-train" ./build.sh --upstream
```
This merges `upstream/autofdo.config` (`CONFIG_AUTOFDO_CLANG=y`) and emits
profiling debug discriminators. Keep the unstripped `vmlinux` from
`work/autofdo-train/linux-7.3.10/vmlinux`.

### Step B — Collect a representative hardware profile
Boot the `autofdo-train` kernel on the target hardware and record branch samples
while running the representative workload (kernel compile + `raye-perf-bench` +
fixed gaming/desktop pass):
```sh
# Intel LBR:
sudo perf record -e BR_INST_RETIRED.NEAR_TAKEN:k -c 500009 -b -a -- \
  /home/techoraye/raye/iso/tools/bench/raye-perf-bench --label autofdo-sample --runs 1

# AMD Zen 4+ BRS (alternative on AMD):
# sudo perf record -e ex_ret_brn_tkn:k -c 500009 -b -a -- ...

create_llvm_prof --binary="$PWD/work/autofdo-train/linux-7.3.10/vmlinux" \
  --profile=perf.data --format=extbinary --out=raye-7.3.10-v3.afdo
```

### Step C — Build with AutoFDO only (or train Propeller next)
AutoFDO-only optimized build:
```sh
CPU_TARGET=v3 TUNING=raye PROFILE_MODE=use \
  CLANG_AUTOFDO_PROFILE="$PWD/raye-7.3.10-v3.afdo" \
  WORK="$PWD/work/v3-afdo" ./build.sh --upstream
```

To add Propeller basic-block layout on top of AutoFDO:
```sh
# 1. Build Propeller training kernel (uses AutoFDO + emits BB labels):
CPU_TARGET=v3 TUNING=raye PROFILE_MODE=propeller-train \
  CLANG_AUTOFDO_PROFILE="$PWD/raye-7.3.10-v3.afdo" \
  WORK="$PWD/work/propeller-train" ./build.sh --upstream

# 2. Boot propeller-train kernel, record perf.data on the same workload, and
#    generate <prefix>_cc_profile.txt and <prefix>_ld_profile.txt with
#    create_llvm_prof --format=propeller.

# 3. Build the final AutoFDO + Propeller kernel:
CPU_TARGET=v3 TUNING=raye PROFILE_MODE=use \
  CLANG_AUTOFDO_PROFILE="$PWD/raye-7.3.10-v3.afdo" \
  CLANG_PROPELLER_PROFILE_PREFIX="$PWD/raye-7.3.10-v3-propeller" \
  WORK="$PWD/work/v3-afdo-propeller" ./build.sh --upstream
```

`build.sh` forwards `CLANG_AUTOFDO_PROFILE` and `CLANG_PROPELLER_PROFILE_PREFIX`
explicitly to `make bindeb-pkg` whenever set, and keeps the default
`PROFILE_MODE=off` build completely deterministic and offline.

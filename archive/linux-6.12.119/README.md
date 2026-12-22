# linux-image-6.12.119-raye

How the package `linux-image-6.12.119-raye` 6.12.119-1+raye4 (November 2026) was
made. Nobody wrote it down at the time: this page was put together afterwards,
on 2026-12-22, from the saved configuration and the commands that made the package.

**Do not install or rebuild it for daily use.** The kernel calls itself
`6.12.119` while the package puts its modules in `/lib/modules/6.12.119-raye`, so
it does not find them. It is being withdrawn; the kernel in this repository replaces it.

## Source

Linux 6.12.119 from kernel.org, without any Raye patch:
<https://cdn.kernel.org/pub/linux/kernel/v6.x/linux-6.12.119.tar.xz>

    sha256 143b287965acb9e270095b95894e59e2eba306d7e1f6b260d4ba74fca70c0333

## Build

With gcc 14.2.0-19 and binutils 2.44 (Debian 13), and `config` from this folder:

    cp config linux-6.12.119/.config
    cd linux-6.12.119
    make olddefconfig && make -j$(nproc) bzImage modules
    make INSTALL_MOD_PATH=../modules modules_install

The package holds that `bzImage`, `System.map`, `config` and the modules, moved
to the `6.12.119-raye` folder, with the install scripts of `linux-image-7.0.14-44r4-raye`.

## What was checked

`vmlinux` was built again this way and compared with the published kernel: the
same 157965 symbols, and the same machine code (7.18 million instructions) once
addresses are left out. The build number, the embedded configuration (it names
the Rust compiler found on the machine) and the key made during the build
differ. The modules were not compared.

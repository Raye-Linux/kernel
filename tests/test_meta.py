#!/usr/bin/env python3
# meta/build-meta.sh: the archive packages that always point at the newest
# Raye kernel (linux-raye, linux-image-raye, linux-headers-raye) and at its
# NVIDIA modules (linux-modules-nvidia-<branch>-raye). Built here from tiny
# stand-in packages, then read back with dpkg-deb.

import os
import shutil
import subprocess

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(os.path.dirname(HERE), "meta", "build-meta.sh")
NVIDIA = os.path.join(os.path.dirname(HERE), "nvidia", "build-nvidia-modules.sh")
REL = "7.0.14-44r4-raye"
KVER = "7.0.0-44.44+raye4"
NVVER = "580.178.04-0ubuntu0.26.04.1"


def deb(tmp, package, version, provides="", conflicts=""):
    root = tmp / package
    (root / "DEBIAN").mkdir(parents=True)
    ctl = f"Package: {package}\nVersion: {version}\nArchitecture: amd64\nMaintainer: x <x@x>\nDescription: x\n"
    if provides:
        ctl += f"Provides: {provides}\n"
    if conflicts:
        ctl += f"Conflicts: {conflicts}\n"
    (root / "DEBIAN" / "control").write_text(ctl)
    out = tmp / f"{package}_{version}_amd64.deb"
    subprocess.run(["dpkg-deb", "--root-owner-group", "-b", str(root), str(out)],
                   check=True, capture_output=True)
    return str(out)


def field(path, name):
    return subprocess.run(["dpkg-deb", "-f", path, name], capture_output=True,
                          text=True, check=True).stdout.strip()


@pytest.fixture
def built(tmp_path):
    image = deb(tmp_path, f"linux-image-{REL}", KVER)
    headers = deb(tmp_path, f"linux-headers-{REL}", KVER)
    nv_open = deb(tmp_path, f"linux-modules-nvidia-580-open-{REL}", f"{NVVER}+raye1")
    nv = deb(tmp_path, f"linux-modules-nvidia-580-{REL}", f"{NVVER}+raye1")
    out = tmp_path / "out"
    subprocess.run(["sh", SCRIPT, str(out), image, headers, nv_open, nv], check=True)
    return {p.split("_")[0]: str(out / p) for p in os.listdir(out)}


def test_script_is_valid_sh():
    assert subprocess.run(["sh", "-n", SCRIPT]).returncode == 0


def test_the_kernel_metapackages_point_at_this_build(built):
    assert set(built) == {"linux-raye", "linux-image-raye", "linux-headers-raye",
                          "linux-modules-nvidia-580-open-raye", "linux-modules-nvidia-580-raye"}
    assert field(built["linux-image-raye"], "Depends") == f"linux-image-{REL} (= {KVER})"
    assert field(built["linux-headers-raye"], "Depends") == f"linux-headers-{REL} (= {KVER})"
    assert field(built["linux-raye"], "Depends") == \
        f"linux-image-raye (= {KVER}), linux-headers-raye (= {KVER})"
    for p in ("linux-raye", "linux-image-raye", "linux-headers-raye"):
        assert field(built[p], "Version") == KVER
        assert field(built[p], "Architecture") == "amd64"


def test_the_nvidia_metapackage_stands_in_for_dkms(built):
    # nvidia-driver-580-open depends on nvidia-dkms-580-open: the Raye
    # modules must satisfy it, or apt pulls DKMS, which builds and signs
    # with a key made on the computer (Easy Anti-Cheat refuses it)
    p = built["linux-modules-nvidia-580-open-raye"]
    assert field(p, "Depends") == \
        f"linux-modules-nvidia-580-open-{REL} (= {NVVER}+raye1), nvidia-kernel-common-580 (>= 580.178.04)"
    assert field(p, "Provides") == f"nvidia-dkms-580-open (= {NVVER}), nvidia-prebuilt-kernel"
    # a newer driver from Ubuntu waits until Raye built its modules
    assert field(p, "Breaks") == "nvidia-kernel-common-580 (>= 580.178.04+1~)"
    assert field(built["linux-modules-nvidia-580-raye"], "Provides") == \
        f"nvidia-dkms-580 (= {NVVER}), nvidia-prebuilt-kernel"


def test_nvidia_metapackage_version_grows_with_the_kernel_and_the_driver(built):
    v = field(built["linux-modules-nvidia-580-open-raye"], "Version")
    assert v == f"{KVER}+nv580.178.04"

    def newer(a, b):
        return subprocess.run(["dpkg", "--compare-versions", a, "gt", b]).returncode == 0
    assert newer("7.0.0-44.44+raye4+nv580.181.02", v)      # driver update
    assert newer("7.0.0-45.45+raye1+nv580.178.04", v)      # kernel update
    assert newer("7.0.0-44.44+raye5+nv580.178.04", v)      # rebuild


def test_the_breaks_lets_the_same_driver_rebuilt_through():
    def holds(version):
        return subprocess.run(["dpkg", "--compare-versions", version, "ge", "580.178.04+1~"]).returncode == 0
    assert not holds("580.178.04-0ubuntu0.26.04.2")   # same upstream, new Ubuntu build
    assert holds("580.181.02-0ubuntu0.26.04.1")       # new upstream: wait for Raye's modules
    assert holds("580.178.05-0ubuntu1")


def test_refuses_a_package_that_is_not_a_raye_kernel(tmp_path):
    bad = deb(tmp_path, "linux-image-7.0.0-44-generic", "7.0.0-44.44")
    headers = deb(tmp_path, f"linux-headers-{REL}", KVER)
    r = subprocess.run(["sh", SCRIPT, str(tmp_path / "o"), bad, headers], capture_output=True, text=True)
    assert r.returncode != 0 and "not a Raye kernel" in r.stderr


def test_the_per_kernel_nvidia_package_also_stands_in_for_dkms():
    # the copy shipped next to the kernel is installed without the
    # metapackage: purging Ubuntu's modules must not take the driver along
    s = open(NVIDIA, encoding="utf-8").read()
    assert "Provides: nvidia-dkms-$branch (= $nvver), nvidia-prebuilt-kernel" in s
    # its old virtual name is now the metapackage's real name
    assert "Provides: linux-modules-nvidia-$branch-raye" not in s


@pytest.mark.parametrize(("locale", "lang"), [
    ('LANG="fr_CA.UTF-8"\n', "fr"),
    ("LANG=de_DE.UTF-8\n", "de"),
    ("LANG=C.UTF-8\n", "en"),
    (None, "en"),
])
def test_image_metapackage_sets_crash_language(built, tmp_path, locale, lang):
    root = tmp_path / "pkg"
    subprocess.run(["dpkg-deb", "-R", built["linux-image-raye"], str(root)],
                   check=True)
    cfg = "/etc/default/grub.d/63-raye-crash-lang.cfg"
    assert (root / "DEBIAN" / "conffiles").read_text().splitlines() == [cfg]
    snippet = (root / cfg.lstrip("/")).read_text()
    locale_file = tmp_path / "locale"
    if locale is not None:
        locale_file.write_text(locale)
    # Redirect the system locale path so the test can run without root.
    injected = tmp_path / "test.cfg"
    injected.write_text(snippet.replace("/etc/default/locale", '"$2"'))
    result = subprocess.run(
        ["sh", "-eu", "-c",
         'LANG=it_IT.UTF-8; GRUB_CMDLINE_LINUX_DEFAULT="quiet splash"; '
         '. "$1"; printf "%s" "$GRUB_CMDLINE_LINUX_DEFAULT"',
         "sh", str(injected), str(locale_file)],
        check=True, capture_output=True, text=True,
    )
    assert result.stdout == f"quiet splash raye.lang={lang}"


V3REL = "7.3.10-r1v3-raye"
V3VER = "7.3.10+raye1"


@pytest.fixture
def built_v3(tmp_path):
    image = deb(tmp_path, f"linux-image-{V3REL}", V3VER)
    headers = deb(tmp_path, f"linux-headers-{V3REL}", V3VER)
    nv = deb(tmp_path, f"linux-modules-nvidia-580-open-{V3REL}", f"{NVVER}+raye1")
    wl = deb(tmp_path, f"linux-modules-broadcom-sta-{V3REL}", "6.30.223.271-29ubuntu1+raye1",
             provides="broadcom-sta-dkms")
    out = tmp_path / "out"
    subprocess.run(["sh", SCRIPT, str(out), image, headers, nv, wl], check=True)
    return {p.split("_")[0]: str(out / p) for p in os.listdir(out)}


def test_the_v3_kernel_never_takes_the_generic_metapackage_names(built_v3):
    # linux-raye and its siblings keep following the generic kernel, which
    # starts on every PC; the v3 kernel is only reached through its own names
    assert set(built_v3) == {"raye-kernel-v3", "raye-kernel-v3-nvidia-580-open",
                             "raye-kernel-v3-modules-broadcom-wl"}


def test_raye_kernel_v3_pulls_image_and_headers_of_this_build(built_v3):
    p = built_v3["raye-kernel-v3"]
    assert field(p, "Depends") == \
        f"linux-image-{V3REL} (= {V3VER}), linux-headers-{V3REL} (= {V3VER})"
    assert field(p, "Version") == V3VER


def test_the_v3_module_metapackages_pull_only_their_own_modules(built_v3):
    nv = built_v3["raye-kernel-v3-nvidia-580-open"]
    assert field(nv, "Depends") == f"linux-modules-nvidia-580-open-{V3REL} (= {NVVER}+raye1)"
    assert field(nv, "Provides") == ""
    wl = built_v3["raye-kernel-v3-modules-broadcom-wl"]
    assert field(wl, "Depends") == \
        f"linux-modules-broadcom-sta-{V3REL} (= 6.30.223.271-29ubuntu1+raye1)"
    assert field(wl, "Provides") == ""


def test_raye_kernel_v3_puts_the_v3_kernel_first_in_grub(built_v3, tmp_path):
    # GRUB sorts r1v3 below r1 (dpkg order), so without this the opted-in PC
    # would keep booting the generic kernel
    root = tmp_path / "v3"
    subprocess.run(["dpkg-deb", "-R", built_v3["raye-kernel-v3"], str(root)], check=True)
    cfg = root / "etc/default/grub.d/64-raye-kernel-v3.cfg"
    assert cfg.read_text() == f"GRUB_TOP_LEVEL=/boot/vmlinuz-{V3REL}\n"
    # not a conffile: removing the package removes the snippet, back to the generic kernel
    assert not (root / "DEBIAN/conffiles").exists()
    for script in ("postinst", "postrm"):
        text = (root / "DEBIAN" / script).read_text()
        assert "update-grub" in text
        assert subprocess.run(["sh", "-n", str(root / "DEBIAN" / script)]).returncode == 0


def test_the_other_v3_metapackages_ship_no_grub_snippet(built_v3, tmp_path):
    for name, deb_path in built_v3.items():
        if name == "raye-kernel-v3":
            continue
        listing = subprocess.run(["dpkg-deb", "-c", deb_path], capture_output=True, text=True,
                                 check=True).stdout
        assert "/etc/" not in listing


# found in a VM on 2026-12-22: the metapackage provided broadcom-sta-dkms and
# the modules it depends on conflict with that name, so apt refused the pair on
# every PC, and a second kernel's modules would have pushed out the first's
@pytest.mark.skipif(not shutil.which("apt-get"), reason="needs apt")
@pytest.mark.parametrize("published", [True, False])
def test_apt_installs_the_out_of_tree_driver_of_two_kernels(tmp_path, published):
    debs = []
    for rel, kver in ((REL, KVER), ("7.3.10-r1-raye", "7.3.10+raye1")):
        image = deb(tmp_path, f"linux-image-{rel}", kver)
        headers = deb(tmp_path, f"linux-headers-{rel}", kver)
        # the packages already published still provide the name themselves
        wl = deb(tmp_path, f"linux-modules-broadcom-sta-{rel}", "6.30.223.271-29ubuntu1+raye1",
                 provides="broadcom-sta-dkms (= 6.30.223.271-29ubuntu1)" if published else "",
                 conflicts="broadcom-sta-dkms")
        out = tmp_path / f"out-{rel}"
        subprocess.run(["sh", SCRIPT, str(out), image, headers, wl], check=True)
        debs.append((wl, str(next(out.glob("linux-modules-broadcom-wl-raye_*.deb")))))
    for d in ("etc/apt", "state/lists/partial", "cache/archives/partial"):
        (tmp_path / "apt" / d).mkdir(parents=True)
    (tmp_path / "apt/status").write_text("")
    wanted = list(debs[0]) if published else [debs[0][0], *debs[1]]
    r = subprocess.run(["apt-get", "-s", "-o", f"Dir={tmp_path}/apt", "-o", f"Dir::State={tmp_path}/apt/state",
                        "-o", f"Dir::State::status={tmp_path}/apt/status", "-o", f"Dir::Cache={tmp_path}/apt/cache",
                        "-o", "APT::Architecture=amd64", "install", *wanted], capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    assert r.stdout.count("Inst ") == len(wanted)


def test_an_older_raye_base_cannot_find_the_driver_by_itself(tmp_path):
    """before 1.0.48 it asks for linux-modules-broadcom-sta-raye, also on a BCM4313 that brcmsmac runs"""
    image, headers = deb(tmp_path, f"linux-image-{REL}", KVER), deb(tmp_path, f"linux-headers-{REL}", KVER)
    wl = deb(tmp_path, f"linux-modules-broadcom-sta-{REL}", "6.30.223.271-29ubuntu1+raye1")
    subprocess.run(["sh", SCRIPT, str(tmp_path / "out"), image, headers, wl], check=True)
    names = [p.name.split("_")[0] for p in (tmp_path / "out").iterdir()]
    assert "linux-modules-broadcom-wl-raye" in names
    assert "linux-modules-broadcom-sta-raye" not in names
    meta = str(next((tmp_path / "out").glob("linux-modules-broadcom-wl-raye_*.deb")))
    assert field(meta, "Provides") == "" and field(meta, "Replaces") == ""

#!/usr/bin/env python3
"""Tests for vb/ (the Verified Boot helper).

Run with plain Python, without pytest, root, or a real ESP:

    python3 -m unittest discover -s tests -p 'test_vb*.py' -v

Every host path is built in a TemporaryDirectory and passed through
`vb --sysroot`, so a test can never sign or replace a real boot file.
The signing tests skip themselves when sbsign, sbverify or a small PE
image is not available.
"""
import atexit
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parent
VB = REPO / "vb" / "vb"
PROFILES = REPO / "vb" / "profiles"
CONFIG = REPO / "config" / "raye.config"
GUID = "8be4df61-93ca-11d2-aa0d-00e098032b8c"

_KEY_TMP = None


def keypair():
    """One RSA key/cert for the whole test run; real openssl, no fixture."""
    global _KEY_TMP
    if _KEY_TMP is None:
        _KEY_TMP = Path(tempfile.mkdtemp(prefix="vb-test-keys-"))
        atexit.register(shutil.rmtree, _KEY_TMP, True)
        subprocess.run(
            [
                "openssl",
                "req",
                "-x509",
                "-newkey",
                "rsa:2048",
                "-nodes",
                "-keyout",
                str(_KEY_TMP / "db.key"),
                "-out",
                str(_KEY_TMP / "db.pem"),
                "-days",
                "1",
                "-subj",
                "/CN=vb test db",
            ],
            check=True,
            capture_output=True,
        )
    return _KEY_TMP / "db.key", _KEY_TMP / "db.pem"


def write(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def write_efi(root, secure_boot=True, setup_mode=False):
    directory = root / "sys/firmware/efi/efivars"
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"SecureBoot-{GUID}").write_bytes(
        b"\x06\x00\x00\x00" + (b"\x01" if secure_boot else b"\x00")
    )
    (directory / f"SetupMode-{GUID}").write_bytes(
        b"\x06\x00\x00\x00" + (b"\x01" if setup_mode else b"\x00")
    )


def new_root(tmp, gpu=None, product=None, vendor="Valve", secure_boot=True, setup_mode=False):
    root = Path(tmp) / "root"
    root.mkdir()
    if gpu:
        dev = root / "sys/bus/pci/devices/0000:04:00.0"
        write(dev / "vendor", "0x1002\n")
        write(dev / "device", f"0x{gpu}\n")
        write(dev / "class", "0x030000\n")
    if product is not None:
        dmi = root / "sys/class/dmi/id"
        write(dmi / "product_name", product + "\n")
        write(dmi / "sys_vendor", vendor + "\n")
    write(root / "etc/os-release", 'PRETTY_NAME="vb test"\n')
    write_efi(root, secure_boot=secure_boot, setup_mode=setup_mode)
    return root


def install_key(root, role="db", scope="default"):
    key, cert = keypair()
    if scope == "custom":
        directory = root / f"var/lib/sbctl/keys/custom/{role}"
    else:
        directory = root / f"var/lib/sbctl/keys/{role}"
    directory.mkdir(parents=True, exist_ok=True)
    shutil.copy2(key, directory / f"{role}.key")
    shutil.copy2(cert, directory / f"{role}.pem")
    return directory


def pe_source():
    candidates = (
        "/usr/lib/systemd/boot/efi/systemd-bootx64.efi",
        "/usr/lib/systemd/boot/efi/linuxx64.efi.stub",
        "/usr/lib/fwupd/efi/fwupdx64.efi",
    )
    for candidate in candidates:
        if os.path.isfile(candidate):
            return candidate
    return None


def run_vb(*args, root=None, timeout=120):
    command = [sys.executable, str(VB)] + [str(arg) for arg in args]
    if root is not None:
        command += ["--sysroot", str(root)]
    return subprocess.run(command, capture_output=True, text=True, timeout=timeout)


def json_out(result):
    if result.returncode != 0:
        raise AssertionError(
            f"vb exited {result.returncode}\nstdout:\n{result.stdout}\nstderr:\n{result.stderr}"
        )
    return json.loads(result.stdout)


def sha(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


class ProfileTests(unittest.TestCase):
    def test_models_lists_lcd_and_oled_as_unverified(self):
        data = json_out(run_vb("models", "--json"))
        profiles = {p["id"]: p for p in data["profiles"]}
        self.assertIn("steamdeck-lcd", profiles)
        self.assertIn("steamdeck-oled", profiles)
        for profile in profiles.values():
            self.assertEqual(profile["status"], "UNVERIFIED")

    def test_profile_ids_are_the_real_pci_ids(self):
        data = json_out(run_vb("models", "--json"))
        ids = {
            p["id"]: p["detect"]["pci"][0]["vendor"] + ":" + p["detect"]["pci"][0]["device"]
            for p in data["profiles"]
        }
        self.assertEqual(ids["steamdeck-lcd"], "1002:163f")
        self.assertEqual(ids["steamdeck-oled"], "1002:1435")

    def test_selftest_passes(self):
        data = json_out(run_vb("selftest", "--json"))
        self.assertTrue(data["ok"])
        self.assertGreaterEqual(len(data["checks"]), 4)


class DetectionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def status(self, **kwargs):
        root = new_root(self.tmp.name, **kwargs)
        return json_out(run_vb("status", "--json", root=root)), root

    def test_lcd_by_pci(self):
        data, _ = self.status(gpu="163f", product="Jupiter")
        self.assertEqual(data["model"]["model"], "steamdeck-lcd")
        self.assertEqual(data["model"]["confidence"], "pci")
        self.assertIn("1002:163f", [d["id"] for d in data["model"]["pci"]])

    def test_oled_by_pci(self):
        data, _ = self.status(gpu="1435", product="Galileo")
        self.assertEqual(data["model"]["model"], "steamdeck-oled")
        self.assertEqual(data["model"]["confidence"], "pci")

    def test_dmi_fallback_when_pci_is_absent(self):
        data, _ = self.status(product="Galileo")
        self.assertEqual(data["model"]["model"], "steamdeck-oled")
        self.assertEqual(data["model"]["confidence"], "dmi")

    def test_desktop_is_unknown(self):
        data, _ = self.status(gpu="2d05", product="Desktop MAG", vendor="MSI")
        self.assertEqual(data["model"]["model"], "unknown")
        self.assertEqual(data["model"]["confidence"], "none")

    def test_pci_wins_and_dmi_conflict_is_reported(self):
        data, _ = self.status(gpu="163f", product="Jupiter Galileo")
        self.assertEqual(data["model"]["model"], "steamdeck-lcd")
        self.assertEqual(data["model"]["confidence"], "pci")
        self.assertTrue(any("Galileo" in w for w in data["model"]["warnings"]))

    def test_two_dmi_tokens_are_ambiguous(self):
        data, _ = self.status(product="Jupiter Galileo")
        self.assertEqual(data["model"]["model"], "ambiguous")

    def test_secure_boot_disabled_is_a_warning(self):
        data, _ = self.status(gpu="163f", product="Jupiter", secure_boot=False)
        self.assertFalse(data["secure_boot"]["enabled"])
        self.assertTrue(any("Secure Boot is disabled" in w for w in data["warnings"]))

    def test_setup_mode_is_a_warning(self):
        data, _ = self.status(gpu="163f", product="Jupiter", setup_mode=True)
        self.assertTrue(data["secure_boot"]["setup_mode"])
        self.assertTrue(any("Setup Mode" in w for w in data["warnings"]))


class KeyTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = new_root(self.tmp.name, gpu="163f", product="Jupiter")

    def test_discovers_default_db_key(self):
        install_key(self.root)
        data = json_out(run_vb("keyinfo", "--json", root=self.root))
        keys = [k for k in data["keys"] if k["role"] == "db"]
        self.assertEqual(len(keys), 1)
        self.assertEqual(keys[0]["scope"], "default")
        self.assertTrue(keys[0]["key_readable"])
        self.assertTrue(keys[0]["pair_ok"])
        self.assertIn("vb test db", keys[0]["subject"])
        self.assertIn(":", keys[0]["sha256"])

    def test_discovers_custom_key(self):
        install_key(self.root, scope="custom")
        data = json_out(run_vb("keyinfo", "--json", root=self.root))
        self.assertEqual(data["keys"][0]["scope"], "custom")

    def test_keyinfo_does_not_print_private_material(self):
        install_key(self.root)
        result = run_vb("keyinfo", "--show-paths", "--json", root=self.root)
        self.assertEqual(result.returncode, 0)
        self.assertNotIn("PRIVATE KEY", result.stdout)
        self.assertNotIn("MII", result.stdout)

    def test_default_key_is_preferred_over_custom(self):
        install_key(self.root, scope="default")
        install_key(self.root, scope="custom")
        (self.root / "boot").mkdir()
        shutil.copy2(pe_source(), self.root / "boot" / "test.efi")
        data = json_out(run_vb("plan", "--json", "/boot/test.efi", root=self.root))
        self.assertTrue(data["records"][0]["key"].endswith("/keys/db/db.key"))

    def test_missing_key_is_an_error(self):
        (self.root / "boot").mkdir()
        shutil.copy2(pe_source(), self.root / "boot" / "test.efi")
        result = run_vb("plan", "/boot/test.efi", root=self.root)
        self.assertEqual(result.returncode, 2)
        self.assertIn("no usable db key pair", result.stderr)


class SigningTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not shutil.which("sbsign") or not shutil.which("sbverify"):
            raise unittest.SkipTest("sbsign/sbverify are not installed")
        source = pe_source()
        if source is None:
            raise unittest.SkipTest("no small PE image to sign")
        cls.pe = source
        cls.key, cls.cert = keypair()

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = new_root(self.tmp.name, gpu="163f", product="Jupiter")
        install_key(self.root)
        (self.root / "boot").mkdir()
        self.file = self.root / "boot" / "test.efi"
        shutil.copy2(self.pe, self.file)

    def test_plan_does_not_touch_the_file(self):
        before = sha(self.file)
        data = json_out(run_vb("plan", "--json", "/boot/test.efi", root=self.root))
        self.assertEqual(data["records"][0]["action"], "would-sign")
        self.assertEqual(sha(self.file), before)
        self.assertFalse((self.root / "boot" / ".vb-backups").exists())

    def test_sign_apply_writes_a_verified_signature_and_a_backup(self):
        before = sha(self.file)
        data = json_out(run_vb("sign", "--apply", "--json", "/boot/test.efi", root=self.root))
        record = data["records"][0]
        self.assertEqual(record["action"], "signed")
        self.assertNotEqual(sha(self.file), before)
        verify = subprocess.run(
            ["sbverify", "--cert", str(self.cert), str(self.file)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(verify.returncode, 0, verify.stderr)
        backup_dir = self.root / "boot" / ".vb-backups"
        self.assertTrue(backup_dir.is_dir())
        manifests = list(backup_dir.glob("*.json"))
        self.assertEqual(len(manifests), 1)
        manifest = json.loads(manifests[0].read_text())
        self.assertEqual(manifest["original_sha256"], before)
        self.assertEqual(sha(Path(manifest["backup"])), before)

    def test_rollback_restores_the_original_bytes(self):
        before = sha(self.file)
        run_vb("sign", "--apply", "/boot/test.efi", root=self.root)
        data = json_out(run_vb("rollback", "--apply", "--json", "/boot/test.efi", root=self.root))
        self.assertEqual(data["record"]["action"], "restored")
        self.assertEqual(sha(self.file), before)

    def test_rollback_refuses_a_file_changed_after_signing(self):
        run_vb("sign", "--apply", "/boot/test.efi", root=self.root)
        with open(self.file, "ab") as f:
            f.write(b"changed")
        result = run_vb("rollback", "/boot/test.efi", root=self.root)
        self.assertEqual(result.returncode, 2)
        self.assertIn("changed since vb signed it", result.stderr)
        forced = run_vb("rollback", "--apply", "--force", "/boot/test.efi", root=self.root)
        self.assertEqual(forced.returncode, 0, forced.stderr)

    def test_second_sign_is_skipped_without_force(self):
        run_vb("sign", "--apply", "/boot/test.efi", root=self.root)
        data = json_out(run_vb("plan", "--json", "/boot/test.efi", root=self.root))
        self.assertEqual(data["records"][0]["action"], "skip")
        forced = json_out(
            run_vb("sign", "--apply", "--force", "--json", "/boot/test.efi", root=self.root)
        )
        self.assertEqual(forced["records"][0]["action"], "signed")

    def test_verify_reports_signed_and_unsigned(self):
        unsigned = self.root / "boot" / "unsigned.efi"
        shutil.copy2(self.pe, unsigned)
        run_vb("sign", "--apply", "/boot/test.efi", root=self.root)
        good = run_vb(
            "verify", "--cert", "/var/lib/sbctl/keys/db/db.pem", "/boot/test.efi", root=self.root
        )
        self.assertEqual(good.returncode, 0, good.stderr)
        bad = run_vb("verify", "/boot/unsigned.efi", root=self.root)
        self.assertEqual(bad.returncode, 1)

    def test_backups_lists_the_manifest(self):
        run_vb("sign", "--apply", "/boot/test.efi", root=self.root)
        data = json_out(run_vb("backups", "--json", "/boot/test.efi", root=self.root))
        self.assertEqual(len(data["backups"]), 1)
        self.assertEqual(data["backups"][0]["original"], "/boot/test.efi")

    def test_symlink_escape_is_refused(self):
        outside = Path(self.tmp.name) / "outside.efi"
        shutil.copy2(self.pe, outside)
        before = sha(outside)
        link = self.root / "boot" / "escape.efi"
        link.symlink_to(outside)
        result = run_vb("sign", "--apply", "/boot/escape.efi", root=self.root)
        self.assertEqual(result.returncode, 2)
        self.assertIn("outside the sandbox", result.stderr)
        self.assertEqual(sha(outside), before)


class EnrollTests(unittest.TestCase):
    def test_enroll_prints_a_manual_procedure(self):
        result = run_vb("enroll")
        self.assertEqual(result.returncode, 0)
        self.assertIn("never", result.stdout)
        self.assertIn("sbctl enroll-keys -m", result.stdout)
        self.assertIn("sbctl status", result.stdout)
        self.assertIn("recovery", result.stdout.lower())

    def test_enroll_apply_is_refused(self):
        result = run_vb("enroll", "--apply")
        self.assertEqual(result.returncode, 2)
        self.assertIn("refusing --apply", result.stderr)

    def test_enroll_json_is_a_plan_not_an_action(self):
        data = json_out(run_vb("enroll", "--json"))
        self.assertFalse(data["apply"])
        self.assertTrue(data["plan"]["commands"])


class ConfigTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def test_lcd_fragment_satisfies_its_required_options(self):
        root = new_root(self.tmp.name, gpu="163f", product="Jupiter")
        data = json_out(run_vb("status", "--json", "--config", str(CONFIG), root=root))
        checks = {c["symbol"]: c for c in data["config"]["checks"]}
        self.assertEqual(data["config"]["kind"], "fragment")
        self.assertFalse(data["config"]["wrong"])
        self.assertFalse(data["config"]["missing"])
        self.assertEqual(checks["CONFIG_RTW88_8822CE"]["status"], "ok")
        self.assertEqual(checks["CONFIG_DRM_AMDGPU"]["status"], "ok")

    def test_oled_fragment_exposes_the_sof_gap(self):
        root = new_root(self.tmp.name, gpu="1435", product="Galileo")
        data = json_out(run_vb("status", "--json", "--config", str(CONFIG), root=root))
        missing = set(data["config"]["not_in_fragment"])
        self.assertIn("CONFIG_SND_SOC_SOF_AMD_VANGOGH", missing)
        self.assertIn("CONFIG_SND_SOC_AMD_SOF_MACH", missing)
        self.assertIn("CONFIG_SND_SOC_SOF_PCI", missing)

    def test_merged_config_missing_option_is_an_error(self):
        root = new_root(self.tmp.name, gpu="163f", product="Jupiter")
        merged = self.tmp.name + "/merged.config"
        lines = [f"CONFIG_TEST_{i:04d}=y" for i in range(600)]
        for symbol, value in {
            "CONFIG_DRM_AMDGPU": "m",
            "CONFIG_AMD_PMC": "m",
            "CONFIG_MFD_STEAMDECK": "m",
            "CONFIG_SENSORS_STEAMDECK": "m",
            "CONFIG_LEDS_STEAMDECK": "m",
            "CONFIG_EXTCON_STEAMDECK": "m",
            "CONFIG_HID_STEAM": "m",
            "CONFIG_I2C_HID_ACPI": "m",
            "CONFIG_MMC_SDHCI": "m",
            "CONFIG_MMC_SDHCI_PCI": "m",
            "CONFIG_RTW88": "m",
            "CONFIG_BT_HCIBTUSB": "m",
            "CONFIG_SND_SOC_AMD_ACP5x": "m",
            "CONFIG_SND_SOC_AMD_VANGOGH_MACH": "m",
            "CONFIG_SND_SOC_CS35L41_SPI": "m",
            "CONFIG_SND_SOC_NAU8821": "m",
        }.items():
            lines.append(f"{symbol}={value}")
        write(Path(merged), "\n".join(lines) + "\n")
        data = json_out(run_vb("status", "--json", "--config", merged, root=root))
        self.assertEqual(data["config"]["kind"], "merged")
        self.assertIn("CONFIG_RTW88_8822CE", data["config"]["missing"])
        self.assertTrue(any("missing required options" in e for e in data["errors"]))
        strict = run_vb("status", "--strict", "--config", merged, root=root)
        self.assertEqual(strict.returncode, 1)

    def test_wrong_value_is_reported(self):
        root = new_root(self.tmp.name, gpu="163f", product="Jupiter")
        merged = Path(self.tmp.name) / "wrong.config"
        lines = [f"CONFIG_TEST_{i:04d}=y" for i in range(600)]
        for line in CONFIG.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("CONFIG_RTW88_8822CE="):
                line = "CONFIG_RTW88_8822CE=n"
            if line.strip().startswith("CONFIG_"):
                lines.append(line.strip())
        merged.write_text("\n".join(lines) + "\n", encoding="utf-8")
        data = json_out(run_vb("status", "--json", "--config", str(merged), root=root))
        checks = {c["symbol"]: c for c in data["config"]["checks"]}
        self.assertEqual(checks["CONFIG_RTW88_8822CE"]["status"], "wrong")


class SafetyTests(unittest.TestCase):
    def test_json_error_is_machine_readable(self):
        result = run_vb("sign", "--json")
        self.assertEqual(result.returncode, 2)
        data = json.loads(result.stdout)
        self.assertIn("error", data)
        self.assertIn("give one or more files", data["error"])

    def test_missing_sysroot_is_refused(self):
        result = run_vb("status", "--sysroot", "/definitely/not/here")
        self.assertEqual(result.returncode, 2)
        self.assertIn("sysroot is not a directory", result.stderr)

    def test_doctor_reports_the_tool_table(self):
        result = run_vb("doctor", "--json")
        self.assertIn(result.returncode, (0, 1))
        data = json.loads(result.stdout)
        for name in ("python3", "sbsign", "sbverify", "openssl", "sbctl", "bootctl", "ukify"):
            self.assertIn(name, data["tools"])


if __name__ == "__main__":
    unittest.main(verbosity=2)

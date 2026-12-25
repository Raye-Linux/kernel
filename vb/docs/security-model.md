# vb security model

This document is about what `vb` can and cannot guarantee. It is written
for the person who is about to run `vb sign --apply` or to enroll a key
on a machine they need to boot again.

## Assets

| Asset | Why it matters |
|---|---|
| Private signing keys (`PK`, `KEK`, `db`, custom `db`) | Anyone who has one can sign code the firmware will run. |
| Firmware `db`/`KEK`/`PK` | They decide which boot loaders and kernels the firmware accepts. |
| The ESP and its boot files | They are what actually runs before Linux. |
| The kernel and modules | Secure Boot and lockdown refuse unsigned ones. |
| A recovery path | The only way back from a bad enrollment. |

## Guarantees

`vb` is built so that a mistaken command is visible before it is
destructive:

1. **Dry run by default.** `vb plan` and `vb sign` without `--apply`
   only read. `vb enroll --apply` is refused with exit code 2.
2. **No key generation, no enrollment.** The tool never calls
   `sbctl create-keys`, `sbctl enroll-keys`, `bootctl install
   --secure-boot-auto-enroll`, or the firmware setup-mode enrollment
   path. It prints the command a human may run.
3. **Backup before replace.** The original file is copied to
   `.vb-backups/` (mode 0700) with a JSON manifest before `sbsign` runs.
4. **Verify before replace.** `sbsign` writes to a temporary file and
   `sbverify --cert` checks that temporary file. The original is
   replaced only after the check succeeds.
5. **Atomic replacement.** `os.replace` swaps the verified temporary
   file over the original, so a crash does not leave a half-written
   kernel.
6. **No private key output.** The key is passed to `sbsign` by path.
   `vb` prints the certificate subject and SHA-256 fingerprint, never
   the key bytes. The selftest also refuses private key material inside
   `vb/` or `keys/`.
7. **Discovered paths, not baked paths.** `vb` searches
   `/var/lib/sbctl`, `/usr/share/secureboot` and `$VB_SBCTL_DIR`, pairs
   `*.key` with `*.pem`/`*.crt`/`*.der`, and checks that the public key
   in the certificate matches the private key. A moved sbctl layout is a
   warning, not a wrong path.
8. **Sandbox confinement.** With `--sysroot DIR`, every path is resolved
   under `DIR`. A symlink that escapes `DIR` is refused. This is how the
   test suite signs real PE images without touching the host's ESP.

## Non-guarantees

`vb` does **not**:

- prove that a discovered `db` key is in the firmware's `db`. Compare
  `vb keyinfo` with `sbctl list-enrolled-keys` yourself;
- prove that a key is trusted by Epic, a game publisher, Microsoft, or
  any other party;
- measure the boot chain, extend PCRs, or check TPM event logs;
- build a UKI. It signs an existing PE/UKI; building one is `ukify`'s
  job (`ukify build --secureboot-private-key=... --secureboot-certificate=...`);
- handle shim/MOK enrollment. Raye's build signs the kernel with the
  Raye key and relies on MokManager for that key;
- stop a local root attacker from replacing files, disabling Secure
  Boot, or reading a key that root can read;
- prevent a signed kernel downgrade. Secure Boot checks the signature,
  not the version. Rollback to an older signed kernel is a security
  decision the operator makes.

## Key discovery and trust

The current sbctl layout is:

```text
/var/lib/sbctl/keys/PK/PK.key + PK.pem
/var/lib/sbctl/keys/KEK/KEK.key + KEK.pem
/var/lib/sbctl/keys/db/db.key + db.pem
/var/lib/sbctl/keys/custom/KEK/...
/var/lib/sbctl/keys/custom/db/...
```

Older installations used `/usr/share/secureboot/keys`. `vb` treats both
as search roots and does not assume that only one exists. When more than
one usable `db` pair is found, `vb` refuses to pick one silently and asks
for `--key`/`--cert`. The default `db` scope is preferred over `custom`;
use `--scope custom` when the custom database is the intended one.

A private key that is not readable is not a failure of the tool: it is
reported as "not readable by this user", and signing stops until the
operator runs it with the right privileges.

## Enrollment is the dangerous step

Enrolling keys writes firmware variables. The exact failure modes depend
on the firmware, but the common ones are:

- clearing the Platform Key and not completing enrollment, leaving the
  machine in Setup Mode;
- enrolling a `db` that does not contain the loader the machine actually
  boots;
- losing the Microsoft KEK/db and breaking Windows or another signed
  loader;
- a firmware quirk that executes on a Secure Boot policy violation.

`vb status` surfaces sbctl's firmware quirks. On the development host it
reported `FQ0001` ("Defaults to executing on Secure Boot policy
violation", CRITICAL). A quirk is a reason to be more careful, not a
reason to skip the backup.

Before running the printed `sbctl enroll-keys` command:

1. Confirm the firmware can enter Setup Mode and clear keys.
2. Keep a recovery USB and know the firmware reset procedure.
3. Run `sbctl status` and `sbctl list-enrolled-keys`.
4. Decide whether `-m` (Microsoft keys) and `-c` (custom keys) are
   needed. Keeping `-m` is what keeps other signed loaders booting.
5. Have the Raye kernel and a known-good kernel on the ESP.

`vb` does not add `--yes-this-might-brick-my-machine`, and neither should
a copy-pasted command.

## systemd-boot and UKIs

`bootctl` in systemd 262 supports `install --secure-boot-auto-enroll=BOOL`
and `--private-key=PATH|URI`, and systemd-boot advertises the "Enroll
SecureBoot keys" feature. `vb` never calls either. Automatic enrollment
is exactly the kind of action this tool exists to keep manual.

A UKI is a PE binary, so `vb sign --apply` can sign an existing UKI. The
normal systemd flow is to sign at build time:

```sh
ukify build ... --secureboot-private-key=db.key --secureboot-certificate=db.pem
```

On the development host `ukify` was **not installed** (neither
`/usr/bin/ukify` nor `/usr/lib/systemd/ukify`), so this repository has
not exercised UKI signing. `vb doctor` reports the absence.

## Prior art and what was not reused

`ryanrudolfoba/SecureBootForSteamDeck` was reviewed on 2026-12-06. Its
GitHub contents API returned only `README.md`; there is no code to import.
The useful part is the operating procedure it documents: generate sbctl
keys, enroll them manually, sign the EFI/kernel files, and keep a revert
path. That procedure is reflected in `vb enroll` and in this document.

`downthecrop/DeckSecureBoot` was reviewed for facts only. It ships a
`keys/` directory, build scripts and baked public/private key material.
`vb` does not copy, trust or reuse any of those keys. A private key that
is published in a repository is not a secret and must never sign a
release kernel.

No code from either project is included in `vb/`.

## Operator checklist

Before `vb sign --apply`:

- [ ] `vb status` shows the expected model and Secure Boot state.
- [ ] `vb keyinfo --show-paths` shows the key you expect, `pair ok`.
- [ ] `sbctl list-enrolled-keys` contains that certificate.
- [ ] `vb plan --sbctl-managed` lists exactly the files you mean.
- [ ] A recovery kernel or USB exists.

After:

- [ ] `vb verify --sbctl-managed` says every file is signed and verified.
- [ ] `vb backups` lists the manifest for each file.
- [ ] The machine boots with Secure Boot on.
- [ ] If not, `vb rollback --apply <file>` from a rescue environment, or
  restore the backup manually.

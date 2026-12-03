# Raye Linux signing certificates

Public certificates only (RSA 4096, valid 2026-11-22 to 2036-11-22). The private keys never leave Raye's build host.

| File | Certificate | Signs | SHA-256 fingerprint |
|---|---|---|---|
| `raye-boot.der` / `.pem` | Raye Linux Secure Boot Signing 2026 | the Raye kernel (enrolled once as a MOK) | `C8:7E:9B:1A:EF:9C:0C:BC:A7:B6:AD:50:F0:1B:7F:1C:86:70:CA:5E:D0:13:74:2F:CB:C8:85:71:03:9E:49:90` |
| `raye-mok.der` / `.pem` | Raye Linux Kernel Module Signing 2026 | every kernel module, NVIDIA's included (built into the kernel) | `C7:DC:B2:C9:31:3D:14:A5:54:16:11:37:57:80:F2:59:35:F3:B2:77:8A:79:4F:97:05:95:17:2C:37:80:19:07` |

Check a file: `openssl x509 -inform DER -in raye-boot.der -noout -fingerprint -sha256`

Also published at https://dl.rayelinux.com/keys/

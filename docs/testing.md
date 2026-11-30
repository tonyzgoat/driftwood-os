# Testing

All scripts are in `tests/` and write to `tests/results/`. They need a
Linux host with `qemu-system-x86`, `qemu-utils`, `ovmf`, `xorriso`,
`python3` and `bc`. Use KVM (`/dev/kvm`) for meaningful timings.

| Test | Command | Passes when |
|---|---|---|
| Boot (BIOS, UEFI, Hatchbox preset at 1 and 2 GB) | `tests/boot-test.sh [ISO]` | a QMP `screendump` shows the Driftwood desktop: not blank, with a light, even menu bar across the top (`tests/lib/screen.py`) |
| Install (BIOS + UEFI) | `tests/install-test.sh [ISO]` | the scripted install to a blank 20 GB qcow2 finishes, and the installed disk boots to the desktop without the ISO |
| Benchmarks | `tests/measure.sh [ISO]` | prints idle RAM, boot time, disk use and the top processes from inside the guest; copy them into `docs/benchmarks.md` |
| Windows apps | `tests/winapps-test.sh DIR` (inside Driftwood) | records install/launch results and screenshots per app. A person sets the final rating |

Test credentials: the scripted install creates the user `tester` with
password `tester` on the throwaway test disk only.

## Hatchbox

`boot-test.sh hatchbox` reproduces the "Linux (64-bit)" preset: q35, e1000,
an AHCI disk, std VGA, user-mode networking, 1 GB and 2 GB, no 3D. Also try
the ISO in Hatchbox itself once per release and note the result in
`benchmarks.md`.

## Manual Calamares checklist (each release)

In QEMU with `-m 1024`, on BIOS and UEFI:

1. Guided install, erase disk → reboot → log in.
2. Guided install with encryption → passphrase at boot (Plymouth prompt) → log in.
3. Manual partitioning (separate `/home`) → reboot.
4. Boot with "non-free firmware" → install → check `/usr/lib/firmware` holds the extra firmware.
5. After each install: the "Install Driftwood" icon is gone, `calamares`
   and `live-boot` are not installed, and `grep -r Driftwood /boot/grub/grub.cfg` matches.

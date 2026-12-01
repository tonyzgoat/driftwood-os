# Benchmarks

Measured, not estimated. All numbers come from the GitHub Actions workflow
(`.github/workflows/build-iso.yml`), which builds the ISO and then runs
`tests/boot-test.sh`, `tests/install-test.sh` and `tests/measure.sh`.

Conditions: QEMU on an `ubuntu-24.04` GitHub runner with KVM
(`-accel kvm -cpu host`), `-machine q35 -m 1024 -smp 1`, std VGA,
virtio-net (e1000 + AHCI for the Hatchbox preset), virtio or AHCI disk. That
is a VM on shared CI hardware, **not** an old PC, so treat the times as a
best case for a machine with an SSD.

To reproduce on a Linux host with QEMU:

```sh
sudo ./build.sh
tests/boot-test.sh          # BIOS, UEFI, Hatchbox 1 GB + 2 GB
tests/install-test.sh       # scripted install to a 20 GB qcow2 (BIOS + UEFI), then boot it
tests/measure.sh            # live ISO, -m 1024 -smp 1, 90 s settle after login
```

## Targets and results (0.1.0, CI run 46673036990, commit 9b255d1)

| Target | Goal | Measured | Met? |
|---|---|---|---|
| Minimum RAM to install and use the desktop | 1 GB | Live desktop and scripted install (BIOS + UEFI) both work at 1024 MB; the installed system boots to the desktop at 1024 MB | yes (Calamares GUI at 1 GB not tested automatically) |
| Idle RAM after login, no apps open (`used` from `free -m`, after drop_caches, 90 s settle) | < 350 MB | **577 MB** (live session; 338 MB of it is process anonymous memory) | **no** |
| ISO size | < 2.5 GB | 1.92 GB (1,921,843,200 bytes) | yes |
| Installed disk footprint (`df` used on `/`) | < 6 GB | 5.3 GB (5,309 MB right after copying the system, before the live-only packages are removed) | yes, narrowly |
| CPU | any x86_64, no AVX | Debian amd64 baseline (x86-64 v1); no Driftwood component needs AVX | by construction; not yet booted with `-cpu qemu64` |
| Boot to desktop on SSD | < 20 s | Installed system: desktop on screen at the first check, 20 s after power-on (BIOS and UEFI). Live ISO: kernel + userspace 15.1 s, desktop session up at 20.2 s of uptime; 30–35 s wall clock from power-on including firmware and the 5 s boot menu countdown | installed: yes (at the limit); live: no |

## Where the idle RAM goes

Largest resident sets in the live session after settling (RSS, so shared
libraries are counted more than once):

| Process | RSS |
|---|---|
| Xorg | 126 MB |
| nm-applet | 99 MB |
| xfdesktop | 84 MB |
| xfce4-session | 77 MB |
| xfce4-panel | 74 MB |
| xfwm4 | 65 MB |
| wrapper-2.0 (one plugin still external) | 28 MB |
| tumblerd, xfsettingsd, Thunar, xfce4-notifyd, xfce4-power-manager, light-locker | 22–27 MB each |

Next candidates, in order of likely saving: Thunar still starts (D-Bus
activation by xfdesktop), `deja-dup-monitor`, light-locker, and Xorg's
software-rendered glamor on VMs without a GPU driver. Getting below 350 MB
with Xfce, NetworkManager's applet and a compositor on Debian 13 may not be
possible without replacing some of those components.

## Before/after log (phase 6)

| CI run | Change | ISO | Idle RAM | Installed |
|---|---|---|---|---|
| 46667972795 (522bdb9) | first build where the desktop starts | 1.92 GB | 706 MB | 5.3 GB |
| 46673036990 (9b255d1) | panel plugins loaded in-process instead of six `wrapper-2.0` processes; Thunar daemon autostart hidden | 1.92 GB | 577 MB | 5.3 GB |

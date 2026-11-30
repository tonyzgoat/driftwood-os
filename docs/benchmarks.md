# Benchmarks

**Status: no measurements yet.** This release (0.1.0) was written on a
Windows host with no Linux build environment, so the ISO has not been built
or measured yet. The table below stays empty until `tests/measure.sh` and
`tests/install-test.sh` have been run on a real build. No number here is
estimated.

How to fill it in, on a Linux host with QEMU (and KVM for the boot-time
figure):

```sh
sudo ./build.sh
tests/measure.sh            # live ISO, -m 1024 -smp 1, 90 s settle after login
tests/install-test.sh       # install to a 20 GB qcow2 (BIOS + UEFI), boot it
```

## Targets (section 4) and results

| Target | Goal | Measured | Met? |
|---|---|---|---|
| Minimum RAM to install and use the desktop | 1 GB (stretch 768 MB) | — | not measured |
| Idle RAM after login, no apps open (`used` from `free -m`, after drop_caches) | < 350 MB | — | not measured |
| ISO size | < 2.5 GB | — | not measured |
| Installed disk footprint (`df` used on `/` after install) | < 6 GB | — | not measured |
| CPU | any x86_64, no AVX | Debian amd64 baseline (x86-64 v1); no Driftwood component needs AVX | by construction; verify by booting with `-cpu qemu64` |
| Boot to desktop on SSD | < 20 s | — | not measured |

Measurement conditions: QEMU, `-machine q35 -m 1024 -smp 1`, std VGA,
virtio-net, KVM if available (the "accel" line of `measure.sh` output must
be recorded with each result).

## Expected size budget (planning only, not a measurement)

Planning notes from before the first build, to be replaced by real numbers:

- Wine (amd64 + i386 multiarch, with recommends) is likely the biggest
  single component. If the ISO or the installed footprint misses its target,
  the first places to cut are Wine's recommended i386 GStreamer plugins,
  `fonts-noto-core` (falling back to DejaVu for non-Latin scripts), and
  `gnome-software` (replacing it with a smaller Flatpak front end).
- Idle RAM: the expected big consumers are Xorg, xfwm4, xfce4-panel (two
  panels), xfdesktop, nm-applet, pipewire + wireplumber, picom and
  xfce4-notifyd. GNOME Software's background service and the Bluetooth
  applet are disabled at login for this reason.

## Before/after log (phase 6)

| Date | Change | ISO | Idle RAM | Installed |
|---|---|---|---|---|
| — | first build | — | — | — |

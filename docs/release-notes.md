# Release notes

## 0.1.0 (untested source release)

The first complete source tree for every phase. It has **not been built
yet**: see [known-issues.md](known-issues.md).

- **Base:** Debian 13 trixie live image via live-build; BIOS (isolinux)
  and UEFI (GRUB) boot; zram swap; masked background units; an opt-in
  non-free firmware layer.
- **Desktop:** Xorg, Xfce 4 components, LightDM with autologin in live mode.
- **Driftwood Shell:** top menu bar with the Driftwood menu and global
  menus (when available); a docklike dock with Trash; Driftwood Find
  (apps, files, settings, calculator, web); overview; xfce4-notifyd
  notification centre; Quick Look (Space in Files); unified System
  Settings.
- **Look:** original Driftwood GTK3/GTK4 theme (light and dark, 7 accent
  colours), generated xfwm4 theme with round left-side buttons, Papirus
  icons recoloured, Inter and JetBrains Mono, four original wallpapers, and
  Plymouth, LightDM, GRUB and Calamares branding.
- **Windows Apps:** WineHQ stable with wine-mono/gecko; `.exe/.msi/.bat/.lnk`
  handler with the bottle dialog; per-app bottles (Windows version, DLL
  overrides, DXVK); icon extraction; a runtimes panel that shows each
  licence first; a compatibility list (all "Not tested yet"); a Windows VM
  fallback.
- **Tests:** QEMU boot test (BIOS, UEFI, Hatchbox preset), scripted
  install test, benchmark script, Windows-app test.

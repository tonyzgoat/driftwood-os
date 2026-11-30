# Known issues — 0.1.0

## Not yet verified (highest priority)

- **The ISO has never been built or booted.** 0.1.0 was written on a
  Windows host with no Linux, WSL, Docker or QEMU available. Every phase's
  code is in place, but none of the phase tests (section 10) have run. Expect
  the first `./build.sh` to surface package-name or hook problems. Fix them,
  then run `tests/boot-test.sh`, `tests/install-test.sh` and
  `tests/measure.sh` in that order.
- Things most likely to need adjustment on the first build:
  - availability of optional packages in trixie (`xfce4-appmenu-plugin`,
    `skippy-xd`, `keyd`). The build tolerates their absence, and the
    fallbacks are documented in `decisions.md`;
  - the format of `calamares-settings-debian`'s `settings.conf`, which the
    `0600` hook edits (the hook refuses to guess and fails loudly);
  - the live-build template text that `bootmenu.py` rewrites (if it doesn't
    match, it prints a warning and leaves the stock menu, so the ISO still
    boots);
  - wine-mono/gecko version detection in `0200-wine` (if it fails, Wine
    offers to download them on first use instead).

## Limitations by design

- **Dock magnification** isn't available (the docklike plugin doesn't do
  it).
- **Global menus** only appear for apps that export them (GTK3 apps with
  appmenu-gtk-module, Qt apps, LibreOffice). Firefox, Electron and Wine apps
  keep their in-window menus.
- **Hot corner** for the overview isn't implemented; use Super+Tab.
- **Mac-style shortcuts** use keyd, so they act at the keyboard level for
  every app. Super+C sends Ctrl+C, which in a terminal means "interrupt".
- **3D in virtual machines** is software-rendered. Expect Windows games
  to be slow or not start without GPU passthrough.
- The **Calamares GUI** isn't covered by the automated install test. That
  test uses a scripted install with the same steps. See `testing.md` for the
  manual checklist.

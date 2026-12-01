# Known issues — 0.1.0

## Open issues

- **Idle RAM is 577 MB, not the < 350 MB target** (see `benchmarks.md` for
  the breakdown). 1 GB machines work, but with little headroom for a browser.
- **Live boot to desktop takes about 20 s of uptime** (30–35 s from power-on
  including firmware and the boot menu). The installed system makes the
  20 s target, just.
- **Installed footprint is 5.3 GB**, under the 6 GB target but with little
  room to spare.
- **xfwm4 logs repeated `g_hash_table_lookup` GLib-CRITICAL warnings** to
  `~/.xsession-errors`. They have no visible effect. The cause is probably
  something the generated xfwm4 theme leaves out.

## Not yet verified

- Booted and tested only in QEMU (CI). Not yet tried on real old hardware,
  with `-cpu qemu64` (no AVX), or at 768 MB.
- The **Calamares GUI** install hasn't been run end to end. The automated
  test uses a scripted install that does the same steps, and it passes on
  BIOS and UEFI.
- **Windows apps:** nothing has been rated yet (`windows-compat.md`).
  `tests/winapps-test.sh` needs to run on real hardware.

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
- Panel plugins are loaded into the panel process to save RAM. If one
  crashes, the whole panel restarts with it.

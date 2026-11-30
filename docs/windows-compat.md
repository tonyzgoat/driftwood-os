# Windows program compatibility

Driftwood runs Windows programs with **Wine**. Wine is not Windows, and no
non-Windows system runs 100% of Windows software. This page lists only what
Driftwood has tested itself, with honest ratings:

- **Works**: installs, starts, and its main features were tried without problems.
- **Works with tweaks**: works after a listed step (a runtime, a DLL override, a Windows version).
- **Doesn't work**: fails to install or start, or is unusable.
- **Not tested yet**: nobody has run the test on this release. It is not a guess either way.

## Status for 0.1.0

**Nothing has been tested yet.** The ISO has not been built on a Linux host
so far (see `benchmarks.md`), so every program below is "Not tested yet". The
test harness is ready: `tests/winapps-test.sh` installs each program in a
fresh bottle, checks the files, launches it, and takes a screenshot. A
person then confirms the rating from the screenshot before this page is
updated.

| Program | Kind | Rating | Notes |
|---|---|---|---|
| Notepad++ | Win32 editor | Not tested yet | |
| 7-Zip | Win32 archiver | Not tested yet | |
| VLC (Windows build) | media player | Not tested yet | |
| GIMP for Windows | large GTK app | Not tested yet | |
| Paint.NET | .NET 8/9 desktop app | Not tested yet | Needs the .NET desktop runtime; expected to be hard |
| LibreOffice for Windows | large MSI | Not tested yet | |
| Microsoft Office 2010/2013 | needs the user's own licence | Not tested yet | The project has no licence to test it; results from users are welcome |
| Steam (Windows client) | game store | Not tested yet | Needs corefonts; anti-cheat games won't run |
| KeePass 2 | .NET Framework 4.x app | Not tested yet | Tests wine-mono first, then `dotnet48` |
| Python for Windows | installer (WiX bundle) | Not tested yet | |
| TrackMania Nations Forever | DirectX 9 game | Not tested yet | Rate on real hardware; in a VM without GPU passthrough it will be slow or fail |

Wine version tested: (filled in from `/usr/share/driftwood/wine-versions` when the tests run)

## How to run the tests

1. Boot Driftwood (live or installed) on the machine to test.
2. Download each installer from its vendor (the "source" links are in
   `shell/data/windows-compat.json`) into one folder. The project doesn't
   redistribute them.
3. Run `tests/winapps-test.sh ~/installers`.
4. Look at `tests/results/winapps-*/<app>.png`, try the program, and set
   the rating and notes in `shell/data/windows-compat.json` and in the
   table above.

## Known hard limits (true for Wine in general, not only Driftwood)

- **Kernel-level anti-cheat** (Vanguard, some BattlEye/EAC configurations,
  FACEIT, many competitive online games): won't run.
- **Kernel drivers**, VPN clients with their own network drivers, hardware
  dongles, printer/scanner vendor drivers: won't work. Use Linux drivers
  where they exist.
- **Programs that need Windows services or deep system integration**:
  antivirus, backup agents, disk tools, system "optimisers", Windows
  Update itself.
- **Most current Adobe (Photoshop CC, Premiere) and Autodesk (AutoCAD,
  Revit, 3ds Max) suites**: they don't install or aren't usable. Older
  versions sometimes work; check WineHQ's AppDB.
- **3D in virtual machines:** without GPU passthrough, a VM has no real
  3D. DXVK can't help, and DirectX games fall back to WineD3D on software
  rendering, so they are very slow or don't start.
- **.NET:** Framework apps usually work on wine-mono. If one doesn't,
  install .NET 4.8 for that bottle (Settings › Windows Apps). Modern
  .NET 6–9 desktop apps vary.

For anything on this list, Settings › Windows Apps › **Run in a Windows VM**
runs a full Windows that you provide, with your own licence. It needs about
4 GB of RAM for the VM itself.

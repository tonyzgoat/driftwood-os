# Design decisions

Why Driftwood is built the way it is. Each entry lists what was chosen, what
else was considered, and why.

## Base: Debian 13 "trixie" (stable), built with live-build

**Chosen:** Debian stable, minimal package set, `live-build`, `--apt-recommends false`.

- Debian has the largest archive (about 60 000 source packages) and about 5
  years of security support per release (3 regular + 2 LTS).
- WineHQ publishes official Debian builds for each stable release, so Wine
  stays current without Driftwood packaging it.
- `live-build` is Debian's own tool for its official live images, so the
  build is reproducible with one command and well documented.
- Debian's kernel still supports every x86_64 CPU, with no AVX or
  x86-64-v2/v3 requirement, which the low-spec target needs. (Some
  distributions now require x86-64-v2 or newer.)

**Considered:**
- **Alpine:** smaller, but musl libc makes Wine/WoW64, Steam and glibc
  binaries painful, and its desktop packaging is thin.
- **Void:** good, but a smaller archive, and its 32-bit multilib for Wine is
  less tested than Debian's.
- **Ubuntu:** heavier defaults (snapd), and the brief asks for Debian.

## Kernel and firmware

Debian's stock `linux-image-amd64` and `firmware-linux-free`. Non-free
firmware (Wi-Fi, some GPUs) ships as a separate squashfs
(`live/firmware-nonfree.squashfs`). live-boot stacks it only when the
"with non-free firmware" boot entry is chosen (`module=nonfree`), and the
installer then copies it to the installed system. The default boot is
entirely free software, and hardware that needs blobs still works with
one menu choice.

## Init: systemd, with units masked

systemd is the Debian default, and Calamares, LightDM, NetworkManager and
udisks all expect it. `0400-driftwood-system.hook.chroot` masks apt timers,
man-db, e2scrub, ModemManager, avahi, wait-online services and
speech-dispatcher. Bluetooth, udisks2, PackageKit and CUPS start only on
demand (udev, D-Bus or socket activation).

## Display: Xorg

Xorg is the most compatible choice for Wine (its X11 driver is mature, and
the Wayland driver is still new), for old GPUs (radeon, nouveau, vesa,
fbdev) and for the Xfce components used here. Wayland can come later.

## Desktop: Xfce 4.20 components, themed and extended

Xfce is light, mature and fully GTK3, which gives one toolkit across the
desktop. Driftwood adds:

| Feature | Implementation | Why |
|---|---|---|
| Top menu bar | xfce4-panel #1 + applicationsmenu with a custom `.menu` (logo menu) | stock, light, configurable |
| Global menus | `xfce4-appmenu-plugin` + `appmenu-gtk3-module` **if present in the suite**; otherwise a spacer and in-window menus | the package has moved in and out of Debian; the build must not depend on it (see `0100-optional-packages`) |
| Dock | xfce4-panel #2 + `xfce4-docklike-plugin` | running indicators, pinning and drag-to-pin with no extra process. Plank was considered, but it is unmaintained upstream and adds a process. Magnification is **not** available (documented) |
| Search | `driftwood-find` (Python/GTK3, ours) | Ulauncher isn't in Debian and keeps a resident Python process. rofi is light but can't easily mix apps, files, calculations and settings in one live list. Find starts on demand and uses no index |
| Overview | `skippy-xd` if present, else `xfdashboard`, else the window switcher | light X11 expose |
| Notifications | `xfce4-notifyd`: log/history and Do Not Disturb in its panel plugin | already in Xfce |
| Quick Look | `driftwood-peek` (ours), bound to Space through a Thunar custom action | sushi needs GNOME's stack |
| Settings | `driftwood-settings` (ours): a grid of panels, wrapping the Xfce tools | one entry point |
| Compositor | picom with the xrender backend: rounded corners, shadows, fades, no blur. "Reduce effects" stops it entirely | xrender works without 3D acceleration (VMs, old GPUs). Blur is too expensive for the target hardware |

## Windows support: system Wine plus a small bottle manager of our own

- **Wine:** `winehq-stable` from WineHQ's Debian repository, with i386
  multiarch for 32-bit programs. wine-mono and wine-gecko are fetched at
  build time in the exact versions that Wine build asks for, so .NET and
  HTML-based installers work offline on first use. Both are free software.
- **Bottles:** `driftwood.bottles` gives one prefix per app, with a Windows
  version, DLL overrides, winetricks runtimes and a DXVK toggle. The Bottles
  Flatpak was considered, but it needs the GNOME Flatpak runtime (about 1 GB
  download and about 150 MB of RAM while open), which is too much on a 1 GB
  machine. Users can still install it from the App Store.
- **Icons and menus:** Wine's own `winemenubuilder` creates `.desktop`
  files and extracts icons for whatever the installer puts in the Start
  menu. Driftwood tags those launchers with their bottle, fills in missing
  icons with `wrestool`/`icotool`, and creates a launcher itself when an
  installer makes none.
- **No Windows binaries on the ISO:** corefonts, VC++ runtimes, .NET and
  d3dx9 are only offered through winetricks, after a dialog that names the
  source, size and licence.

## Installer: Calamares, with Debian's configuration plus Driftwood branding

`calamares-settings-debian` already handles guided/manual partitioning,
LUKS full-disk encryption, BIOS and UEFI, and installs the right GRUB
package offline from the ISO pool. Driftwood keeps all of that and only
changes the branding and adds a post-install step (removing the live-only
launcher and copying the opt-in firmware).

## Theme

The GTK3 theme loads GTK's built-in Adwaita (shipped inside libgtk, not
copied) and restyles the visible surfaces with Driftwood's own palette and
shapes. The xfwm4 theme is generated as PNGs by a stdlib-only Python script,
so the art comes from source. Icons are Papirus (GPL-3.0) with folder colours
hue-shifted to Driftwood teal. Fonts are Inter and JetBrains Mono (both OFL).
No Apple names, fonts, icons, wallpapers or themes are used; the layout is
macOS-like, and the art is original.

## Size choices

LibreOffice, Thunderbird, printing (CUPS) and QEMU are one-click optional
installs rather than ISO content. Together they would add about 600 MB.

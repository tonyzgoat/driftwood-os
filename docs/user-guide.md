# Driftwood user guide

> Screenshots will be added from the first tested build (`tests/results/`).
> They are not mocked up here.

## Trying and installing

1. Write the ISO to a USB stick (any 4 GB+ stick; use GNOME Disks,
   balenaEtcher or `dd`), or attach it to a virtual machine.
2. Boot from it. The menu offers:
   - **Try or install Driftwood**: the normal choice.
   - **Safe graphics**: use this if the screen stays black.
   - **With non-free firmware**: use this if Wi-Fi or graphics don't work
     without vendor firmware. The firmware is then also installed.
   - **Load to RAM**: runs entirely from memory (needs 3 GB).
3. The live desktop starts without a password. Click **Install
   Driftwood**, the first pinned icon in the dock, to install. You can choose to erase the disk,
   install alongside another system, or partition manually, and you can
   encrypt the disk.

The live session runs on 1 GB of RAM. In a virtual machine, give it 1–2 GB.

## The desktop

| | |
|---|---|
| **Menu bar** (top) | Driftwood menu at the left (About this PC, System Settings, App Store, Applications, Sleep, Restart, Shut Down, Lock, Log Out), the current app's menus if the app shares them, then search, status icons, Wi-Fi, sound, battery, clock and notifications at the right |
| **Dock** (bottom) | the Applications grid, pinned and running apps (a dot under running ones), then Trash. Right-click an app to pin it, or drag one from the Applications grid. Drop files on Trash to delete them. The dock stays visible; System Settings > Dock can make it hide |
| **Desktop** | just the wallpaper, to save about 50 MB of memory. Your Desktop folder is in Files; System Settings > Dock > Show files on the desktop turns the icons on |
| **Windows** | close/minimise/maximise are the round buttons at the left of the title bar. Double-click the title bar to maximise. Drag a window to a screen edge to tile it |
| **Find** (Super+Space) | type an app's name, a file name, a setting, or a sum like `12*7+3`. Enter opens the result or copies the answer |
| **Overview** (Super+Tab) | all open windows at once. Click one to switch to it |
| **Quick Look** | select a file in Files and press Space. Press Space again to close |
| **Notifications** | the bell at the top right shows past notifications and turns on Do Not Disturb |

### Keyboard shortcuts

| Keys | Action |
|---|---|
| Super+Space | Find |
| Super+Tab | Overview |
| Super+Q, Super+W | Close the window |
| Super+M | Minimise |
| Super+L | Lock |
| Super+E | Files |
| Super+Shift+3 / 4 | Screenshot of the screen / an area |
| Ctrl+Alt+T | Terminal |

The usual Ctrl+C, Ctrl+V and similar shortcuts work everywhere. To use
Super+C/V/X/Z/A/S/F/T/N/O/P/R like on a Mac, turn on **System Settings ›
Keyboard › Mac-style shortcuts**.

## System Settings

- **Appearance**: light or dark, accent colour (Tide, Coral, Kelp, Dusk,
  Amber, Shell, Slate) and wallpaper.
- **Dock & Menu Bar**: auto-hide and size.
- **Reduce Effects**: turns off shadows, rounded corners, transparency and
  animations. Use it on very old or slow graphics.
- **Windows Apps**: see below.
- **Optional Apps**: one-click LibreOffice, Thunderbird, printing and
  Windows VM support.
- **Updates**: install Debian security updates now, or turn on daily
  automatic security updates.
- Other panels (Displays, Sound, Network, Bluetooth, Power, Mouse, Disks
  and more) open the matching Xfce tool.

## Windows programs

Double-click a `.exe` or `.msi`. For an installer, Driftwood asks where to
put it:

- **A new app bottle** (recommended): the program gets its own private
  Windows environment, so it can't break other programs. You can pick
  which Windows version it should think it runs on.
- **An existing bottle**: use this for add-ons and plug-ins.
- **Run once**: runs it in a shared bottle without creating anything new.

After installing, the program shows up in Find, the Applications grid and
the menu, and you can pin it to the Dock. In **System Settings › Windows
Apps** you can:

- change a bottle's Windows version, add DLL overrides, open its C: drive,
  or delete it;
- install runtimes such as the Microsoft core fonts, Visual C++, .NET 4.8
  and DirectX 9 extras. Each one tells you what it downloads and its licence
  before it starts;
- turn on DXVK for faster 3D games. This only appears if your PC has a
  Vulkan-capable GPU;
- see the compatibility list. Ratings are from Driftwood's own tests, and
  "Not tested yet" is common in early releases;
- **run in a Windows VM** for programs Wine can't run. You need your own
  Windows installer and licence, and 6–8 GB of RAM in the PC.

Wine can't run some software: games with kernel anti-cheat, programs that
install drivers, and most Adobe and Autodesk suites. See
[windows-compat.md](windows-compat.md).

## Getting more apps

**App Store** (in the Driftwood menu) installs apps from Debian and from
Flathub.

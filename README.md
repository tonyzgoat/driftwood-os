# Driftwood OS

A light, tidy desktop operating system for old and low-spec PCs. It's
built on Debian stable and Xfce, has a top menu bar, a dock, Super+Space
search and an overview of all windows, and runs many Windows programs
through Wine. Driftwood has its own original look.

```
sudo ./build.sh        # → out/driftwood-<version>-amd64.iso
```

| | |
|---|---|
| Build it | [docs/building.md](docs/building.md): Debian host, Docker or WSL2 |
| Why it's built this way | [docs/decisions.md](docs/decisions.md) |
| Use it | [docs/user-guide.md](docs/user-guide.md) |
| Windows programs | [docs/windows-compat.md](docs/windows-compat.md) |
| Numbers | [docs/benchmarks.md](docs/benchmarks.md) |
| Testing | [docs/testing.md](docs/testing.md) |
| Status | [docs/release-notes.md](docs/release-notes.md), [docs/known-issues.md](docs/known-issues.md) |

## Layout

```
build.sh     one-command ISO build (live-build)
config/      package lists, chroot/binary hooks, files copied into the image
shell/       Driftwood Shell: Find, System Settings, Windows Apps, Peek (Python + GTK3)
theme/       logo, wallpapers, GTK/xfwm4/Plymouth/Calamares sources and generators
tests/       QEMU boot/install/benchmark tests and the Windows-app test
docs/        documentation
```

## Licences

- Code (build scripts, shell, theme generators): GPL-3.0-or-later.
- Original artwork (logo, wallpapers, boot art, icons drawn here): CC BY-SA 4.0.
- Icons derived from Papirus: GPL-3.0. Fonts (Inter, JetBrains Mono): OFL-1.1,
  installed from Debian.
- Everything on the ISO is free and redistributable. Optional proprietary
  runtimes (Microsoft core fonts, VC++ and .NET) are downloaded only when
  the user asks, after a notice that shows their licence.

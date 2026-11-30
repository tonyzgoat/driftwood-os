# Building Driftwood

One command builds the ISO: `sudo ./build.sh`. It prints the ISO path,
size and SHA-256 at the end. The first build downloads about 1.5 GB of
Debian and WineHQ packages and takes 20–60 minutes. Later builds reuse the
package cache.

Disk space: about 15 GB free for the build tree.

## On GitHub Actions (no Linux or admin rights needed)

`.github/workflows/build-iso.yml` builds the ISO on a GitHub-hosted runner
inside the privileged Debian container from `./Dockerfile`, then runs the
boot, install and benchmark tests in QEMU with KVM.

1. Push this repository to GitHub. Use a public repo: private repos only
   get about 500 MB of free artifact storage, and the ISO is larger.
2. Open the **Actions** tab, choose **Build ISO**, then **Run workflow**.
   Pushes to `main` also start it.
3. When it finishes (about 30–60 minutes), download the **driftwood-iso**
   artifact. **test-results** holds the boot screenshots and benchmark
   output, and **build-log** holds live-build's full log.
4. Pushing a tag such as `v0.1.0` also attaches the ISO to a GitHub Release.
   Release files are limited to 2 GB each.

## On a Debian 13 (trixie) host

```sh
sudo apt-get install live-build debootstrap apt-utils xorriso squashfs-tools isolinux \
     syslinux-common grub-pc-bin grub-efi-amd64-bin mtools dosfstools \
     python3 librsvg2-bin curl gpg
git clone <this repo> driftwood && cd driftwood
sudo ./build.sh
```

Result: `out/driftwood-<version>-amd64.iso` (+ `.sha256`).

`sudo ./build.sh clean` drops the build tree but keeps the package cache;
`sudo ./build.sh purge` drops both.

## In Docker (any Linux host)

```sh
docker build -t driftwood-build .
docker run --rm --privileged -v "$PWD":/src -v driftwood-cache:/build driftwood-build
```

`--privileged` is required because live-build mounts `/proc` and `/sys`
inside its chroot.

## On Windows (WSL2)

```powershell
wsl --install -d Debian
```

Then, inside the Debian shell:

```sh
sudo apt-get update && sudo apt-get install -y live-build debootstrap apt-utils xorriso \
     squashfs-tools isolinux syslinux-common grub-pc-bin grub-efi-amd64-bin \
     mtools dosfstools python3 librsvg2-bin curl gpg git
cp -r /mnt/c/path/to/driftwood ~/driftwood && cd ~/driftwood
sudo DRIFTWOOD_BUILD_DIR=/var/tmp/driftwood-build ./build.sh
cp out/*.iso /mnt/c/Users/$USER/Downloads/   # back to Windows
```

Build from the Linux filesystem (`~`), not `/mnt/c`. live-build needs
case-sensitive paths and device nodes, and `build.sh` refuses a build
directory under `/mnt`.

## Options (environment variables)

| Variable | Default | |
|---|---|---|
| `DRIFTWOOD_SUITE` | `trixie` | Debian suite |
| `DRIFTWOOD_MIRROR` | `http://deb.debian.org/debian` | use a closer mirror or apt-cacher-ng |
| `DRIFTWOOD_BUILD_DIR` | `./build` | where live-build works |

## What the build does

1. `lb config` with the options in `build.sh` (suite, archive areas, BIOS +
   UEFI boot, xz squashfs, no recommends).
2. Copies `config/` (package lists, hooks, static files), the Python shell,
   the theme sources and the compatibility list into the live-build tree.
3. `lb build`. The chroot hooks run in order:
   - `0100` optional packages (global menu, skippy-xd, keyd), each one
     allowed to be missing
   - `0200` Wine from WineHQ, plus wine-mono/gecko matched to that Wine
   - `0300` renders all artwork from SVG and Python sources (wallpapers,
     icons, GTK/xfwm4 themes, Plymouth, LightDM)
   - `0400` system tuning (zram, masked units, journald, Flathub remote)
   - `0500` downloads the non-free firmware into an opt-in layer
   - `0600` Calamares branding
   - `9000` slimming (docs, caches) and the initramfs rebuild
4. The binary hook rebrands the boot menus and builds the firmware layer.

#!/bin/bash
# Driftwood OS — one-command ISO build.
#
#   sudo ./build.sh            # build out/driftwood-<version>-amd64.iso
#   sudo ./build.sh clean      # remove the build tree (keeps the apt cache)
#   sudo ./build.sh purge      # remove everything, including the apt cache
#
# Runs on a Debian 13 (trixie) host, in WSL2 Debian, or in the container from
# ./Dockerfile (see docs/building.md). Needs root because live-build uses
# debootstrap and chroot.
set -euo pipefail

REPO="$(cd "$(dirname "$0")" && pwd)"
VERSION="$(cat "$REPO/VERSION")"
SUITE="${DRIFTWOOD_SUITE:-trixie}"
MIRROR="${DRIFTWOOD_MIRROR:-http://deb.debian.org/debian}"
BUILD="${DRIFTWOOD_BUILD_DIR:-$REPO/build}"
OUT="$REPO/out"
ISO_NAME="driftwood-${VERSION}-amd64.iso"

log() { printf '\033[1;36m[driftwood]\033[0m %s\n' "$*"; }
die() { printf '\033[1;31m[driftwood] error:\033[0m %s\n' "$*" >&2; exit 1; }

[ "$(id -u)" -eq 0 ] || die "run as root (sudo ./build.sh)"

case "${1:-build}" in
  clean) cd "$BUILD" 2>/dev/null && lb clean || true; exit 0 ;;
  purge) cd "$BUILD" 2>/dev/null && lb clean --purge || true; rm -rf "$BUILD"; exit 0 ;;
  build) ;;
  *) die "unknown command: $1" ;;
esac

for tool in lb debootstrap apt-ftparchive xorriso mksquashfs python3 rsvg-convert; do
  command -v "$tool" >/dev/null || die "missing '$tool' — run: apt-get install live-build debootstrap apt-utils xorriso squashfs-tools python3 librsvg2-bin"
done

# A WSL checkout under /mnt/c is case-insensitive and has no device nodes;
# live-build cannot chroot there. Refuse early with a clear message.
case "$BUILD" in
  /mnt/*) die "build dir $BUILD is on a Windows drive; set DRIFTWOOD_BUILD_DIR=/var/tmp/driftwood-build" ;;
esac

log "Driftwood $VERSION — suite $SUITE — build dir $BUILD"
mkdir -p "$BUILD" "$OUT"
cd "$BUILD"

# Start each build from a clean chroot/binary stage but keep the package cache,
# so a rebuild doesn't re-download ~1.5 GB.
lb clean --binary >/dev/null 2>&1 || true
lb clean >/dev/null 2>&1 || true
rm -rf config auto

# ---------------------------------------------------------------- lb config
lb config \
  --mode debian \
  --distribution "$SUITE" \
  --architectures amd64 \
  --archive-areas "main contrib non-free-firmware" \
  --mirror-bootstrap "$MIRROR" \
  --mirror-chroot "$MIRROR" \
  --mirror-binary "$MIRROR" \
  --mirror-chroot-security "http://security.debian.org/debian-security" \
  --mirror-binary-security "http://security.debian.org/debian-security" \
  --security true --updates true \
  --binary-images iso-hybrid \
  --bootloaders "grub-efi,syslinux" \
  --debian-installer none \
  --firmware-binary false \
  --firmware-chroot false \
  --apt-recommends false \
  --apt-indices false \
  --cache-packages true \
  --chroot-squashfs-compression-type xz \
  --iso-application "Driftwood OS" \
  --iso-publisher "Driftwood OS project" \
  --iso-volume "DRIFTWOOD_${VERSION//./_}" \
  --image-name "driftwood-${VERSION}" \
  --linux-flavours amd64 \
  --linux-packages "linux-image" \
  --bootappend-live "boot=live components quiet splash username=driftwood hostname=driftwood user-fullname=Driftwood locales=en_US.UTF-8" \
  --memtest none \
  --win32-loader false

# ---------------------------------------------------------------- config tree
log "assembling config from $REPO/config"
cp -a "$REPO/config/." config/
# Executable bits get lost when the repo is copied as a zip or uploaded
# through a web page; restore them so live-build can run the hooks.
chmod 0755 config/hooks/live/* config/includes.chroot/usr/lib/driftwood/* 2>/dev/null || true

# Ship the shell, theme sources and generators into the image. The chroot
# hooks (config/hooks/live/*.hook.chroot) render SVGs to PNGs, generate the
# xfwm4 theme and wire everything up, so the repository only holds sources.
STAGE=config/includes.chroot/usr/share/driftwood
mkdir -p "$STAGE" config/includes.chroot/usr/bin config/includes.chroot/usr/lib/python3/dist-packages
cp -a "$REPO/theme" "$STAGE/theme-src"
cp -a "$REPO/shell/driftwood" config/includes.chroot/usr/lib/python3/dist-packages/
install -m 0755 "$REPO"/shell/bin/* config/includes.chroot/usr/bin/
install -D -m 0755 "$REPO/shell/libexec/root-helper" config/includes.chroot/usr/lib/driftwood/root-helper
install -D -m 0644 "$REPO/shell/data/polkit/org.driftwood.root-helper.policy" \
  config/includes.chroot/usr/share/polkit-1/actions/org.driftwood.root-helper.policy
cp -a "$REPO/shell/data/." "$STAGE/"
rm -rf "$STAGE/polkit"
cp "$REPO/docs/windows-compat.md" "$STAGE/windows-compat.md"
echo "$VERSION" > "$STAGE/VERSION"

# Boot menu art (GRUB on UEFI, isolinux on BIOS). The binary hook
# 0900-driftwood-bootmenu.hook.binary wires these into the generated menus.
mkdir -p config/includes.binary/boot/driftwood
rsvg-convert -w 1024 -h 768 "$REPO/theme/boot/grub-bg.svg"  -o config/includes.binary/boot/driftwood/grub-bg.png
rsvg-convert -w 640  -h 480 "$REPO/theme/boot/isolinux.svg" -o config/includes.binary/boot/driftwood/splash.png
mkdir -p config/driftwood-tools
install -m 0644 "$REPO/theme/tools/bootmenu.py" config/driftwood-tools/bootmenu.py

# ---------------------------------------------------------------- build
log "running lb build (this takes 20-60 min the first time)"
lb build 2>&1 | tee "$BUILD/build.log"

ISO_SRC="$(ls -1 "$BUILD"/driftwood-*.iso 2>/dev/null | head -n1 || true)"
[ -n "$ISO_SRC" ] && [ -f "$ISO_SRC" ] || die "lb build produced no ISO — see $BUILD/build.log"
mv -f "$ISO_SRC" "$OUT/$ISO_NAME"
( cd "$OUT" && sha256sum "$ISO_NAME" > "$ISO_NAME.sha256" )
[ -n "${SUDO_UID:-}" ] && chown "$SUDO_UID:${SUDO_GID:-$SUDO_UID}" "$OUT" "$OUT/$ISO_NAME" "$OUT/$ISO_NAME.sha256"

SIZE_B=$(stat -c %s "$OUT/$ISO_NAME")
SIZE_H=$(numfmt --to=iec --suffix=B "$SIZE_B")
log "done"
echo
echo "  ISO:  $OUT/$ISO_NAME"
echo "  Size: $SIZE_H ($SIZE_B bytes)"
echo "  SHA256: $(cut -d' ' -f1 "$OUT/$ISO_NAME.sha256")"
LIMIT=$((2500 * 1024 * 1024))
[ "$SIZE_B" -le "$LIMIT" ] || echo "  WARNING: ISO is over the 2.5 GB target"

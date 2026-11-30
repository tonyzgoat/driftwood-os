#!/bin/bash
# Install test (section 10): install Driftwood to a blank 20 GB qcow2 disk,
# then boot the installed disk (without the ISO) and wait for the desktop.
#
#   tests/install-test.sh [ISO] [bios|uefi|both]   (default: both)
#
# The install step is scripted (/usr/lib/driftwood/autotest install). It does
# what Calamares' exec phase does — partition, unpack the same squashfs,
# install GRUB from the ISO's pool, remove live packages — but it does NOT
# drive the Calamares UI. The Calamares GUI path is checked by hand; see
# docs/testing.md for that checklist.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/lib/common.sh"
ISO="${1:-$(ls -1t "$HERE"/../out/driftwood-*-amd64.iso 2>/dev/null | head -n1)}"
WHICH="${2:-both}"
[ -f "$ISO" ] || { echo "no ISO"; exit 2; }
RES="$HERE/results"; mkdir -p "$RES"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
extract_boot "$ISO" "$WORK/boot"

one() {
  local fw="$1" disk="$WORK/disk-$1.qcow2" fwargs=()
  qemu-img create -f qcow2 "$disk" 20G >/dev/null
  if [ "$fw" = uefi ]; then
    local ovmf; ovmf="$(find_ovmf)"; [ -n "$ovmf" ] || { echo "no OVMF"; return 1; }
    cp "$ovmf" "$WORK/ovmf-$fw.fd"
    fwargs=(-drive "if=pflash,format=raw,file=$WORK/ovmf-$fw.fd")
  fi
  echo "=== install ($fw) ==="
  local log="$RES/install-$fw.log"; : > "$log"
  timeout 3600 qemu-system-x86_64 "${ACCEL[@]}" -machine q35 -m 1024 -smp 1 "${fwargs[@]}" \
    -cdrom "$ISO" -drive "file=$disk,if=virtio,format=qcow2" \
    -kernel "$WORK/boot/vmlinuz" -initrd "$WORK/boot/initrd.img" \
    -append "$LIVE_APPEND driftwood.autotest=install systemd.unit=multi-user.target" \
    -nic user,model=virtio-net-pci -display none -serial "file:$log" -no-reboot
  if ! grep -q "DRIFTWOOD-TEST: install-done" "$log"; then
    echo "  install FAILED — see $log"; return 1
  fi
  echo "  installed; booting the installed disk"
  local sock="$WORK/qmp-$fw.sock" shot="$WORK/inst-$fw.ppm" blog="$RES/installed-boot-$fw.log"
  qemu-system-x86_64 "${ACCEL[@]}" -machine q35 -m 1024 -smp 1 "${fwargs[@]}" \
    -drive "file=$disk,if=virtio,format=qcow2" -vga std -display none \
    -nic user,model=virtio-net-pci -qmp "unix:$sock,server,nowait" -serial "file:$blog" &
  local pid=$! t=0 ok=1
  while [ $t -lt 300 ]; do
    sleep 10; t=$((t + 10))
    python3 "$HERE/lib/qmp.py" "$sock" screendump "{\"filename\": \"$shot\"}" >/dev/null 2>&1 || continue
    if python3 "$HERE/lib/screen.py" "$shot" --desktop >/dev/null; then ok=0; break; fi
  done
  cp "$shot" "$RES/installed-$fw.ppm" 2>/dev/null
  kill $pid 2>/dev/null; wait $pid 2>/dev/null
  [ $ok -eq 0 ] && echo "  PASS: installed system ($fw) reached the desktop" \
                || echo "  FAIL: installed system ($fw) showed no desktop (see $RES/installed-$fw.ppm)"
  return $ok
}

fails=0
case "$WHICH" in
  bios|uefi) one "$WHICH" || fails=1 ;;
  both) one bios || fails=$((fails+1)); one uefi || fails=$((fails+1)) ;;
esac
exit $fails

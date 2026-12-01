#!/bin/bash
# Benchmarks for docs/benchmarks.md (section 4), measured — not estimated.
#
#   tests/measure.sh [ISO]
#
# Boots the live ISO in QEMU with -m 1024 -smp 1, lets the desktop settle
# 90 s after login, and reads RAM / boot time / process list from the guest
# over the serial port. Also reports ISO size. Installed-disk footprint
# comes from install-test.sh (df after install), recorded the same way.
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
. "$HERE/lib/common.sh"
ISO="${1:-$(ls -1t "$HERE"/../out/driftwood-*-amd64.iso 2>/dev/null | head -n1)}"
[ -f "$ISO" ] || { echo "no ISO"; exit 2; }
RES="$HERE/results"; mkdir -p "$RES"
WORK="$(mktemp -d)"; trap 'rm -rf "$WORK"' EXIT
extract_boot "$ISO" "$WORK/boot"
LOG="$RES/measure.log"; : > "$LOG"

qemu-system-x86_64 "${ACCEL[@]}" -machine q35 -m 1024 -smp 1 -cdrom "$ISO" \
  -kernel "$WORK/boot/vmlinuz" -initrd "$WORK/boot/initrd.img" \
  -append "$LIVE_APPEND driftwood.autotest=measure" \
  -vga std -display none -nic user,model=virtio-net-pci -serial "file:$LOG" \
  -qmp "unix:$WORK/qmp.sock,server,nowait" &
PID=$!
ok=0
wait_serial "$LOG" "DRIFTWOOD-TEST: measure-done" 600 || ok=1
# What was on screen at the end (the session the numbers describe).
timeout 25 python3 "$HERE/lib/qmp.py" "$WORK/qmp.sock" screendump "{\"filename\": \"$WORK/m.ppm\"}" >/dev/null 2>&1 && {
  cp "$WORK/m.ppm" "$RES/measure-screen.ppm"
  command -v pnmtopng >/dev/null && pnmtopng "$WORK/m.ppm" > "$RES/measure-screen.png" 2>/dev/null
  echo "screen: $(python3 "$HERE/lib/screen.py" "$WORK/m.ppm")"
}
echo "ISO size: $(du -h "$ISO" | cut -f1) ($(stat -c %s "$ISO") bytes)"
echo "accel: ${ACCEL[*]}"
[ $ok -eq 0 ] || echo "measurement timed out — partial output below"
# Serial output carries terminal escape codes; strip them so the report is readable.
grep -a "DRIFTWOOD-TEST:" "$LOG" | sed 's/.*DRIFTWOOD-TEST: //' | sed 's/\x1b\[[0-9;?]*[A-Za-z]//g' | tr -d '\r' | tr -cd '[:print:]\n'
kill $PID 2>/dev/null; wait $PID 2>/dev/null

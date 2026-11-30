#!/bin/bash
# Automated boot test (section 10). Boots the ISO in QEMU with 1 GB RAM and
# 1 CPU and passes when the Driftwood desktop is on screen.
#
#   tests/boot-test.sh [ISO] [bios|uefi|hatchbox|all]   (default: all)
#
# Profiles
#   bios      q35, SeaBIOS, std VGA, virtio-net, AHCI
#   uefi      q35, OVMF, std VGA, virtio-net, AHCI
#   hatchbox  Hatchbox "Linux (64-bit)" preset: q35, e1000, AHCI disk,
#             std VGA, user-mode networking, 1 GB (also run at 2 GB), no 3D
#
# Needs: qemu-system-x86, ovmf, python3. Uses KVM when /dev/kvm exists (the
# 20 s boot target is only meaningful with KVM).
set -u
HERE="$(cd "$(dirname "$0")" && pwd)"
ISO="${1:-$(ls -1t "$HERE"/../out/driftwood-*-amd64.iso 2>/dev/null | head -n1)}"
WHICH="${2:-all}"
TIMEOUT="${BOOT_TIMEOUT:-300}"
[ -f "$ISO" ] || { echo "no ISO found (pass it as the first argument)"; exit 2; }
RES="$HERE/results"
mkdir -p "$RES"
WORK="$(mktemp -d)"
trap 'rm -rf "$WORK"' EXIT

ACCEL=(-accel tcg)
[ -w /dev/kvm ] && ACCEL=(-accel kvm -cpu host)

find_ovmf() {
  for f in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd /usr/share/ovmf/OVMF.fd /usr/share/qemu/OVMF.fd; do
    [ -f "$f" ] && { echo "$f"; return; }
  done
}

run_profile() {
  local name="$1" mem="$2"; shift 2
  local sock="$WORK/qmp-$name.sock" shot="$WORK/$name.ppm" log="$RES/boot-$name-${mem}M.log"
  echo "=== $name (${mem} MB) ==="
  local start=$(date +%s.%N)
  qemu-system-x86_64 "${ACCEL[@]}" -machine q35 -m "$mem" -smp 1 \
    -cdrom "$ISO" -boot d -vga std -display none \
    -qmp "unix:$sock,server,nowait" -serial "file:$log" "$@" &
  local pid=$!
  local ok=1 t=0 desktop_at=""
  sleep 5
  while [ $t -lt "$TIMEOUT" ]; do
    sleep 5; t=$((t + 5))
    python3 "$HERE/lib/qmp.py" "$sock" screendump "{\"filename\": \"$shot\"}" >/dev/null 2>&1 || continue
    local st
    st="$(python3 "$HERE/lib/screen.py" "$shot" 2>/dev/null)"
    if python3 "$HERE/lib/screen.py" "$shot" --desktop >/dev/null 2>&1; then
      desktop_at="$(echo "$(date +%s.%N) - $start" | bc)"
      ok=0; echo "  desktop after ${desktop_at}s: $st"; break
    fi
  done
  cp "$shot" "$RES/boot-$name-${mem}M.ppm" 2>/dev/null
  command -v pnmtopng >/dev/null && pnmtopng "$shot" > "$RES/boot-$name-${mem}M.png" 2>/dev/null
  # RAM after login, measured inside the guest is in benchmarks; here we only check it boots.
  kill "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
  if [ $ok -eq 0 ]; then
    echo "  PASS"
    echo "$name,${mem},pass,${desktop_at}" >> "$RES/boot-summary.csv"
  else
    echo "  FAIL (no desktop within ${TIMEOUT}s; last screen: $RES/boot-$name-${mem}M.ppm)"
    echo "$name,${mem},fail," >> "$RES/boot-summary.csv"
  fi
  return $ok
}

fails=0
NET_VIRTIO=(-nic user,model=virtio-net-pci)
if [ "$WHICH" = bios ] || [ "$WHICH" = all ]; then
  run_profile bios 1024 "${NET_VIRTIO[@]}" || fails=$((fails + 1))
fi
if [ "$WHICH" = uefi ] || [ "$WHICH" = all ]; then
  OVMF="$(find_ovmf)"
  if [ -z "$OVMF" ]; then echo "OVMF not found (apt install ovmf)"; fails=$((fails + 1))
  else
    cp "$OVMF" "$WORK/ovmf.fd"
    run_profile uefi 1024 "${NET_VIRTIO[@]}" -drive "if=pflash,format=raw,file=$WORK/ovmf.fd" || fails=$((fails + 1))
  fi
fi
if [ "$WHICH" = hatchbox ] || [ "$WHICH" = all ]; then
  qemu-img create -f qcow2 "$WORK/hb.qcow2" 20G >/dev/null
  HB=(-nic user,model=e1000 -device ahci,id=ahci -drive "if=none,id=hd,file=$WORK/hb.qcow2,format=qcow2" -device ide-hd,drive=hd,bus=ahci.0)
  run_profile hatchbox 1024 "${HB[@]}" || fails=$((fails + 1))
  run_profile hatchbox 2048 "${HB[@]}" || fails=$((fails + 1))
fi
echo
[ $fails -eq 0 ] && echo "ALL BOOT TESTS PASSED" || echo "$fails BOOT TEST(S) FAILED"
exit $fails

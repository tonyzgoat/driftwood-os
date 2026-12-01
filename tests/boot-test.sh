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

. "$HERE/lib/common.sh"     # ACCEL, ovmf_setup

run_profile() {
  local name="$1" mem="$2"; shift 2
  # One socket per run: QEMU can't bind a socket path a killed run left behind.
  local sock="$WORK/qmp-$name-$mem.sock" shot="$WORK/$name-$mem.ppm" log="$RES/boot-$name-${mem}M.log"
  rm -f "$sock" "$shot"
  echo "=== $name (${mem} MB) ==="
  local start=$(date +%s.%N) t0=$(date +%s)
  # Hard wall-clock limits everywhere: a hung QEMU or QMP call must never
  # stall the whole job.
  timeout -s KILL $((TIMEOUT + 60)) qemu-system-x86_64 "${ACCEL[@]}" -machine q35 -m "$mem" -smp 1 \
    -cdrom "$ISO" -boot d -vga std -display none \
    -qmp "unix:$sock,server,nowait" -serial "file:$log" "$@" 2>"$WORK/qemu-$name-$mem.err" &
  local pid=$!
  local ok=1 desktop_at="" st="" last_report=0 shots=0
  sleep 5
  while [ $(( $(date +%s) - t0 )) -lt "$TIMEOUT" ] && kill -0 "$pid" 2>/dev/null; do
    sleep 5
    timeout 25 python3 "$HERE/lib/qmp.py" "$sock" screendump "{\"filename\": \"$shot\"}" >/dev/null 2>&1 || continue
    shots=$((shots + 1))
    st="$(timeout 25 python3 "$HERE/lib/screen.py" "$shot" 2>/dev/null)"
    # A screenshot every minute, so a failure shows how far boot got.
    if [ $(( $(date +%s) - last_report )) -ge 60 ]; then
      last_report=$(date +%s)
      echo "  t=$(( last_report - t0 ))s $st"
      command -v pnmtopng >/dev/null && pnmtopng "$shot" > "$RES/boot-$name-${mem}M-t$(( last_report - t0 )).png" 2>/dev/null
    fi
    if echo "$st" | grep -q '"desktop": true'; then
      desktop_at="$(echo "$(date +%s.%N) - $start" | bc)"
      ok=0; echo "  desktop after ${desktop_at}s: $st"; break
    fi
  done
  local note=""
  kill -0 "$pid" 2>/dev/null || [ $ok -eq 0 ] || note="$note QEMU-exited-early"
  [ "$shots" -gt 0 ] || note="$note no-screendump(QMP unreachable)"
  [ -s "$WORK/qemu-$name-$mem.err" ] && note="$note qemu-stderr: $(head -c 300 "$WORK/qemu-$name-$mem.err" | tr '\n' ' ')"
  [ -n "$note" ] && echo "  $note"
  cp "$shot" "$RES/boot-$name-${mem}M.ppm" 2>/dev/null
  command -v pnmtopng >/dev/null && pnmtopng "$shot" > "$RES/boot-$name-${mem}M.png" 2>/dev/null
  # $pid is the timeout wrapper; kill QEMU under it too, or it keeps running
  # and holds the disk image lock the next profile needs.
  pkill -KILL -P "$pid" 2>/dev/null; kill -9 "$pid" 2>/dev/null; wait "$pid" 2>/dev/null
  echo "$name ${mem}MB: $( [ $ok -eq 0 ] && echo "PASS ${desktop_at}s" || echo FAIL )${note} last=$st" >> "$RES/summary.txt"
  if [ $ok -eq 0 ]; then
    echo "  PASS"
    echo "$name,${mem},pass,${desktop_at}" >> "$RES/boot-summary.csv"
  else
    echo "  FAIL (no desktop within ${TIMEOUT}s; last screen: $RES/boot-$name-${mem}M.ppm)"
    echo "$name,${mem},fail," >> "$RES/boot-summary.csv"
  fi
  return $ok
}

echo "accel: ${ACCEL[*]}  timeout per profile: ${TIMEOUT}s  ISO: $ISO" | tee "$RES/summary.txt"
fails=0
NET_VIRTIO=(-nic user,model=virtio-net-pci)
if [ "$WHICH" = bios ] || [ "$WHICH" = all ]; then
  run_profile bios 1024 "${NET_VIRTIO[@]}" || fails=$((fails + 1))
fi
if [ "$WHICH" = uefi ] || [ "$WHICH" = all ]; then
  if ! ovmf_setup "$WORK"; then echo "OVMF not found (apt install ovmf)"; fails=$((fails + 1))
  else
    run_profile uefi 1024 "${NET_VIRTIO[@]}" "${OVMF_ARGS[@]}" || fails=$((fails + 1))
  fi
fi
if [ "$WHICH" = hatchbox ] || [ "$WHICH" = all ]; then
  # A fresh blank disk per run, so no run can hold another's image lock.
  for mem in 1024 2048; do
    qemu-img create -f qcow2 "$WORK/hb-$mem.qcow2" 20G >/dev/null
    HB=(-nic user,model=e1000 -device ahci,id=ahci -drive "if=none,id=hd,file=$WORK/hb-$mem.qcow2,format=qcow2" -device ide-hd,drive=hd,bus=ahci.0)
    run_profile hatchbox "$mem" "${HB[@]}" || fails=$((fails + 1))
  done
fi
echo
[ $fails -eq 0 ] && echo "ALL BOOT TESTS PASSED" || echo "$fails BOOT TEST(S) FAILED"
exit $fails

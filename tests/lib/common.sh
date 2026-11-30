# Shared helpers for the QEMU tests. Source me.
HERE="${HERE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
ACCEL=(-accel tcg)
[ -w /dev/kvm ] && ACCEL=(-accel kvm -cpu host)

find_ovmf() {
  for f in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd /usr/share/ovmf/OVMF.fd /usr/share/qemu/OVMF.fd; do
    [ -f "$f" ] && { echo "$f"; return; }
  done
}

# extract_boot ISO DIR -> DIR/vmlinuz DIR/initrd.img and prints the live append line
extract_boot() {
  local iso="$1" dir="$2"
  mkdir -p "$dir"
  local k i
  k="$(xorriso -indev "$iso" -find /live -name 'vmlinuz*' 2>/dev/null | tr -d "'" | head -n1)"
  i="$(xorriso -indev "$iso" -find /live -name 'initrd.img*' 2>/dev/null | tr -d "'" | head -n1)"
  xorriso -osirrox on -indev "$iso" -extract "$k" "$dir/vmlinuz" -extract "$i" "$dir/initrd.img" >/dev/null 2>&1
  chmod u+w "$dir"/vmlinuz "$dir"/initrd.img
}

LIVE_APPEND="boot=live components quiet splash username=driftwood hostname=driftwood locales=en_US.UTF-8 console=tty0 console=ttyS0,115200"

# wait_serial LOG PATTERN TIMEOUT
wait_serial() {
  local log="$1" pat="$2" to="$3" t=0
  while [ $t -lt "$to" ]; do
    grep -q "$pat" "$log" 2>/dev/null && return 0
    sleep 5; t=$((t + 5))
  done
  return 1
}

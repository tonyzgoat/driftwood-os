# Shared helpers for the QEMU tests. Source me.
HERE="${HERE:-$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)}"
ACCEL=(-accel tcg)
[ -w /dev/kvm ] && ACCEL=(-accel kvm -cpu host)

find_ovmf() {
  for f in /usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_CODE.fd /usr/share/ovmf/OVMF.fd /usr/share/qemu/OVMF.fd; do
    [ -f "$f" ] && { echo "$f"; return; }
  done
}

# ovmf_setup DIR -> sets OVMF_ARGS: read-only firmware code + a private,
# writable copy of the matching variable store. (Giving QEMU only the CODE
# file leaves UEFI without NVRAM, and it may never reach the boot loader.)
ovmf_setup() {
  local dir="$1" code vars
  OVMF_ARGS=()
  for pair in "/usr/share/OVMF/OVMF_CODE_4M.fd /usr/share/OVMF/OVMF_VARS_4M.fd" \
              "/usr/share/OVMF/OVMF_CODE.fd /usr/share/OVMF/OVMF_VARS.fd"; do
    set -- $pair; code="$1"; vars="$2"
    if [ -f "$code" ] && [ -f "$vars" ]; then
      cp "$vars" "$dir/ovmf-vars-$$-$RANDOM.fd"
      OVMF_ARGS=(-drive "if=pflash,format=raw,unit=0,readonly=on,file=$code"
                 -drive "if=pflash,format=raw,unit=1,file=$(ls -1t "$dir"/ovmf-vars-*.fd | head -n1)")
      return 0
    fi
  done
  for f in /usr/share/ovmf/OVMF.fd /usr/share/qemu/OVMF.fd; do   # combined image
    [ -f "$f" ] && { cp "$f" "$dir/ovmf-$$.fd"; OVMF_ARGS=(-drive "if=pflash,format=raw,file=$dir/ovmf-$$.fd"); return 0; }
  done
  return 1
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

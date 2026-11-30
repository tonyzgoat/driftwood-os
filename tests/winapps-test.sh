#!/bin/bash
# Windows app test: install and launch every app on the compatibility list
# in a fresh bottle, and record what happened.
#
#   tests/winapps-test.sh INSTALLERS_DIR [APP_ID...]
#
# Run INSIDE a Driftwood session (live or installed) with a display. Put the
# installers you downloaded from each vendor (see "source" in
# shell/data/windows-compat.json) in INSTALLERS_DIR; nothing is downloaded
# by this script, and no Windows binaries are kept in the repository.
#
# For each app it: creates bottle "test-<id>", installs any runtimes the
# entry lists, runs the installer silently (or interactively if no silent
# flag is known), checks the expected .exe exists, launches it, waits 25 s,
# checks a window from that bottle appeared and takes a screenshot.
#
# Result per app: installed (yes/no), window (yes/no), and a SUGGESTED
# rating. A human must look at the screenshot and confirm the rating before
# it goes into windows-compat.json — "a window opened" is not "it works".
set -u
DIR="${1:?usage: winapps-test.sh INSTALLERS_DIR [APP_ID...]}"
shift
HERE="$(cd "$(dirname "$0")" && pwd)"
COMPAT="${COMPAT:-/usr/share/driftwood/windows-compat.json}"
[ -f "$COMPAT" ] || COMPAT="$HERE/../shell/data/windows-compat.json"
OUT="$HERE/results/winapps-$(date +%Y%m%d-%H%M)"
mkdir -p "$OUT"
CSV="$OUT/results.csv"
echo "id,name,installer,installed,window,suggested_rating,wine" > "$CSV"
WINEVER="$(wine --version 2>/dev/null)"

ids=("$@")
[ ${#ids[@]} -gt 0 ] || mapfile -t ids < <(python3 -c "import json,sys;[print(a['id']) for a in json.load(open('$COMPAT'))['apps']]")

for id in "${ids[@]}"; do
  eval "$(python3 - "$COMPAT" "$id" <<'PY'
import json, shlex, sys
apps = {a["id"]: a for a in json.load(open(sys.argv[1]))["apps"]}
a = apps[sys.argv[2]]
print("NAME=%s" % shlex.quote(a["name"]))
print("PATTERN=%s" % shlex.quote(a["installer"]))
print("SILENT=(%s)" % " ".join(shlex.quote(x) for x in a.get("silent", [])))
print("VERIFY=%s" % shlex.quote(a["verify_exe"]))
print("RUNTIMES=(%s)" % " ".join(shlex.quote(x) for x in a.get("runtimes", [])))
PY
)"
  inst="$(ls -1 "$DIR" | grep -E "^${PATTERN}$" | head -n1)"
  if [ -z "$inst" ]; then
    echo "[$id] no installer matching '$PATTERN' in $DIR — skipped"
    echo "$id,\"$NAME\",,skipped,,untested,$WINEVER" >> "$CSV"
    continue
  fi
  echo "[$id] $NAME — $inst"
  bottle="test-$id"
  driftwood-bottles delete "$bottle" >/dev/null 2>&1
  driftwood-bottles create "$bottle" --windows win10 >/dev/null
  PFX="$HOME/.local/share/driftwood/bottles/$bottle/prefix"
  for rt in "${RUNTIMES[@]}"; do
    WINEPREFIX="$PFX" winetricks --unattended "$rt" > "$OUT/$id-winetricks-$rt.log" 2>&1
  done
  WINEPREFIX="$PFX" WINEDEBUG=-all timeout 1800 \
    driftwood-bottles install "$bottle" "$DIR/$inst" "${SILENT[@]}" > "$OUT/$id-install.log" 2>&1
  exe="$(cd "$PFX/drive_c/Program Files" 2>/dev/null && ls -d $VERIFY 2>/dev/null | head -n1)"
  [ -z "$exe" ] && exe="$(cd "$PFX/drive_c/Program Files (x86)" 2>/dev/null && ls -d $VERIFY 2>/dev/null | head -n1)"
  if [ -z "$exe" ]; then
    echo "[$id]   install: FAILED (expected $VERIFY not found)"
    echo "$id,\"$NAME\",$inst,no,no,broken?,$WINEVER" >> "$CSV"
    continue
  fi
  full="$(find "$PFX/drive_c" -path "*/$exe" -print -quit 2>/dev/null)"
  [ -n "$full" ] || full="$PFX/drive_c/Program Files/$exe"
  echo "[$id]   installed: $exe"
  before="$(wmctrl -l | wc -l)"
  WINEPREFIX="$PFX" WINEDEBUG=-all wine "$full" > "$OUT/$id-run.log" 2>&1 &
  sleep 25
  after="$(wmctrl -l | wc -l)"
  import -window root "$OUT/$id.png" 2>/dev/null || xfce4-screenshooter -f -s "$OUT/$id.png" 2>/dev/null
  if [ "$after" -gt "$before" ]; then win=yes; sug=works?; else win=no; sug=broken?; fi
  echo "[$id]   window appeared: $win  (suggested: $sug — confirm with $OUT/$id.png)"
  echo "$id,\"$NAME\",$inst,yes,$win,$sug,$WINEVER" >> "$CSV"
  WINEPREFIX="$PFX" wineserver -k 2>/dev/null
done
echo
echo "Results: $CSV"
echo "Review the screenshots, then update ratings in shell/data/windows-compat.json and docs/windows-compat.md."

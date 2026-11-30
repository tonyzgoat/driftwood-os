#!/usr/bin/env python3
"""Build the "Driftwood" icon theme: Papirus (GPL-3.0) with its folder icons
recoloured to Driftwood's palette, inheriting everything else from Papirus.

    recolor-icons.py /usr/share/icons/Papirus /usr/share/icons/Driftwood

Recolouring is a hue shift: every saturated colour in a folder icon is moved
to Driftwood's teal hue, keeping its lightness, so Papirus's shading survives.
Output icons are derived from Papirus and stay under GPL-3.0.
"""
import colorsys
import configparser
import glob
import os
import re
import sys

TARGET_HUE = 176 / 360.0      # Driftwood "Tide" teal
TARGET_SAT = 0.52
HEX = re.compile(r"#([0-9a-fA-F]{6})\b")


def shift(m):
    h = m.group(1)
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    hh, ll, ss = colorsys.rgb_to_hls(r, g, b)
    if ss < 0.18 or ll > 0.92 or ll < 0.08:   # greys, whites, near-black: keep
        return m.group(0)
    r, g, b = colorsys.hls_to_rgb(TARGET_HUE, ll, min(1.0, TARGET_SAT * (0.6 + ss * 0.6)))
    return "#%02x%02x%02x" % (int(r * 255), int(g * 255), int(b * 255))


def main():
    src, dst = sys.argv[1], sys.argv[2]
    papirus = configparser.ConfigParser(interpolation=None, strict=False)
    papirus.optionxform = str          # keep "MinSize", "Context"... as written
    papirus.read(os.path.join(src, "index.theme"))
    dirs = []
    for d in sorted(glob.glob(os.path.join(src, "*", "places"))):
        rel = os.path.relpath(d, src)
        out = os.path.join(dst, rel)
        os.makedirs(out, exist_ok=True)
        n = 0
        for f in glob.glob(os.path.join(d, "folder*.svg")) + glob.glob(os.path.join(d, "user-*.svg")):
            name = os.path.basename(f)
            if re.match(r"folder-(blue|red|green|yellow|orange|violet|grey|brown|cyan|teal|pink|indigo|"
                        r"magenta|black|white|nordic|paleorange|palebrown|deeporange|darkcyan|adwaita|"
                        r"bluegrey|breeze|carmine|yaru)(-|\.)", name):
                continue                      # skip the alternate colour sets
            real = os.path.realpath(f)
            try:
                svg = open(real, encoding="utf-8").read()
            except (OSError, UnicodeDecodeError):
                continue
            open(os.path.join(out, name), "w", encoding="utf-8").write(HEX.sub(shift, svg))
            n += 1
        if n:
            dirs.append(rel)
    idx = ["[Icon Theme]", "Name=Driftwood", "Comment=Papirus with Driftwood colours",
           "Inherits=Papirus,Adwaita,hicolor", "Directories=" + ",".join(dirs), ""]
    for rel in dirs:
        idx.append("[%s]" % rel)
        if papirus.has_section(rel):
            for k, v in papirus.items(rel):
                idx.append("%s=%s" % (k, v))
        else:
            size = re.match(r"(\d+)", rel)
            idx += ["Size=%s" % (size.group(1) if size else 48), "Context=Places", "Type=Fixed"]
        idx.append("")
    open(os.path.join(dst, "index.theme"), "w").write("\n".join(idx))
    print("Driftwood icons: %d directories" % len(dirs))


if __name__ == "__main__":
    main()

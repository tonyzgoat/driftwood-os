#!/usr/bin/env python3
"""Inspect a QEMU `screendump` (PPM, P6) and decide what's on screen.

    screen.py FILE.ppm            -> prints JSON stats, exit 0
    screen.py FILE.ppm --desktop  -> exit 0 only if it looks like the Driftwood desktop

"Looks like the desktop" = not blank (many distinct colours, real variance)
AND a light menu bar across the top ~24 px whose background covers most of
it (the Driftwood menu bar is sand-coloured in the default light mode;
its text and icons are a small share). This rejects a black
screen, the firmware/GRUB menu, the Plymouth splash (dark, uniform) and a
text console.
"""
import json
import sys


def read_ppm(path):
    data = open(path, "rb").read()
    parts, i = [], 0
    while len(parts) < 4:
        while data[i:i + 1].isspace():
            i += 1
        if data[i:i + 1] == b"#":
            while data[i:i + 1] not in (b"\n", b""):
                i += 1
            continue
        j = i
        while not data[j:j + 1].isspace():
            j += 1
        parts.append(data[i:j])
        i = j
    i += 1
    assert parts[0] == b"P6", "not a binary PPM"
    w, h, mx = int(parts[1]), int(parts[2]), int(parts[3])
    return w, h, data[i:i + w * h * 3]


def stats(path):
    w, h, px = read_ppm(path)
    step = max(1, (w * h) // 40000)          # sample ~40k pixels
    colours, total, sq, n = set(), 0.0, 0.0, 0
    for k in range(0, w * h, step):
        r, g, b = px[3 * k], px[3 * k + 1], px[3 * k + 2]
        colours.add((r >> 3, g >> 3, b >> 3))
        lum = 0.299 * r + 0.587 * g + 0.114 * b
        total += lum
        sq += lum * lum
        n += 1
    mean = total / n
    var = sq / n - mean * mean
    # top strip (menu bar), skipping the outer 10% where status icons sit
    strip_l, strip_n, strip_sq = 0.0, 0, 0.0
    for y in range(2, min(22, h)):
        for x in range(int(w * 0.35), int(w * 0.65), 4):
            k = (y * w + x) * 3
            lum = 0.299 * px[k] + 0.587 * px[k + 1] + 0.114 * px[k + 2]
            strip_l += lum
            strip_sq += lum * lum
            strip_n += 1
    sm = strip_l / strip_n
    sv = strip_sq / strip_n - sm * sm
    # Menu bar background: the most common luminance across the full top
    # strip, and what share of the strip is that colour. Text, the clock
    # and icons are a minority, so they raise the variance but not this.
    lums = []
    for y in range(3, min(21, h)):
        for x in range(0, w, 3):
            k = (y * w + x) * 3
            lums.append(int(0.299 * px[k] + 0.587 * px[k + 1] + 0.114 * px[k + 2]))
    lums.sort()
    med = lums[len(lums) // 2]
    share = sum(1 for v in lums if abs(v - med) <= 12) / len(lums)
    return dict(width=w, height=h, colours=len(colours), mean=round(mean, 1), variance=round(var, 1),
                menubar_mean=round(sm, 1), menubar_variance=round(sv, 1),
                menubar_bg=med, menubar_bg_share=round(share, 2))


def looks_like_desktop(s):
    # Mean > 50: the wallpaper has been drawn, not just the bar on black
    # (a frame seen mid-startup that should not count as "desktop up").
    not_blank = s["colours"] > 60 and s["variance"] > 150 and s["mean"] > 50
    # A light bar across the top that is mostly one colour.
    menubar = s["menubar_bg"] > 180 and s["menubar_bg_share"] > 0.75
    return not_blank and menubar


if __name__ == "__main__":
    s = stats(sys.argv[1])
    s["not_blank"] = s["colours"] > 60 and s["variance"] > 150
    s["desktop"] = looks_like_desktop(s)
    print(json.dumps(s))
    if "--desktop" in sys.argv:
        sys.exit(0 if s["desktop"] else 1)
    if "--not-blank" in sys.argv:
        sys.exit(0 if s["not_blank"] else 1)

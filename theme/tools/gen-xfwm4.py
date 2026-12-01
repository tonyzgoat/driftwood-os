#!/usr/bin/env python3
"""Generate the Driftwood xfwm4 (window border) theme as PNGs.

Pure standard library, so it runs in the build chroot without extra deps:
    gen-xfwm4.py OUTDIR light|dark

Design: a flat light title bar with a rounded top, 1px hairline border, and
three round controls on the left — red close, amber minimise, green
maximise — that show their glyph on hover and turn grey when the window is
in the background. Original artwork, GPL-3.0-or-later, Driftwood OS project.
"""
import math
import os
import struct
import sys
import zlib

TITLE_H = 30
BORDER = 4          # side/bottom frame width (outer 3px soft, inner 1px line)
RADIUS = 10         # top corner radius
BTN_W = 20          # each button slot
DOT = 12            # button diameter
SS = 4              # supersampling factor

COLOURS = {"close": (255, 95, 87), "hide": (254, 188, 46), "maximize": (40, 200, 64)}
PALETTES = {
    "light": dict(title=(236, 236, 238), title_in=(246, 246, 247), line=(208, 208, 212),
                  line_in=(222, 222, 226), text="#3A3A3C", text_in="#A1A1A6",
                  idle=(208, 208, 212), back=(214, 214, 218), glyph=(80, 20, 10)),
    "dark": dict(title=(56, 56, 58), title_in=(44, 44, 46), line=(26, 26, 28),
                 line_in=(34, 34, 36), text="#E5E5EA", text_in="#7C7C82",
                 idle=(90, 90, 94), back=(76, 76, 80), glyph=(60, 15, 5)),
}


def png(path, w, h, px):
    """px: list of rows, each a list of (r,g,b,a)."""
    raw = b"".join(b"\x00" + bytes(c for p in row for c in p) for row in px)
    def chunk(t, d):
        c = struct.pack(">I", len(d)) + t + d
        return c + struct.pack(">I", zlib.crc32(t + d) & 0xFFFFFFFF)
    data = (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9)) + chunk(b"IEND", b""))
    with open(path, "wb") as f:
        f.write(data)


def blend(dst, src, a):
    return tuple(int(round(d * (1 - a) + s * a)) for d, s in zip(dst, src))


def canvas(w, h, rgb, a=255):
    return [[(rgb[0], rgb[1], rgb[2], a) for _ in range(w)] for _ in range(h)]


def coverage(w, h, inside):
    """Supersampled coverage map for a shape test inside(x, y) -> bool."""
    cov = [[0.0] * w for _ in range(h)]
    n = SS * SS
    for y in range(h):
        for x in range(w):
            c = 0
            for sy in range(SS):
                for sx in range(SS):
                    if inside(x + (sx + 0.5) / SS, y + (sy + 0.5) / SS):
                        c += 1
            cov[y][x] = c / n
    return cov


def paint(img, cov, rgb):
    for y, row in enumerate(cov):
        for x, a in enumerate(row):
            if a > 0:
                r, g, b, al = img[y][x]
                nr, ng, nb = blend((r, g, b), rgb, a)
                img[y][x] = (nr, ng, nb, al)


def seg_dist(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def button(pal, kind, state, toggled=False):
    w, h = BTN_W, TITLE_H
    bg = pal["title"] if state != "inactive" else pal["title_in"]
    img = canvas(w, h, bg)
    cx, cy, r = w / 2, h / 2, DOT / 2
    if state == "inactive":
        col = pal["back"]
    else:
        col = COLOURS.get(kind, pal["idle"])
    if state == "pressed":
        col = tuple(int(c * 0.82) for c in col)
    paint(img, coverage(w, h, lambda x, y: math.hypot(x - cx, y - cy) <= r), col)
    # A faint darker rim, so the dots read on light title bars.
    rim = tuple(int(c * 0.86) for c in col)
    paint(img, coverage(w, h, lambda x, y: r - 0.7 <= math.hypot(x - cx, y - cy) <= r), rim)
    # Glyphs appear on hover/press only (calm at rest).
    if state in ("prelight", "pressed"):
        g = pal["glyph"]
        k = 2.6
        if kind == "close":
            segs = [(cx - k, cy - k, cx + k, cy + k), (cx - k, cy + k, cx + k, cy - k)]
        elif kind == "hide":
            segs = [(cx - k, cy, cx + k, cy)]
        elif kind == "maximize":
            if toggled:
                segs = [(cx - k, cy - k + 2, cx + k - 2, cy - k + 2), (cx + k - 2, cy - k + 2, cx + k - 2, cy + k),
                        (cx - k + 2, cy + k, cx + k - 2, cy + k), (cx - k + 2, cy - k + 4, cx - k + 2, cy + k)]
            else:
                segs = [(cx - k, cy - k, cx + k, cy - k), (cx + k, cy - k, cx + k, cy + k),
                        (cx + k, cy + k, cx - k, cy + k), (cx - k, cy + k, cx - k, cy - k)]
        else:
            segs = [(cx - k, cy, cx + k, cy), (cx, cy - k, cx, cy + k)]
        th = 0.8 if kind == "maximize" else 0.95
        paint(img, coverage(w, h, lambda x, y: any(seg_dist(x, y, *s) <= th for s in segs)), g)
    return img


def title_piece(pal, active, w):
    return canvas(w, TITLE_H, pal["title"] if active else pal["title_in"])


def corner(pal, active, side):
    """Rounded top corner: TITLE_H tall, RADIUS+BORDER wide."""
    w, h = RADIUS + BORDER, TITLE_H
    fill = pal["title"] if active else pal["title_in"]
    line = pal["line"] if active else pal["line_in"]
    img = canvas(w, h, fill, 0)
    cx = (BORDER + RADIUS) if side == "left" else (w - BORDER - RADIUS)
    cy = RADIUS + 1

    def inside(x, y):
        if y >= cy:
            return (x >= BORDER - 1) if side == "left" else (x <= w - BORDER + 1)
        return math.hypot(x - cx, y - cy) <= RADIUS + 0.5 and (
            x >= BORDER - 1 if side == "left" else x <= w - BORDER + 1)
    cov_outer = coverage(w, h, inside)

    def inner(x, y):
        if y >= cy:
            return (x >= BORDER) if side == "left" else (x <= w - BORDER)
        return math.hypot(x - cx, y - cy) <= RADIUS - 0.5
    cov_inner = coverage(w, h, inner)
    for y in range(h):
        for x in range(w):
            a_out, a_in = cov_outer[y][x], cov_inner[y][x]
            if a_out <= 0:
                img[y][x] = (fill[0], fill[1], fill[2], 0)
                continue
            rgb = blend(line, fill, a_in / a_out if a_out else 0)
            img[y][x] = (rgb[0], rgb[1], rgb[2], int(255 * a_out))
    return img


def side_piece(pal, active, horizontal, length=8):
    line = pal["line"] if active else pal["line_in"]
    fill = pal["title"] if active else pal["title_in"]
    w, h = (length, BORDER) if horizontal else (BORDER, length)
    img = canvas(w, h, fill, 0)
    for y in range(h):
        for x in range(w):
            d = y if horizontal else x        # distance from window edge
            inner_edge = (d == 0)
            img[y][x] = (line[0], line[1], line[2], 255) if inner_edge else (line[0], line[1], line[2], 0)
    return img


def flip(img, horiz=True, vert=False):
    out = [list(reversed(r)) if horiz else list(r) for r in img]
    return list(reversed(out)) if vert else out


def main():
    out, variant = sys.argv[1], (sys.argv[2] if len(sys.argv) > 2 else "light")
    pal = PALETTES[variant]
    os.makedirs(out, exist_ok=True)

    def save(name, img):
        png(os.path.join(out, name + ".png"), len(img[0]), len(img), img)

    for active, tag in ((True, "active"), (False, "inactive")):
        for i, w in ((1, 4), (2, 4), (3, 8), (4, 4), (5, 4)):
            save("title-%d-%s" % (i, tag), title_piece(pal, active, w))
        save("top-left-" + tag, corner(pal, active, "left"))
        save("top-right-" + tag, corner(pal, active, "right"))
        left = side_piece(pal, active, horizontal=False)
        save("left-" + tag, flip(left))                       # line on the inner (right) edge
        save("right-" + tag, left)
        bottom = side_piece(pal, active, horizontal=True)
        save("bottom-" + tag, bottom)
        # Bottom-left corner: only the pixel where the two hairlines meet.
        bl = side_piece(pal, active, horizontal=True, length=BORDER)
        for y in range(BORDER):
            for x in range(BORDER):
                bl[y][x] = bl[y][x][:3] + ((255,) if (y == 0 and x == BORDER - 1) else (0,))
        save("bottom-left-" + tag, bl)
        save("bottom-right-" + tag, flip(bl))

    for kind in ("close", "hide", "maximize", "menu", "shade", "stick"):
        for state in ("active", "inactive", "prelight", "pressed"):
            save("%s-%s" % (kind, state), button(pal, kind, state))
            if kind in ("maximize", "shade", "stick"):
                save("%s-toggled-%s" % (kind, state), button(pal, kind, state, toggled=True))

    with open(os.path.join(out, "themerc"), "w") as f:
        f.write("""# Driftwood xfwm4 theme (%s). Generated by gen-xfwm4.py. GPL-3.0-or-later.
active_text_color=%s
inactive_text_color=%s
button_offset=8
button_spacing=0
full_width_title=true
title_alignment=center
title_horizontal_offset=0
title_vertical_offset_active=0
title_vertical_offset_inactive=0
title_shadow_active=false
title_shadow_inactive=false
maximized_offset=0
show_app_icon=false
shadow_delta_height=0
""" % (variant, pal["text"], pal["text_in"]))


if __name__ == "__main__":
    main()

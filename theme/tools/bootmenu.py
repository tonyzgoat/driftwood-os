#!/usr/bin/env python3
"""Rebrand the boot menus live-build generated (run from the binary/ dir).

live-build writes boot/grub/grub.cfg (UEFI, and BIOS via grub when used) and
isolinux/live.cfg (BIOS). Rather than forking live-build's templates, this
script edits the generated files: it renames the default entry and adds
"safe graphics" and "non-free firmware" entries copied from it, so it keeps
working when live-build changes kernel paths or template details.
"""
import glob
import os
import re
import shutil
import sys

NAME = "Driftwood"
EXTRA = [
    ("{n} (safe graphics)", "nomodeset driftwood.safegfx=1"),
    ("{n} with non-free firmware (Wi-Fi, GPUs)", "module=nonfree driftwood.nonfree=1"),
    ("{n} (load to RAM, needs 3 GB)", "toram"),
]

GRUB_THEME = """\
title-text: ""
desktop-image: "/boot/driftwood/grub-bg.png"
desktop-color: "#101A24"
+ boot_menu {
  left = 22%
  width = 56%
  top = 36%
  height = 44%
  item_color = "#B8C6CB"
  selected_item_color = "#FFFFFF"
  item_height = 30
  item_spacing = 6
  item_padding = 10
  icon_width = 0
  icon_height = 0
  scrollbar = false
}
+ label {
  top = 88%
  left = 0
  width = 100%
  align = "center"
  color = "#6F8790"
  text = "Arrow keys to choose, Enter to boot, E to edit"
}
"""


def patch_grub(path):
    src = open(path, encoding="utf-8").read()
    blocks = list(re.finditer(r'menuentry\s+"([^"]*)"([^{]*)\{(.*?)\n\}', src, re.S))
    live = [b for b in blocks if "boot=live" in b.group(3)
            and not re.search(r"fail.?safe", b.group(1), re.I)]
    if not live:
        print("bootmenu: no live entry in", path)
        return
    first = live[0]
    body, opts = first.group(3), first.group(2)
    new_first = 'menuentry "Try or install %s"%s{%s\n}' % (NAME, opts, body)
    extras = []
    for label, args in EXTRA:
        b = re.sub(r"(\n\s*linux\s+\S+)", lambda m: m.group(1) + " " + args, body, count=1)
        extras.append('menuentry "%s" {%s\n}' % (label.format(n=NAME), b))
    src = src[:first.start()] + new_first + "\n" + "\n".join(extras) + src[first.end():]
    src = re.sub(r'menuentry\s+"[^"]*fail.?safe[^"]*"', 'menuentry "%s (fail-safe)"' % NAME, src, flags=re.I)
    src = src.replace("Live system", NAME)
    open(path, "w", encoding="utf-8").write(src)
    print("bootmenu: patched", path)


def patch_grub_theme(grubdir):
    for theme in glob.glob(os.path.join(grubdir, "**", "theme.txt"), recursive=True):
        open(theme, "w", encoding="utf-8").write(GRUB_THEME)
        print("bootmenu: wrote", theme)
    cfg = os.path.join(grubdir, "config.cfg")
    if os.path.exists(cfg):
        txt = open(cfg, encoding="utf-8").read()
        txt = re.sub(r"(?m)^set\s+timeout=.*$", "set timeout=8", txt)
        open(cfg, "w", encoding="utf-8").write(txt)


def patch_isolinux(path):
    src = open(path, encoding="utf-8").read()
    blocks = list(re.finditer(r"(?ms)^label\s+(\S+)\n(.*?)(?=^label\s|\Z)", src))
    live = [b for b in blocks if "boot=live" in b.group(2) and "failsafe" not in b.group(1)]
    if not live:
        print("bootmenu: no live label in", path)
        return
    first = live[0]
    body = re.sub(r"(?m)^(\s*menu label\s+).*$", r"\1^Try or install " + NAME, first.group(2), count=1)
    out = "label %s\n%s" % (first.group(1), body)
    for i, (label, args) in enumerate(EXTRA):
        b = re.sub(r"(?m)^(\s*menu label\s+).*$", lambda mm: mm.group(1) + label.format(n=NAME), first.group(2), count=1)
        b = re.sub(r"(?m)^(\s*append\s+.*)$", lambda mm: mm.group(1) + " " + args, b, count=1)
        b = re.sub(r"(?m)^\s*menu default\s*\n", "", b)
        out += "label driftwood-extra%d\n%s" % (i, b)
    src = src[:first.start()] + out + src[first.end():]
    src = src.replace("Live system", NAME)
    open(path, "w", encoding="utf-8").write(src)
    print("bootmenu: patched", path)


def main():
    root = sys.argv[1] if len(sys.argv) > 1 else "."
    art = os.path.join(root, "boot", "driftwood")
    for p in glob.glob(os.path.join(root, "boot", "grub", "grub.cfg")):
        patch_grub(p)
    if os.path.isdir(os.path.join(root, "boot", "grub")):
        patch_grub_theme(os.path.join(root, "boot", "grub"))
    for d in ("isolinux", "syslinux"):
        for p in glob.glob(os.path.join(root, d, "live*.cfg")):
            patch_isolinux(p)
        splash = os.path.join(root, d, "splash.png")
        if os.path.exists(splash) and os.path.exists(os.path.join(art, "splash.png")):
            shutil.copyfile(os.path.join(art, "splash.png"), splash)
    for p in glob.glob(os.path.join(root, "boot", "grub", "**", "splash.png"), recursive=True):
        shutil.copyfile(os.path.join(art, "grub-bg.png"), p)


if __name__ == "__main__":
    main()

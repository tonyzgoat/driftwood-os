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
TIMEOUT_S = 5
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
    # live-build's menus wait forever by default. Boot the first entry after
    # a short countdown, so unattended boots (VMs, tests, kiosks) work.
    for name in ("config.cfg", "grub.cfg"):
        cfg = os.path.join(grubdir, name)
        if not os.path.exists(cfg):
            continue
        txt = open(cfg, encoding="utf-8").read()
        txt = re.sub(r"(?m)^\s*set\s+timeout=.*$", "set timeout=%d" % TIMEOUT_S, txt)
        if name == "grub.cfg":
            txt = txt.rstrip("\n") + "\n\n# Driftwood: auto-boot the first entry\nset default=0\nset timeout=%d\n" % TIMEOUT_S
        open(cfg, "w", encoding="utf-8").write(txt)
        print("bootmenu: timeout %ds in %s" % (TIMEOUT_S, cfg))


def patch_isolinux_timeout(d):
    """syslinux counts in tenths of a second; 0 means wait forever."""
    for p in glob.glob(os.path.join(d, "*.cfg")):
        txt = open(p, encoding="utf-8").read()
        new = re.sub(r"(?mi)^\s*timeout\s+\d+\s*$", "timeout %d" % (TIMEOUT_S * 10), txt)
        new = re.sub(r"(?mi)^\s*prompt\s+\d+\s*$", "prompt 0", new)
        if os.path.basename(p) == "isolinux.cfg" and not re.search(r"(?mi)^\s*timeout\s", new):
            new = new.rstrip("\n") + "\ntimeout %d\n" % (TIMEOUT_S * 10)
        if new != txt:
            open(p, "w", encoding="utf-8").write(new)
            print("bootmenu: timeout in", p)


def patch_isolinux(path):
    src = open(path, encoding="utf-8").read()
    blocks = list(re.finditer(r"(?ms)^label\s+(\S+)\n(.*?)(?=^label\s|\Z)", src))
    live = [b for b in blocks if "boot=live" in b.group(2) and "failsafe" not in b.group(1)]
    if not live:
        print("bootmenu: no live label in", path)
        return
    first = live[0]
    body = re.sub(r"(?m)^(\s*menu label\s+).*$", r"\1^Try or install " + NAME, first.group(2), count=1)
    if not re.search(r"(?mi)^\s*menu default\s*$", body):
        body = "\tmenu default\n" + body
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
        if os.path.isdir(os.path.join(root, d)):
            patch_isolinux_timeout(os.path.join(root, d))
        splash = os.path.join(root, d, "splash.png")
        if os.path.exists(splash) and os.path.exists(os.path.join(art, "splash.png")):
            shutil.copyfile(os.path.join(art, "splash.png"), splash)
    for p in glob.glob(os.path.join(root, "boot", "grub", "**", "splash.png"), recursive=True):
        shutil.copyfile(os.path.join(art, "grub-bg.png"), p)


if __name__ == "__main__":
    main()

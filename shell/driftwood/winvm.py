"""Fallback for software Wine can't run: a Windows VM the user provides.

Driftwood ships no Windows image. This tool creates a disk image in
~/Windows VM/, boots QEMU/KVM with the user's own Windows .iso the first
time, and afterwards just starts the VM. It needs the optional
"Windows VM support" package set (QEMU) and a CPU with virtualisation.
"""
import os
import shutil
import subprocess
import sys

import gi
gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

VM_DIR = os.path.join(os.path.expanduser("~"), "Windows VM")
DISK = os.path.join(VM_DIR, "windows.qcow2")


def mem_total_mb():
    with open("/proc/meminfo") as f:
        for line in f:
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) // 1024
    return 0


def msg(kind, text, sub):
    d = Gtk.MessageDialog(message_type=kind, buttons=Gtk.ButtonsType.OK, text=text)
    d.format_secondary_text(sub)
    d.run()
    d.destroy()


def main(argv=None):
    qemu = shutil.which("qemu-system-x86_64")
    if not qemu:
        msg(Gtk.MessageType.INFO, "Windows VM support isn't installed",
            "Install it from System Settings › Optional Apps › Windows VM support (about 150 MB), "
            "then try again.")
        subprocess.Popen(["driftwood-settings", "--panel", "apps"])
        return 1
    total = mem_total_mb()
    vm_mem = max(2048, min(8192, total // 2))
    if total < 6000:
        d = Gtk.MessageDialog(message_type=Gtk.MessageType.WARNING, buttons=Gtk.ButtonsType.OK_CANCEL,
                              text="This PC has %d MB of RAM" % total)
        d.format_secondary_text("Windows 10/11 needs about 4 GB for itself. With less than 6 GB in this PC, "
                                "the VM and Driftwood will both be very slow. Continue anyway?")
        r = d.run()
        d.destroy()
        if r != Gtk.ResponseType.OK:
            return 1
    kvm = os.access("/dev/kvm", os.R_OK | os.W_OK)
    os.makedirs(VM_DIR, exist_ok=True)
    args = [qemu, "-name", "Windows (Driftwood VM)", "-machine", "q35", "-m", str(vm_mem),
            "-smp", str(max(1, (os.cpu_count() or 2) // 2)),
            "-drive", "file=%s,format=qcow2" % DISK,
            "-device", "qemu-xhci", "-device", "usb-tablet", "-vga", "std", "-display", "gtk",
            "-nic", "user,model=e1000", "-audiodev", "pa,id=snd0", "-device", "ich9-intel-hda",
            "-device", "hda-output,audiodev=snd0"]
    if kvm:
        args += ["-enable-kvm", "-cpu", "host"]
    if not os.path.exists(DISK):
        d = Gtk.FileChooserNative.new("Choose your Windows installer (.iso)", None,
                                      Gtk.FileChooserAction.OPEN, "Use", "Cancel")
        f = Gtk.FileFilter()
        f.set_name("Disc images")
        f.add_pattern("*.iso")
        d.add_filter(f)
        if d.run() != Gtk.ResponseType.ACCEPT:
            return 1
        iso = d.get_filename()
        msg(Gtk.MessageType.INFO, "Creating the virtual machine",
            "Driftwood will create a 64 GB virtual disk (it only uses space as Windows fills it) in "
            "“Windows VM” in your home folder, then start the Windows installer. You need your own "
            "Windows licence to activate it." + ("" if kvm else
            "\n\nHardware virtualisation (KVM) isn't available, so the VM will be extremely slow. "
            "Enable VT-x/AMD-V in your PC's firmware settings."))
        subprocess.check_call(["qemu-img", "create", "-f", "qcow2", DISK, "64G"])
        args += ["-cdrom", iso, "-boot", "order=dc"]
    os.execv(qemu, args)


if __name__ == "__main__":
    sys.exit(main())

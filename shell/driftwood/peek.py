"""Driftwood Peek: Quick Look-style preview. Space in Thunar, Space/Esc to close.

Images, text/code, PDFs (first page), folders (item count) and anything with
a thumbnail; everything else shows its icon and details. No daemon.
"""
import os
import sys
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GdkPixbuf, Gio, GLib, Gtk, Pango  # noqa: E402

TEXT_LIMIT = 200_000


def human(n):
    for unit in ("bytes", "KB", "MB", "GB"):
        if n < 1024:
            return "%d %s" % (n, unit) if unit == "bytes" else "%.1f %s" % (n, unit)
        n /= 1024.0
    return "%.1f TB" % n


class Peek(Gtk.Window):
    def __init__(self, path):
        super().__init__(title=os.path.basename(path))
        self.set_type_hint(Gdk.WindowTypeHint.DIALOG)
        self.set_position(Gtk.WindowPosition.CENTER)
        self.connect("key-press-event", self.on_key)
        self.connect("destroy", Gtk.main_quit)
        geo = Gdk.Display.get_default().get_primary_monitor() or Gdk.Display.get_default().get_monitor(0)
        area = geo.get_workarea()
        self.max_w, self.max_h = int(area.width * 0.7), int(area.height * 0.75)

        gfile = Gio.File.new_for_path(path)
        info = gfile.query_info("standard::*,time::modified,thumbnail::path", Gio.FileQueryInfoFlags.NONE, None)
        ctype = info.get_content_type() or ""
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        v.set_border_width(12)
        self.add(v)

        body = None
        try:
            if ctype.startswith("image/"):
                body = self.image(path)
            elif ctype == "application/pdf":
                body = self.pdf(path)
            elif Gio.content_type_is_a(ctype, "text/plain") or ctype in ("application/json", "application/xml",
                                                                          "application/x-shellscript"):
                body = self.text(path)
            elif info.get_file_type() == Gio.FileType.DIRECTORY:
                body = self.folder(path)
        except (GLib.Error, OSError, UnicodeDecodeError):
            body = None
        if body is None:
            thumb = info.get_attribute_byte_string("thumbnail::path")
            if thumb and os.path.exists(thumb):
                body = self.image(thumb)
            else:
                img = Gtk.Image.new_from_gicon(info.get_icon(), Gtk.IconSize.DIALOG)
                img.set_pixel_size(128)
                body = img
                self.set_default_size(380, 280)
        v.pack_start(body, True, True, 0)

        size = info.get_size() if info.get_file_type() != Gio.FileType.DIRECTORY else None
        mod = info.get_modification_date_time()
        meta = "%s  ·  %s%s" % (Gio.content_type_get_description(ctype),
                                (human(size) + "  ·  ") if size is not None else "",
                                mod.to_local().format("%-d %b %Y, %H:%M") if mod else "")
        lbl = Gtk.Label(xalign=0.5)
        lbl.set_markup("<b>%s</b>\n<small>%s</small>" % (GLib.markup_escape_text(os.path.basename(path)),
                                                          GLib.markup_escape_text(meta)))
        lbl.set_justify(Gtk.Justification.CENTER)
        lbl.set_ellipsize(Pango.EllipsizeMode.MIDDLE)
        v.pack_start(lbl, False, False, 0)
        hb = Gtk.Box(spacing=6, halign=Gtk.Align.CENTER)
        openb = Gtk.Button(label="Open with %s" % (self._default_app_name(ctype) or "default app"))
        openb.connect("clicked", lambda *_: (Gio.AppInfo.launch_default_for_uri(gfile.get_uri(), None), self.destroy()))
        hb.pack_start(openb, False, False, 0)
        v.pack_start(hb, False, False, 0)
        self.show_all()

    def _default_app_name(self, ctype):
        app = Gio.AppInfo.get_default_for_type(ctype, False)
        return app.get_display_name() if app else None

    def image(self, path):
        pb = GdkPixbuf.Pixbuf.new_from_file_at_scale(path, self.max_w, self.max_h, True)
        return Gtk.Image.new_from_pixbuf(pb)

    def pdf(self, path):
        gi.require_version("Poppler", "0.18")
        from gi.repository import Poppler
        import cairo
        doc = Poppler.Document.new_from_file(Gio.File.new_for_path(path).get_uri(), None)
        pg = doc.get_page(0)
        w, h = pg.get_size()
        scale = min(self.max_w / w, self.max_h / h, 2.0)
        surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(w * scale), int(h * scale))
        cr = cairo.Context(surf)
        cr.set_source_rgb(1, 1, 1)
        cr.paint()
        cr.scale(scale, scale)
        pg.render(cr)
        pb = Gdk.pixbuf_get_from_surface(surf, 0, 0, surf.get_width(), surf.get_height())
        return Gtk.Image.new_from_pixbuf(pb)

    def text(self, path):
        with open(path, "rb") as f:
            raw = f.read(TEXT_LIMIT)
        txt = raw.decode("utf-8")
        view = Gtk.TextView(editable=False, monospace=True, wrap_mode=Gtk.WrapMode.WORD_CHAR)
        view.get_buffer().set_text(txt)
        view.set_left_margin(8)
        sc = Gtk.ScrolledWindow()
        sc.add(view)
        self.set_default_size(min(780, self.max_w), min(560, self.max_h))
        return sc

    def folder(self, path):
        n = len(os.listdir(path))
        img = Gtk.Image.new_from_icon_name("folder", Gtk.IconSize.DIALOG)
        img.set_pixel_size(128)
        v = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=6)
        v.pack_start(img, True, True, 0)
        v.pack_start(Gtk.Label(label="%d item%s" % (n, "" if n == 1 else "s")), False, False, 0)
        self.set_default_size(380, 300)
        return v

    def on_key(self, _w, ev):
        if ev.keyval in (Gdk.KEY_space, Gdk.KEY_Escape):
            self.destroy()
            return True
        return False


def main(argv=None):
    argv = argv if argv is not None else sys.argv
    if len(argv) < 2 or not os.path.exists(argv[1]):
        print("usage: driftwood-peek FILE")
        return 2
    Peek(os.path.abspath(argv[1]))
    Gtk.main()
    return 0

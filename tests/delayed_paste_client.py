"""A separate X11 client that defers fetching the clipboard after Ctrl+V."""
import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk

window = Gtk.Window()
field = Gtk.Entry()
window.add(field)
clip = Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD)
gestures = 0


def fetch():
    print(clip.wait_for_text(), flush=True)
    return False


def pressed(_window, event):
    global gestures
    if event.keyval != Gdk.KEY_v or not event.state & Gdk.ModifierType.CONTROL_MASK:
        return False
    gestures += 1
    if gestures == 1:
        GLib.timeout_add(1400, fetch)
        GLib.timeout_add(5100, fetch)
    else:
        fetch()
        Gtk.main_quit()
    return True


window.connect("key-press-event", pressed)
window.show_all()
print(window.get_window().get_xid(), flush=True)
Gtk.main()

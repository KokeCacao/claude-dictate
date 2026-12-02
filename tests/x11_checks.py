"""Runs on a private X server. Uses real GTK selection owners and XTest events."""
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from physical_key import physical
from dictate.desktop import Desktop, Gdk, GdkX11, GLib, Gtk, CLIP


def spin(seconds, until=lambda: False):
    deadline = time.monotonic() + seconds
    loop = GLib.MainContext.default()
    while time.monotonic() < deadline:
        while loop.pending():
            loop.iteration(False)
        if until():
            break
        time.sleep(0.005)


def key(*args):
    subprocess.run(["xdotool", *args], check=True)


events = []
desk = Desktop(events.append)
desk.lib.cd_enabled(1)
windows = []
for title in ("first", "second"):
    window = Gtk.Window()
    field = Gtk.Entry()
    window.add(field)
    window.show_all()
    windows.append((window, field))
spin(0.10)

def focus(idx):
    w, field = windows[idx]
    field.grab_focus()
    key("windowfocus", str(w.get_window().get_xid()))
    spin(0.05)

focus(0)
physical("Control_R", True)
spin(.16, lambda: bool(events))
assert events == [1], "voice should start before the long-hold decision"
spin(.23)
physical("Control_R", False)
spin(0.08)
assert events == [1, 2], events
events.clear()
physical("Control_R", True)
physical("Control_R", False)
spin(.12)
assert not events, events
physical("Control_R", True)
physical("c", True)
physical("c", False)
physical("Control_R", False)
spin(0.30)
assert not events, events

# Opening the mic early must not turn a brief tap or a slower Ctrl+C into dictation.
physical("Control_R", True)
spin(.16, lambda: bool(events))
physical("Control_R", False)
spin(.05)
assert events == [1, 3], events
events.clear()
field = windows[0][1]
field.set_text("copy this selection")
field.select_region(0, -1)
physical("Control_R", True)
spin(.16, lambda: bool(events))
physical("c", True)
physical("c", False)
physical("Control_R", False)
spin(.08)
assert events == [1, 3], events
assert Gtk.Clipboard.get(CLIP).wait_for_text() == "copy this selection"
field.set_text("")
events.clear()
physical("Control_R", True)
spin(0.27)
desk.lib.cd_escape(1)
physical("Escape", True)
physical("Escape", False)
physical("Control_R", False)
spin(0.1)
desk.lib.cd_escape(0)
assert events == [1, 3], events
desk.lib.cd_enabled(0)

# Give the original clipboard two different MIME representations.
owner = Gtk.Invisible.new()
owner.realize()
original = {"UTF8_STRING": b"old contents", "application/x-clip-test": b'\x00\x01rich\xff'}
def provide(_w, selection, *_):
    name = selection.get_target().name()
    selection.set(selection.get_target(), 8, original[name])
owner.connect("selection-get", provide)
Gtk.selection_add_targets(owner, CLIP, [Gtk.TargetEntry.new(name, 0, n) for n, name in enumerate(original)])
assert Gtk.selection_owner_set(owner, CLIP, Gdk.CURRENT_TIME)
focus(1)
results = []
desk.clipboard.paste("中文 mixed text", lambda *out: results.append(out))
spin(5, lambda: bool(results))
assert results == [(True, "")], results
assert windows[0][1].get_text() == "" and windows[1][1].get_text() == "中文 mixed text"
clip = Gtk.Clipboard.get(CLIP)
for name, data in original.items():
    s = clip.wait_for_contents(Gdk.Atom.intern(name, False))
    assert s and bytes(s.get_data()) == data, name

# Whoever copies something new while the target app is reading wins.
results.clear()
desk.clipboard.paste("next", lambda *out: results.append(out))
spin(0.1, lambda: desk.clipboard.read)
clip.set_text("new external clipboard", -1)
spin(1, lambda: bool(results))
assert clip.wait_for_text() == "new external clipboard"
# GNOME Terminal enables Paste asynchronously after it learns the new targets.
terminal = Gtk.Window()
terminal.set_wmclass("gnome-terminal-server", "Gnome-terminal")
terminal.add(Gtk.Entry())
terminal.show_all()
terminal.get_child().grab_focus()
spin(.08)
key("windowfocus", str(terminal.get_window().get_xid()))
seen = []
advertised = [False]
def changed(*_):
    advertised[0] = False
    def ready():
        advertised[0] = True
        return False
    GLib.timeout_add(55, ready)
clip.connect("owner-change", changed)
def terminal_key(_widget, e):
    if e.keyval in (Gdk.KEY_v, Gdk.KEY_V) and e.state & Gdk.ModifierType.CONTROL_MASK:
        if e.state & Gdk.ModifierType.SHIFT_MASK and advertised[0]:
            seen.append(clip.wait_for_text())
            def second_request():
                seen.append(clip.wait_for_text())
                return False
            GLib.timeout_add(410, second_request)
        return True
    return False
terminal.connect("key-press-event", terminal_key)
spin(.08)
advertised[0] = False
results.clear()
desk.clipboard.paste("terminal text", lambda *out: results.append(out))
spin(5, lambda: bool(results))
assert seen == ["terminal text", "terminal text"] and results == [(True, "")], (seen, results)
assert clip.wait_for_text() == "new external clipboard"
key("key", "ctrl+shift+v")
spin(.55)
assert seen[2:] == ["new external clipboard", "new external clipboard"], seen

# A clipboard watcher reads immediately. The real destination reads twice,
# including after the old global timeout. The next manual Ctrl+V uses the backup.
with subprocess.Popen([sys.executable, str(Path(__file__).with_name("delayed_paste_client.py"))],
                      stdout=subprocess.PIPE, text=True) as client:
    try:
        key("windowfocus", client.stdout.readline().strip())
        results.clear()
        desk.clipboard.paste("delayed dictation", lambda *out: results.append(out))
        spin(.32)
        clip.wait_for_text()
        key("key", "a")  # Typing while the destination catches up is not another paste.
        spin(.83)
        assert not results, "a background clipboard read was counted as a successful paste"
        spin(4.40)
        key("key", "ctrl+v")
        spin(2, lambda: client.poll() is not None)
        assert client.poll() == 0, "destination did not receive both paste shortcuts"
        reads = client.stdout.read().splitlines()
        assert reads == ["delayed dictation", "delayed dictation", "new external clipboard"], reads
        assert results == [(True, "")], results
    finally:
        if client.poll() is None:
            client.kill()

# The restored X11 selection stays available after a tray exit until the next owner.
desk.close()
GLib.timeout_add(80, lambda: (clip.set_text("after exit", -1), False)[1])
desk.clipboard.serve_restored_until_replaced()
assert clip.wait_for_text() == "after exit"

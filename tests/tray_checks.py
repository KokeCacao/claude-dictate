"""Exercise the indicator, history copy and the launcher's single-instance handoff."""
import json
import os
import shlex
import subprocess
import sys
import time
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from dictate.app import GLib, Gtk, Tray
from dictate.desktop import Gdk
from dictate.config import AUTOSTART, DATA, ENTRY, fallback_profiles, profile_root, runtime_dir
from dictate.history import History
from dictate.voice import VoiceSession


def descendants(widget):
    yield widget
    if isinstance(widget, Gtk.Container):
        for child in widget.get_children():
            yield from descendants(child)


backup = Path(os.environ["CLAUDE_ACCOUNTS_DIR"]) / "profiles" / "second"
backup.mkdir(parents=True)
(backup / ".registered").touch()
preferred = profile_root()
with patch.object(VoiceSession, "start"):
    tray = Tray(runtime_dir())
    options = tray.account_item.get_submenu().get_children()
    allow, = [item for item in options if type(item) is Gtk.CheckMenuItem and item.get_label() == backup.name]
    assert not allow.get_active()
    allow.activate()
    assert fallback_profiles() == [backup]
    with (patch.object(tray.voice, "screen", return_value="Login expired"),
          patch("dictate.accounts.signed_in", side_effect=lambda p: p == backup)):
        deadline = time.monotonic() + 3
        while tray.voice.profile == preferred and time.monotonic() < deadline:
            GLib.MainContext.default().iteration(False)
            time.sleep(.005)
        assert tray.voice.profile == backup and profile_root() == preferred
        assert backup.name in tray.account_item.get_label()
        assert json.loads((runtime_dir() / "status.json").read_text())["profile"] == backup.name
    allow.activate()
    assert not fallback_profiles() and tray.voice.profile == preferred

# Claude can expose REC on the second refresh. The panel should catch it
# before the previous 120 ms first poll, and must wait for the actual footer.
rule = "─" * 65
idle = f"{rule}\n❯ \n{rule}\nhold space to speak"
recording = f"{rule}\n❯ ▁\n{rule}\n● REC · tap to send"
with patch.object(tray.voice, "screen", side_effect=[idle, idle, recording]), patch.object(tray.voice, "key"):
    tray.control.status("ready", "就绪")
    tray.control.press()
    assert tray.state == "arming"
    deadline = time.monotonic() + .110
    while tray.state == "arming" and time.monotonic() < deadline:
        while Gtk.events_pending():
            Gtk.main_iteration_do(False)
        time.sleep(.001)
    assert tray.state == "recording", "top bar lagged behind microphone readiness"
    tray.control.pause()

menu = [item for item in tray.menu.get_children() if item.get_label() == "听写历史"]
assert len(menu) == 1 and menu[0].get_sensitive(), "missing usable history menu before first dictation"
menu[0].activate()
window, = [w for w in Gtk.Window.list_toplevels() if w.get_title() == "听写历史" and w.get_visible()]
copy, = [w for w in descendants(window) if isinstance(w, Gtk.Button) and w.get_label() == "复制全文"]
assert not copy.get_sensitive()
utterance = "完整听写\n保留标点。"
def cannot_paste(text, done):
    stored = History()
    assert stored.entries()[0][1] == utterance, "history was not committed before attempting paste"
    stored.close()
    done(False, "无法粘贴")
with patch.object(tray.desktop.clipboard, "paste", cannot_paste):
    tray.deliver(utterance, lambda *args: None)
copy.clicked()
assert Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() == utterance
with patch.object(tray.desktop.clipboard, "paste", lambda text, done: done(True, "")):
    tray.deliver("第二条", lambda *args: None)
view, = [w for w in descendants(window) if isinstance(w, Gtk.TreeView)]
view.get_selection().select_path(1)
copy.clicked()
assert Gtk.Clipboard.get(Gdk.SELECTION_CLIPBOARD).wait_for_text() == utterance
window.close()
while Gtk.events_pending():
    Gtk.main_iteration_do(False)
assert not window.get_visible()
menu[0].activate()
assert window.get_visible() and copy.get_sensitive()
window.hide()
Gdk.Display.get_default().sync()
tray.desktop.close()


def visible_windows():
    return subprocess.run(["xdotool", "search", "--onlyvisible", "--name", "^听写历史$"],
                          capture_output=True, text=True).stdout.splitlines()


def desktop_command(path):
    line = next(line for line in path.read_text().splitlines() if line.startswith("Exec="))
    return shlex.split(line.removeprefix("Exec="))


subprocess.run([str(ENTRY), "--install"], check=True)
status = runtime_dir() / "status.json"
status.unlink(missing_ok=True)
with subprocess.Popen(desktop_command(AUTOSTART)) as daemon:
    try:
        deadline = time.monotonic() + 4
        while not status.is_file() and time.monotonic() < deadline:
            time.sleep(.02)
        assert json.loads(status.read_text())["pid"] == daemon.pid, "autostart did not own the listening process"
        assert not visible_windows(), "autostart opened history without an explicit request"
        launcher = desktop_command(DATA / "applications/claude-dictate.desktop")
        for _ in range(2):
            subprocess.run(launcher, check=True, timeout=4)
            assert len(visible_windows()) == 1 and daemon.poll() is None
    finally:
        daemon.terminate()

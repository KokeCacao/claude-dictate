"""GTK selections and X11 input for a focused desktop application."""
import ctypes
import time

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("GdkX11", "3.0")
from gi.repository import Gdk, GdkX11, GLib, Gtk

from .config import ROOT

CLIP = Gdk.SELECTION_CLIPBOARD
MAGIC_TARGETS = {"TARGETS", "MULTIPLE", "TIMESTAMP", "SAVE_TARGETS", "DELETE",
                 "INSERT_SELECTION", "INSERT_PROPERTY", "INCR", "ATOM_PAIR"}
TEXT_TYPES = ("UTF8_STRING", "text/plain;charset=utf-8", "text/plain", "TEXT", "COMPOUND_TEXT", "STRING")


class Desktop:
    def __init__(self, key_event):
        try:
            self.lib = ctypes.CDLL(str(ROOT / "build/desktop.so"))
        except OSError as e:
            raise RuntimeError("请先运行 ./install.sh 编译 X11 支持") from e
        action = ctypes.CFUNCTYPE(None, ctypes.c_int)
        self.callback = action(key_event)
        self.lib.cd_open.argtypes = [action]
        self.lib.cd_clip_owner.restype = ctypes.c_ulong
        self.lib.cd_paste.argtypes = [ctypes.c_ulong]
        self.lib.cd_paste_requestor.argtypes = [ctypes.c_ulong, ctypes.c_uint32]
        if not self.lib.cd_open(self.callback):
            raise RuntimeError("全局听写需要 Xorg 桌面、XInput2 和 XTest")
        self.clipboard = ClipboardTransfer(self.lib)

    def close(self):
        self.clipboard.abort()
        self.lib.cd_close()


class ClipboardTransfer:
    """Serve the transcript on demand, then serve the original clipboard formats."""
    def __init__(self, lib):
        self.lib = lib
        self.clip = Gtk.Clipboard.get(CLIP)
        self.widget = Gtk.Invisible.new()
        self.widget.add_events(Gdk.EventMask.PROPERTY_CHANGE_MASK)
        self.widget.realize()
        self.xid = GdkX11.X11Window.get_xid(self.widget.get_window())
        self.widget.connect("selection-get", self._provide)
        self.widget.connect("selection-request-event", self._requested)
        self.widget.connect("selection-clear-event", self._lost)
        self.backup = {}
        self.original = {}
        self.text = None
        self.late_text = None
        self.request_payload = None
        self.targets = ()
        self.done = None
        self.serial = 0
        self.sent = False
        self.read = False
        self.restore_timer = 0
        self.claim_time = Gdk.CURRENT_TIME

    def _set_targets(self, names):
        names = tuple(names)
        if self.targets == names:
            return
        Gtk.selection_clear_targets(self.widget, CLIP)
        entries = [Gtk.TargetEntry.new(name, 0, n) for n, name in enumerate(names)]
        if entries:
            Gtk.selection_add_targets(self.widget, CLIP, entries)
        self.targets = names

    def _claim(self, names):
        self._set_targets(names)
        return Gtk.selection_owner_set(self.widget, CLIP, self.claim_time)

    def _lost(self, *_):
        if Gdk.selection_owner_get(CLIP) != self.widget.get_window():
            self.backup = {}
            self.late_text = None
            if self.text is not None and self.done:
                self._finish(False, "剪贴板已更新，可从听写历史复制")
        return False

    def _requested(self, widget, event):
        if self.late_text is None or event.selection != CLIP:
            return False
        # GTK's selection-get omits the requesting window. Keep the requestor
        # through the default handler, including TARGETS and MULTIPLE handling.
        reader = self.lib.cd_paste_requestor(event.requestor.get_xid(), event.time)
        # A proxy can use a different process. While delivery is pending, it
        # may fetch the transcript, but only the destination can confirm it.
        text = self.text
        if reader == 1:
            text = self.late_text
        elif reader < 0:
            text = None
        backup = self.original if self.text is not None else self.backup
        previous_targets = self.targets
        self.request_payload = (text, backup, reader == 1)
        self._set_targets(TEXT_TYPES if text is not None else backup)
        try:
            return Gtk.Widget.do_selection_request_event(widget, event)
        finally:
            self.request_payload = None
            self._set_targets(previous_targets)

    def _provide(self, _widget, selection, _info, _time):
        name = selection.get_target().name()
        if self.request_payload is not None:
            text, backup, target = self.request_payload
        else:
            # GTK can convert selections locally without a SelectionRequest.
            reader = self.lib.cd_paste_requestor(self.xid, _time) if self.sent and self.done else 0
            target = reader == 1
            text = self.late_text if target else self.text
            if reader < 0:
                text = None
            backup = self.original if self.text is not None else self.backup
        if text is None:
            item = backup.get(name)
            if item:
                kind, bits, data = item
                selection.set(Gdk.Atom.intern(kind, False), bits, data)
        elif name in TEXT_TYPES:
            supplied = selection.set_text(text, -1)
            if target and self.done and self.text is not None and supplied:
                self.read = True
                if self.restore_timer:
                    GLib.source_remove(self.restore_timer)
                self.restore_timer = GLib.timeout_add(750, self._after_read, self.serial)

    def _after_read(self, serial):
        if serial == self.serial and self.done:
            # Chromium validates the clipboard generation across a paste's reads.
            # Announce the restored formats after the destination's reads settle.
            self._restore()
            # Terminals refresh Paste sensitivity on owner-change. Let them
            # process the new TARGETS before the indicator reports completion.
            self.restore_timer = GLib.timeout_add(110, self._complete, serial)
        return False

    def _complete(self, serial):
        if serial == self.serial and self.done:
            self.restore_timer = 0
            self._finish(True, "")
        return False

    def paste(self, text, callback):
        self.abort()
        self.serial += 1
        serial = self.serial
        self.done = callback
        self.sent = self.read = False
        self.original = {}
        self.claim_time = GdkX11.x11_get_server_time(self.widget.get_window())
        owner = self.lib.cd_clip_owner()
        if owner == self.xid:
            self.original = self.backup
            self._offer(serial, text, owner)
        elif not owner:
            self._offer(serial, text, owner)
        else:
            def targets(_clip, atoms, *_):
                if serial != self.serial or not self.done:
                    return
                names = [atom for atom in (atoms or []) if atom.name() not in MAGIC_TARGETS]
                if not names:
                    self._finish(False, "无法读取原剪贴板，可从听写历史复制")
                    return
                self._save_next(serial, iter(names), text, owner, 0)
            self.clip.request_targets(targets, None)
        GLib.timeout_add(4500, self._timeout, serial)

    def _save_next(self, serial, targets, text, owner, size):
        if serial != self.serial or not self.done:
            return
        if self.lib.cd_clip_owner() != owner:
            self._finish(False, "剪贴板已更新，可从听写历史复制")
            return
        atom = next(targets, None)
        if atom is None:
            if self.original:
                self._offer(serial, text, owner)
            else:
                self._finish(False, "无法备份剪贴板，可从听写历史复制")
            return

        def received(_clip, selection, *_):
            if serial != self.serial or not self.done:
                return
            count = selection.get_length()
            if size + max(0, count) > 128 * 1024 * 1024:
                self._finish(False, "剪贴板过大，可从听写历史复制")
                return
            if count >= 0 and selection.get_data_type() is not None:
                self.original[atom.name()] = (selection.get_data_type().name(), selection.get_format(),
                                              bytes(selection.get_data() or b""))
            GLib.idle_add(self._save_next, serial, targets, text, owner, size + max(0, count))

        self.clip.request_contents(atom, received, None)

    def _offer(self, serial, text, original_owner):
        if self.lib.cd_clip_owner() != original_owner:
            self._finish(False, "剪贴板已更新，可从听写历史复制")
            return
        self.text = text
        if not self._claim(TEXT_TYPES):
            self._finish(False, "无法取得剪贴板，可从听写历史复制")
            return
        # Terminal emulators update Paste sensitivity after the TARGETS exchange.
        GLib.timeout_add(110, self._send_when_ready, serial, time.monotonic() + 2)

    def _send_when_ready(self, serial, deadline):
        if serial != self.serial or not self.done:
            return False
        if self.lib.cd_clip_owner() != self.xid:
            self._finish(False, "剪贴板已更新，可从听写历史复制")
            return False
        result = self.lib.cd_paste(self.xid)
        if result == 1:
            self.sent = True
            self.late_text = self.text
        elif result == 0 and time.monotonic() < deadline:
            GLib.timeout_add(35, self._send_when_ready, serial, deadline)
        else:
            message = "剪贴板已更新" if result == -2 else "当前窗口无法接收粘贴"
            self._finish(False, message + "，可从听写历史复制")
        return False

    def _timeout(self, serial):
        if serial == self.serial and self.done:
            if not self.read:
                self._finish(False, "尚未确认应用收到文字，可从听写历史复制")
            elif self.text is not None:
                GLib.source_remove(self.restore_timer)
                self._after_read(serial)
        return False

    def _restore(self):
        if self.text is not None:
            self.text = None
            self.claim_time = GdkX11.x11_get_server_time(self.widget.get_window())
            if self.lib.cd_clip_owner() == self.xid:
                self.backup = self.original
                if self.backup or self.late_text is not None:
                    self._claim(self.backup)
                else:
                    Gtk.selection_owner_set(None, CLIP, self.claim_time)
            else:
                self.backup = {}
        self.original = {}

    def _finish(self, ok, message):
        callback, self.done = self.done, None
        if self.restore_timer:
            GLib.source_remove(self.restore_timer)
            self.restore_timer = 0
        self.serial += 1
        self._restore()
        if callback:
            callback(ok, message)

    def abort(self):
        self.late_text = None
        if self.done:
            self._finish(False, "已取消粘贴")

    def serve_restored_until_replaced(self):
        # X11 selections live in their owner. After a menu exit, let a fresh
        # instance start immediately while GTK finishes serving the restored data.
        if not self.backup or Gdk.selection_owner_get(CLIP) != self.widget.get_window():
            return
        loop = GLib.MainLoop()

        def cleared(*_):
            loop.quit()
            return False

        self.widget.connect("selection-clear-event", cleared)
        loop.run()

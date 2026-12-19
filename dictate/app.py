import fcntl
import json
import os
import signal
import sys
import textwrap
import threading
import unicodedata

import gi
gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
try:
    gi.require_version("AyatanaAppIndicator3", "0.1")
    from gi.repository import AyatanaAppIndicator3 as Indicator
except (ImportError, ValueError):
    gi.require_version("AppIndicator3", "0.1")
    from gi.repository import AppIndicator3 as Indicator
from gi.repository import Gio, GLib, Gtk

from .accounts import AccountMonitor
from .config import (AUTOSTART, fallback_profiles, preferences, profile_choices, profile_root,
                     runtime_dir, save_preferences, set_autostart)
from .controller import Controller
from .desktop import Desktop
from .history import History
from .history_window import HistoryWindow
from .voice import VoiceSession

ICONS = {
    "recording": "media-record-symbolic", "captured": "emblem-ok-symbolic",
    "arming": "content-loading-symbolic", "finishing": "content-loading-symbolic",
    "starting": "content-loading-symbolic", "pasting": "edit-paste-symbolic",
    "setup": "dialog-warning-symbolic", "login": "dialog-warning-symbolic", "error": "dialog-warning-symbolic",
    "paused": "media-playback-pause-symbolic",
}

POLL_MS = {"ready": 12_000, "starting": 440, "setup": 440, "login": 1000, "arming": 25,
           "recording": 120, "finishing": 120}


def check_in_background(check, finished):
    def worker():
        GLib.idle_add(finished, check())
    threading.Thread(target=worker, daemon=True).start()


def panel_tail(text, width=24):
    text = " ".join(text.split())
    size = 0
    for i in range(len(text) - 1, -1, -1):
        size += 2 if unicodedata.east_asian_width(text[i]) in "FW" else 1
        if size >= width and i:
            return "…" + text[i + 1:]
    return text


class Tray:
    def __init__(self, run, quit_loop=Gtk.main_quit):
        self.run = run
        self.quit_loop = quit_loop
        self.running = True
        self.retain_clipboard = False
        self.timer = 0
        self.partial = ""
        self.history = History()
        self.history_window = None
        self.live = preferences().get("preview", True)
        self.state, self.message = "starting", "正在连接 Claude"
        self.indicator = Indicator.Indicator.new("claude-dictate", "audio-input-microphone-symbolic",
                                                Indicator.IndicatorCategory.APPLICATION_STATUS)
        self.indicator.set_title("Claude 语音输入")
        self.menu = Gtk.Menu()
        self.status_item = self.item("正在连接 Claude")
        self.status_item.set_sensitive(False)
        self.preview_item = self.item("")
        self.preview_item.set_sensitive(False)
        self.hint = self.item("按住右 Ctrl 说话，松开填入")
        self.hint.set_sensitive(False)
        self.menu.append(Gtk.SeparatorMenuItem())
        self.item("听写历史", self.show_history)
        self.menu.append(Gtk.SeparatorMenuItem())
        self.preview_switch = self.check("顶栏实时预览", self.live, self.toggle_preview)
        self.autostart_switch = self.check("登录时启动", AUTOSTART.exists(), self.toggle_autostart)
        self.pause_switch = self.check("暂停听写", False, self.toggle_pause)
        self.add_profiles()
        self.item("重新连接 Claude", self.reconnect)
        self.item("打开 Claude 听写终端", self.terminal)
        self.menu.append(Gtk.SeparatorMenuItem())
        self.item("退出", self.quit)
        self.menu.show_all()
        self.preview_item.hide()
        self.indicator.set_menu(self.menu)
        self.indicator.set_status(Indicator.IndicatorStatus.ACTIVE)
        self.voice = VoiceSession()
        self.desktop = Desktop(self.on_key)
        self.control = Controller(self.voice, self.changed, self.preview, self.deliver)
        self.accounts = AccountMonitor(self.control, check_in_background)
        self.reconnect(None)

    def schedule(self):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = 0
        ms = POLL_MS.get(self.state)
        if self.running and ms is not None:
            self.timer = GLib.timeout_add(ms, self.poll)

    def poll(self):
        self.timer = 0
        self.control.tick()
        self.accounts.poll()
        if not self.timer:
            self.schedule()
        return False

    def item(self, label, action=None):
        w = Gtk.MenuItem.new_with_label(label)
        if action:
            w.connect("activate", action)
        self.menu.append(w)
        return w

    def check(self, label, active, action):
        w = Gtk.CheckMenuItem.new_with_label(label)
        w.set_active(active)
        w.connect("toggled", action)
        self.menu.append(w)
        return w

    def add_profiles(self):
        paths = profile_choices()
        self.account_item = None
        if len(paths) < 2:
            return
        sub = Gtk.Menu()
        self.account_item = self.item("Claude 账号")
        self.account_item.set_submenu(sub)
        heading = Gtk.MenuItem.new_with_label("首选账号")
        heading.set_sensitive(False)
        sub.append(heading)
        group = None
        for path in paths:
            option = Gtk.RadioMenuItem.new_with_label_from_widget(group, path.name)
            group = option
            option.set_active(path == profile_root())
            option.connect("toggled", self.select_profile, path)
            sub.append(option)
        sub.append(Gtk.SeparatorMenuItem())
        heading = Gtk.MenuItem.new_with_label("登录失效时允许切换到")
        heading.set_sensitive(False)
        sub.append(heading)
        allowed = fallback_profiles()
        for path in paths:
            option = Gtk.CheckMenuItem.new_with_label(path.name)
            option.set_active(path in allowed)
            option.connect("toggled", self.toggle_fallback, path)
            sub.append(option)

    def toggle_fallback(self, item, path):
        allowed = [p for p in fallback_profiles() if p != path]
        if item.get_active():
            allowed.append(path)
        save_preferences(fallback_profiles=[str(p) for p in allowed])
        self.accounts.reset()
        if (not item.get_active() and self.voice.profile == path and path != profile_root()
                and not self.pause_switch.get_active()):
            self.reconnect(None)

    def select_profile(self, item, path):
        if item.get_active() and path != profile_root():
            save_preferences(profile=str(path))
            self.reconnect(None)

    def on_key(self, action):
        if self.running:
            {1: self.control.press, 2: self.control.release, 3: self.control.cancel}[action]()

    def changed(self, state, message):
        self.state, self.message = state, message
        self.desktop.lib.cd_enabled(state in {"ready", "arming", "recording", "finishing", "captured"})
        self.desktop.lib.cd_escape(state in {"arming", "recording", "finishing", "captured"})
        self.status_item.set_label(message)
        profile = self.voice.profile.name
        if self.account_item is not None:
            self.account_item.set_label(f"Claude 账号（{profile}）")
        icon = ICONS.get(state, "audio-input-microphone-symbolic")
        if state == "ready" and message != "就绪":
            icon = "dialog-warning-symbolic"
        self.indicator.set_icon_full(icon, message)
        self.render_preview()
        tmp = self.run / "status.tmp"
        tmp.write_text(json.dumps({"state": state, "message": message, "pid": os.getpid(),
                                   "profile": profile}, ensure_ascii=False))
        os.replace(tmp, self.run / "status.json")
        self.schedule()

    def preview(self, text):
        self.partial = text
        self.render_preview()

    def render_preview(self):
        recording = self.state in {"arming", "recording", "finishing", "captured"}
        if recording and self.live and self.partial:
            label = panel_tail(self.partial)
            self.preview_item.set_label(textwrap.fill(self.partial[-200:], width=38))
            self.preview_item.show()
        else:
            label = {"arming": "准备", "recording": "录音", "finishing": "转写", "captured": "已识别"}.get(self.state, "")
            self.preview_item.hide()
        self.indicator.set_label(label, "")

    def deliver(self, text, done):
        stamp = self.history.add(text)
        if self.history_window is not None and self.history_window.get_visible():
            self.history_window.added(stamp, text)
        self.desktop.clipboard.paste(text, done)

    def show_history(self, _=None):
        if self.history_window is None:
            self.history_window = HistoryWindow(self.history)
        self.history_window.open()

    def toggle_preview(self, item):
        self.live = item.get_active()
        save_preferences(preview=self.live)
        self.render_preview()

    def toggle_autostart(self, item):
        set_autostart(item.get_active())

    def toggle_pause(self, item):
        if item.get_active():
            self.control.pause()
            self.desktop.clipboard.abort()
        else:
            self.reconnect(None)

    def reconnect(self, _):
        if self.pause_switch.get_active():
            self.pause_switch.set_active(False)
            return
        self.accounts.reset()
        self.voice.profile = profile_root()
        self.control.connect()
        self.desktop.clipboard.abort()

    def terminal(self, _):
        try:
            self.voice.open_terminal()
        except (RuntimeError, OSError) as e:
            self.status_item.set_label(str(e))

    def quit(self, menu_item=None):
        if self.running:
            self.retain_clipboard = menu_item is not None
            self.running = False
            self.control.pause()
            self.desktop.close()
            self.history.close()
            if self.history_window is not None:
                self.history_window.destroy()
            self.indicator.set_status(Indicator.IndicatorStatus.PASSIVE)
            (self.run / "status.json").unlink(missing_ok=True)
            self.quit_loop()
        return False


def main(show_history=False):
    ok, _ = Gtk.init_check()
    session = os.environ.get("XDG_SESSION_TYPE")
    if not ok or session == "wayland" or (not session and os.environ.get("WAYLAND_DISPLAY")):
        raise RuntimeError("请在 Linux 的 X11（Xorg）图形桌面中启动 Claude 语音输入")
    run = runtime_dir()
    app = Gio.Application(application_id="me.kokecacao.ClaudeDictate",
                          flags=Gio.ApplicationFlags.HANDLES_COMMAND_LINE)
    app.add_main_option("history", 0, GLib.OptionFlags.NONE, GLib.OptionArg.NONE, "打开听写历史", None)
    tray = None
    signals = []
    with (run / "lock").open("a") as lock:
        def launch(application, command):
            nonlocal tray
            if tray is None:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    print("Claude 语音输入已在顶栏运行")
                    return 0
                try:
                    tray = Tray(run, application.quit)
                except (RuntimeError, OSError) as error:
                    print(error, file=sys.stderr)
                    return 1
                application.hold()
                signals.extend(GLib.unix_signal_add(GLib.PRIORITY_DEFAULT, n, tray.quit)
                               for n in (signal.SIGTERM, signal.SIGINT))
            if command.get_options_dict().contains("history"):
                tray.show_history()
            return 0

        app.connect("command-line", launch)
        try:
            result = app.run(["claude-dictate"] + (["--history"] if show_history else []))
        finally:
            if tray and tray.running:
                tray.quit()
            for source in signals:
                if GLib.MainContext.default().find_source_by_id(source):
                    GLib.source_remove(source)
    if tray and tray.retain_clipboard:
        tray.desktop.clipboard.serve_restored_until_replaced()
    return result

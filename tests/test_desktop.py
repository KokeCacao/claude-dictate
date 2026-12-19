import os
import shutil
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from dictate.config import ROOT


class DesktopTests(unittest.TestCase):
    def test_wayland_with_xwayland_and_no_session_type_is_detected_before_startup(self):
        from dictate import app
        with patch.dict(os.environ, {"WAYLAND_DISPLAY": "wayland-0", "DISPLAY": ":1"}, clear=True), \
             patch.object(app.Gtk, "init_check", return_value=(True, [])), \
             patch.object(app, "runtime_dir", side_effect=AssertionError("started on XWayland")):
            with self.assertRaisesRegex(RuntimeError, "Xorg|X11"):
                app.main()

    @unittest.skipUnless(shutil.which("xvfb-run") and shutil.which("xdotool"), "Requires Xvfb and xdotool")
    def test_recording_indicator_history_and_installed_launcher(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, GDK_BACKEND="x11", XDG_SESSION_TYPE="x11", NO_AT_BRIDGE="1",
                       GIO_USE_VFS="local", XDG_CONFIG_HOME=directory + "/config",
                       XDG_DATA_HOME=directory + "/data", XDG_RUNTIME_DIR=directory,
                       CLAUDE_DICTATE_CLI="/usr/bin/true", CLAUDE_CONFIG_DIR=directory + "/profile",
                       CLAUDE_ACCOUNTS_DIR=directory + "/accounts")
            result = subprocess.run(["xvfb-run", "-a", "/usr/bin/dbus-run-session", "--", "/usr/bin/python3",
                                     str(ROOT / "tests/tray_checks.py")], env=env, capture_output=True,
                                    text=True, timeout=25)
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

    @unittest.skipUnless(shutil.which("xvfb-run") and shutil.which("xdotool"), "Requires Xvfb and xdotool")
    def test_x11_shortcuts_clipboard_formats_and_focus(self):
        env = dict(os.environ, GDK_BACKEND="x11", GTK_IM_MODULE="gtk-im-context-simple", NO_AT_BRIDGE="1",
                   GIO_USE_VFS="local")
        result = subprocess.run(["xvfb-run", "-a", "/usr/bin/dbus-run-session", "--", "/usr/bin/python3",
                                 str(ROOT / "tests/x11_checks.py")], env=env, capture_output=True, text=True,
                                timeout=30)
        self.assertEqual(result.returncode, 0, result.stderr + result.stdout)

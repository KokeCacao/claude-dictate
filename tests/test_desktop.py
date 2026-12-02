import os
import shutil
import subprocess
import tempfile
import unittest

from dictate.config import ROOT


class DesktopTests(unittest.TestCase):
    @unittest.skipUnless(shutil.which("xvfb-run") and shutil.which("xdotool"), "Requires Xvfb and xdotool")
    def test_recording_indicator_history_and_installed_launcher(self):
        with tempfile.TemporaryDirectory() as directory:
            env = dict(os.environ, GDK_BACKEND="x11", XDG_SESSION_TYPE="x11", NO_AT_BRIDGE="1",
                       GIO_USE_VFS="local", XDG_CONFIG_HOME=directory + "/config",
                       XDG_DATA_HOME=directory + "/data", XDG_RUNTIME_DIR=directory,
                       CLAUDE_DICTATE_CLI="/usr/bin/true", CLAUDE_CONFIG_DIR=directory + "/profile")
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

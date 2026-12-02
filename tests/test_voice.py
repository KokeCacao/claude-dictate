import json
import os
import socket
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from dictate.config import ROOT, profile_choices
from dictate.controller import Controller
from dictate.voice import VoiceSession, composer, screen_issue

RULE = "─" * 65


def screen(text="", footer="hold space to speak"):
    return f"❯ old transcript\n● Operation stopped by hook\n{RULE}\n❯\u00a0{text}\n{RULE}\n  {footer}\n"


class Session:
    def __init__(self):
        self.keys = []
        self.view = screen()
        self.result = None
        self.starts = 0

    def start(self):
        self.starts += 1
        self.view = screen()
        self.result = None

    def close(self):
        self.result = None

    def screen(self):
        return self.view

    def key(self, key):
        self.keys.append(key)

    def receive(self):
        r, self.result = self.result, None
        return r


class VoiceTests(unittest.TestCase):
    def test_opens_dedicated_tmux_session_in_the_available_desktop_terminal(self):
        session = VoiceSession()
        session.tmux = ['/usr/bin/tmux', '-S', '/a path/voice.sock', '-f', '/dev/null']
        attach = [*session.tmux, 'attach-session', '-t', 'voice']
        for name, switches in [('xdg-terminal-exec', []), ('x-terminal-emulator', ['-e']),
                               ('gnome-terminal', ['--']), ('konsole', ['-e']),
                               ('xfce4-terminal', ['--execute']), ('xterm', ['-e'])]:
            with self.subTest(name=name), tempfile.TemporaryDirectory() as tmp:
                terminal = Path(tmp) / name
                terminal.touch(mode=0o755)
                with patch.dict(os.environ, PATH=tmp), patch('dictate.voice.subprocess.Popen') as launch:
                    session.open_terminal()
                self.assertEqual(launch.call_args.args[0], [str(terminal), *switches, *attach])

    def test_no_terminal_launcher_shows_the_actual_attach_command(self):
        session = VoiceSession()
        session.tmux = ['tmux', '-S', '/a path/voice.sock']
        with patch.dict(os.environ, PATH='/nonexistent'), self.assertRaisesRegex(RuntimeError, 'attach-session'):
            session.open_terminal()

    def test_profile_discovery_skips_unreadable_siblings(self):
        with tempfile.TemporaryDirectory() as tmp:
            home = Path(tmp)
            default, other, locked = (home / (".claude" + suffix) for suffix in ("", "-work", "-locked"))
            for path in (default, other, locked):
                path.mkdir()
            (other / ".credentials.json").touch()
            locked.chmod(0)
            try:
                with patch.object(Path, "home", return_value=home), patch.dict(os.environ, CLAUDE_CONFIG_DIR=str(default)), patch("dictate.config.preferences", return_value={}):
                    self.assertEqual(profile_choices(), [default, other])
            finally:
                locked.chmod(0o700)

    def test_default_profile_preserves_claudes_implicit_bootstrap(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ):
            os.environ.pop("CLAUDE_CONFIG_DIR", None)
            session = VoiceSession(Path(tmp) / "work")
            with (patch("dictate.voice.runtime_dir", return_value=Path(tmp)),
                  patch("dictate.voice.profile_root", return_value=Path.home() / ".claude"),
                  patch("dictate.voice.claude_binary", return_value="/usr/bin/true"),
                  patch.object(session, "_run") as run):
                try:
                    session.start()
                    self.assertNotIn("CLAUDE_CONFIG_DIR", run.call_args.kwargs["env"])
                finally:
                    session.close()

    def test_composer_with_real_claude_layout(self):
        self.assertEqual(composer(screen('Try "write a test for <filepath>"')).text, "")
        self.assertEqual(composer(screen("Docker 容器▃", "● REC · tap to send")).text, "Docker 容器")
        self.assertEqual(composer(screen("Try again")).text, "Try again")
        self.assertIsNone(composer("Accessing workspace:\n ❯ No, exit\n   Yes, I trust this folder"))
        self.assertTrue(screen_issue("Yes, I trust this folder"))

    def test_hook_delivers_utf8_and_stops_even_on_receiver_failure(self):
        with tempfile.TemporaryDirectory() as directory, socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as receiver:
            dest = directory + "/socket"
            receiver.bind(dest)
            cmd = [sys.executable, str(ROOT / "dictate/hook.py"), dest]
            line = "/command 这句 Keep punctuation."
            def invoke():
                result = subprocess.run(cmd, input=json.dumps({"prompt": line}), text=True, capture_output=True,
                                        check=True, timeout=3)
                self.assertFalse(json.loads(result.stdout)["continue"])
            invoke()
            self.assertEqual(receiver.recv(1024).decode(), line)
            Path(dest).unlink()
            invoke()


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.now = 100
        self.session = Session()
        self.output = []
        self.previews = []
        def deliver(text, done):
            self.output.append(text)
            done(True, "")
        self.ctrl = Controller(self.session, lambda *_: None, self.previews.append, deliver, lambda: self.now)
        self.ctrl.connect()
        self.step()
        self.ctrl.press()

    def step(self, n=1):
        self.now += n
        self.ctrl.tick()

    def record(self):
        self.session.view = screen("Hello▃", "● REC · tap to send")
        self.step()
        self.assertEqual(self.ctrl.state, "recording")

    def test_release_before_mic_ready_stops_when_recording_begins(self):
        self.ctrl.release()
        self.session.view = screen("▁", "● REC · tap to send")
        self.step()
        self.assertEqual(self.session.keys, ["Space", "Space"])

    def test_short_final_draft_submitted_once(self):
        self.record()
        self.ctrl.release()
        self.session.view = screen("你好")
        self.step()
        self.step()
        self.step()
        self.assertEqual(self.session.keys, ["Space", "Space", "Enter"])
        self.session.result = "你好"
        self.step()
        self.assertEqual(self.output, ["你好"])

    def test_auto_stop_while_held(self):
        self.record()
        self.session.result = "到这里"
        self.step()
        self.assertEqual(self.ctrl.state, "captured")
        self.assertFalse(self.output)
        self.ctrl.release()
        self.assertEqual(self.output, ["到这里"])
        self.assertEqual(self.session.keys, ["Space"])

    def test_release_after_auto_stop_does_not_restart_microphone(self):
        self.record()
        self.session.view = screen("Hi.")
        self.ctrl.release()
        self.assertEqual(self.session.keys, ["Space"])
        self.step()
        self.assertEqual(self.session.keys, ["Space", "Enter"])

    def test_cancel_disarms_late_result(self):
        self.record()
        self.ctrl.cancel()
        self.session.result = "old generation"
        self.step()
        self.ctrl.release()
        self.assertFalse(self.output)
        self.assertEqual(self.session.starts, 2)

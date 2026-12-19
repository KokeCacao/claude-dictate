import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import Mock, call, patch

from dictate.accounts import AccountMonitor, signed_in
from dictate.config import fallback_profiles, profile_choices
from dictate.controller import Controller


class ProfileTests(unittest.TestCase):
    def test_named_profiles_are_discovered_but_need_explicit_approval(self):
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, HOME=tmp):
            home = Path(tmp)
            store = home / "accounts"
            primary = home / ".claude"
            backup = store / "profiles" / "second"
            backup.mkdir(parents=True)
            (backup / ".registered").touch()
            (backup.parent / "unregistered").mkdir()
            settings = {}
            with (patch.dict(os.environ, CLAUDE_ACCOUNTS_DIR=str(store), CLAUDE_CONFIG_DIR=str(primary)),
                  patch("dictate.config.preferences", return_value=settings)):
                self.assertEqual(profile_choices(), [primary, backup])
                self.assertEqual(fallback_profiles(), [])
                settings["fallback_profiles"] = [None, "relative", str(backup), str(backup)]
                self.assertEqual(fallback_profiles(), [backup])
                self.assertEqual(profile_choices(), [primary, backup])

    def test_cli_verifies_the_selected_profile_and_ignores_inconclusive_results(self):
        with (tempfile.TemporaryDirectory() as tmp, patch("dictate.accounts.claude_binary", return_value="/bin/claude"),
              patch("dictate.accounts.subprocess.run") as run):
            path = Path(tmp)
            valid = dict(loggedIn=True, authMethod="claude.ai", apiProvider="firstParty", configDirectory=tmp)
            run.return_value = subprocess.CompletedProcess([], 0, json.dumps(valid))
            self.assertIs(signed_in(path), True)
            self.assertEqual(run.call_args.args[0], ["/bin/claude", "auth", "status", "--json"])
            self.assertEqual(run.call_args.kwargs["env"].get("CLAUDE_CONFIG_DIR"), tmp)
            for fields in (dict(authMethod="apiKey"), dict(apiProvider="other"), dict(configDirectory="/wrong")):
                run.return_value.stdout = json.dumps({**valid, **fields})
                self.assertIsNone(signed_in(path))
            run.return_value = subprocess.CompletedProcess([], 1, '{"loggedIn": false}')
            self.assertIs(signed_in(path), False)
            run.return_value.stdout = "invalid JSON"
            self.assertIsNone(signed_in(path))
            run.side_effect = subprocess.TimeoutExpired("claude", 5)
            self.assertIsNone(signed_in(path))


class RecoveryTests(unittest.TestCase):
    def setUp(self):
        self.now = 0
        self.first = Path("/primary")
        self.other = Path("/backup")
        self.allowed = [self.other]
        self.auth = {self.first: False, self.other: True}
        self.session = Mock(profile=self.first)
        self.session.receive.return_value = None
        self.session.screen.return_value = self.screen()
        self.control = Controller(self.session, Mock(), Mock(), Mock(), clock=lambda: self.now)
        self.monitor = AccountMonitor(self.control, lambda check, done: done(check()), clock=lambda: self.now)
        for name, value in (("profile_root", self.first), ("fallback_profiles", self.allowed)):
            self.enter_patch(name, return_value=value)
        self.probe = self.enter_patch("signed_in", side_effect=self.auth.get)
        self.control.connect()

    def enter_patch(self, name, **kwargs):
        p = patch("dictate.accounts." + name, **kwargs)
        self.addCleanup(p.stop)
        return p.start()

    @staticmethod
    def screen(footer="hold space to speak", text=""):
        return f"──────\n❯ {text}\n──────\n{footer}"

    def step(self, seconds=1):
        self.now += seconds
        self.control.tick()
        self.monitor.poll()

    def test_expired_with_prompt_on_startup_falls_back_and_keeps_preference(self):
        self.session.screen.return_value = self.screen("⚠ Not logged in · run /login")
        self.step()
        self.assertEqual(self.control.state, "starting")
        self.assertEqual(self.session.profile, self.other)
        self.session.screen.return_value = self.screen()
        self.step()
        self.assertEqual(self.control.state, "ready")
        self.auth[self.first] = True
        self.step(301)
        self.assertEqual(self.session.profile, self.other)
        self.assertEqual(self.session.start.call_count, 2)

    def test_idle_status_detects_silent_expiry_but_not_a_timeout(self):
        self.auth[self.first] = None
        self.step()
        self.assertEqual(self.control.state, "ready")
        self.step(299)
        self.assertEqual(self.probe.call_args_list, [call(self.first)])
        self.auth[self.first] = False
        self.step()
        self.assertEqual(self.session.profile, self.other)

    def test_all_expired_waits_for_external_login_without_restarting(self):
        self.auth[self.other] = False
        self.step()
        self.assertEqual(self.control.state, "login")
        self.auth[self.first] = True
        self.step(59)
        self.session.start.assert_called_once()
        self.assertEqual(self.probe.call_count, 2)
        self.step()
        self.step()
        self.assertEqual(self.control.state, "ready")
        self.assertEqual(self.session.start.call_count, 2)
        self.assertEqual(self.session.profile, self.first)

    def test_bad_tui_after_successful_probe_does_not_cycle(self):
        self.auth[self.first] = True
        self.session.screen.return_value = "Login expired"
        for _ in range(12):
            self.step()
        self.assertEqual(self.session.start.call_count, 3)
        self.assertEqual(self.control.state, "login")

    def test_trust_and_microphone_prompts_do_not_switch_profiles(self):
        for screen in ("Yes, I trust this folder", "No recording device", "Voice connection failed"):
            self.session.screen.return_value = screen
            self.step()
            self.assertEqual(self.control.state, "setup")
        self.probe.assert_not_called()
        self.session.start.assert_called_once()

    def test_press_checks_login_before_sending_space_and_respects_allowlist(self):
        self.control.tick()
        self.allowed.clear()
        self.session.screen.return_value = self.screen("Please run /login")
        self.control.press()
        self.monitor.poll()
        self.session.key.assert_not_called()
        self.probe.assert_called_once_with(self.first)
        self.assertEqual(self.control.state, "login")

    def test_draft_and_history_cannot_trigger_switch_or_replay_on_expiry(self):
        self.control.tick()
        self.control.press()
        self.session.screen.return_value = "Not logged in\n" + self.screen("● REC · tap to send", "login expired")
        self.step()
        self.assertEqual(self.control.state, "recording")
        self.probe.assert_not_called()
        self.session.screen.return_value = self.screen("⚠ Not logged in", "partial words")
        self.step()
        self.control.release()
        self.assertEqual(self.session.profile, self.other)
        self.assertEqual(self.session.key.call_args_list, [call("Space"), call("Escape")])
        self.control.deliver.assert_not_called()
        self.assertFalse(self.control.held)

    def test_pending_results_cannot_interrupt_recording_pause_or_manual_reconnect(self):
        for action in (self.control.press, self.control.pause, self.control.connect):
            with self.subTest(action=action.__name__):
                self.control.connect()
                self.monitor.submit = Mock()
                self.step()
                check, done = self.monitor.submit.call_args.args
                action()
                state = self.control.state
                done(check())
                self.assertEqual(self.control.state, state)
                self.assertEqual(self.session.profile, self.first)

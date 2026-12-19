"""Check Claude Code logins without reading or copying its credentials."""
import json
import os
import subprocess
import time
from pathlib import Path

from .config import WORKSPACE, claude_binary, fallback_profiles, profile_root

IDLE_CHECK_SECONDS = 300
LOGIN_RETRY_SECONDS = 60


def claude_env(cli, profile):
    """Probe and start the CLI with the same profile and bootstrap file."""
    env = os.environ.copy()
    for key in ("TMUX", "TMUX_PANE", "CLAUDECODE"):
        env.pop(key, None)
    # Explicitly setting the default path changes which bootstrap file Claude reads.
    if profile != Path.home() / ".claude":
        env["CLAUDE_CONFIG_DIR"] = str(profile)
    elif env.get("CLAUDE_CONFIG_DIR") != str(profile):
        env.pop("CLAUDE_CONFIG_DIR", None)
    env["PATH"] = str(Path(cli).parent) + os.pathsep + env.get("PATH", os.defpath)
    return env


def signed_in(profile):
    """True for a verified Claude.ai login, False for logout, None if inconclusive."""
    try:
        if not profile.is_dir():
            return False
        cli = claude_binary()
        result = subprocess.run(
            [cli, "auth", "status", "--json"], cwd=WORKSPACE, env=claude_env(cli, profile),
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, timeout=5)
        data = json.loads(result.stdout)
        if not isinstance(data, dict):
            return None
        directory = data.get("configDirectory")
        if directory is not None and Path(directory).resolve() != profile.resolve():
            return None
        if data.get("loggedIn") is False:
            return False
        if (result.returncode == 0 and data.get("loggedIn") is True
                and data.get("authMethod") == "claude.ai" and data.get("apiProvider") == "firstParty"):
            return True
    except (OSError, RuntimeError, TypeError, ValueError, subprocess.TimeoutExpired):
        pass
    return None


def choose_profile(current, alternatives, expired, recent):
    if not expired:
        # A slow CLI or an unfamiliar status format must not evict a working session.
        if signed_in(current) is not False:
            return current
    elif current not in recent and signed_in(current) is True:
        # The user may already have renewed this login in another terminal.
        return current
    for path in alternatives:
        if path != current and path not in recent and signed_in(path) is True:
            return path
    return None


class AccountMonitor:
    """Check in the background. Only the desktop thread may replace a session."""
    def __init__(self, control, submit, clock=time.monotonic):
        self.control = control
        self.submit = submit
        self.clock = clock
        self.busy = False
        self.reset()

    def reset(self):
        self.checked = None
        self.next_check = 0
        self.retry_after = {}

    def poll(self):
        control = self.control
        if self.busy or control.state not in {"ready", "login"}:
            return
        now = self.clock()
        key = (control.generation, control.state)
        if self.checked == key and now < self.next_check:
            return
        current = control.session.profile
        expired = control.state == "login"
        alternatives = list(dict.fromkeys([profile_root(), *fallback_profiles()]))
        recent = {p for p, deadline in self.retry_after.items() if deadline > now}
        self.checked = key
        self.next_check = now + (LOGIN_RETRY_SECONDS if expired else IDLE_CHECK_SECONDS)
        self.busy = True

        def finished(target):
            self.busy = False
            if self.checked != key or key != (control.generation, control.state):
                # Recording, paused, or the user has changed accounts since the probe.
                self.checked = None
                return
            if target is None:
                control.require_login()
                self.checked = (control.generation, "login")
                self.next_check = self.clock() + LOGIN_RETRY_SECONDS
            elif expired or target != current:
                # If the CLI reports success but the TUI still rejects this login,
                # give the other profiles a turn instead of bouncing between them.
                self.retry_after[target] = self.clock() + LOGIN_RETRY_SECONDS
                control.session.profile = target
                control.connect(f"正在重新连接 Claude（{target.name}）")

        self.submit(lambda: choose_profile(current, alternatives, expired, recent), finished)

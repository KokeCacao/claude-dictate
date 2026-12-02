"""Drive a dedicated Claude Code TUI. Its submit hook returns final text via IPC."""
import json
import os
import re
import shlex
import shutil
import socket
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import NamedTuple

from .config import ROOT, WORKSPACE, claude_binary, profile_root, runtime_dir

RULE = re.compile(r"^[─━╌┄╴╶]{5}")
PROMPT = re.compile(r"^\s*[❯›>]\s?(.*)$")
METER = "▁▂▃▄▅▆▇█"
PLACEHOLDER = re.compile(r'^Try [“"].+[”"]$')


class Composer(NamedTuple):
    text: str
    footer: str

    @property
    def recording(self):
        footer = self.footer.lower()
        return "tap to send" in footer or "● rec" in footer or "listening…" in footer


def composer(screen):
    """Read the bottom bordered prompt only, excluding conversation, menus and hints."""
    lines = screen.splitlines()
    for i in range(len(lines) - 1, 0, -1):
        match = PROMPT.match(lines[i])
        if not match or not RULE.match(lines[i - 1].strip()):
            continue
        content = [match.group(1).rstrip()]
        for j in range(i + 1, len(lines)):
            if RULE.match(lines[j].strip()):
                footer = "\n".join(lines[j + 1:]).strip()
                text = "\n".join(content).strip()
                if "tap to send" in footer.lower() or "● rec" in footer.lower():
                    text = text.rstrip(METER).rstrip()
                if PLACEHOLDER.fullmatch(text):
                    text = ""
                return Composer(text, footer)
            content.append(lines[j].removeprefix("  ").rstrip())
    return None


def screen_issue(screen):
    s = screen.lower()
    for phrases, message in (
        (("is this a project you created", "yes, i trust this folder", "trust this workspace"), "请从顶栏打开 Claude 终端，确认听写工作目录"),
        (("choose the text style", "choose the theme", "select a login method", "let’s get started", "let's get started"), "请从顶栏打开 Claude 终端，完成首次设置"),
        (("please run /login", "not logged in", "voice mode needs a claude.ai account", "needs a claude subscription", "voice isn't available"), "请在 Claude Code 登录支持 /voice 的账号，再重新连接"),
        (("no audio detected", "lost the microphone", "no recording device", "couldn't open a microphone", "microphone access is denied"), "麦克风无法录音，请检查系统输入设备"),
        (("voice connection failed", "voice stream error", "voice recording failed", "dictation error:", "voice mode needs sox"), "Claude 语音连接或录音失败，请查看 Claude 终端"),
    ):
        if any(phrase in s for phrase in phrases):
            return message
    return ""


class VoiceSession:
    def __init__(self, workspace=WORKSPACE):
        self.workspace = Path(workspace)
        self.temp = None
        self.receiver = None
        self.tmux = []

    def start(self):
        self.close()
        cli = claude_binary()
        tmux = shutil.which("tmux")
        if not tmux:
            raise RuntimeError("找不到 tmux")
        self.workspace.mkdir(parents=True, mode=0o700, exist_ok=True)
        self.temp = tempfile.TemporaryDirectory(prefix="s-", dir=runtime_dir())
        p = Path(self.temp.name)
        self.tmux = [tmux, "-S", str(p / "tmux"), "-f", "/dev/null"]
        try:
            self.receiver = socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM)
            self.receiver.setblocking(False)
            sock_path = str(p / "text")
            self.receiver.bind(sock_path)
            command = shlex.join([sys.executable, str(ROOT / "dictate/hook.py"), sock_path])
            settings = {
                "voice": {"enabled": True, "mode": "tap"},
                "model": "haiku", "tui": "default", "disableAllHooks": False,
                "hooks": {"UserPromptSubmit": [{"hooks": [{
                    "type": "command", "command": command, "onFailure": "block",
                }]}]},
            }
            # Respect the user's existing dictation language without loading unrelated hooks.
            config = profile_root()
            try:
                language = json.loads((config / "settings.json").read_text()).get("language")
                if isinstance(language, str):
                    settings["language"] = language
            except (OSError, ValueError, AttributeError):
                pass
            path = p / "settings.json"
            path.write_text(json.dumps(settings, ensure_ascii=False))
            env = os.environ.copy()
            env.pop("TMUX", None)
            env.pop("TMUX_PANE", None)
            env.pop("CLAUDECODE", None)
            # The CLI uses a different bootstrap file when its default directory
            # is explicitly set. Preserve the normal login and first-run state.
            if config != Path.home() / ".claude":
                env["CLAUDE_CONFIG_DIR"] = str(config)
            elif env.get("CLAUDE_CONFIG_DIR") != str(config):
                env.pop("CLAUDE_CONFIG_DIR", None)
            env["PATH"] = str(Path(cli).parent) + os.pathsep + env.get("PATH", os.defpath)
            self._run("new-session", "-d", "-s", "voice", "-x", "112", "-y", "36",
                      "-c", str(self.workspace), cli, "--settings", str(path),
                      "--setting-sources", "", "--strict-mcp-config", "--tools", "",
                      "--no-chrome", env=env)
        except Exception:
            self.close()
            raise

    def _run(self, *args, env=None):
        if not self.tmux:
            raise RuntimeError("Claude 听写会话已关闭")
        try:
            p = subprocess.run([*self.tmux, *args], stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                               text=True, timeout=2, env=env)
        except (OSError, subprocess.TimeoutExpired) as error:
            raise RuntimeError("无法连接听写终端") from error
        if p.returncode:
            raise RuntimeError("Claude 听写终端已关闭，请重新连接")
        return p.stdout

    def key(self, key):
        self._run("send-keys", "-t", "voice:0.0", key)

    def screen(self):
        return self._run("capture-pane", "-p", "-t", "voice:0.0")

    def receive(self):
        if not self.receiver:
            return None
        try:
            return self.receiver.recv(220_000).decode("utf-8")
        except BlockingIOError:
            return None

    def open_terminal(self):
        if not self.tmux:
            raise RuntimeError("请先重新连接 Claude")
        attach = [*self.tmux, "attach-session", "-t", "voice"]
        launchers = (
            ("xdg-terminal-exec",),
            ("x-terminal-emulator", "-e"),
            ("gnome-terminal", "--"),
            ("ptyxis", "--"),
            ("kgx", "--"),
            ("konsole", "-e"),
            ("xfce4-terminal", "--execute"),
            ("mate-terminal", "--"),
            ("kitty",),
            ("alacritty", "-e"),
            ("xterm", "-e"),
        )
        for name, *args in launchers:
            executable = shutil.which(name)
            if executable:
                subprocess.Popen([executable, *args, *attach], start_new_session=True)
                return
        raise RuntimeError("请在桌面终端中运行 " + shlex.join(attach))

    def close(self):
        if self.tmux:
            try:
                self._run("kill-server")
            except RuntimeError:
                pass
        self.tmux = []
        if self.receiver:
            self.receiver.close()
            self.receiver = None
        if self.temp:
            self.temp.cleanup()
            self.temp = None

import json
import os
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ENTRY = ROOT / "claude-dictate"
CONFIG = Path(os.environ.get("XDG_CONFIG_HOME", Path.home() / ".config")) / "claude-dictate"
DATA = Path(os.environ.get("XDG_DATA_HOME", Path.home() / ".local/share"))
WORKSPACE = DATA / "claude-dictate" / "workspace"
AUTOSTART = CONFIG.parent / "autostart" / "claude-dictate.desktop"


def runtime_dir():
    path = Path(os.environ.get("XDG_RUNTIME_DIR", f"/run/user/{os.getuid()}")) / "claude-dictate"
    path.mkdir(mode=0o700, exist_ok=True)
    if path.is_symlink() or path.stat().st_uid != os.getuid() or path.stat().st_mode & 0o077:
        raise RuntimeError(f"需要仅当前用户可访问的目录 {path}")
    return path


def preferences():
    try:
        data = json.loads((CONFIG / "settings.json").read_text())
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def save_preferences(**changes):
    import tempfile
    CONFIG.mkdir(parents=True, mode=0o700, exist_ok=True)
    prefs = preferences()
    prefs.update(changes)
    with tempfile.NamedTemporaryFile(mode="w", dir=CONFIG, delete=False) as out:
        json.dump(prefs, out, ensure_ascii=False, indent=2)
        out.write("\n")
    os.replace(out.name, CONFIG / "settings.json")


def profile_root():
    chosen = preferences().get("profile") or os.environ.get("CLAUDE_CONFIG_DIR")
    return Path(chosen).expanduser() if chosen else Path.home() / ".claude"


def fallback_profiles():
    """Only profiles explicitly approved for online dictation may be tried."""
    paths = preferences().get("fallback_profiles", [])
    if not isinstance(paths, list):
        return []
    return list(dict.fromkeys(Path(p) for p in paths if isinstance(p, str) and os.path.isabs(p)))


def profile_choices():
    """Discover sibling profiles and named accounts without opening credentials."""
    default = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude")
    roots = [default, profile_root(), *fallback_profiles()]
    pattern = ".claude*" if default.parent == Path.home() else "*"
    for candidate in sorted(default.parent.glob(pattern)):
        try:
            if (candidate / ".credentials.json").is_file():
                roots.append(candidate)
        except OSError:
            continue
    accounts = Path(os.environ.get("CLAUDE_ACCOUNTS_DIR") or Path.home() / ".local/share/claude-accounts")
    try:
        roots.extend(marker.parent for marker in sorted((accounts / "profiles").glob("*/.registered"))
                     if marker.is_file())
    except OSError:
        pass
    return list(dict.fromkeys(roots))


def claude_binary():
    for candidate in (os.environ.get("CLAUDE_DICTATE_CLI"), preferences().get("claude"),
                      shutil.which("claude"), Path.home() / ".local/bin/claude"):
        if candidate and os.access(candidate, os.X_OK) and Path(candidate).is_file():
            return str(Path(candidate).absolute())
    raise RuntimeError("找不到 claude。请在能运行 claude 的终端重新执行 ./install.sh")


def desktop_entry(show_history=False):
    # Desktop Entry Exec strings use double quoting; literal percent is %%.
    path = str(ENTRY).replace("%", "%%")
    for char in ('\\', '"', '`', '$'):
        path = path.replace(char, '\\' + char)
    path = path.replace('\\', '\\\\')
    args = " --history" if show_history else ""
    return ('[Desktop Entry]\nType=Application\nName=Claude Dictate\n'
            'Name[zh_CN]=Claude 语音输入\nComment=Hold right Ctrl to dictate with Claude Code\n'
            f'Exec="{path}"{args}\nIcon=audio-input-microphone\nTerminal=false\n'
            'Categories=Utility;Accessibility;\nX-GNOME-Autostart-enabled=true\n')


def set_autostart(enabled):
    if enabled:
        AUTOSTART.parent.mkdir(parents=True, exist_ok=True)
        AUTOSTART.write_text(desktop_entry())
    else:
        AUTOSTART.unlink(missing_ok=True)


def install():
    executable = claude_binary()
    save_preferences(claude=executable)
    path = DATA / "applications/claude-dictate.desktop"
    path.parent.mkdir(parents=True, exist_ok=True)
    first = not path.exists()
    path.write_text(desktop_entry(show_history=True))
    if first or AUTOSTART.exists():
        set_autostart(True)
    print(f"已安装 {path}\n启动 {ENTRY}")

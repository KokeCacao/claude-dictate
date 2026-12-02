# Install Claude Dictate on Ubuntu

**English** · [简体中文](INSTALL.zh-CN.md)

Use these steps on the desktop where you want to dictate. Installation is complete when the microphone appears in the top bar and you can speak a sentence into an empty text field.

## 1. Check the desktop and Claude Code

Open a terminal in the user’s graphical session and run the following commands.

```sh
uname -s
printf 'desktop=%s session=%s display=%s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE" "$DISPLAY"
command -v claude
claude --version
```

The supported target is **Ubuntu GNOME on Xorg** (`session=x11`). You’ll need a microphone, GNOME’s Ubuntu AppIndicators extension, and access to `/voice` in Claude Code. If you’re using SSH or a container, run the final launch and dictation check in the actual desktop session. To switch from Wayland, save your work, log out, and choose **Ubuntu on Xorg** from the gear menu on the login screen.

If Claude Code is missing, follow its official installation instructions. Sign in to a Claude.ai account in the interactive CLI using `/login` if needed. If voice is disabled, enter `/voice` and follow the microphone check. Claude Code manages the credentials. The Claude Dictate installer only needs the path to the executable. [Claude Code setup](https://code.claude.com/docs/en/setup) · [Voice dictation requirements](https://code.claude.com/docs/en/voice-dictation)

## 2. Install the dependencies and the app

Install any missing system packages. Only the package installation requires `sudo`.

```sh
sudo apt install git build-essential pkg-config libx11-dev libxi-dev libxtst-dev libxres-dev libglib2.0-dev \
  python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 gnome-shell-extension-appindicator \
  tmux gnome-terminal alsa-utils
```

If you already have a permanent checkout, open its directory. For a fresh installation, use the following commands. If the target directory already exists, inspect it before using it.

```sh
mkdir -p "$HOME/.local/opt"
git clone https://github.com/KokeCacao/claude-dictate.git "$HOME/.local/opt/claude-dictate"
cd "$HOME/.local/opt/claude-dictate"
```

```sh
./install.sh
```

The installer uses `/usr/bin/python3`, builds the X11 helper, and adds an app menu entry for the current user. This entry points to the checkout, so keep the directory. If `claude` is available only in a particular terminal environment, run the installer there. If you move the checkout later, rerun the installer from its new location.

## 3. Launch and try a sentence

Open **Claude Dictate** from the Ubuntu app menu (**Claude 语音输入** in a Chinese locale). From a terminal in the graphical session, you can also run `gtk-launch claude-dictate`. If `gtk-launch` is unavailable, run `./claude-dictate` in a desktop terminal, leave it running, and use a second terminal to check the status.

```sh
./claude-dictate --status
```

| `state` | What to do |
| --- | --- |
| `starting` | Give Claude a few seconds to start, then check again. |
| `setup` | In the tray menu, choose **打开 Claude 听写终端** (open the Claude dictation terminal). Follow the prompt to trust the dedicated workspace or sign in. Choose **重新连接 Claude** (reconnect) if needed. |
| `ready` | Try a sentence. If the `message` field reports a device or session problem, follow its instructions first. |
| `off` | Start the app from the Ubuntu app menu. |
| `paused` | Uncheck **暂停听写** (pause dictation) in the tray menu. |
| `error` | Read `message`, inspect the Claude dictation terminal, and reconnect after resolving the issue. |

**Try it in a blank note.** Focus the text field, hold **Right Ctrl** on its own, and wait for **录音** (recording) in the top bar. Say a short sentence, then release the key. The finished sentence should appear at the cursor. Open **听写历史** (dictation history) from the microphone menu to find it there as well. If you’re installing for someone, they can do this last microphone check themselves.

If the tray icon is missing, check that the **Ubuntu AppIndicators** extension is enabled. If no audio is captured, check the input device under **Settings → Sound** and look for `/voice` messages in the Claude dictation terminal.

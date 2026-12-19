# Install Claude Dictate

**English** · [简体中文](INSTALL.zh-CN.md)

Choose the desktop where the words should appear. If you’re installing for someone over SSH, in a container, or through WSL, use the operating system of their graphical desktop.

| Desktop | Which project to install |
| --- | --- |
| **Windows 10 or 11** | Follow the [original Windows project by android6](https://github.com/android6/claude-dictate). Its AutoHotkey v2 app uses **Ctrl+Space** to start and stop. Choose this route for dictation into Windows apps, including when the installation agent runs in WSL. |
| **macOS 26 or later** | Follow the [macOS project by maximcdq](https://github.com/maximcdq/claude-dictate-mac). It brings Claude Code’s `/voice` to Mac apps with **Fn** as the default hold-to-talk key and supports Apple silicon and Intel. |
| **Earlier macOS** | For system-wide voice typing, enable Apple’s built-in **Dictation** in Keyboard settings. This option uses Apple’s speech recognition. [Apple’s Dictation guide](https://support.apple.com/en-us/guide/mac-help/mh40584/mac) |
| **Linux with an X11 desktop** | Continue below for **Right Ctrl** dictation. The installer includes package commands for Debian/Ubuntu, Fedora and Arch Linux families. |

## 1. Check the Linux session and microphone

Check the following in a terminal on the target desktop.

```sh
cat /etc/os-release
printf 'desktop=%s session=%s display=%s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE" "$DISPLAY"
command -v claude
claude --version
```

The global shortcut and paste need a local **X11 (Xorg)** session with a display. If the session is Wayland, save your work and choose an X11 session at login. Some distributions offer an “Xorg” entry for the current desktop. On systems that ship only Wayland for that desktop, an X11-capable desktop such as Xfce is another option. XWayland alone cannot deliver the shortcut across native Wayland apps.

For the microphone menu, use a panel with AppIndicator/StatusNotifier support. On GNOME, enable the [AppIndicator extension](https://extensions.gnome.org/extension/615/appindicator-support/). On Xfce, add **Status Tray Plugin** to the panel. On Plasma, enable **System Tray**. Panels differ in how much live preview text they display.

You’ll need a local microphone, internet access, and Claude Code signed in to a Claude.ai account. If the CLI is missing, follow its setup guide. Open `claude`, use `/login` if prompted, and try recording a phrase with `/voice` before continuing. Claude Code handles the account credentials. [Claude Code setup](https://code.claude.com/docs/en/setup) · [Voice requirements](https://code.claude.com/docs/en/voice-dictation)

## 2. Install the Linux app

Use an existing permanent checkout, or install Git with your system package manager and clone the project.

```sh
mkdir -p "$HOME/.local/opt"
git clone https://github.com/KokeCacao/claude-dictate.git "$HOME/.local/opt/claude-dictate"
cd "$HOME/.local/opt/claude-dictate"
./install.sh --print-deps
```

Run the package command it prints. It selects `apt` on Debian/Ubuntu and derivatives such as Linux Mint, `dnf` on Fedora, or `pacman` on Arch and its derivatives. If you downloaded the [ZIP](https://github.com/KokeCacao/claude-dictate/archive/refs/heads/master.zip), extract it to a permanent directory, open it in a terminal, and start with `./install.sh --print-deps`.

**Other distributions** can install equivalent packages with their own package manager. Building requires a C compiler, Make, and `pkg-config` modules `x11 xi xtst xres glib-2.0`. Running requires the system Python 3 (tested with 3.10 and later) at `/usr/bin/python3` with PyGObject, GTK 3, GdkX11 and AyatanaAppIndicator3 (or AppIndicator3), plus tmux and a graphical terminal. The package commands include `xterm` as a fallback terminal and ALSA’s `arecord` as a fallback for microphone capture.

With dependencies installed, run the installer **as your desktop user**.

```sh
./install.sh
```

It builds the X11 helper, adds a user app-menu entry and enables startup at login on the first install. Keep the checkout in place. If you move it, rerun the installer at its new location. If `claude` is available only in a particular terminal environment, run the installer there.

## 3. Try a sentence

Launch **Claude Dictate** (**Claude 语音输入** in a Chinese locale) from the app menu, or run `./claude-dictate` in a graphical terminal. In a second terminal, check the state.

```sh
./claude-dictate --status
```

| State | What to do |
| --- | --- |
| `starting` | Give Claude a few seconds to start, then check again. |
| `login` | Sign in to the preferred profile or an approved backup in Claude Code. Dictation reconnects automatically within about a minute. |
| `setup` | In the microphone menu choose **打开 Claude 听写终端** (open the dictation terminal). Follow the prompt to trust the workspace or sign in. Choose **重新连接 Claude** (reconnect) if needed. |
| `ready` | Focus a blank note and try the shortcut. |
| `paused` / `off` | Uncheck **暂停听写** (pause dictation) in the menu, or start the app if it is off. |
| `error` | Read the `message` field, check the dictation terminal, and reconnect after resolving the issue. |

To enable automatic switching, check backup profiles under **Claude 账号** in the microphone menu. Claude Dictate discovers sibling profiles and accounts registered under `~/.local/share/claude-accounts/profiles/`. It also respects `CLAUDE_ACCOUNTS_DIR`. Each new profile may ask you to confirm the dictation workspace once. The app checks `claude auth status --json` and leaves credential management to Claude Code.

Hold **Right Ctrl** on its own, wait for the recording indicator, say a short sentence and release. Check that the sentence appears at the cursor. Open **听写历史** (dictation history) from the microphone menu to find it again. When installing for someone else, leave this microphone check to the person at the keyboard.

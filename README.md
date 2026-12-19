# <img src="docs/media/logo.svg" width="36" height="36" alt=""> Claude Dictate

**English** · [简体中文](README.zh-CN.md)

**Hold Right Ctrl to speak. Release it to type.** Claude Dictate brings Claude Code’s voice input to the app you’re already using on your Linux X11 desktop. Dictate a chat reply, add a line to your meeting notes, or give your terminal agent its next task.

[![Looping demo of Right Ctrl dictation. The top bar previews speech, the complete sentence appears in a note on release, and the same sentence can be copied from history.](docs/media/dictation.webp)](https://kokecacao.github.io/claude-dictate/media/claude-dictate.mp4)

[Watch the full demo with sound · 21 seconds](https://kokecacao.github.io/claude-dictate/media/claude-dictate.mp4) · [Install with your agent](#install-with-your-agent)

## From voice to cursor

1. Click where you want the words to go. Hold **Right Ctrl** on its own. When the top bar shows **录音** (recording), start speaking. You’ll see a live preview there as you talk.
2. Release **Right Ctrl**. The finished sentence appears in whichever field has focus when the transcript arrives. You can even click a different window while you’re speaking.
3. Edit the text or press **Enter** when you’re ready to send it. To discard a take while recording, press **Esc**.

Shortcuts such as **Ctrl+C** still work. If you copied a link or an image before dictating, it’s still there the next time you paste.

## Find that sentence again

Click the microphone in the top bar and choose **听写历史** (dictation history). Claude Dictate saves each finished transcript before pasting it, so you can recover a line even if an app missed the paste. Select an entry and click **复制全文** (copy full text). The screenshot shows the actual window with sample entries.

<img src="docs/media/history.png" alt="Dictation history showing three sample entries, the full text of the selected entry, and the copy button" width="605">

Claude transcribes your speech online using the language in your selected Claude Code profile. Claude Dictate stores your text history locally in `~/.local/share/claude-dictate/history.sqlite3` and respects `XDG_DATA_HOME`.

## Switch accounts when a login expires

If you have multiple profiles, open **Claude 账号** (Claude accounts) in the microphone menu. Its title shows the active profile. Choose your preferred profile, then check any backups under **登录失效时允许切换到**. Backups are off by default. Choose only accounts you want to use for online transcription.

When a login expires, Claude Dictate checks your preferred profile and approved backups. Your preference stays saved. If all logins expire, the app checks once a minute and reconnects after you sign back in to one of them. If recording was interrupted, wait until the microphone is ready and dictate again. Choose **重新连接 Claude** to retry your preferred profile immediately.

## Install with your agent

Use one link on any of these desktops. Your agent can pick the right installer.

| Your desktop | Get Claude Dictate |
| --- | --- |
| **Linux · X11** | Use this project on Debian, Ubuntu, Fedora or Arch. Hold **Right Ctrl** to dictate. [Linux installation guide](INSTALL.md) |
| **Windows 10 / 11** | The original AutoHotkey app uses **Ctrl+Space**. [android6/claude-dictate](https://github.com/android6/claude-dictate) |
| **macOS 26+** | Hold **Fn** with the Mac version. [maximcdq/claude-dictate-mac](https://github.com/maximcdq/claude-dictate-mac) |

Copy this message to an agent that can run commands on your computer.

```text
Please install Claude Dictate on this computer. Read INSTALL.md at the link below. Identify the desktop OS and follow the matching project’s instructions. On Linux, check the display session and distribution before installing dependencies. Start the app and help me dictate my first sentence.

https://github.com/KokeCacao/claude-dictate
```

<details>
<summary><strong>Install Linux manually or download the ZIP</strong></summary>

You’ll need an X11 session, a microphone, and a Claude.ai account signed in to Claude Code with working `/voice`. Clone the project to a directory you’ll keep or [download the ZIP](https://github.com/KokeCacao/claude-dictate/archive/refs/heads/master.zip).

```sh
mkdir -p "$HOME/.local/opt"
git clone https://github.com/KokeCacao/claude-dictate.git "$HOME/.local/opt/claude-dictate"
cd "$HOME/.local/opt/claude-dictate"
./install.sh --print-deps
```

Run the printed `apt`, `dnf` or `pacman` command, then install and launch as your desktop user.

```sh
./install.sh
./claude-dictate
```

The installer adds an app-menu entry and enables startup at login. If you move the checkout, rerun the installer. Other Linux distributions, tray setup, Wayland session choices and earlier macOS releases are covered in the [installation guide](INSTALL.md).

</details>

<details>
<summary><strong>Under the hood and running the tests</strong></summary>

A dedicated tmux session runs Claude Code in voice mode. The top bar reads the live preview from its input field. When the transcript is ready, a `UserPromptSubmit` hook returns the text over a private Unix socket and stops that submission. The X11 helper pastes with **Ctrl+V** in regular apps and **Ctrl+Shift+V** in terminals that bind that shortcut to paste. It preserves readable clipboard formats and gives priority to anything you copy during dictation.

Run `./claude-dictate --status` from the project directory to check the current state and active profile. The tray menu lets you pause dictation, reconnect to Claude, or toggle startup at login.

Install Xvfb (including `xvfb-run`), `xauth`, `xdotool` and `dbus-run-session`, then run `make check`. The installer and X11 integration tests have run on Ubuntu 22.04.5, Debian 13, Fedora 44 and Arch Linux. The original desktop setup used Ubuntu GNOME 42 and Claude Code 2.1.310.

The tests cover short phrases, cancellation, automatic stops, focus changes, terminal paste, clipboard formats and concurrent updates, and history. The X11 tests run in an isolated Xvfb display.

</details>

Inspired by the original [android6/claude-dictate](https://github.com/android6/claude-dictate). The upstream license is included in [LICENSE.upstream](LICENSE.upstream).

# <img src="docs/media/logo.svg" width="36" height="36" alt=""> Claude Dictate

**English** · [简体中文](README.zh-CN.md)

**Hold Right Ctrl to speak. Release it to type.** Claude Dictate brings Claude Code’s voice input to the app you’re already using on Ubuntu. Dictate a chat reply, add a line to your meeting notes, or give your terminal agent its next task.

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

## Install with your agent

You’ll need **Ubuntu GNOME on Xorg (X11)**, a microphone, and a signed-in Claude Code account with working `/voice`. Tested on Ubuntu 22.04.5 with GNOME 42 and Claude Code 2.1.310.

Copy this message to an agent that can run commands on your desktop computer.

```text
Please install and start Claude Dictate on my Linux desktop. Follow INSTALL.md in this repository to check my environment, install the dependencies and app, verify its status, and walk me through my first dictation. Let me know when I need to sign in or use the microphone.

https://github.com/KokeCacao/claude-dictate
```

<details>
<summary><strong>Install it yourself or download the ZIP</strong></summary>

In a terminal on your GNOME desktop, check that `echo "$XDG_SESSION_TYPE"` prints `x11` and `claude --version` works. Install the Ubuntu dependencies, then clone the project to a directory you’ll keep.

```sh
sudo apt install git build-essential pkg-config libx11-dev libxi-dev libxtst-dev libxres-dev libglib2.0-dev \
  python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 gnome-shell-extension-appindicator \
  tmux gnome-terminal alsa-utils

mkdir -p "$HOME/.local/opt"
git clone https://github.com/KokeCacao/claude-dictate.git "$HOME/.local/opt/claude-dictate"
cd "$HOME/.local/opt/claude-dictate"
./install.sh
./claude-dictate
```

You can also [download the ZIP](https://github.com/KokeCacao/claude-dictate/archive/refs/heads/master.zip). Extract it to a permanent directory, then run the last two commands from there. The installer adds an app menu entry and enables startup at login on first install. If you move the directory, rerun `./install.sh` from its new location.

The [installation guide](INSTALL.md) covers switching to Xorg, first-time Claude prompts, and checking the tray status.

</details>

<details>
<summary><strong>Under the hood and running the tests</strong></summary>

A dedicated tmux session runs Claude Code in voice mode. The top bar reads the live preview from its input field. When the transcript is ready, a `UserPromptSubmit` hook returns the text over a private Unix socket and stops that submission. The X11 helper pastes with **Ctrl+V** in regular apps and **Ctrl+Shift+V** in terminals. It preserves readable clipboard formats and gives priority to anything you copy during dictation.

Run `./claude-dictate --status` from the project directory to check the current state. The tray menu lets you pause dictation, reconnect to Claude, or toggle startup at login. If the app finds multiple signed-in Claude profiles in sibling directories, the menu also lets you switch accounts.

```sh
sudo apt install xvfb xauth xdotool
make check
```

The tests cover short phrases, cancellation, automatic stops, focus changes, terminal paste, clipboard formats and concurrent updates, and history. The X11 tests run in an isolated Xvfb display.

</details>

Inspired by the original [android6/claude-dictate](https://github.com/android6/claude-dictate). The upstream license is included in [LICENSE.upstream](LICENSE.upstream).

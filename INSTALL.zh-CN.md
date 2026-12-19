# 安装 Claude Dictate

[English](INSTALL.md) · **简体中文**

先确认文字要输入到哪台电脑的桌面。安装 Agent 即使运行在 SSH、容器或 WSL 里，也要按用户实际使用的图形桌面选版本。

| 用户的桌面 | 安装哪个版本 |
| --- | --- |
| **Windows 10 / 11** | 按 [android6 的 Windows 原版](https://github.com/android6/claude-dictate) 安装。它使用 AutoHotkey v2，按一次 **Ctrl+Space** 开始，再按一次结束。要向 Windows 应用输入文字，即使 Agent 在 WSL 中也选这个版本。 |
| **macOS 26 及以上** | 按 [maximcdq 的 macOS 版](https://github.com/maximcdq/claude-dictate-mac) 安装。它同样使用 Claude Code 的 `/voice`，默认按住 **Fn** 听写，支持 Apple 芯片和 Intel Mac。 |
| **更早的 macOS** | 想在各个应用里用语音打字，可以在键盘设置中开启系统自带的「听写」。这个选项使用 Apple 的语音识别。[Apple 听写指南](https://support.apple.com/zh-cn/guide/mac-help/mh40584/mac) |
| **Linux 的 X11 桌面** | 继续下面的步骤，使用本仓库的 **右 Ctrl** 听写。安装器内置 Debian/Ubuntu、Fedora 和 Arch Linux 系列的依赖命令。 |

## 1. 检查 Linux 桌面和麦克风

在用户图形桌面的终端里运行以下命令。

```sh
cat /etc/os-release
printf 'desktop=%s session=%s display=%s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE" "$DISPLAY"
command -v claude
claude --version
```

全局快捷键和粘贴需要本机 **X11（Xorg）** 图形会话和有效的显示器连接。当前为 Wayland 时，请保存工作，在登录界面选择 X11 会话。部分发行版为现用桌面提供「Xorg」选项。如果该桌面只提供 Wayland，也可以选择支持 X11 的桌面，例如 Xfce。单独安装 XWayland 无法让快捷键覆盖原生 Wayland 应用。

麦克风菜单需要支持 AppIndicator / StatusNotifier 的面板。在 GNOME 上启用 [AppIndicator 扩展](https://extensions.gnome.org/extension/615/appindicator-support/)，在 Xfce 面板中添加「状态托盘插件」（Status Tray Plugin），在 Plasma 中启用「系统托盘」。不同面板能显示的实时预览文字有所差异。

准备本机麦克风、网络，以及已登录 Claude.ai 账号的 Claude Code。若缺少 CLI，先按官方指南安装。打开 `claude`，按提示用 `/login` 登录，再用 `/voice` 试录一句。登录凭据由 Claude Code 管理。[Claude Code 安装说明](https://code.claude.com/docs/zh-CN/setup) · [语音听写要求](https://code.claude.com/docs/zh-CN/voice-dictation)

## 2. 安装 Linux 版

已有长期保留的工作副本时直接进入该目录。全新安装可先用系统包管理器安装 Git，再获取项目。

```sh
mkdir -p "$HOME/.local/opt"
git clone https://github.com/KokeCacao/claude-dictate.git "$HOME/.local/opt/claude-dictate"
cd "$HOME/.local/opt/claude-dictate"
./install.sh --print-deps
```

执行打印出来的依赖安装命令。Debian、Ubuntu 及 Linux Mint 等衍生版会得到 `apt` 命令，Fedora 使用 `dnf`，Arch 及其衍生版使用 `pacman`。也可以[下载 ZIP](https://github.com/KokeCacao/claude-dictate/archive/refs/heads/master.zip)，解压到长期保留的位置，在该目录从 `./install.sh --print-deps` 开始。

**其他发行版**可以用自己的包管理器安装等效依赖。编译需要 C 编译器、Make，以及 `pkg-config` 能找到的 `x11 xi xtst xres glib-2.0`。运行需要系统的 Python 3（`/usr/bin/python3`，已验证的版本从 3.10 起）、PyGObject、GTK 3、GdkX11、AyatanaAppIndicator3（或 AppIndicator3）、tmux 和图形终端。上述安装命令还包含备用终端 `xterm`，以及在 Claude 需要备用录音程序时提供 `arecord` 的 ALSA 工具。

装好依赖后，**以当前桌面用户身份**运行安装器。

```sh
./install.sh
```

它会编译 X11 模块，添加应用菜单入口，并在首次安装时启用登录自启。入口指向当前工作副本，请保留目录。如果移动了目录，在新位置重新运行安装器即可。若只有某个终端能找到 `claude`，请在那个终端运行安装器。

## 3. 试说第一句

在应用菜单打开 **Claude 语音输入**（英文界面为 **Claude Dictate**），也可以在桌面终端运行 `./claude-dictate`。在另一终端检查状态。

```sh
./claude-dictate --status
```

| 状态 | 处理方式 |
| --- | --- |
| `starting` | 等待 Claude 启动，数秒后再查一次。 |
| `login` | 听写在等待可用的登录。用 Claude Code 登录首选账号或已勾选的备用账号，听写会在一分钟左右自动重连。 |
| `setup` | 从麦克风菜单选择「打开 Claude 听写终端」，按提示确认工作目录或登录，需要时选择「重新连接 Claude」。 |
| `ready` | 在空白笔记里点一下，试说一句。 |
| `paused` / `off` | 分别取消菜单里的「暂停听写」，或从应用菜单启动程序。 |
| `error` | 查看 `message` 和 Claude 听写终端中的提示，处理后重新连接。 |

如需自动切换，在麦克风菜单的 **Claude 账号** 下勾选备用账号。听写可发现同级配置和 `~/.local/share/claude-accounts/profiles/` 下已注册的账号，也支持 `CLAUDE_ACCOUNTS_DIR`。每个新账号首次使用时可能需要确认听写目录。听写通过 `claude auth status --json` 检查登录，凭据由 Claude Code 管理。

单独按住 **右 Ctrl**，等到录音指示出现，说「今天试试语音输入」，再松手。确认文字出现在光标处，再从麦克风菜单打开「听写历史」，就能找到刚才那句话。如果由 Agent 安装，这一步留给坐在电脑前的人完成。

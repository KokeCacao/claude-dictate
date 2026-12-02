# 在 Ubuntu 桌面安装 Claude Dictate

[English](INSTALL.md) · **简体中文**

这份说明供收到安装请求的 Agent 和手动安装的用户使用。目标是让顶栏出现麦克风，并能在一个空白输入框里完成第一次听写。

## 1. 检查当前桌面和 Claude

在用户已登录的图形会话里运行以下命令。

```sh
uname -s
printf 'desktop=%s session=%s display=%s\n' "$XDG_CURRENT_DESKTOP" "$XDG_SESSION_TYPE" "$DISPLAY"
command -v claude
claude --version
```

目标环境为 Ubuntu、GNOME 和 Xorg（`session=x11`），需要可用的麦克风、Ubuntu AppIndicators 顶栏支持，以及已登录且可用 `/voice` 的 Claude Code。如果正在使用 SSH、容器或无图形界面的终端，请在实际桌面的终端完成启动和试用。Wayland 用户可以保存工作，手动注销，在登录界面的齿轮菜单选 **Ubuntu on Xorg** 再登录。

如果尚未安装 Claude Code，先按官方说明准备 CLI。登录由用户在 `claude` 的交互界面完成，可用 `/login`。语音功能需要 Claude.ai 账号登录。如果还未启用听写，在 Claude 中输入 `/voice`，按提示检查麦克风。凭据由 Claude Code 管理，安装本工具只需要可执行文件的路径。[Claude Code 官方安装说明](https://code.claude.com/docs/zh-CN/setup) · [语音听写要求](https://code.claude.com/docs/zh-CN/voice-dictation)

## 2. 安装依赖并获取代码

下面列出 Ubuntu 所需软件包。已有依赖可直接复用。只有安装系统包需要 `sudo`。

```sh
sudo apt install git build-essential pkg-config libx11-dev libxi-dev libxtst-dev libxres-dev libglib2.0-dev \
  python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 gnome-shell-extension-appindicator \
  tmux gnome-terminal alsa-utils
```

已有此仓库的长期工作副本时，直接进入该目录。全新安装可运行下面三行。如目标目录已存在，请先确认其中内容和来源。

```sh
mkdir -p "$HOME/.local/opt"
git clone https://github.com/KokeCacao/claude-dictate.git "$HOME/.local/opt/claude-dictate"
cd "$HOME/.local/opt/claude-dictate"
```

```sh
./install.sh
```

安装器使用 `/usr/bin/python3`，编译 X11 模块，并为当前用户安装应用菜单入口。入口指向本工作副本，请保留目录。若刚装好的 `claude` 只有在某个终端环境中可用，请在那个终端执行安装器。以后移动了目录，重新运行安装器即可更新入口路径。

## 3. 启动和验收

在 Ubuntu 应用菜单打开 **Claude 语音输入**（英文界面显示 **Claude Dictate**）。Agent 也可以在图形会话运行 `gtk-launch claude-dictate`。如果缺少 `gtk-launch`，在桌面终端前台运行 `./claude-dictate`，保留该终端，再从另一终端查询状态。

```sh
./claude-dictate --status
```

| `state` | 处理方式 |
| --- | --- |
| `starting` | 等待 Claude 启动，数秒后再查一次。 |
| `setup` | 打开顶栏麦克风菜单中的「打开 Claude 听写终端」。由用户按提示信任专用工作目录或完成登录，必要时选「重新连接 Claude」。 |
| `ready` | 可以试说。若 `message` 提示设备或会话异常，先按提示处理。 |
| `off` / `paused` / `error` | 分别检查应用是否已启动、菜单的「暂停听写」是否打开，或按照 `message` 检查 Claude 终端后重新连接。 |

**最后试一句。** 打开空白笔记，点进输入区，单独按住 **右 Ctrl**，等顶栏显示「录音」后说「今天试试语音输入」，再松手。看到整句出现在光标处，就完成了首次听写。顶栏麦克风菜单的「听写历史」中也能找到这句。安装 Agent 可以核对状态，把需要用户实际开口的这一步说明清楚。

如果顶栏看不到图标，确认 GNOME 扩展 **Ubuntu AppIndicators** 已启用。如果没有录到声音，在 Ubuntu「设置 → 声音」里检查输入设备，再到 Claude 听写终端查看 `/voice` 的提示。

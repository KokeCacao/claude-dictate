# Claude Dictate

[English](README.md) · **简体中文**

**按住右 Ctrl 说话，松手，文字就到了光标的位置。** Claude Dictate 把 Claude Code 的语音输入带到 Linux 的 X11 桌面。回一条消息、写几行笔记，或在终端里给 Agent 交代任务，都可以直接对着眼前的输入框说。

[![循环演示：按住右 Ctrl 说话、松手填入笔记，再从历史复制原文](docs/media/dictation.webp)](https://kokecacao.github.io/claude-dictate/media/claude-dictate.mp4)

**[观看 21 秒有声完整版 ↗](https://kokecacao.github.io/claude-dictate/media/claude-dictate.mp4)**　·　**[让 Agent 帮我安装 ↓](#让-agent-帮我安装)**

## 说完那句，接着手头的事

比如你正在写周会提纲，光标停在空白的一行。

1. **按住右 Ctrl。** 看到顶栏显示「录音」，就可以开口。边说边看，顶栏会预览最近识别出的几个字。
2. **说一句「周五的演示，留十分钟给大家提问。」** 松开右 Ctrl，转写完成后，整句会填进此时拥有焦点的输入框。想换个落点，听写时用鼠标点过去就行。
3. **看一眼，再发送。** 文字和手打的一样，可以改。回车由你来按。这一段想重说，录音时按 `Esc` 就能取消。

平时的 `Ctrl+C` 等组合键照常使用。听写前已经复制的链接或图片，下一次手动粘贴时仍然可用。

## 刚才那句，还能找回来

点顶栏麦克风，打开 **听写历史**。每段定稿在粘贴前就会保存。即使输入框没接住，选中那条记录，点 **复制全文** 就能继续用。下面是应用实窗，内容为演示用的三条听写。

<img src="docs/media/history.png" alt="真实的 GTK 听写历史窗口，展示三条示例、当前选中的完整转写和复制全文按钮" width="610">

语音由所选账号的 **Claude 服务在线转写**，识别语言沿用该 Claude Code 配置。工具在本机保存文字历史，默认位置是 `~/.local/share/claude-dictate/history.sqlite3`，也遵循 `XDG_DATA_HOME`。

## 登录过期时自动切换

有多个 Claude 配置时，点顶栏麦克风，打开 **Claude 账号**。菜单标题显示当前听写账号。先选首选账号，再在 **登录失效时允许切换到** 下勾选备用账号。默认不勾选任何备用账号。只勾选你愿意用来在线转写的账号。

登录失效后，听写会检查首选账号和你允许的备用账号，保留首选设置。如果都已过期，听写每分钟复查一次，重新登录其中一个即可自动恢复。录音中断时，请等到就绪再按右 Ctrl 重说。点 **重新连接 Claude** 可以立即重试首选账号。

## 让 Agent 帮我安装

把同一个仓库链接发给 Agent，它会根据你使用的桌面选择安装方式。

| 你的桌面 | 对应版本 |
| --- | --- |
| **Linux · X11** | 使用本项目，在 Debian、Ubuntu、Fedora 或 Arch 上按住 **右 Ctrl** 听写。[Linux 安装指南](INSTALL.zh-CN.md) |
| **Windows 10 / 11** | 原版通过 AutoHotkey 实现，快捷键是 **Ctrl+Space**。[android6/claude-dictate](https://github.com/android6/claude-dictate) |
| **macOS 26 及以上** | Mac 版默认按住 **Fn** 听写。[maximcdq/claude-dictate-mac](https://github.com/maximcdq/claude-dictate-mac) |

把下面整段复制给能操作你电脑的 Agent 即可。

```text
请帮我在这台电脑安装 Claude Dictate。先读下面仓库里的 INSTALL.zh-CN.md，识别桌面操作系统，按对应项目的指南安装。若是 Linux，先确认图形会话和发行版，再安装依赖。装好后启动程序，带我试说第一句。

https://github.com/KokeCacao/claude-dictate
```

<details>
<summary><strong>手动安装 Linux 版，或下载 ZIP</strong></summary>

准备 X11 桌面、本机麦克风，以及已登录 Claude.ai 账号、可用 `/voice` 的 Claude Code。把项目克隆到打算长期保留的位置，也可以[下载 ZIP](https://github.com/KokeCacao/claude-dictate/archive/refs/heads/master.zip) 后解压。

```sh
mkdir -p "$HOME/.local/opt"
git clone https://github.com/KokeCacao/claude-dictate.git "$HOME/.local/opt/claude-dictate"
cd "$HOME/.local/opt/claude-dictate"
./install.sh --print-deps
```

执行打印出来的 `apt`、`dnf` 或 `pacman` 命令，再以桌面用户身份安装并启动程序。

```sh
./install.sh
./claude-dictate
```

安装器会添加应用菜单入口，并在首次安装时启用登录自启。如果移动项目，在新位置重新运行安装器。其他 Linux 发行版的依赖、如何选择 X11 会话、如何开启托盘和旧版 macOS 的听写方式都在[安装指南](INSTALL.zh-CN.md)里。

</details>

<details>
<summary><strong>工作原理、运行状态与开发验证</strong></summary>

专用的 tmux 会话驱动 Claude Code 的语音模式，顶栏预览来自会话的编辑框。定稿时，`UserPromptSubmit` 钩子把文字通过私有 Unix 套接字交还给桌面工具，并终止该次提交。X11 向普通应用发送 `Ctrl+V`，向终端发送 `Ctrl+Shift+V`，终端需将这个组合键绑定为粘贴。项目保留剪贴板中可读取的格式，期间用户新复制的内容优先。

在项目目录执行 `./claude-dictate --status` 可以查询状态和当前听写账号。顶栏菜单可以暂停听写或重新连接 Claude。[安装指南](INSTALL.zh-CN.md) 中列出了首次启动和常见状态的处理方法。

先安装 Xvfb（含 `xvfb-run`）、`xauth`、`xdotool` 和 `dbus-run-session`，再运行 `make check`。安装器和 X11 集成测试已在 Ubuntu 22.04.5、Debian 13、Fedora 44 和 Arch Linux 运行通过。最初使用的桌面环境为 Ubuntu GNOME 42，Claude Code 版本为 2.1.310。

测试覆盖短句、取消、自动停止、切窗、终端粘贴、剪贴板的多种格式与并发更新，以及历史记录。X11 集成测试在独立的 Xvfb 中运行。

</details>

本项目专注 Linux 桌面，沿用了 [android6/claude-dictate](https://github.com/android6/claude-dictate) 的听写思路。上游许可见 [LICENSE.upstream](LICENSE.upstream)。

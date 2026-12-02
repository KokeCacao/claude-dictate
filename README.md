# Claude Dictate for Ubuntu

在 Ubuntu GNOME 的 Xorg 会话里，按住右 Ctrl 说话，松开后把 Claude Code `/voice` 的转写填到当前光标。顶栏麦克风图标提供实时预览、状态和设置。已在 Ubuntu 22.04.5、GNOME 42 和 Claude Code 2.1.310 上验证。

## 使用

1. 在浏览器、聊天软件或终端中点进输入框。
2. 单独按住**右 Ctrl**。约 60 毫秒后程序请求打开麦克风，顶栏显示“录音”时即可开口。按住满 220 毫秒再松开才会填入文字。短按或中途按下其他键会取消听写，Ctrl+C 等组合键照常交给前台应用。
3. 松开右 Ctrl，定稿会粘贴到出字时拥有焦点的窗口。可以边听写边用鼠标换窗口。按回车发送消息或执行命令。录音中按 **Esc** 可以放弃这一段。

顶栏显示最近几个词，菜单里可以看更长的预览。菜单也可以暂停听写、重连、打开专用 Claude 终端、开关登录自启。检测到同级目录中有多个已登录 Claude 配置时，菜单提供账号切换。识别语言沿用所选配置中的 `language`，语音交给 Claude 服务转写。

点顶栏麦克风 → **听写历史**，或点应用菜单中的 **Claude 语音输入**。记录按时间倒序显示，选中一条即可查看原文、点击 **复制全文**。每条定稿在粘贴前保存到本机，重启后仍可找回。首次启动新版时，会从 Claude 的专用听写会话找回已有转写。历史保存的是文字，文件位于 `~/.local/share/claude-dictate/history.sqlite3`（遵循 `XDG_DATA_HOME`）。

## 安装和启动

需要可用的本机麦克风、可使用 `/voice` 的 Claude Code 登录、Ubuntu 的 AppIndicator 顶栏支持。新机器缺少系统依赖时可安装以下软件包。

```sh
sudo apt install build-essential pkg-config libx11-dev libxi-dev libxtst-dev libxres-dev libglib2.0-dev \
  python3-gi gir1.2-gtk-3.0 gir1.2-ayatanaappindicator3-0.1 tmux gnome-terminal alsa-utils
```

在项目目录运行以下命令。安装器使用系统 Python，保存当前可执行的 Claude 路径，添加应用菜单入口，并在首次安装时启用登录自启。移动项目后，在新位置再运行安装器。

```sh
./install.sh
./claude-dictate
```

也可以从 Ubuntu 应用菜单搜索 **Claude 语音输入**。顶栏若提示首次设置，选“打开 Claude 听写终端”，在 Claude 中确认专用工作目录。需要登录账号时，在普通终端运行 Claude 的 `/login`，然后通过顶栏重新连接。查询运行状态可执行 `./claude-dictate --status`。

## 工作方式

专用 tmux 会话运行带独立设置的 Claude Code。物理按下和释放分别控制 Claude 的 tap 模式。实时预览取自该会话的编辑框。定稿由 `UserPromptSubmit` 钩子通过私有 Unix 套接字回传，钩子随即终止本次提交。短句若停留在 Claude 编辑框中，工具会提交给同一钩子。取消会换用新的私有会话，过期结果随旧套接字失效。静音和单段时长遵循所装 Claude 版本；提前完成的定稿会等你松键再填入。

X11 用普通应用的 Ctrl+V 或终端的 Ctrl+Shift+V 粘贴。程序备份剪贴板中的文本及其他可读取格式，按接收快捷键的应用识别读取请求。同一次自动粘贴可以延迟或重复取回转写，下次手动粘贴会得到原剪贴板内容。期间主动复制的新内容优先。自动粘贴失败时可从“听写历史”找回原文。通过菜单退出时，如果原剪贴板数据仍由本程序持有，GTK 会继续提供这些数据至下一次复制。

## 验证

```sh
sudo apt install xvfb xauth xdotool
make check
```

测试覆盖短句、取消、自动停止、松手时切窗、终端粘贴、剪贴板的多种格式和并发更新。X11 测试在私有 Xvfb 中运行。开发时还用独立虚拟麦克风和真实 Claude 服务，实测了 Chrome、GNOME Terminal 和 Qt 输入框的听写。

Windows 原项目为 android6/claude-dictate，上游许可见 `LICENSE.upstream`。

https://github.com/android6/claude-dictate

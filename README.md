# Brightctl

[![CI](https://github.com/Louisyoung7/brightctl/actions/workflows/ci.yml/badge.svg)](https://github.com/Louisyoung7/brightctl/actions/workflows/ci.yml)

Brightctl 是一个 Linux 下的外接显示器控制工具，通过 DDC/CI 协议调节亮度、对比度、音量、输入源、色温、RGB 增益等参数。图形界面基于 PySide6，底层调用 `ddcutil`。

## 功能

- 自动检测支持 DDC/CI 的显示器，过滤笔记本内屏
- 按显示器 MCCS 能力表动态生成控件：连续值滑块、枚举下拉、只读信息
- 滑块 120ms 防抖，DDC 调用全部在后台线程，不阻塞界面
- 按显示器保存预设档（JSON，可手工编辑）
- 系统托盘驻留，关闭窗口不退出
- pyudev 监听 DRM 热插拔事件，插拔显示器自动重检
- 开机自启开关（XDG autostart）
- 检查 GitHub Releases 更新，不占用 API 速率额度，支持系统或手动 HTTP/SOCKS5 代理
- 命令行模式，可绑定桌面快捷键做亮度 `+/-` 调整
- 单元测试使用 FakeBackend，无需真实显示器

## 截图

![Brightctl 主界面](docs/screenshot.png)

## 环境要求

- Linux（X11 / Wayland 均可；外接屏走 i2c，与显示服务器无关）
- Python 3.10+
- ddcutil 1.4+（已在 1.4.1 实测）
- 当前用户有 `/dev/i2c-*` 访问权限

### 权限检查

`ddcutil` 安装包会附带 udev 规则，通常只需把用户加入 `i2c` 组：

```bash
sudo usermod -aG i2c "$USER"   # 重新登录后生效
ddcutil detect
```

如果 `ddcutil detect` 能列出你的外接显示器，说明权限已经就绪。

## 安装

```bash
sudo apt install ddcutil
git clone https://github.com/Louisyoung7/brightctl.git
cd brightctl
python3 -m venv .venv
.venv/bin/pip install -e .
```

启动图形界面：

```bash
.venv/bin/brightctl
```

### 桌面菜单入口

```bash
mkdir -p ~/.local/share/applications ~/.local/share/icons/hicolor/scalable/apps ~/.local/bin
ln -sf "$PWD/.venv/bin/brightctl" ~/.local/bin/brightctl
cp packaging/brightctl.desktop ~/.local/share/applications/
cp packaging/brightctl.svg ~/.local/share/icons/hicolor/scalable/apps/
update-desktop-database ~/.local/share/applications
```

## 使用

### 图形界面

- 左侧选择显示器，右侧按能力表生成控件
- 预设栏可保存、应用、删除当前显示器的参数组合
- F5 刷新参数；「文件 → 重新检测显示器」手动重扫
- 「设置 → 首选项…」打开独立设置：开机自启、更新检查、代理配置
- 有系统托盘时关闭窗口会驻留到托盘，托盘菜单可恢复窗口、打开首选项或退出

### 命令行

```bash
brightctl detect
brightctl get brightness
brightctl set brightness 80
brightctl set brightness +5        # 相对调整
brightctl set input 0x11 --bus 15
brightctl presets
brightctl apply 夜间
```

VCP 码可以写十六进制（如 `10`）或名称别名：`brightness`、`contrast`、`volume`、
`input`、`preset`、`sharpness`、`red`、`green`、`blue`、`language`。

绑定 GNOME 快捷键（设置 → 键盘 → 自定义快捷键），命令填绝对路径：

```bash
$HOME/.../brightctl/.venv/bin/brightctl set brightness +5
$HOME/.../brightctl/.venv/bin/brightctl set brightness -5
```

## 配置

- 预设档：`~/.config/brightctl/presets.json`
- 窗口几何、代理设置等界面状态：`~/.config/brightctl/brightctl.conf`（QSettings）
- 开机自启项：`~/.config/autostart/brightctl.desktop`（记录当前 Python 解释器的绝对路径，重建虚拟环境后需在设置里重新开关一次）

## 开发

```bash
python3 -m venv .venv
.venv/bin/pip install -e ".[dev]"
QT_QPA_PLATFORM=offscreen .venv/bin/pytest -q
.venv/bin/python -m build
```

项目结构：

```
src/brightctl/
  backends/   # ddcutil CLI 封装与文本输出解析
  models/     # Display / VCP 数据模型与内建码表
  services/   # 后台工作线程、预设、热插拔、开机自启、代理配置、更新检查
  ui/         # 主窗口、动态控件、设置对话框、托盘图标
  cli.py      # 命令行入口
  app.py      # 启动分发（CLI / GUI）
tests/        # 解析、预设、CLI、控件、worker、自启、代理、设置对话框、更新单测
```

## CI 与发布

- `ci.yml`：push / PR 时运行 Python 3.10、3.12 测试矩阵，并构建 wheel 与 sdist；构建产物可从 Actions 页面下载
- `release.yml`：仅手动触发（workflow_dispatch），校验 tag 与 pyproject 版本一致后创建 GitHub Release

## 已知限制

- ddcutil 1.4.x 启动和检测较慢，首次加载界面需要几秒
- 笔记本内屏（eDP）通常不支持 DDC/CI，会被自动过滤
- 部分显示器切换输入源后 DDC 通道会暂时失效，按 F5 重试即可
- 托盘图标依赖桌面环境支持（GNOME 需要 AppIndicator 扩展）
- 目前只支持 Linux + i2c 显示器，USB 显示器未验证

## License

[MIT](LICENSE)

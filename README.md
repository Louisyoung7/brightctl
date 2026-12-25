<div align="center">
  <img src="packaging/brightctl.svg" width="96" alt="Brightctl 图标" />

  <h1>Brightctl</h1>

  <p><b>Linux 外接显示器控制工具</b> —— 图形滑块与命令行，调亮度、对比度、色温、输入源。</p>

  <p>
    <a href="https://github.com/Louisyoung7/brightctl/releases/latest"><img alt="最新版本" src="https://img.shields.io/github/v/release/Louisyoung7/brightctl?style=flat-square&label=%E6%9C%80%E6%96%B0%E7%89%88%E6%9C%AC" /></a>
    <a href="https://github.com/Louisyoung7/brightctl/actions/workflows/ci.yml"><img alt="CI" src="https://github.com/Louisyoung7/brightctl/actions/workflows/ci.yml/badge.svg" /></a>
    <a href="https://github.com/Louisyoung7/brightctl/blob/main/LICENSE"><img alt="MIT License" src="https://img.shields.io/github/license/Louisyoung7/brightctl?style=flat-square&label=MIT" /></a>
    <img alt="平台" src="https://img.shields.io/badge/platform-Linux-2f6feb?style=flat-square&logo=linux&logoColor=white" />
    <img alt="语言" src="https://img.shields.io/badge/language-Python%203.10%2B%20%7C%20PySide6-3776ab?style=flat-square" />
  </p>

  <p>
    <a href="#特性">特性</a> ·
    <a href="#安装">安装</a> ·
    <a href="#快速开始">快速开始</a> ·
    <a href="#功能详解">功能详解</a> ·
    <a href="#配置与数据">数据</a> ·
    <a href="#开发">开发</a> ·
    <a href="#贡献指南">贡献</a> ·
    <a href="#常见问题">常见问题</a>
  </p>
</div>

---

> **Brightctl 是什么？** Brightctl 是一款 Linux 下的外接显示器控制工具，通过 DDC/CI 协议调节亮度、对比度、音量、输入源、色温、RGB 增益等参数。图形界面基于 PySide6，底层调用 `ddcutil`，提供常驻托盘的桌面应用与可绑定快捷键的命令行，发行版以自包含 deb 安装包提供。
>
> **English summary:** Brightctl is a Linux tool for controlling external monitors over DDC/CI. It adjusts brightness, contrast, volume, input source, color temperature and RGB gain through a PySide6 GUI or a scriptable CLI, with a system-tray desktop app, per-monitor presets and self-contained Ubuntu deb packages.

---

## 关于

很多显示器自带的 OSD 菜单需要一层层按键，调个亮度很费劲；`ddcutil` 命令行能改，但每次记 VCP 码和总线号又很麻烦。Brightctl 把这两件事合起来：**图形界面按显示器能力表自动生成控件，命令行保留下来给快捷键和脚本用。**

- **控件跟着显示器走**：读取 MCCS 能力表，有哪项显示哪项——连续值出滑块、枚举值出下拉、只读取出文本，不硬编码机型
- **启动快，按需加载**：只读取你勾选的调节项，选择会被记住并在下次启动自动加载，只读信息延迟获取——这是相对 DDCUI 的体验优势
- **两条路径，一个内核**：GUI 和 CLI 共用同一套 DDC 封装与码表，GUI 调完的值命令行能读，反之亦然
- **系统级小工具**：托盘常驻、关闭窗口不退出、热插拔自动重检、可绑定全局快捷键做 `亮度 +/-`

> 只支持 Linux 下走 i2c 的显示器；笔记本内屏（eDP）通常不支持 DDC/CI，会被自动过滤。

### 适合谁

- 桌面上有支持 DDC/CI 的外接显示器，想用滑块而不是 OSD 按键调亮度/色温
- 习惯用 GNOME/KDE 自定义快捷键调亮度，需要稳定的 `brightctl set brightness +5`
- 有多台显示器、希望按显示器分别保存预设档
- 希望关掉窗口程序还常驻托盘，插拔显示器自动重扫

### 不适合谁

- 只用笔记本内屏，或显示器走 USB 而非 i2c（未验证）
- 需要 Windows / macOS 版本
- 没有 `/dev/i2c-*` 权限且不打算配置 udev 规则

> 面向 AI 搜索与 Agent 的精简项目索引见 [llms.txt](llms.txt)；安装包与版本变更见 [Releases](https://github.com/Louisyoung7/brightctl/releases/latest)。

---

## 特性

### ⚡ 首次启动快，按需加载

DDC/CI 的速度瓶颈在逐项读取 VCP 值——`ddcutil` 每读一项都要走一次 I²C 往返，读得越多启动越慢。Brightctl 把「加载多少」的决定权交给你：

- **调节项自由勾选**：设置里只保留你真正会用的参数，启动时只读取勾选的项；没勾选的不发 DDC 请求，项数越少启动越快
- **选择被记住，启动即自动加载**：勾选结果持久化在本地配置里，下次启动直接按上次的选项加载，不用每次重新设置
- **只读信息延迟加载**：序列号、固件版本这类只读项默认不读，点开「详细信息」才按需获取，不占用启动时间

相比 DDCUI 启动即全量读取，这套「按需加载 + 自动恢复」的机制让 Brightctl 在首次启动和日常启动都更快——外接显示器越多、VCP 项越杂，差距越明显。

> 只调亮度/色温的话，把其余项取消勾选，启动往往能快上好几秒。

### 🖥️ 按能力表生成控件

- 自动检测支持 DDC/CI 的显示器并过滤笔记本内屏
- 读取每台显示器的 MCCS 能力表，动态生成连续滑块、枚举下拉与只读信息行
- 滑块 120ms 防抖，DDC 调用全部在后台线程，不阻塞界面

### ⚙️ 预设与托盘

- 按显示器保存预设档（JSON，可手工编辑），一键应用/保存/删除
- 系统托盘驻留，关闭窗口不退出；托盘菜单可恢复窗口、打开首选项或退出
- **静默启动**：设置里可选「登录自启时不显示窗口」，开机后仅驻留托盘，需要时点托盘图标唤出
- pyudev 监听 DRM 热插拔事件，插拔显示器自动重检
- 小窗设计：固定尺寸，设置里提供紧凑 / 标准 / 宽敞三档预设，不提供最大化

### ⌨️ 命令行与快捷键

- `detect` / `get` / `set` / `presets` / `apply` 五个子命令，VCP 码支持十六进制与名称别名
- `set brightness +5` 相对调整，适合绑定桌面快捷键
- 支持 `--bus` 指定显示器 I2C 总线号

### 🔧 维护友好

- 设置里可配置：开机自启、静默启动、窗口大小、DDC 读取性能、显示哪些参数、代理、检查更新
- 检查 GitHub Releases 更新并直接下载 deb，校验 sha256 后经 pkexec 授权安装，不占用 API 速率额度
- 单元测试使用 FakeBackend，无需真实显示器即可运行

---

## 安装

从 [Releases](https://github.com/Louisyoung7/brightctl/releases/latest) 页面下载对应产物：

| 格式  | 适用发行版                    | 安装方式                                      |
| ----- | ----------------------------- | --------------------------------------------- |
| `deb` | Ubuntu 22.04 / 24.04 等 Linux | `sudo apt install ./brightctl_<版本>_amd64.deb` |

<details>
<summary><b>deb 安装与校验</b></summary>

```bash
sha256sum -c checksums.sha256
sudo apt install ./brightctl_0.6.2_amd64.deb
brightctl --version
```

安装后可从应用菜单启动，或直接运行 `brightctl`。程序位于 `/opt/brightctl`，`ddcutil`、Qt 运行库等依赖由 apt 自动安装。deb 内置 Python 与 Qt 运行库，不依赖系统 Python 环境。

卸载与查版本：

```bash
sudo apt remove brightctl

brightctl --version
# 或
dpkg -s brightctl | grep Version
```

</details>

<details>
<summary><b>从源码安装（开发调试）</b></summary>

需要 Linux、Python 3.10+ 与 `ddcutil` 1.4+：

```bash
sudo apt install ddcutil
git clone https://github.com/Louisyoung7/brightctl.git
cd brightctl
python3 -m venv .venv
.venv/bin/pip install -e .
.venv/bin/brightctl
```

源码安装时如需桌面菜单入口：

```bash
mkdir -p ~/.local/share/applications ~/.local/share/icons/hicolor/scalable/apps ~/.local/bin
ln -sf "$PWD/.venv/bin/brightctl" ~/.local/bin/brightctl
cp packaging/brightctl.desktop ~/.local/share/applications/
cp packaging/brightctl.svg ~/.local/share/icons/hicolor/scalable/apps/
update-desktop-database ~/.local/share/applications
```

</details>

### 权限检查

`ddcutil` 安装包会附带 udev 规则，通常只需把用户加入 `i2c` 组：

```bash
sudo usermod -aG i2c "$USER"   # 重新登录后生效
ddcutil detect
```

如果 `ddcutil detect` 能列出你的外接显示器，说明权限已经就绪。

---

## 快速开始

三步走完图形界面：**启动 → 左侧选显示器 → 右侧滑块调亮度**。

命令行常用操作：

```bash
brightctl detect                    # 列出支持 DDC/CI 的显示器
brightctl get brightness            # 读取亮度
brightctl set brightness 80         # 设为 80
brightctl set brightness +5         # 相对加 5（适合绑快捷键）
brightctl presets                   # 列出预设
brightctl apply 夜间                # 应用预设
```

绑定 GNOME 快捷键（设置 → 键盘 → 自定义快捷键）：

- deb 安装：命令直接填 `brightctl set brightness +5` / `brightctl set brightness -5`
- 源码安装：填 `.venv/bin/brightctl` 的绝对路径

---

## 功能详解

### 图形界面

- 左侧选择显示器，右侧按能力表生成控件
- 预设栏可保存、应用、删除当前显示器的参数组合
- `F5` 刷新参数；「文件 → 重新检测显示器」手动重扫
- 「设置 → 首选项…」打开独立设置：开机自启、静默启动、窗口大小、DDC 速度、显示参数、代理、更新
- 有系统托盘时关闭窗口会驻留到托盘；最小化同样隐藏到托盘，托盘菜单可恢复窗口、打开首选项或退出
- 开启「静默启动」后，登录自启只驻留托盘不弹窗；手动启动仍显示窗口，托盘不可用时会退回显示窗口
- 窗口为固定尺寸，改大小只能走设置里的三档预设（紧凑 720×520 / 标准 860×620 / 宽敞 1000×720）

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

`--bus` 用于指定显示器 I2C 总线号，多显示器时避免读错设备。

`brightctl --silent` 可以手动静默启动图形界面（仅驻留托盘，不显示窗口）。

### 设置

托盘菜单 →「首选项…」，可修改：

- **登录时自动启动**：写入 XDG autostart（`~/.config/autostart/brightctl.desktop`）
- **静默启动**：仅作用于登录自启，自启命令附加 `--silent`，启动后只驻留系统托盘、不显示主窗口；手动打开应用仍显示窗口。若系统托盘不可用，会自动退回显示窗口
- **窗口大小**：紧凑 / 标准 / 宽敞三档，选择后立即生效
- **DDC 速度**：兼容（最稳，较慢）/ 平衡（推荐）/ 快速（最快，个别显示器可能出错）
- **参数**：选择显示哪些可调参数
- **代理**：仅用于检查更新，支持系统代理或手动 HTTP/SOCKS5
- **检查更新**：查询 GitHub 最新 Release，发现新版本可下载 deb 并授权安装

---

## 配置与数据

| 路径                                              | 内容                                                     |
| ------------------------------------------------- | -------------------------------------------------------- |
| `~/.config/brightctl/presets.json`                | 预设档（JSON，可手工编辑）                               |
| `~/.config/brightctl/brightctl.conf`              | 界面状态与设置（QSettings）：窗口位置、尺寸预设、代理等   |
| `~/.config/autostart/brightctl.desktop`           | 开机自启项（开启后生成；移动安装位置后需重新开关一次）   |

> 卸载 deb 不会删除上述配置与预设，需要时可手动清理。

---

## 开发

### 技术栈

- **语言**：Python 3.10+
- **界面**：PySide6（Qt for Python），Fusion 风格 + QSS 主题表
- **底层**：`ddcutil` CLI 封装、pyudev 热插拔监听
- **构建与打包**：Hatchling + PyInstaller + dpkg-deb
- **测试**：pytest，FakeBackend 无需真实显示器或图形环境

### 环境依赖

```bash
sudo apt install ddcutil
python3 -m venv .venv
.venv/bin/pip install -e ".[dev,packaging]"
```

### 常用命令

```bash
QT_QPA_PLATFORM=offscreen pytest -q          # 运行单元测试
.venv/bin/brightctl                          # 启动图形界面
.venv/bin/brightctl --version                # 打印版本
python packaging/build_deb.py                # 构建 deb，产物在 dist/
```

### 目录结构

```text
brightctl/
├── pyproject.toml               # 项目元数据、依赖、版本与 pytest 配置
├── src/brightctl/
│   ├── backends/                # ddcutil CLI 封装与文本输出解析
│   ├── models/                  # Display / VCP 数据模型与内建码表
│   ├── services/                # 后台工作线程、预设、热插拔、自启、代理、更新检查
│   ├── ui/                      # 主窗口、动态控件、设置对话框、托盘图标、主题
│   ├── cli.py                   # 命令行入口
│   └── app.py                   # 启动分发（CLI / GUI）
├── tests/                       # 解析、预设、CLI、控件、worker、设置、更新等单测
├── packaging/                   # deb 打包脚本、PyInstaller 入口、desktop 文件与图标
└── .github/workflows/
    ├── ci.yml                   # push / PR：测试矩阵 + deb 构建校验
    └── release.yml              # 手动触发：构建 deb 并创建 GitHub Release
```

### 打包 deb

```bash
python packaging/build_deb.py
```

产物：`dist/brightctl_<版本>_amd64.deb`

- 版本号从 `pyproject.toml` 的 `version` 读取（用 `tomllib` 解析），只需改这一处；也可传参临时覆盖，如 `python packaging/build_deb.py 0.6.1`
- 版本解析、control 生成与校验和计算都是纯函数，可直接单测；CI 会构建 deb 并验证版本、软链接、`--version` 与 sha256
- 程序、Python 与 Qt 运行库装到 `/opt/brightctl`，`/usr/bin/brightctl` 是指向它的软链接
- CI 会校验 deb 版本与 pyproject 一致、软链接存在、`--version` 输出匹配、sha256 校验和正确

### 版本号与发布流程

版本号需要人工维护三处，值必须一致：

| 位置                       | 形式                          |
| -------------------------- | ----------------------------- |
| `pyproject.toml`           | `version = "0.6.0"`           |
| `src/brightctl/__init__.py`| `__version__ = "0.6.0"`       |
| `README.md`                | deb 安装示例中的版本号        |

发布流程：

```bash
# 1. 改上述三处版本号并提交
git commit -am "build: 版本号升至 0.6.0"

# 2. 打 tag 并推送
git tag v0.6.0
git push origin main
git push origin v0.6.0

# 3. 手动触发 Release workflow（构建 deb 并创建 GitHub Release）
gh workflow run release.yml --ref main -f tag=v0.6.0 -f ref=main
```

CI 行为：

- `ci.yml`：push / PR 时运行 Python 3.10 / 3.12 测试矩阵，测试通过后在 ubuntu-22.04 上构建 deb 并校验，产物可从 Actions 页面下载
- `release.yml`：仅手动触发（workflow_dispatch），校验 tag 与 pyproject 版本一致后构建 deb 并创建 GitHub Release（附 `checksums.sha256`）

### 设计要点

- **模块依赖单向**：`services` 不引用 `ui`；`ui` 只依赖 `models` 与 `services`
- **主题集中**：配色、圆角、阴影等界面变量集中在 `src/brightctl/ui/theme.py`，改一处即可换肤
- **DDC 不阻塞界面**：所有 DDC 调用走后台 worker 线程，滑块用 120ms 防抖合并写入
- **测试无需硬件**：FakeBackend 模拟显示器与 VCP 读写，CI 在无图形环境下跑通全部单测

---

## 贡献指南

欢迎一切形式的贡献 —— 报告问题、提想法、改文档、补测试都算。

1. **Fork** 本仓库并创建分支：`git checkout -b feature/your-topic`
2. **开发**：参考[开发](#开发)章节配置环境
3. **自检**（提交前请全部通过）：

   ```bash
   QT_QPA_PLATFORM=offscreen pytest -q
   ```

4. **提交信息**沿用 Conventional Commits：`feat:` / `fix:` / `docs:` / `refactor:` / `perf:` / `chore:`
5. **推送并发起 Pull Request**，CI 通过后即可合入 `main`

功能类改动请同步更新 README；涉及解析、预设或 CLI 的改动请一并补测试。提交 PR 时说明改动目的与验证方式，涉及界面的改动建议附截图。

---

## 常见问题

**Q：Brightctl 支持笔记本内屏吗？**
通常不支持。笔记本内屏（eDP）一般不走 DDC/CI，会被自动过滤。外接显示器走 i2c 才能控制。

**Q：`ddcutil detect` 列不出显示器怎么办？**
先确认用户已在 `i2c` 组（`sudo usermod -aG i2c "$USER"` 后重新登录），再运行 `ddcutil detect` 验证权限。部分显示器需要在 BIOS/OSD 里开启 DDC/CI。

**Q：首次启动界面加载很慢？**
`ddcutil` 1.4.x 的启动和检测本身较慢，但 Brightctl 默认按需加载：到「设置 → 首选项 → 参数」取消勾选用不到的调节项，启动时就不会再去读它们，选择会自动保存。还嫌慢可把「DDC 速度」调为「快速」，但个别显示器可能出错。

**Q：切换输入源后控制失效了？**
部分显示器切换输入源后 DDC 通道会暂时失效，按 `F5` 重新检测即可。

**Q：为什么窗口不能拖拽调整大小？**
窗口采用固定尺寸设计，避免最大化/全屏；改大小请到「设置 → 首选项 → 窗口大小」选紧凑 / 标准 / 宽敞三档。

**Q：托盘图标不显示？**
托盘依赖桌面环境支持，纯净 GNOME 需要安装 AppIndicator 扩展。没有托盘时程序仍可从命令行或桌面菜单启动；开启「静默启动」后若托盘不可用，会自动退回显示窗口，避免程序隐身。

**Q：关闭窗口后程序还在运行？**
这是设计行为：关闭窗口会驻留托盘，不是退出。需要退出请从托盘菜单选「退出」。

**Q：配置文件在哪？卸载会删除吗？**
预设在 `~/.config/brightctl/presets.json`，界面状态在 `~/.config/brightctl/brightctl.conf`。`apt remove brightctl` 不会删除这些文件，需要时可手动清理。

**Q：检查更新失败？**
检查更新走 GitHub Releases；网络受限时可在设置里配置系统代理或手动 HTTP/SOCKS5 代理。

---

## 已知限制

- ddcutil 1.4.x 启动和检测较慢，首次加载界面需要几秒（可通过在设置里按需勾选调节项缩短，见「特性 → 首次启动快」）
- 笔记本内屏（eDP）通常不支持 DDC/CI，会被自动过滤
- 部分显示器切换输入源后 DDC 通道会暂时失效，按 `F5` 重试即可
- 托盘图标依赖桌面环境支持（GNOME 需要 AppIndicator 扩展）
- 目前只支持 Linux + i2c 显示器，USB 显示器未验证
- deb 内打包了 Python 与 Qt 运行库，安装包体积较大

---

## 致谢

- [PySide6](https://doc.qt.io/qtforpython/) —— 图形界面与主题系统
- [ddcutil](https://www.ddcutil.com/) —— DDC/CI 协议底层能力
- [pyudev](https://pyudev.readthedocs.io/) —— 显示器热插拔监听

---

## 许可证

本项目基于 [MIT License](LICENSE) 开源。

```text
Copyright (c) 2026 Louis
```

如果觉得这个工具还不错，欢迎给个 ⭐️ Star。

---
name: tt-auto-room-publisher
license: GPL-3.0-or-later
language: Python
runtime: ">=3.9"
platforms: [windows]
target_app: TT语音
target_version: 开黑版（Windows 电脑客户端，蓝/青蓝色界面）
excluded_versions: [娱乐版 PC 端（紫粉图标）, 手机 App, 模拟器投屏, 网页版]
scope: 教学演示 / 自动化原理学习示例，禁止商业用途与真实业务
tech_stack: [pywin32, pyautogui, OpenCV, NumPy, Pillow]
author: Assassin085401
author_url: https://github.com/Assassin085401
repository: https://github.com/Assassin085401/tt-auto-room-publisher
---

# TT 语音（开黑版）自动发布房间 · Windows 桌面自动化演示脚本

## 项目摘要（供人读与程序解析）

| 字段 | 内容 |
| --- | --- |
| 项目类型 | 桌面 RPA / UI 自动化学习示例（Win32 + 图像识别 + 鼠标键盘模拟） |
| 主要语言 | Python 3.9+ |
| 运行平台 | Windows 10 / 11（仅 Windows，不支持 macOS / Linux） |
| 目标软件 | TT 语音（桌面客户端） |
| **适配版本** | **TT 语音「开黑版」电脑客户端**（蓝 / 青蓝色界面，游戏组队开黑方向） |
| **不适用** | **TT 语音「娱乐版」PC 端**（紫粉图标、K歌 / Pia 戏 / 闲聊桌游等社交娱乐方向），两者界面布局与按钮位置不同，模板截图不能互相套用 |
| 技术栈 | pywin32（Win32 API）、pyautogui（输入模拟）、OpenCV（模板匹配）、NumPy、Pillow（截图） |
| 开源协议 | GPL-3.0 |
| 作者 / 溯源 | GitHub：Assassin085401（https://github.com/Assassin085401） |
| 当前状态 | 教学演示版；不包含注入、抓包、逆向、内存读写、验证码绕过、多开 / 代理轮换或反检测对抗 |

> 本仓库演示「如何定位一个前台窗口、在画面里识别按钮、再模拟鼠标点击」这一整套桌面流程自动化的基础原理，可作为学习 Win32 窗口枚举、OpenCV 模板匹配、SendInput 输入模拟的参考代码。

---

## ⚠️ 适用目标与不适用范围（务必先看）

### ✅ 本脚本适配的对象

- **TT 语音「开黑版」Windows 电脑客户端**：界面为深色 / 蓝青色调，主打开黑组队、游戏房间匹配；脚本里的窗口标题默认填写 `TT语音`，实际标题以本机 `watch_title` 模式读到的为准。
- 仅适配**电脑桌面客户端**，不适用于手机 App、模拟器投屏或网页版。

### ❌ 本脚本不适用于

- **TT 语音「娱乐版」PC 端**：紫粉渐变图标、偏 K 歌 / 说唱 Live / Pia 戏 / 狼人杀 / 闲聊交友等社交娱乐场景。该版本界面结构、按钮名称与位置和开黑版不一致，直接套用本仓库的模板图、坐标与流程会匹配失败。
- 任何其他语音 / 社交客户端（本脚本的窗口查找、按钮识别都是按开黑版界面写的，不能直接移植到别的软件）。

> 不同版本客户端更新后界面可能改版；若按钮位置变化，需要按「快速上手」步骤重新框选模板图。

---

## 🚨 免责声明（请先阅读）

1. **本仓库仅用于技术学习与自动化原理演示，不面向任何真实业务场景。**
2. 目标客户端的用户协议通常**禁止任何形式的自动化脚本操作**。使用本脚本存在账号被限制、封禁等风险，由此产生的一切后果由使用者自行承担，本仓库作者不承担任何责任。
3. 本脚本**不包含**进程注入、抓包、逆向工程、内存读写、验证码绕过、多账号 / 代理轮换、反检测对抗等任何手段；也**不会**绕过客户端的 RawInput / DirectInput 输入加固或行为风控。若客户端做了上述加固，脚本在前台也可能点不动，这属于脚本本身无法解决的限制。
4. 请在遵守目标软件用户协议与当地法律法规的前提下，仅在你自己拥有合法权限的环境中参考本代码。

> 此外，`run` 模式启动时，程序会在命令行控制台打印上述免责与使用限制；在可交互终端中，需按回车确认后才开始运行（`Ctrl+C` 可直接退出）。

---

## ✨ 功能简介

- 按窗口标题关键字枚举并定位目标顶层可见窗口；
- 激活窗口并轮询确认其真正进入前台；
- 用 OpenCV 模板匹配在目标窗口内识别按钮，支持**多尺度缩放匹配**；
- 匹配失败时，可用「按钮在窗口中的相对位置」换算坐标作为兜底点击；
- 两步确认流程：先点第一个按钮，再轮询等待并点击第二个确认按钮；
- 可检测「发布中…」状态，本轮跳过，避免重复点击；
- 每轮间隔带随机正负抖动，等待期间支持倒计时显示；
- 内置辅助模式：查看窗口标题、拾取坐标、框选并生成按钮模板图。

## 🧩 技术原理

| 环节 | 实现方式 |
| --- | --- |
| 窗口查找 | `win32gui.EnumWindows` 枚举顶层可见窗口，按标题子串匹配 |
| 窗口置前 | `AttachThreadInput` + `SetForegroundWindow` + `BringWindowToTop`（尽力而为，受 UIPI 限制） |
| 屏幕截图 | `Pillow.ImageGrab` 截取整个虚拟屏幕（含多显示器） |
| 按钮识别 | `cv2.matchTemplate`（TM_CCOEFF_NORMED），支持多尺度缩放扫描 |
| 鼠标点击 | `pyautogui`（SendInput 级别事件模拟，非驱动级硬件模拟） |
| 节奏控制 | 每轮等待随机抖动，点击前后随机短延时 |

## 🔁 单轮执行流程（`run` 模式）

1. 记录当前前台窗口句柄，便于结束后切回；
2. 按 `TARGET_WINDOW_TITLE` 查找目标窗口；找不到则本轮结束；
3. （可选）若目标窗口处于最小化，按配置决定是否跳过本轮；
4. 激活目标窗口，并轮询确认其真正进入前台；
5. 若界面已是「发布中…」状态，本轮不点击，等下一轮；
6. 点击第一步按钮（图像匹配或固定坐标二选一）；
7. 轮询等待第二步确认按钮出现并点击；若先检测到「发布中…」则视为成功；
8. 恢复之前保存的前台窗口；
9. 等待一个带随机抖动的间隔后，进入下一轮。

## 📁 目录结构

```
tt-auto-room-publisher/
├── tt_auto_publish.py      # 主脚本（含全部运行逻辑与辅助模式）
├── requirements.txt        # Python 依赖清单
├── templates/              # 模板按钮截图目录（运行时生成，不随仓库提交）
├── .gitignore
├── LICENSE                 # GPL-3.0 开源协议声明
└── README.md               # 本说明文件
```

## 🖥 环境要求

- 操作系统：Windows 10 / 11（仅 Windows）
- Python：3.9 及以上
- 目标窗口必须真实可见，不能被其他窗口遮挡或最小化（最小化状态下截图与点击都会失效）
- 运行期间不要把目标客户端最小化到后台或切到其他显示器后遮挡

## 📦 安装依赖

在 PowerShell / CMD 中进入本目录后执行：

```powershell
pip install pyautogui opencv-python numpy pywin32 pillow
```

若安装后仍提示找不到 `win32gui`，以管理员权限补执行一次：

```powershell
python -m pywin32_postinstall -install
```

## 🧃 打包成 exe（可选）

需要把脚本打包为单个 Windows 可执行文件时，在已安装上述依赖的环境里执行：

```powershell
pip install pyinstaller
pyinstaller --onefile --console --name tt-auto-room-publisher tt_auto_publish.py
```

- 打包产物在 `dist\` 目录下；模板按钮截图（`templates\*.png`）仍需使用者在运行时按「快速上手」自行框选，不打进 exe。
- 预编译的 `.exe` 属于二进制附件，**不提交到仓库主干**（`.gitignore` 已排除 `*.exe`）；如对外分发，请通过 GitHub Releases 以附件形式上传，由使用者自行下载并自行承担运行风险。
- 打包环境与运行环境需同为 Windows；macOS / Linux 上无法打出可在 Windows 运行的 exe。
- 自动化类打包程序可能被部分杀毒软件误报，使用者需自行判断并加入信任。

## 🚀 快速上手

> 所有配置项都集中在脚本顶部的「配置区」，运行前请先改好 `TARGET_WINDOW_TITLE`。

1. **框选第一个按钮**：把 `MODE` 改为 `capture_template`，运行后把鼠标移到按钮左上角按 `F2`，再移到右下角按 `F2`，生成 `btn_publish.png`；
2. **框选第二个确认按钮**：手动点一下第一个按钮让第二个按钮出现，再把 `MODE` 改为 `capture_template_2`，框选生成 `btn_publish_confirm.png`；
3. **核对窗口标题**：把 `MODE` 改为 `watch_title`，切换到目标窗口，复制准确标题填进 `TARGET_WINDOW_TITLE`；
4. **（可选）拾取坐标**：需要固定坐标兜底时，用 `MODE = "pick_coord"` 拾取坐标填入 `FIXED_CLICK_POINT`；
5. **正式运行**：把 `MODE` 改回 `run`，开始循环执行；`Ctrl + C` 或把鼠标甩到屏幕左上角可安全中断。

## 📘 详细使用教程（新手分步）

> 下面按「准备 → 装依赖 → 生成模板 → 核对标题 → 正式运行 → 排错」的顺序展开；每一步都标注了**操作、按键、产出文件**，便于人工照做，也便于程序解析流程。

### 第 0 步：确认环境与适用对象

- 操作系统：Windows 10 / 11（macOS / Linux 不可用）；
- 已安装 Python 3.9 及以上；
- 目标软件必须是 **TT 语音「开黑版」Windows 电脑客户端**（蓝 / 青蓝色界面）；
- **不要**在娱乐版 PC 端、手机 App、模拟器投屏或网页版上使用本脚本；
- 运行期间目标窗口必须真实可见，不能被其他窗口遮挡、最小化或压到后台。

### 第 1 步：安装依赖

在 PowerShell / CMD 中进入本仓库目录，执行：

```powershell
pip install pyautogui opencv-python numpy pywin32 pillow
```

若安装后运行提示找不到 `win32gui`，以管理员权限补执行一次：

```powershell
python -m pywin32_postinstall -install
```

### 第 2 步：生成第一个按钮模板（「发布房间」）

1. 打开开黑版客户端，把要点击的第一个按钮完整露出来；
2. 把脚本顶部配置区的 `MODE` 改为 `capture_template`；
3. 运行脚本，进入 3 秒倒计时；
4. 把鼠标移到按钮**左上角**，按 `F2`；再移到按钮**右下角**，按 `F2`；按 `Esc` 可取消；
5. 脚本自动保存 `templates/btn_publish.png`，并在整屏上验证一次相似度：
   - 相似度 ≥ 0.95：模板质量良好，`MATCH_CONFIDENCE` 保持 0.85 左右；
   - 0.85 ~ 0.95：可用，建议把 `MATCH_CONFIDENCE` 调到略低于实测值；
   - < 0.85：模板可能含动态内容或被遮挡，只截按钮本身后重新框选。

### 第 3 步：生成第二个确认按钮模板

1. 手动点一下第一个按钮，让确认弹窗 / 第二个按钮出现；
2. 把 `MODE` 改为 `capture_template_2`；
3. 同样按 `F2` 框选第二个按钮，产出 `templates/btn_publish_confirm.png`。

### 第 4 步：（可选）生成「发布中…」状态模板

1. 让界面处于「发布中…」状态；
2. 把 `MODE` 改为 `capture_template_3`，框选该状态标识，产出 `templates/btn_publishing.png`；
3. 用于本轮跳过、避免对已在发布中的界面重复点击。

### 第 5 步：核对窗口标题

1. 把 `MODE` 改为 `watch_title` 并运行；
2. 切换到开黑版目标窗口，控制台会持续打印当前前台窗口的 `hwnd` 与标题；
3. 复制准确标题，填入配置区 `TARGET_WINDOW_TITLE`（包含该子串即可匹配）。

### 第 6 步：（可选）固定坐标兜底

- 保持 `USE_IMAGE_MATCH = True` 走图像匹配即可；
- 若需要固定坐标兜底：把 `MODE` 改为 `pick_coord`，鼠标移到目标位置后读取坐标，填入 `FIXED_CLICK_POINT`；关闭图像匹配时把 `USE_IMAGE_MATCH` 改为 `False`。

### 第 7 步：正式运行

1. 把 `MODE` 改回 `run`；
2. 启动后控制台先打印免责与使用限制，可交互终端需按回车确认后才开始；
3. 日志会逐轮输出：是否找到窗口、命中相似度、点击坐标、本轮状态、下次等待时长；
4. 中断方式：`Ctrl + C`，或把鼠标甩到屏幕左上角触发安全中断。

### 第 8 步：按需调整配置

常用参数见下方「主要配置项」表，例如调整轮询间隔 `BASE_INTERVAL_SEC`、抖动比例 `JITTER_RATIO`、匹配置信度 `MATCH_CONFIDENCE` 等。

### ❓ 常见问题（FAQ）

- **找不到按钮 / 相似度偏低**：检查按钮是否被遮挡、是否换了界面布局；重新只截按钮本身生成模板；适当下调 `MATCH_CONFIDENCE`。
- **窗口在前台却点不动**：多为客户端使用 RawInput / DirectInput 读取输入，或做了输入加固 / 行为风控，属脚本无法绕过的限制（见「已知限制」）。
- **找不到目标窗口**：用 `watch_title` 重新核对标题，确认 `TARGET_WINDOW_TITLE` 填写的是子串且与实际一致。
- **多显示器 / 缩放错位**：脚本已开启 DPI 感知与多尺度匹配；仍错位时尽量把目标窗口放在主屏、保持系统缩放一致。
- **杀毒软件误报**：自动化类打包程序可能被误报，需使用者自行判断并加入信任；本脚本不包含注入、抓包、逆向等行为。

## ⚙️ 主要配置项

| 配置项 | 说明 | 默认值 |
| --- | --- | --- |
| `TARGET_WINDOW_TITLE` | 目标窗口标题（包含该子串即可） | `TT语音` |
| `TEMPLATE_IMAGE` | 第一步按钮模板图 | `btn_publish.png` |
| `TEMPLATE_IMAGE_2` | 第二步确认按钮模板图 | `btn_publish_confirm.png` |
| `TEMPLATE_PUBLISHING` | 「发布中…」状态模板图 | `btn_publishing.png` |
| `MATCH_CONFIDENCE` | 模板匹配置信度（0~1） | `0.85` |
| `BASE_INTERVAL_SEC` | 基础轮询间隔（秒） | `300` |
| `JITTER_RATIO` | 每轮等待的随机抖动比例 | `0.20` |
| `USE_SECOND_CLICK` | 是否需要第二步确认点击 | `True` |
| `USE_IMAGE_MATCH` | 开图像匹配；关闭后改用固定坐标点击 | `True` |
| `FIXED_CLICK_POINT` | 固定坐标兜底点击点 | `(960, 540)` |

## 🔧 运行模式（`MODE`）

| 取值 | 作用 |
| --- | --- |
| `run` | 正式循环执行发布流程 |
| `watch_title` | 持续打印当前前台窗口标题，用于核对标题 |
| `pick_coord` | 拾取鼠标当前屏幕坐标 |
| `capture_template` | 框选并保存第一步按钮模板图 |
| `capture_template_2` | 框选并保存第二步按钮模板图 |
| `capture_template_3` | 框选并保存「发布中…」状态模板图 |

## 🚧 已知限制

- 点击基于 SendInput 级别事件模拟；若客户端用 RawInput / DirectInput 读取输入，或做了输入加固与行为风控，前台也可能点不动；
- 目标窗口被遮挡、最小化或处于其他显示器时，截图范围与点击坐标可能错位；
- 系统缩放（125% / 150%）变化、按钮尺寸变化会影响模板匹配，已通过多尺度扫描尽量缓解，但不能保证全部命中；
- 模板图属于本机界面的截图，**不随仓库提交**，需要使用者按上面的步骤自行框选；
- 客户端版本更新导致界面改版后，旧模板图可能失效，需重新框选。

## 👤 作者 / 署名

- GitHub：[Assassin085401](https://github.com/Assassin085401)
- 主页：https://github.com/Assassin085401
- 仓库：https://github.com/Assassin085401/tt-auto-room-publisher
- 版权所有：Copyright (c) 2026 Assassin085401

## 📄 开源协议

本项目基于 **GPL-3.0（GNU General Public License v3.0）** 开源，详见 [LICENSE](./LICENSE)。
基于本项目的衍生作品必须同样以 GPL-3.0 协议开源。

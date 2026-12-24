# -*- coding: utf-8 -*-
# =============================================================================
# 作者 / 署名（可溯源）
#   GitHub : Assassin085401
#   主页   : https://github.com/Assassin085401
#   仓库   : https://github.com/Assassin085401/tt-auto-room-publisher
#   版权   : Copyright (c) 2026 Assassin085401
#
# 适配目标：TT 语音「开黑版」Windows 电脑客户端（蓝/青蓝色界面，游戏开黑方向）；
#           不适用于 TT 语音「娱乐版」PC 端（紫粉图标、K歌/Pia戏/社交娱乐方向）。
#
# 本程序为自由软件，你可以在 GNU 通用公共许可证（GPL-3.0）条款下重新分发
# 和/或修改它；详情请见仓库根目录 LICENSE 或 https://www.gnu.org/licenses/gpl-3.0.txt
# =============================================================================
# ！！警示！！
# 本脚本仅用于技术学习与自动化原理演示。
# TT 语音客户端禁止任何形式的自动化操作，使用本脚本存在账号被封禁的风险；
# 客户端加固（RawInput / DirectInput / 反调试等）与平台行为风控无法通过本脚本绕过。
# 由此产生的一切后果由使用者自行承担，请勿用于真实业务。
# =============================================================================
"""
TT 语音自动发布房间 —— 自动化演示脚本（Windows / Python 3.9+）

=============================== 重要提醒 ===============================
1. 本脚本属于“系统硬件级模拟点击”（模拟真实鼠标键盘事件），不是接口调用，
   目标窗口必须真实可见：被其他窗口遮挡、最小化还原后又被盖住，都会导致点击失败。
2. TT 语音客户端的使用协议禁止任何形式的自动化脚本操作，使用本脚本存在
   账号被限制/封禁的风险。本代码仅用于技术学习与自动化原理演示，
   请勿用于生产环境或真实业务，后果自负。
3. 全程只使用公开的 win32 API + pyautogui + OpenCV 图像模板匹配，
   不包含注入、抓包、逆向、内存读写等任何手段。
4. 注意：pyautogui 的点击本质是 SendInput 级别的事件模拟，不是驱动级硬件模拟；
   客户端若使用 RawInput / DirectInput 读取输入，或做了加固与行为风控，即使窗口
   在前台也可能点不动，这是脚本本身无法解决的。
=========================================================================

依赖安装（在 PowerShell / CMD 中执行，一次性安装全部依赖）：
    pip install pyautogui opencv-python numpy pywin32 pillow

若 pywin32 安装后仍提示找不到 win32gui，再补执行一次（管理员权限）：
    python -m pywin32_postinstall -install

使用方法：
    1) 先用 MODE = "capture_template" 框选“发布房间”按钮，生成 btn_publish.png；
    2) 手动点一下发布按钮，让第二个按钮出现，再用 MODE = "capture_template_2"
       框选第二个按钮，生成 btn_publish_confirm.png；
    3) 再用 MODE = "watch_title" 复制准确窗口标题，填入 TARGET_WINDOW_TITLE；
    4) 需要固定坐标兜底时，用 MODE = "pick_coord" 拾取坐标；
    5) 改回 MODE = "run" 正式运行，Ctrl+C 优雅退出。
"""

import ctypes
import logging
import os
import random
import sys
import time

import cv2
import numpy as np
import pyautogui
import pywintypes
import win32api
import win32con
import win32gui
import win32process
from PIL import ImageGrab

# ======================== 配置区（全部集中在这里） ========================
TARGET_WINDOW_TITLE = "TT语音"          # 目标窗口标题，包含该子串即可
TEMPLATE_IMAGE = "btn_publish.png"      # 第一步按钮模板（发布房间）
TEMPLATE_IMAGE_2 = "btn_publish_confirm.png"  # 第二步按钮模板（第一个按钮点完后出现的确认按钮）
TEMPLATE_PUBLISHING = "btn_publishing.png"    # 「发布中…」状态按钮模板（用于跳过本轮）
MATCH_CONFIDENCE = 0.85                 # 模板匹配置信度 0~1，越高越严格
BASE_INTERVAL_SEC = 5 * 60              # 基础间隔：5 分钟（每轮检查一次）
JITTER_RATIO = 0.20                     # 每轮等待的随机正负抖动比例（±20%）
ACTIVATE_RETRIES = 2                    # 激活目标窗口最多重试次数
RUN_IMMEDIATELY = True                  # 启动后是否立即跑第一轮（否则先等待一轮）
SHOW_COUNTDOWN = True                   # 等待期间显示距离下一轮的剩余时间

# 若为 True：检测到 TT 处于最小化时直接跳过本轮，不还原、不弹出窗口
SKIP_IF_TT_MINIMIZED = False

# 若为 True：点完第一个按钮后，再等待并点击第二个确认按钮（发布需要两步的场景）
USE_SECOND_CLICK = True

# 多尺度匹配：窗口被拉大/缩小、系统缩放变化时，按比例缩放模板再匹配
USE_MULTI_SCALE = True
SCALE_MIN = 0.75                        # 最小缩放比例
SCALE_MAX = 1.35                        # 最大缩放比例
SCALE_STEP = 0.05                       # 缩放步长

# 相对坐标兜底：图像匹配失败时，用上次命中的“按钮在窗口中的相对位置”换算坐标点击
USE_RATIO_FALLBACK = True

# 发布中检测：若界面已是「发布中…」状态，则本轮不点击，等下一轮再检查
USE_PUBLISHING_SKIP = True

# 备用方案：关掉图像匹配，改用固定坐标点击（把 True 改成 False 即可切换）
USE_IMAGE_MATCH = True
FIXED_CLICK_POINT = (960, 540)          # USE_IMAGE_MATCH=False 时使用的屏幕坐标

# 运行模式：run=正式循环 / watch_title=打印前台窗口标题 / pick_coord=拾取坐标
#          capture_template=框选按钮并保存模板图
MODE = "run"
# ======================================================================

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("tt_auto_publish")

# ---- Windows 系统参数：虚拟屏幕（多显示器时为负坐标起点） ----
SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77

# ---- 截图辅助用到的虚拟键码 ----
VK_F2 = 0x71
VK_ESCAPE = 0x1B


def enable_dpi_awareness():
    """开启 DPI 感知，避免 125%/150% 缩放下截图坐标与鼠标坐标对不上。"""
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)  # 2 = PER_MONITOR_DPI_AWARE
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:
            pass


def human_pause(min_sec=0.2, max_sec=0.6):
    """随机延时，模拟真人操作的节奏。"""
    time.sleep(random.uniform(min_sec, max_sec))


# ============================ 窗口相关函数 ============================

def safe_title(hwnd):
    """安全获取窗口标题，句柄失效时返回占位文本而不是抛异常。"""
    try:
        return win32gui.GetWindowText(hwnd) or "<无标题>"
    except pywintypes.error:
        return "<句柄已失效>"


def get_foreground_window():
    """获取当前前台窗口句柄。"""
    try:
        return win32gui.GetForegroundWindow()
    except pywintypes.error:
        return 0


def find_window(title_keyword):
    """
    按标题关键字枚举顶层可见窗口，返回句柄；找不到返回 None。
    优先精确匹配，其次按标题长度最短的模糊匹配。
    """
    if not title_keyword:
        log.warning("TARGET_WINDOW_TITLE 为空，无法查找窗口")
        return None

    keyword = title_keyword.lower()
    matched = []

    def _enum_callback(hwnd, _):
        try:
            if not win32gui.IsWindowVisible(hwnd):
                return
            text = win32gui.GetWindowText(hwnd).strip()
            if text and keyword in text.lower():
                matched.append((hwnd, text))
        except pywintypes.error:
            return

    try:
        win32gui.EnumWindows(_enum_callback, None)
    except pywintypes.error as exc:
        log.warning("枚举窗口失败：%s", exc)
        return None

    if not matched:
        return None

    matched.sort(key=lambda item: (item[1].lower() != keyword, len(item[1])))
    if len(matched) > 1:
        log.info("匹配到 %d 个窗口，选用标题最短的一个：%s", len(matched), matched[0][1])
    return matched[0][0]


def _force_foreground(hwnd):
    """
    强制把窗口调到前台。
    直接 SetForegroundWindow 常被系统前台锁拦截，这里用 AttachThreadInput
    临时附加输入线程，再 SetForegroundWindow + BringWindowToTop 提高成功率。

    注意：AttachThreadInput 在新版 Win11 的 UIPI（用户界面特权隔离）下有可能失效，
    例如跨完整性级别、目标进程受保护时会直接失败。这里只是“尽力而为”的增强手段：
    如果 AttachThreadInput 调用失败，不要中断流程，继续执行后面的
    ShowWindow / SetForegroundWindow / BringWindowToTop 置前逻辑即可。
    """
    fg_hwnd = get_foreground_window()
    if fg_hwnd == hwnd:
        return

    current_tid = win32api.GetCurrentThreadId()
    attached_tids = []
    try:
        for target_hwnd in (fg_hwnd, hwnd):
            if not target_hwnd:
                continue
            try:
                tid = win32process.GetWindowThreadProcessId(target_hwnd)[0]
            except pywintypes.error:
                continue
            if tid and tid != current_tid:
                try:
                    win32process.AttachThreadInput(current_tid, tid, True)
                    attached_tids.append(tid)
                except pywintypes.error:
                    # UIPI 下可能被拒绝：忽略失败，继续走后面的置前逻辑，不中断流程
                    pass

        win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
        win32gui.SetForegroundWindow(hwnd)
        win32gui.BringWindowToTop(hwnd)
    finally:
        for tid in attached_tids:
            try:
                win32process.AttachThreadInput(current_tid, tid, False)
            except pywintypes.error:
                pass


def wait_until_foreground(hwnd, timeout=1.2, interval=0.15):
    """
    轮询确认目标窗口是否真正进入前台：最多等待 timeout 秒，每 interval 秒检查一次。
    避免 API 调用返回后系统还没完成切换就继续往下走。
    """
    deadline = time.monotonic() + timeout
    while True:
        if get_foreground_window() == hwnd:
            return True
        if time.monotonic() >= deadline:
            return False
        time.sleep(interval)


def activate_window(hwnd, retries=ACTIVATE_RETRIES):
    """
    激活目标窗口：最小化先还原，再置前；最多重试 retries 次，每次重试带随机延时。
    置前请求发出后轮询确认（最多 1.2 秒，每 150ms 一次），确认成功才返回 True。
    返回 True/False，不抛异常。
    """
    for attempt in range(1, retries + 1):
        try:
            if win32gui.IsIconic(hwnd):
                win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
                human_pause(0.3, 0.8)

            _force_foreground(hwnd)

            # 不是调用完 API 就直接继续，而是轮询确认窗口真正到了前台
            if wait_until_foreground(hwnd, timeout=1.2, interval=0.15):
                log.info("激活成功：%s（第 %d 次尝试）", safe_title(hwnd), attempt)
                return True
            log.warning("第 %d 次激活未生效，窗口可能被其他窗口遮挡或前台锁未释放", attempt)
        except pywintypes.error as exc:
            log.warning("第 %d 次激活出错：%s", attempt, exc)

        if attempt < retries:
            human_pause(0.6, 1.6)  # 重试之间的随机延时

    return False


def get_window_rect(hwnd):
    """获取窗口屏幕矩形 (left, top, right, bottom)，失败返回 None。"""
    try:
        return win32gui.GetWindowRect(hwnd)
    except pywintypes.error:
        return None


def point_in_rect(x, y, rect):
    left, top, right, bottom = rect
    return left <= x <= right and top <= y <= bottom


def restore_foreground_window(hwnd):
    """切回之前保存的前台窗口。"""
    if not hwnd:
        log.info("原始前台窗口无效，跳过切回")
        return
    try:
        if not win32gui.IsWindow(hwnd):
            log.warning("原始前台窗口已关闭，无法切回")
            return
    except pywintypes.error:
        log.warning("原始前台窗口句柄已失效，无法切回")
        return

    if get_foreground_window() == hwnd:
        return
    if activate_window(hwnd):
        log.info("已切回原始前台窗口：%s", safe_title(hwnd))
    else:
        log.warning("切回原始前台窗口失败：%s", safe_title(hwnd))


# ============================ 截图与点击函数 ============================

def app_dir():
    """程序所在目录：源码运行时是脚本目录，打包成 exe 后是 exe 所在目录。"""
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    return os.path.dirname(os.path.abspath(__file__))


def resolve_path(path):
    """相对路径优先按 exe/脚本目录解析；打包后回退到 PyInstaller 解压目录。"""
    if os.path.isabs(path):
        return path
    candidate = os.path.join(app_dir(), path)
    if os.path.exists(candidate):
        return candidate
    bundle_dir = getattr(sys, "_MEIPASS", None)
    if bundle_dir:
        bundled = os.path.join(bundle_dir, path)
        if os.path.exists(bundled):
            return bundled
    return candidate


_TEMPLATE_CACHE = {}  # 模板绝对路径 -> (修改时间, 文件大小, 图像)


def load_template(path):
    """读取并缓存模板图片；文件被替换后自动重新加载，兼容中文路径。"""
    path = resolve_path(path)
    if not os.path.exists(path):
        raise FileNotFoundError("模板图片不存在：%s" % path)

    stat = os.stat(path)
    cached = _TEMPLATE_CACHE.get(path)
    if cached and cached[0] == stat.st_mtime_ns and cached[1] == stat.st_size:
        return cached[2]

    data = np.fromfile(path, dtype=np.uint8)
    image = cv2.imdecode(data, cv2.IMREAD_COLOR)
    if image is None:
        raise ValueError("模板图片无法解码（不是有效图片？）：%s" % path)
    _TEMPLATE_CACHE[path] = (stat.st_mtime_ns, stat.st_size, image)
    return image


def grab_screen():
    """
    截取整个虚拟屏幕（含多显示器），返回 (BGR ndarray, 屏幕原点)。
    原点可能为负数，匹配坐标需要加上它才能还原为真实屏幕坐标。
    """
    origin_x = ctypes.windll.user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
    origin_y = ctypes.windll.user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
    image = ImageGrab.grab(all_screens=True)
    bgr = cv2.cvtColor(np.array(image), cv2.COLOR_RGB2BGR)
    return bgr, (origin_x, origin_y)


def crop_to_window(screen, origin, target_hwnd):
    """
    把模板搜索范围裁剪到目标窗口，减少耗时并避免匹配到其他窗口的相似图案。
    返回 (裁剪后的截图, 裁剪区域在原截图中的偏移)；无法裁剪时返回原图。
    """
    if not target_hwnd:
        return screen, (0, 0)

    rect = get_window_rect(target_hwnd)
    if rect is None:
        return screen, (0, 0)

    screen_h, screen_w = screen.shape[:2]
    left = max(rect[0], origin[0])
    top = max(rect[1], origin[1])
    right = min(rect[2], origin[0] + screen_w)
    bottom = min(rect[3], origin[1] + screen_h)
    if right <= left or bottom <= top:
        return screen, (0, 0)

    x, y = left - origin[0], top - origin[1]
    return screen[y:bottom - origin[1], x:right - origin[0]], (x, y)


def _match_best(screen, template, confidence):
    """
    先按原始尺寸匹配；未达阈值且开启多尺度时，按比例缩放模板再匹配。
    返回 (最高相似度, 左上角坐标(截图坐标系), 实际使用的模板宽, 实际使用的模板高)。
    """
    screen_h, screen_w = screen.shape[:2]
    tpl_h, tpl_w = template.shape[:2]

    if tpl_h > screen_h or tpl_w > screen_w:
        return 0.0, None, tpl_w, tpl_h

    result = cv2.matchTemplate(screen, template, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)

    if max_val >= confidence or not USE_MULTI_SCALE:
        return max_val, max_loc, tpl_w, tpl_h

    # 多尺度扫描：窗口拉大/缩小后按钮像素尺寸会变化，用缩放后的模板再匹配
    scale = SCALE_MIN
    while scale <= SCALE_MAX + 1e-6:
        if abs(scale - 1.0) > 1e-6:
            new_w, new_h = int(round(tpl_w * scale)), int(round(tpl_h * scale))
            if 4 <= new_w <= screen_w and 4 <= new_h <= screen_h:
                scaled = cv2.resize(template, (new_w, new_h), interpolation=cv2.INTER_AREA)
                res = cv2.matchTemplate(screen, scaled, cv2.TM_CCOEFF_NORMED)
                _, val, _, loc = cv2.minMaxLoc(res)
                if val > max_val:
                    max_val, max_loc, tpl_w, tpl_h = val, loc, new_w, new_h
                if val >= confidence:
                    return val, loc, new_w, new_h
        scale += SCALE_STEP

    return max_val, max_loc, tpl_w, tpl_h


_RATIO_CACHE = {}  # 模板路径 -> (按钮中心相对窗口的 x/y 比例)


def detect_template(template_path, confidence=MATCH_CONFIDENCE, target_hwnd=None):
    """只判断模板是否出现在屏幕上（不移动鼠标、不点击），返回 True/False。"""
    try:
        template = load_template(template_path)
    except Exception as exc:
        log.warning("状态模板加载失败：%s", exc)
        return False

    screen, origin = grab_screen()
    search_screen, search_offset = crop_to_window(screen, origin, target_hwnd)
    max_val, max_loc, tpl_w, tpl_h = _match_best(search_screen, template, confidence)
    if max_loc is None or max_val < confidence:
        return False
    if target_hwnd:
        rect = get_window_rect(target_hwnd)
        if rect is None:
            return False
        center_x = origin[0] + search_offset[0] + max_loc[0] + tpl_w // 2
        center_y = origin[1] + search_offset[1] + max_loc[1] + tpl_h // 2
        if not point_in_rect(center_x, center_y, rect):
            return False
    log.info("命中状态模板「%s」：相似度 %.3f，位置 (%d, %d)",
             os.path.basename(template_path), max_val,
             origin[0] + search_offset[0] + max_loc[0],
             origin[1] + search_offset[1] + max_loc[1])
    return True


def _remember_ratio(template_path, hwnd, screen_x, screen_y):
    """记录按钮中心在窗口矩形内的相对位置（0~1），供下次匹配失败时兜底。"""
    rect = get_window_rect(hwnd)
    if rect is None:
        return
    left, top, right, bottom = rect
    width, height = right - left, bottom - top
    if width <= 0 or height <= 0:
        return
    _RATIO_CACHE[template_path] = ((screen_x - left) / width, (screen_y - top) / height)
    log.info("已记录按钮相对位置：%s -> (%.4f, %.4f)",
             os.path.basename(template_path), *_RATIO_CACHE[template_path])


def _click_ratio(template_path, target_hwnd):
    """按记录下来的相对位置换算绝对坐标点击（窗口移动/缩放后的兜底方案）。"""
    ratio = _RATIO_CACHE.get(template_path)
    if ratio is None:
        log.warning("没有可用的相对位置记录，无法兜底：%s", os.path.basename(template_path))
        return False

    rect = get_window_rect(target_hwnd)
    if rect is None:
        return False
    left, top, right, bottom = rect
    click_x = int(left + ratio[0] * (right - left))
    click_y = int(top + ratio[1] * (bottom - top))

    if not point_in_rect(click_x, click_y, rect):
        log.warning("相对坐标兜底失败：换算点 (%d, %d) 不在目标窗口内", click_x, click_y)
        return False
    if get_foreground_window() != target_hwnd:
        log.warning("点击前发现目标窗口已不在前台（被遮挡），跳过兜底点击")
        return False

    click_x += random.randint(-2, 2)
    click_y += random.randint(-2, 2)
    log.warning("图像匹配失败，改用相对坐标兜底点击：%s (%d, %d)",
                os.path.basename(template_path), click_x, click_y)
    # 注意：这里同样是 SendInput 级别的事件模拟，前台被遮挡或客户端加固时会点不动
    pyautogui.moveTo(click_x, click_y,
                     duration=random.uniform(0.25, 0.60),
                     tween=pyautogui.easeInOutQuad)
    human_pause(0.08, 0.25)
    pyautogui.click()
    return True


def click_by_image(template_path=TEMPLATE_IMAGE, confidence=MATCH_CONFIDENCE, target_hwnd=None,
                   log_miss=True, allow_ratio=True):
    """
    OpenCV 模板匹配找按钮 -> 移动鼠标 -> 点击。全程随机延时。
    返回 True/False，失败只记录日志。
    """
    try:
        template = load_template(template_path)
    except Exception as exc:
        log.error("模板图片加载失败：%s", exc)
        return False

    screen, origin = grab_screen()
    search_screen, search_offset = crop_to_window(screen, origin, target_hwnd)
    screen_h, screen_w = search_screen.shape[:2]

    # 先原始尺寸匹配，未达阈值再按比例缩放模板多尺度匹配
    max_val, max_loc, tpl_w, tpl_h = _match_best(search_screen, template, confidence)
    if max_loc is None:
        log.error("模板尺寸(%dx%d)大于屏幕截图(%dx%d)，无法匹配", tpl_w, tpl_h, screen_w, screen_h)
        return False

    # 可选策略（按需启用，默认保持上面的单一最优点）：
    # 收集所有高于置信度的匹配点，再挑“离目标窗口中心最近”的那一个，
    # 适合界面里存在多个外观相同的按钮、且只需要点窗口中那个的场景。
    #
    # matches = np.where(result >= confidence)
    # if len(matches[0]) > 0:
    #     rect_for_pick = get_window_rect(target_hwnd) if target_hwnd else None
    #     if rect_for_pick:
    #         win_cx = (rect_for_pick[0] + rect_for_pick[2]) // 2
    #         win_cy = (rect_for_pick[1] + rect_for_pick[3]) // 2
    #     else:
    #         win_cx = origin[0] + screen_w // 2
    #         win_cy = origin[1] + screen_h // 2
    #     best_loc, best_dist = None, None
    #     for pt_y, pt_x in zip(matches[0], matches[1]):
    #         cx = origin[0] + int(pt_x) + tpl_w // 2
    #         cy = origin[1] + int(pt_y) + tpl_h // 2
    #         dist = (cx - win_cx) ** 2 + (cy - win_cy) ** 2
    #         if best_dist is None or dist < best_dist:
    #             best_dist, best_loc = dist, (int(pt_x), int(pt_y))
    #     max_loc = best_loc
    #     max_val = float(result[max_loc[1], max_loc[0]])

    if max_val < confidence:
        if log_miss:
            log.warning("未找到按钮「%s」，最高相似度 %.3f < 阈值 %.2f",
                        os.path.basename(template_path), max_val, confidence)
        if allow_ratio and USE_RATIO_FALLBACK and target_hwnd:
            return _click_ratio(template_path, target_hwnd)
        return False

    center_x = origin[0] + search_offset[0] + max_loc[0] + tpl_w // 2
    center_y = origin[1] + search_offset[1] + max_loc[1] + tpl_h // 2

    if target_hwnd:
        rect = get_window_rect(target_hwnd)
        if rect is None:
            log.warning("无法获取目标窗口位置，放弃点击")
            return False
        if not point_in_rect(center_x, center_y, rect):
            log.warning("匹配点 (%d, %d) 不在目标窗口内，可能匹配到了其他区域的相似图像，跳过",
                        center_x, center_y)
            return False
        if get_foreground_window() != target_hwnd:
            log.warning("点击前发现目标窗口已不在前台（被遮挡），跳过本轮点击")
            return False
        if USE_RATIO_FALLBACK:
            _remember_ratio(template_path, target_hwnd, center_x, center_y)

    click_x = center_x + random.randint(-2, 2)
    click_y = center_y + random.randint(-2, 2)

    # 注意：下面是 SendInput 级别的事件模拟（pyautogui 的鼠标移动/点击），
    # 不是驱动级硬件模拟。若客户端使用 RawInput / DirectInput 读取输入，
    # 或做了输入加固，就算窗口在前台也可能“点不动”，这属于脚本无法绕过的限制。
    pyautogui.moveTo(click_x, click_y,
                     duration=random.uniform(0.25, 0.60),
                     tween=pyautogui.easeInOutQuad)
    human_pause(0.08, 0.25)
    pyautogui.click()
    log.info("已点击按钮：相似度 %.3f，坐标 (%d, %d)", max_val, click_x, click_y)
    return True


def click_by_fixed_point(point=FIXED_CLICK_POINT, target_hwnd=None):
    """
    备用方案：固定屏幕坐标点击（不需要模板图片）。
    与 click_by_image 二选一，由 USE_IMAGE_MATCH 开关控制。
    """
    if not point:
        log.warning("未配置 FIXED_CLICK_POINT，跳过点击")
        return False

    base_x, base_y = point
    if target_hwnd:
        rect = get_window_rect(target_hwnd)
        if rect is None:
            log.warning("无法获取目标窗口位置，放弃点击")
            return False
        if not point_in_rect(base_x, base_y, rect):
            log.warning("固定坐标 (%d, %d) 不在目标窗口内，跳过点击", base_x, base_y)
            return False
        if get_foreground_window() != target_hwnd:
            log.warning("点击前发现目标窗口已不在前台（被遮挡），跳过本轮点击")
            return False

    click_x = base_x + random.randint(-2, 2)
    click_y = base_y + random.randint(-2, 2)

    # 注意：下面同样是 SendInput 级别的事件模拟（pyautogui 的鼠标移动/点击），
    # 若客户端使用 RawInput / DirectInput 或做了输入加固，前台状态下也可能点不动。
    pyautogui.moveTo(click_x, click_y,
                     duration=random.uniform(0.25, 0.60),
                     tween=pyautogui.easeInOutQuad)
    human_pause(0.08, 0.25)
    pyautogui.click()
    log.info("已按固定坐标点击：(%d, %d)", click_x, click_y)
    return True


# ============================ 单轮流程与主循环 ============================

def wait_and_click_image(template_path=TEMPLATE_IMAGE_2, confidence=MATCH_CONFIDENCE,
                         target_hwnd=None, timeout=8.0, interval=0.4, success_template=None):
    """
    轮询等待第二个按钮出现后再点击。
    若先检测到 success_template（通常是「发布中…」），说明本次无需二次确认，直接视为成功。
    """
    deadline = time.monotonic() + timeout
    while True:
        # 优先检查发布状态：原尺寸即可命中时，无需再扫描确认按钮的多个尺度
        if success_template and detect_template(success_template, confidence, target_hwnd):
            log.info("未出现第二个确认按钮，但界面已进入发布中，视为发布成功")
            return True
        # 轮询阶段不做相对坐标兜底，避免弹窗还没出来就按比例乱点
        if click_by_image(template_path, confidence, target_hwnd, log_miss=False, allow_ratio=False):
            return True
        if time.monotonic() >= deadline:
            break
        time.sleep(random.uniform(interval * 0.8, interval * 1.2))

    # 超时后再给一次兜底机会（此时弹窗应已渲染完成）
    if click_by_image(template_path, confidence, target_hwnd, log_miss=True, allow_ratio=True):
        return True
    log.warning("等待 %.1f 秒仍未出现第二个按钮「%s」",
                timeout, os.path.basename(template_path))
    return False


def run_once():
    """执行一轮：保存前台 -> 找窗口 -> 激活 -> 点击 -> 切回。返回状态字符串。"""
    original_hwnd = get_foreground_window()
    log.info("已保存原始前台窗口：%s (hwnd=%s)", safe_title(original_hwnd), original_hwnd)

    hwnd = find_window(TARGET_WINDOW_TITLE)
    if not hwnd:
        log.warning("未找到目标窗口：%s（请先用 watch_title 模式确认标题）", TARGET_WINDOW_TITLE)
        return "未找到目标窗口"

    # 可选开关：TT 最小化时直接跳过本轮，不还原、不弹出窗口
    if SKIP_IF_TT_MINIMIZED:
        try:
            if win32gui.IsIconic(hwnd):
                log.info("检测到 TT 处于最小化，SKIP_IF_TT_MINIMIZED=True，跳过本轮")
                return "TT 已最小化，已跳过"
        except pywintypes.error as exc:
            log.warning("检测最小化状态失败：%s", exc)
            return "检测最小化状态失败"

    if not activate_window(hwnd):
        log.warning("激活目标窗口失败（可能被其他窗口遮挡或权限不足），跳过本轮")
        return "激活目标窗口失败"

    # 原始前台窗口本身就是 TT 时，无需再切回，避免无意义的重复激活
    original_is_target = (original_hwnd == hwnd)

    # 已经是「发布中…」状态：本轮不点击，等下一个周期再检查
    if USE_PUBLISHING_SKIP and detect_template(TEMPLATE_PUBLISHING, MATCH_CONFIDENCE, hwnd):
        log.info("界面当前已是「发布中…」，本轮跳过发布，等待下一轮")
        if not original_is_target:
            restore_foreground_window(original_hwnd)
        return "已在发布中，跳过本轮"

    status = "点击失败"
    try:
        human_pause(0.4, 1.2)  # 等界面稳定
        if USE_IMAGE_MATCH:
            first_ok = click_by_image(TEMPLATE_IMAGE, MATCH_CONFIDENCE, hwnd)
        else:
            first_ok = click_by_fixed_point(FIXED_CLICK_POINT, hwnd)

        if not first_ok:
            status = "第一步未找到按钮/点击失败"
        elif USE_IMAGE_MATCH and USE_SECOND_CLICK:
            human_pause(0.4, 0.8)  # 给弹窗一点起始时间，随后轮询等待
            if wait_and_click_image(
                    TEMPLATE_IMAGE_2, MATCH_CONFIDENCE, hwnd, timeout=8.0,
                    success_template=TEMPLATE_PUBLISHING if USE_PUBLISHING_SKIP else None):
                status = "发布流程成功"
            else:
                status = "第一步成功，第二步未找到按钮"
        else:
            status = "点击成功"
    finally:
        human_pause(0.5, 1.5)
        if original_is_target:
            log.info("原始前台窗口就是 TT 本身，跳过切回窗口逻辑")
        else:
            restore_foreground_window(original_hwnd)

    return status


def next_wait_seconds():
    """基础间隔 + 随机正负抖动，避免固定周期。"""
    low = max(1.0, BASE_INTERVAL_SEC * (1 - JITTER_RATIO))
    high = BASE_INTERVAL_SEC * (1 + JITTER_RATIO)
    return random.uniform(low, high)


def wait_with_countdown(seconds):
    """等待并显示剩余时间；控制台每秒刷新，重定向到日志时每分钟记录一次。"""
    if not SHOW_COUNTDOWN:
        time.sleep(seconds)
        return

    deadline = time.monotonic() + seconds
    interactive = sys.stdout.isatty()
    last_logged_minute = None

    while True:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break

        total_seconds = max(1, int(remaining + 0.999))
        minutes, secs = divmod(total_seconds, 60)
        if interactive:
            print("\r距离下一轮还有 %02d:%02d " % (minutes, secs), end="", flush=True)
        elif minutes != last_logged_minute:
            log.info("距离下一轮还剩约 %d 分 %02d 秒", minutes, secs)
            last_logged_minute = minutes

        time.sleep(min(1.0, remaining))

    if interactive:
        print("\r距离下一轮还有 00:00，开始执行……", flush=True)


def print_disclaimer():
    """在命令行醒目打印启动免责声明与使用限制（保护作者，使用者需先知悉）。"""
    banner = (
        "=" * 68 + "\n"
        "  TT 语音（开黑版）桌面自动化演示脚本 · 启动声明与使用限制\n"
        "=" * 68 + "\n"
        "  1. 本脚本仅供编程学习与自动化原理演示，禁止用于任何商业用途或真实业务。\n"
        "  2. 目标客户端用户协议通常禁止自动化操作；使用本脚本存在账号被限制、\n"
        "     封禁等风险，由此造成的一切后果由使用者自行承担，作者不承担任何责任。\n"
        "  3. 软件按「现状（AS IS）」提供，不附带任何明示或默示担保（包括但不限于\n"
        "     可用性、准确性、适销性或特定用途适用性）。\n"
        "  4. 仅适配 TT 语音「开黑版」Windows 电脑客户端；不适用于「娱乐版」PC 端，\n"
        "     也不适用于手机 App、模拟器投屏或网页版。\n"
        "  5. 本脚本不含进程注入、抓包、逆向工程、内存读写、验证码绕过、\n"
        "     多账号/代理轮换或反检测对抗，也不绕过客户端输入加固与行为风控。\n"
        "  6. 使用者须遵守目标软件用户协议及当地法律法规；违规或不当使用由\n"
        "     使用者自负其责。\n"
        "  7. 版权署名：Assassin085401\n"
        "     主页：https://github.com/Assassin085401\n"
        "=" * 68
    )
    print(banner)


def main_loop():
    """主循环：每轮结束后随机等待，再进入下一轮；Ctrl+C 优雅退出。"""
    log.info("启动完成 | 目标窗口：%s | 模板：%s | 置信度：%.2f | 基础间隔：%.0f 秒（±%.0f%%）",
             TARGET_WINDOW_TITLE, TEMPLATE_IMAGE, MATCH_CONFIDENCE,
             BASE_INTERVAL_SEC, JITTER_RATIO * 100)
    log.info("按 Ctrl+C 可随时优雅退出（鼠标移到屏幕角落也会触发安全中断）")

    round_no = 0
    wait_sec = None
    try:
        while True:
            if not (RUN_IMMEDIATELY and round_no == 0):
                if wait_sec is None:
                    wait_sec = next_wait_seconds()
                log.info("等待 %.1f 秒（约 %.1f 分钟）后开始下一轮……", wait_sec, wait_sec / 60)
                wait_with_countdown(wait_sec)

            round_no += 1
            log.info("===== 第 %d 轮开始 =====", round_no)
            started = time.time()
            try:
                status = run_once()
            except pyautogui.FailSafeException:
                log.warning("触发 pyautogui 安全中断（鼠标移到屏幕角落），停止运行")
                break
            except Exception as exc:  # 单轮异常不退出，进入下一轮
                log.exception("本轮执行出现异常，已跳过：%s", exc)
                status = "异常：%s" % exc

            elapsed = time.time() - started
            wait_sec = next_wait_seconds()
            log.info("===== 第 %d 轮结束 | 状态：%s | 本轮耗时 %.1f 秒 | 下次等待 %.1f 秒（约 %.1f 分钟） =====",
                     round_no, status, elapsed, wait_sec, wait_sec / 60)
    except KeyboardInterrupt:
        log.info("收到 Ctrl+C，已安全退出主循环")


# ============================ 辅助小工具 ============================

def watch_foreground_title():
    """持续打印当前前台窗口标题，方便复制准确的窗口标题。Ctrl+C 退出。"""
    print("持续打印前台窗口标题（切换窗口即可看到变化），Ctrl+C 退出：")
    last_title = None
    try:
        while True:
            hwnd = get_foreground_window()
            title = safe_title(hwnd)
            if title != last_title:
                print("hwnd=%s  标题=%r" % (hwnd, title))
                last_title = title
            time.sleep(0.3)
    except KeyboardInterrupt:
        print("\n已退出")


def pick_coordinate():
    """坐标拾取：把鼠标移到目标位置，输出屏幕上对应的坐标。Ctrl+C 退出。"""
    print("请在 3 秒内把鼠标移动到要点击的位置……")
    for i in (3, 2, 1):
        print(i)
        time.sleep(1)

    print("已开始拾取坐标（移动鼠标会实时刷新），Ctrl+C 退出：")
    last_point = None
    try:
        while True:
            pos = pyautogui.position()
            point = (int(pos.x), int(pos.y))
            if point != last_point:
                print("当前坐标: (%d, %d)" % point)
                last_point = point
            time.sleep(0.2)
    except KeyboardInterrupt:
        if last_point:
            print("\n已退出，可把 %r 填入 FIXED_CLICK_POINT" % (last_point,))
        else:
            print("\n已退出")


def _wait_hotkey_press(vk_codes, poll=0.05):
    """
    轮询等待指定虚拟键之一被按下，返回触发的键码。
    只响应“按下瞬间”（检测按下沿），避免长按重复触发；不依赖第三方热键库。
    """
    pressed_before = {vk: False for vk in vk_codes}
    while True:
        for vk in vk_codes:
            down = bool(win32api.GetAsyncKeyState(vk) & 0x8000)
            if down and not pressed_before[vk]:
                return vk
            pressed_before[vk] = down
        time.sleep(poll)


def _capture_point(tip):
    """提示用户把鼠标移到目标点后按 F2 记录坐标；按 Esc 取消并返回 None。"""
    print(tip)
    vk = _wait_hotkey_press([VK_F2, VK_ESCAPE])
    if vk == VK_ESCAPE:
        return None
    pos = pyautogui.position()
    point = (int(pos.x), int(pos.y))
    print("  已记录：(%d, %d)" % point)
    human_pause(0.3, 0.6)
    return point


def capture_template(output_path=TEMPLATE_IMAGE):
    """
    按钮截图辅助：框选按钮并保存为模板图。
    操作：鼠标移到按钮左上角按 F2，再移到右下角按 F2，Esc 取消。
    结束后会自动在整屏上验证一次匹配效果，并给出 MATCH_CONFIDENCE 建议。
    """
    print("=" * 64)
    print("按钮截图辅助：请先把 TT 界面上的目标按钮完整露出来（不要被其他窗口遮挡）")
    print("操作：鼠标移到按钮【左上角】按 F2；再移到【右下角】按 F2；按 Esc 取消")
    print("=" * 64)

    for i in (3, 2, 1):
        print("倒计时 %d ..." % i)
        time.sleep(1)

    top_left = _capture_point("① 把鼠标移到按钮【左上角】，按 F2：")
    if not top_left:
        print("已取消")
        return
    bottom_right = _capture_point("② 把鼠标移到按钮【右下角】，按 F2：")
    if not bottom_right:
        print("已取消")
        return

    x1, x2 = sorted((top_left[0], bottom_right[0]))
    y1, y2 = sorted((top_left[1], bottom_right[1]))
    width, height = x2 - x1, y2 - y1
    if width < 8 or height < 8:
        print("选区太小（%dx%d），已放弃，请重新框选" % (width, height))
        return

    screen, origin = grab_screen()
    rel_left, rel_top = x1 - origin[0], y1 - origin[1]
    crop = screen[max(rel_top, 0):rel_top + height, max(rel_left, 0):rel_left + width]
    if crop.size == 0:
        print("截图区域超出屏幕范围，已放弃，请重新框选")
        return

    path = output_path if os.path.isabs(output_path) else os.path.join(app_dir(), output_path)
    ok, buffer = cv2.imencode(".png", crop)
    if not ok:
        print("图片编码失败，未保存")
        return
    buffer.tofile(path)  # 用 tofile 写文件，兼容中文路径
    print("已保存模板：%s（%dx%d 像素）" % (path, crop.shape[1], crop.shape[0]))

    # 立即在整屏上验证一次，确认模板能被稳定匹配
    screen_now, origin_now = grab_screen()
    if crop.shape[0] > screen_now.shape[0] or crop.shape[1] > screen_now.shape[1]:
        print("警告：模板尺寸大于屏幕截图，无法匹配")
        return

    result = cv2.matchTemplate(screen_now, crop, cv2.TM_CCOEFF_NORMED)
    _, max_val, _, max_loc = cv2.minMaxLoc(result)
    hit_x = origin_now[0] + max_loc[0] + crop.shape[1] // 2
    hit_y = origin_now[1] + max_loc[1] + crop.shape[0] // 2
    print("验证：当前屏幕最高相似度 %.3f，命中中心 (%d, %d)" % (max_val, hit_x, hit_y))
    if max_val >= 0.95:
        print("模板质量良好，MATCH_CONFIDENCE 保持 0.85 左右即可")
    elif max_val >= 0.85:
        print("可用，建议把 MATCH_CONFIDENCE 设为 %.2f" % max(0.75, max_val - 0.05))
    else:
        print("相似度偏低：模板可能含动态内容或已被遮挡，建议只截按钮本身后重新框选")


if __name__ == "__main__":
    enable_dpi_awareness()
    pyautogui.FAILSAFE = True     # 鼠标甩到屏幕左上角可紧急中断
    pyautogui.PAUSE = 0.05

    if MODE == "watch_title":
        watch_foreground_title()
    elif MODE == "pick_coord":
        pick_coordinate()
    elif MODE == "capture_template":
        capture_template(TEMPLATE_IMAGE)
    elif MODE == "capture_template_2":
        capture_template(TEMPLATE_IMAGE_2)
    elif MODE == "capture_template_3":
        capture_template(TEMPLATE_PUBLISHING)
    elif MODE == "run":
        print_disclaimer()
        if sys.stdout.isatty():
            try:
                input("阅读完毕，按 Enter 继续启动（Ctrl+C 退出）...")
            except KeyboardInterrupt:
                print("\n已取消启动")
                sys.exit(0)
        main_loop()
    else:
        log.error("未知 MODE：%s（可选 run / watch_title / pick_coord / capture_template / capture_template_2）", MODE)

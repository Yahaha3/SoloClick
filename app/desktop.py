"""
点了么 · PUNCH
--------------
桌面入口：pywebview 承载 HTML 界面，core.py 负责 Win32 键盘钩子与连点。

注意：pywebview 会把 js_api 上所有「非下划线」属性递归暴露给前端，
所以内部状态一律用 _ 前缀，对外只留一组扁平方法。
"""

from __future__ import annotations

import ctypes
import json
import os
import shutil
import sys
import threading
import time
import uuid
from ctypes import wintypes
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
if not (APP_DIR / "index.html").exists():  # onefile 打包后的兜底
    APP_DIR = Path(getattr(sys, "_MEIPASS", APP_DIR)) / "app"
ROOT = APP_DIR.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import core  # noqa: E402

import webview  # noqa: E402

try:
    import psutil
except ImportError:  # 性能读数只是锦上添花
    psutil = None

CFG_DIR = Path(os.environ.get("APPDATA", str(Path.home()))) / "DianLeMe"
LEGACY_DIR = CFG_DIR.with_name("SoloClick")  # 旧名字留下的配置，首次启动顺手搬过来
AUTOSAVE = CFG_DIR / "last.json"
GEOMETRY = CFG_DIR / "window.json"

MIN_INTERVAL, MAX_INTERVAL = 1, 60000
DEFAULT_SIZE = (1120, 780)

# 窗口引用不能挂在 Api 实例上，否则会被 pywebview 序列化暴露给前端
_WINDOW = None

# ---------- 无边框窗口的自定义缩放 ----------
# 注意：core.py 会给 ctypes.windll.user32.GetCursorPos 设 argtypes（用它自己的 POINT），
# 而 windll.user32 是全进程共享的单例。这里单独开一个 WinDLL 实例，避免两边的
# 结构体类型互相顶掉 —— 否则 _resize_loop 会抛 ArgumentError，拖拽缩放直接失效。
_user32 = ctypes.WinDLL("user32", use_last_error=True)
VK_LBUTTON = 0x01
SWP_NOZORDER = 0x0004
SWP_NOACTIVATE = 0x0010
RESIZE_EDGES = {"n", "s", "e", "w", "ne", "nw", "se", "sw"}
MIN_SIZE = (320, 220)  # 逻辑像素：可以一路缩到「缩略图」尺寸

# 窗口几何：GetWindowPlacement 记得最大化之前的正常尺寸
SW_SHOWMAXIMIZED = 3
MONITOR_DEFAULTTONEAREST = 2
WM_SETICON = 0x0080
IMAGE_ICON = 1
LR_LOADFROMFILE = 0x0010


class WINDOWPLACEMENT(ctypes.Structure):
    _fields_ = [
        ("length", wintypes.UINT),
        ("flags", wintypes.UINT),
        ("showCmd", wintypes.UINT),
        ("ptMinPosition", wintypes.POINT),
        ("ptMaxPosition", wintypes.POINT),
        ("rcNormalPosition", wintypes.RECT),
    ]


class MONITORINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("rcMonitor", wintypes.RECT),
        ("rcWork", wintypes.RECT),
        ("dwFlags", wintypes.DWORD),
    ]



def _hwnd():
    """取本进程的顶层窗口句柄（pywebview 的 native 是 WinForms 窗体）。"""
    if _WINDOW is not None:
        native = getattr(_WINDOW, "native", None)
        try:
            if native is not None:
                return int(native.Handle.ToInt64())
        except Exception:
            pass

    pid = os.getpid()
    found: list[int] = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def enum_proc(hwnd, _):
        owner = wintypes.DWORD()
        _user32.GetWindowThreadProcessId(hwnd, ctypes.byref(owner))
        if owner.value == pid and _user32.IsWindowVisible(hwnd):
            rect = wintypes.RECT()
            _user32.GetWindowRect(hwnd, ctypes.byref(rect))
            if rect.right - rect.left > 200 and rect.bottom - rect.top > 140:
                found.append(int(hwnd))
        return True

    _user32.EnumWindows(enum_proc, 0)
    return found[0] if found else 0


def _is_maximized() -> bool:
    hwnd = _hwnd()
    return bool(hwnd and _user32.IsZoomed(hwnd))


# ---------- 窗口大小 / 位置的记忆 ----------
def _scale_of(hwnd) -> float:
    try:
        return (_user32.GetDpiForWindow(hwnd) or 96) / 96.0
    except Exception:
        return 1.0


def load_geometry():
    """读取上次退出时的窗口矩形（逻辑像素）；不可用时返回 None 走默认居中。"""
    try:
        data = json.loads(GEOMETRY.read_text(encoding="utf-8"))
        w, h = int(data["w"]), int(data["h"])
        x, y = int(data["x"]), int(data["y"])
    except Exception:
        return None
    if w < MIN_SIZE[0] or h < MIN_SIZE[1]:
        return None
    return {"x": x, "y": y, "w": w, "h": h, "max": bool(data.get("max"))}


def _snapshot_geometry():
    """当前窗口的正常态矩形（逻辑像素）+ 是否最大化。"""
    hwnd = _hwnd()
    if not hwnd:
        return None
    wp = WINDOWPLACEMENT()
    wp.length = ctypes.sizeof(WINDOWPLACEMENT)
    if not _user32.GetWindowPlacement(hwnd, ctypes.byref(wp)):
        return None
    r = wp.rcNormalPosition
    scale = _scale_of(hwnd)
    return {
        "x": round(r.left / scale),
        "y": round(r.top / scale),
        "w": max(MIN_SIZE[0], round((r.right - r.left) / scale)),
        "h": max(MIN_SIZE[1], round((r.bottom - r.top) / scale)),
        "max": wp.showCmd == SW_SHOWMAXIMIZED,
    }


_LAST_GEO = None


def save_geometry(force=True):
    """落盘窗口几何；force=False 时只在变化后写，供后台看门狗反复调用。"""
    global _LAST_GEO
    snap = _snapshot_geometry()
    if not snap:
        return
    if not force and snap == _LAST_GEO:
        return
    _LAST_GEO = snap
    try:
        CFG_DIR.mkdir(parents=True, exist_ok=True)
        GEOMETRY.write_text(json.dumps(snap), encoding="utf-8")
    except Exception:
        pass


def _geometry_keeper():
    """每秒巡检一次：拖拽缩放、最大化、被强杀之前都能记住尺寸。"""
    while True:
        time.sleep(1.2)
        try:
            save_geometry(force=False)
        except Exception:
            pass


def _ensure_on_screen():
    """换过显示器 / 拔掉扩展屏后，别把窗口留在看不见的地方。"""
    hwnd = _hwnd()
    if not hwnd or _user32.IsZoomed(hwnd) or _user32.IsIconic(hwnd):
        return
    rect = wintypes.RECT()
    if not _user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        return
    info = MONITORINFO()
    info.cbSize = ctypes.sizeof(MONITORINFO)
    hmon = _user32.MonitorFromWindow(hwnd, MONITOR_DEFAULTTONEAREST)
    if not hmon or not _user32.GetMonitorInfoW(hmon, ctypes.byref(info)):
        return
    work = info.rcWork
    w = min(rect.right - rect.left, work.right - work.left)
    h = min(rect.bottom - rect.top, work.bottom - work.top)
    x = min(max(rect.left, work.left), work.right - w)
    y = min(max(rect.top, work.top), work.bottom - h)
    if (x, y, w, h) != (rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top):
        _user32.SetWindowPos(hwnd, 0, x, y, w, h, SWP_NOZORDER | SWP_NOACTIVATE)


def _set_window_icon():
    """无边框窗口也要有自己的任务栏图标。"""
    ico = APP_DIR / "assets" / "dianleme.ico"
    hwnd = _hwnd()
    if not ico.exists() or not hwnd:
        return
    _user32.LoadImageW.restype = ctypes.c_void_p
    for size, which in ((32, 1), (16, 0)):
        hicon = _user32.LoadImageW(None, str(ico), IMAGE_ICON, size, size, LR_LOADFROMFILE)
        if hicon:
            _user32.SendMessageW(hwnd, WM_SETICON, which, hicon)


def _apply_geometry(geo):
    """按记忆的矩形精确落位。pywebview 的 width/height 会带上 16×39 的边框误差，这里以物理像素为准。"""
    hwnd = _hwnd()
    if not hwnd or not geo:
        return
    scale = _scale_of(hwnd)
    x, y = round(geo["x"] * scale), round(geo["y"] * scale)
    w, h = round(geo["w"] * scale), round(geo["h"] * scale)
    if _user32.IsZoomed(hwnd):
        _user32.ShowWindow(hwnd, 9)  # SW_RESTORE
    _user32.SetWindowPos(hwnd, 0, x, y, w, h, SWP_NOZORDER | SWP_NOACTIVATE)


_REVEALED = False


def _reveal():
    """窗口先隐藏着建好，摆到正确位置再显示，避免启动时先闪一下错误尺寸。"""
    global _REVEALED
    if _REVEALED:
        return
    _REVEALED = True
    try:
        _apply_geometry(_GEO)
        if _GEO and _GEO.get("max"):
            hwnd = _hwnd()
            if hwnd:
                _user32.ShowWindow(hwnd, SW_SHOWMAXIMIZED)
    except Exception:
        pass
    try:
        _ensure_on_screen()
        _set_window_icon()
    except Exception:
        pass
    if _WINDOW is not None:
        try:
            _WINDOW.show()
        except Exception:
            pass


def _migrate_legacy():
    """旧名字 SoloClick 的配置，第一次启动时搬到 DianLeMe 下。"""
    if not LEGACY_DIR.exists():
        return
    try:
        CFG_DIR.mkdir(parents=True, exist_ok=True)
        for name in ("last.json", "window.json"):
            src, dst = LEGACY_DIR / name, CFG_DIR / name
            if src.exists() and not dst.exists():
                shutil.copy2(src, dst)
    except Exception:
        pass


_GEO = None


class Api:
    def __init__(self) -> None:
        self._engine = core.EngineController()
        self._tasks: list[dict] = []
        self._cfg = "untitled"
        self._lock = threading.RLock()
        self._proc = psutil.Process(os.getpid()) if psutil else None
        if self._proc:
            self._proc.cpu_percent(interval=None)  # 首次调用用于建立基线
        self._load_autosave()
        # F8 全局切换监听：钩子线程里只做派发，重活交给后台线程
        self._engine.set_hotkey(core.HOTKEY_VK, self._on_hotkey)

    # ---------- 监听 ----------
    def _on_hotkey(self):
        """跑在低级键盘钩子里，必须立刻返回，否则系统会判定钩子超时。"""
        threading.Thread(target=self._apply_hotkey, daemon=True).start()

    def _apply_hotkey(self):
        with self._lock:
            self._engine.set_hook_active(not self._engine.is_hook_active())
            active = self._engine.is_hook_active()
            if not active:
                self._engine.stop_all()
        self._notify_hook(active)

    @staticmethod
    def _notify_hook(active: bool):
        if _WINDOW is None:
            return
        try:
            _WINDOW.evaluate_js(
                "window.__onHook && window.__onHook(%s)" % ("true" if active else "false")
            )
        except Exception:
            pass

    # ---------- 内部 ----------
    @staticmethod
    def _sanitize(key, interval, mode):
        key = str(key or "").strip().lower()
        if not key:
            raise ValueError("目标按键不能为空")
        try:
            interval = int(interval)
        except (TypeError, ValueError):
            raise ValueError("间隔必须是整数")
        if not (MIN_INTERVAL <= interval <= MAX_INTERVAL):
            raise ValueError("间隔需在 1 – 60000 毫秒之间")
        mode = "hold" if str(mode).lower() == "hold" else "toggle"
        return key, interval, mode

    def _autosave(self):
        try:
            CFG_DIR.mkdir(parents=True, exist_ok=True)
            payload = {
                "version": 4,
                "mutex_mode": self._engine.mutex_mode,
                "injection_mode": self._engine.get_injection_mode(),
                "tasks": [
                    {
                        "id": t["id"],
                        "key": t["key"],
                        "interval": t["interval"],
                        "mode": t["mode"],
                        "enabled": t.get("enabled", True),
                    }
                    for t in self._tasks
                ],
            }
            AUTOSAVE.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception:
            pass

    def _load_autosave(self):
        if not AUTOSAVE.exists():
            return
        try:
            data = json.loads(AUTOSAVE.read_text(encoding="utf-8"))
        except Exception:
            return
        self._engine.set_mutex_mode(bool(data.get("mutex_mode")))
        self._engine.set_injection_mode(data.get("injection_mode") or "auto")
        for t in data.get("tasks", []):
            try:
                key, interval, mode = self._sanitize(t.get("key"), t.get("interval"), t.get("mode"))
            except ValueError:
                continue
            tid = str(t.get("id") or uuid.uuid4())
            enabled = bool(t.get("enabled", True))
            self._tasks.append(
                {"id": tid, "key": key, "interval": interval, "mode": mode, "enabled": enabled}
            )
            self._engine.add_task(tid, key, interval, mode, enabled)

    def _rebuild_engine(self):
        """按键或参数变化后必须重建 ClickTask —— vk 码在构造时就固定了。"""
        running = {t["id"] for t in self._tasks if self._engine.get_task_status(t["id"])}
        for tid in list(self._engine.tasks.keys()):
            self._engine.remove_task(tid)
        for t in self._tasks:
            self._engine.add_task(
                t["id"], t["key"], t["interval"], t["mode"], t.get("enabled", True)
            )
        for tid in running:
            if tid in self._engine.tasks:
                self._engine.tasks[tid].start()

    def _perf(self):
        if not self._proc:
            return {"cpu": None, "mem": None}
        try:
            return {
                "cpu": self._proc.cpu_percent(interval=None),
                "mem": self._proc.memory_info().rss / (1024 * 1024),
            }
        except Exception:
            return {"cpu": None, "mem": None}

    # ---------- 界面接口 ----------
    def get_state(self):
        with self._lock:
            return {
                "ok": True,
                "tasks": [
                    {
                        "id": t["id"],
                        "key": t["key"],
                        "interval": t["interval"],
                        "mode": t["mode"],
                        "enabled": bool(t.get("enabled", True)),
                        "running": bool(self._engine.get_task_status(t["id"])),
                    }
                    for t in self._tasks
                ],
                "hook": bool(self._engine.is_hook_active()),
                "mutex": bool(self._engine.mutex_mode),
                "injection": self._engine.get_injection_info(),
                "cfg": self._cfg,
                "perf": self._perf(),
            }

    def add(self, key, interval, mode):
        try:
            key, interval, mode = self._sanitize(key, interval, mode)
        except ValueError as exc:
            return {"ok": False, "msg": str(exc)}
        with self._lock:
            tid = str(uuid.uuid4())
            self._tasks.append(
                {"id": tid, "key": key, "interval": interval, "mode": mode, "enabled": True}
            )
            self._engine.add_task(tid, key, interval, mode, True)
            self._autosave()
        return {"ok": True, "id": tid}

    def set_enabled(self, task_id, enabled):
        """单项启停：全局监听仍在，只掐掉这一条按键。"""
        enabled = bool(enabled)
        with self._lock:
            for t in self._tasks:
                if t["id"] == task_id:
                    t["enabled"] = enabled
                    self._engine.set_task_enabled(task_id, enabled)
                    self._autosave()
                    return {"ok": True, "enabled": enabled}
        return {"ok": False, "msg": "任务不存在"}

    def set_all_enabled(self, enabled):
        enabled = bool(enabled)
        with self._lock:
            for t in self._tasks:
                t["enabled"] = enabled
            self._engine.set_all_enabled(enabled)
            self._autosave()
        return {"ok": True, "enabled": enabled}

    def update(self, task_id, key, interval, mode):
        try:
            key, interval, mode = self._sanitize(key, interval, mode)
        except ValueError as exc:
            return {"ok": False, "msg": str(exc)}
        with self._lock:
            for t in self._tasks:
                if t["id"] == task_id:
                    t.update(key=key, interval=interval, mode=mode)
                    self._rebuild_engine()
                    self._autosave()
                    return {"ok": True}
        return {"ok": False, "msg": "任务不存在"}

    def remove(self, task_id):
        with self._lock:
            self._tasks = [t for t in self._tasks if t["id"] != task_id]
            self._engine.remove_task(task_id)
            self._autosave()
        return {"ok": True}

    def set_mutex(self, enabled):
        self._engine.set_mutex_mode(bool(enabled))
        self._autosave()
        return {"ok": True}

    def set_injection(self, mode):
        """auto = 硬件可用就硬件，否则系统模拟；winapi = 强制系统；hardware = 强制硬件。"""
        if mode not in ("auto", "winapi", "hardware"):
            return {"ok": False, "msg": "未知的注入方式"}
        with self._lock:
            self._engine.set_injection_mode(mode)
            self._autosave()
        return {"ok": True, "injection": self._engine.get_injection_info()}

    def set_hook(self, active):
        self._engine.set_hook_active(bool(active))
        if not active:
            self._engine.stop_all()
        return {"ok": True}

    def set_hotkey_enabled(self, enabled):
        """编辑弹层打开时临时停用 F8，避免一边改配置一边被全局快捷键打断。"""
        vk = core.HOTKEY_VK if enabled else 0
        self._engine.set_hotkey(vk, self._on_hotkey)
        return {"ok": True}

    def stop_all(self):
        self._engine.stop_all()
        return {"ok": True}

    # ---------- 配置 ----------
    def export_cfg(self):
        if not _WINDOW:
            return {"ok": False, "msg": "窗口未就绪"}
        target = _WINDOW.create_file_dialog(
            webview.SAVE_DIALOG,
            directory=str(CFG_DIR),
            save_filename=f"{self._cfg if self._cfg != 'untitled' else 'dianleme'}.json",
            file_types=("JSON 配置 (*.json)",),
        )
        if not target:
            return {"ok": False}
        path = target[0] if isinstance(target, (list, tuple)) else target
        payload = {
            "version": 4,
            "mutex_mode": self._engine.mutex_mode,
            "injection_mode": self._engine.get_injection_mode(),
            "tasks": [
                {
                    "key": t["key"],
                    "interval": t["interval"],
                    "mode": t["mode"],
                    "enabled": t.get("enabled", True),
                }
                for t in self._tasks
            ],
        }
        try:
            Path(path).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        except Exception as exc:
            return {"ok": False, "msg": f"写入失败：{exc}"}
        self._cfg = Path(path).stem
        return {"ok": True, "cfg": self._cfg}

    def import_cfg(self):
        if not _WINDOW:
            return {"ok": False, "msg": "窗口未就绪"}
        picked = _WINDOW.create_file_dialog(
            webview.OPEN_DIALOG, directory=str(CFG_DIR), file_types=("JSON 配置 (*.json)",)
        )
        if not picked:
            return {"ok": False}
        path = picked[0] if isinstance(picked, (list, tuple)) else picked
        try:
            data = json.loads(Path(path).read_text(encoding="utf-8"))
        except Exception as exc:
            return {"ok": False, "msg": f"读取失败：{exc}"}

        rows = data.get("tasks") if isinstance(data, dict) else data
        if not isinstance(rows, list):
            return {"ok": False, "msg": "文件里没有任务列表"}

        with self._lock:
            self._engine.stop_all()
            for tid in list(self._engine.tasks.keys()):
                self._engine.remove_task(tid)
            self._tasks = []
            for row in rows:
                if not isinstance(row, dict):
                    continue
                try:
                    key, interval, mode = self._sanitize(
                        row.get("key"), row.get("interval", 50), row.get("mode", "toggle")
                    )
                except ValueError:
                    continue
                tid = str(uuid.uuid4())
                enabled = bool(row.get("enabled", True))
                self._tasks.append(
                    {"id": tid, "key": key, "interval": interval, "mode": mode, "enabled": enabled}
                )
                self._engine.add_task(tid, key, interval, mode, enabled)
            if isinstance(data, dict) and "mutex_mode" in data:
                self._engine.set_mutex_mode(bool(data["mutex_mode"]))
            if isinstance(data, dict) and data.get("injection_mode"):
                self._engine.set_injection_mode(data["injection_mode"])
            self._autosave()
        self._cfg = Path(path).stem
        return {"ok": True}

    # ---------- 窗口 ----------
    def begin_resize(self, edge):
        """无边框窗口没有系统边框，用原生拖拽循环实现八向缩放。"""
        edge = str(edge or "").strip().lower()
        if edge not in RESIZE_EDGES:
            return {"ok": False}
        threading.Thread(target=self._resize_loop, args=(edge,), daemon=True).start()
        return {"ok": True}

    def _resize_loop(self, edge):
        hwnd = _hwnd()
        if not hwnd:
            return

        if _user32.IsZoomed(hwnd):
            _user32.ShowWindow(hwnd, 9)  # SW_RESTORE
            time.sleep(0.08)

        dpi = _user32.GetDpiForWindow(hwnd) or 96
        scale = dpi / 96.0
        min_w, min_h = int(MIN_SIZE[0] * scale), int(MIN_SIZE[1] * scale)

        pt = wintypes.POINT()
        _user32.GetCursorPos(ctypes.byref(pt))
        rect = wintypes.RECT()
        _user32.GetWindowRect(hwnd, ctypes.byref(rect))
        left, top, right, bottom = rect.left, rect.top, rect.right, rect.bottom
        start_x, start_y = pt.x, pt.y

        while _user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000:
            _user32.GetCursorPos(ctypes.byref(pt))
            dx, dy = pt.x - start_x, pt.y - start_y
            l, t, r, b = left, top, right, bottom
            if "w" in edge:
                l = min(left + dx, right - min_w)
            if "e" in edge:
                r = max(right + dx, left + min_w)
            if "n" in edge:
                t = min(top + dy, bottom - min_h)
            if "s" in edge:
                b = max(bottom + dy, top + min_h)
            _user32.SetWindowPos(
                hwnd, 0, l, t, r - l, b - t, SWP_NOZORDER | SWP_NOACTIVATE
            )
            time.sleep(0.008)
        save_geometry()

    def win(self, action):
        if not _WINDOW:
            return {"ok": False}
        if action == "min":
            _WINDOW.minimize()
        elif action == "max":
            if _is_maximized():
                _WINDOW.restore()
            else:
                _WINDOW.maximize()
        elif action == "close":
            _WINDOW.destroy()
        return {"ok": True, "max": _is_maximized()}

    def shutdown(self):
        try:
            self._engine.set_hook_active(False)
            self._engine.stop_all()
        except Exception:
            pass
        self._autosave()


def main():
    global _WINDOW, _GEO
    _migrate_legacy()
    api = Api()
    _GEO = load_geometry()
    width, height = (_GEO["w"], _GEO["h"]) if _GEO else DEFAULT_SIZE
    pos = {"x": _GEO["x"], "y": _GEO["y"]} if _GEO else {}

    window = webview.create_window(
        "点了么",
        url=str(APP_DIR / "index.html"),
        js_api=api,
        width=width,
        height=height,
        min_size=MIN_SIZE,
        resizable=True,
        frameless=True,
        easy_drag=False,
        background_color="#EAE8E1",
        hidden=True,
        **pos,
    )
    _WINDOW = window
    window.events.loaded += _reveal
    window.events.shown += _set_window_icon
    window.events.closing += save_geometry
    window.events.closed += api.shutdown
    threading.Thread(target=_geometry_keeper, daemon=True).start()
    # 兜底：页面万一没触发 loaded，也不能让窗口一直藏着
    threading.Timer(6.0, _reveal).start()
    webview.start(debug=bool(os.environ.get("DIANLEME_DEBUG")))


if __name__ == "__main__":
    main()

"""The camera window: picture-in-picture placement and the debug overlay drawn on top."""
import cv2

from config import CALIBRATION_FRAMES, CAMERA_SIZE, DUCK_THRESHOLD, LANE_LINES, START_FULLSCREEN, WINDOW_SCALE
from pose import KEY_POINTS

TITLE = "Tracker  (C = recalibrate, F = fullscreen, Q = quit)"


def open_window():
    try:   # real pixels on every screen, otherwise display scaling (e.g. 300% on a 4K TV) throws the window off
        import ctypes
        ctypes.windll.user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))   # per-monitor aware v2
    except AttributeError:
        pass
    cv2.namedWindow(TITLE, cv2.WINDOW_NORMAL)   # resizable instead of fixed tiny size
    try:
        _picture_in_picture()
    except AttributeError:   # not Windows: leave it as a normal window
        pass
    if START_FULLSCREEN:   # stretches the picture to fill your whole screen
        cv2.setWindowProperty(TITLE, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_FULLSCREEN)


def _picture_in_picture():
    """No title bar, always on top, bottom-right corner of whichever screen it opened on (Windows only)."""
    import ctypes
    from ctypes import wintypes

    class MonitorInfo(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("screen", wintypes.RECT), ("work", wintypes.RECT), ("flags", wintypes.DWORD)]

    user32 = ctypes.windll.user32
    user32.SetWindowPos.argtypes = [wintypes.HWND, wintypes.HWND] + [ctypes.c_int] * 4 + [wintypes.UINT]
    user32.MonitorFromWindow.restype = wintypes.HMONITOR
    user32.MonitorFromWindow.argtypes = [wintypes.HWND, wintypes.DWORD]

    hwnd = user32.FindWindowW(None, TITLE)
    user32.SetWindowLongW(hwnd, -16, 0x80000000 | 0x10000000)   # GWL_STYLE = WS_POPUP | WS_VISIBLE
    info = MonitorInfo(cb=ctypes.sizeof(MonitorInfo))
    user32.GetMonitorInfoW(user32.MonitorFromWindow(hwnd, 2), ctypes.byref(info))   # MONITOR_DEFAULTTONEAREST
    screen = info.screen   # whole screen, not the work area: the fullscreen game hides the taskbar
    w = int((screen.right - screen.left) * WINDOW_SCALE)
    h = w * CAMERA_SIZE[1] // CAMERA_SIZE[0]
    user32.SetWindowPos(hwnd, -1, screen.right - w, screen.bottom - h, w, h,
                        0x0020 | 0x0040)   # HWND_TOPMOST, FRAMECHANGED | SHOWWINDOW


def toggle_fullscreen():
    fullscreen = cv2.getWindowProperty(TITLE, cv2.WND_PROP_FULLSCREEN) == cv2.WINDOW_FULLSCREEN
    cv2.setWindowProperty(TITLE, cv2.WND_PROP_FULLSCREEN, cv2.WINDOW_NORMAL if fullscreen else cv2.WINDOW_FULLSCREEN)


def draw_overlay(frame, landmarks, controls, state):
    h, w = frame.shape[:2]
    s = h / 720   # scale so dots and text look the same at any resolution

    for line in LANE_LINES:
        cv2.line(frame, (int(line * w), 0), (int(line * w), h), (255, 255, 255), int(2 * s))

    if landmarks:   # only the points the game actually uses
        for i in KEY_POINTS:
            cv2.circle(frame, (int(landmarks[i].x * w), int(landmarks[i].y * h)), int(6 * s), (0, 255, 255), -1)
        cx, cy, _ = controls.smooth   # smoothed hip center = what picks your lane
        cv2.circle(frame, (int(cx * w), int(cy * h)), int(12 * s), (0, 0, 255), -1)

    if not state["tracked"]:
        status = "NO PERSON IN FRAME"
    elif not controls.calibrated():
        status = f"STAND STILL - calibrating {len(controls.samples)}/{CALIBRATION_FRAMES}"
    else:
        status = f"LANE {state['lane']}" + ("  JUMP" if state["jump"] else "") + ("  DUCK" if state["duck"] else "")
    cv2.putText(frame, status, (int(20 * s), int(50 * s)), cv2.FONT_HERSHEY_SIMPLEX, 1.2 * s, (0, 255, 0), int(3 * s))

    if controls.calibrated():   # live numbers for tuning the thresholds
        tuning = (f"jump {controls.jump_amount:.3f} / {controls.jump_needed:.3f}    "
                  f"duck {controls.duck_amount:.2f} / {DUCK_THRESHOLD}")
        cv2.putText(frame, tuning, (int(20 * s), int(90 * s)), cv2.FONT_HERSHEY_SIMPLEX,
                    0.8 * s, (255, 255, 255), int(2 * s))

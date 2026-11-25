"""Webcam setup and per-frame cleanup."""
import cv2

from config import BRIGHTEN, CAMERA_SIZE, CAMERA_UPSIDE_DOWN, EXPOSURE


def open_camera(index):
    cam = cv2.VideoCapture(index)   # default backend: DirectShow (CAP_DSHOW) capped this webcam at 5fps
    cam.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*"MJPG"))   # needed for high res at full fps
    cam.set(cv2.CAP_PROP_FRAME_WIDTH, CAMERA_SIZE[0])
    cam.set(cv2.CAP_PROP_FRAME_HEIGHT, CAMERA_SIZE[1])
    if EXPOSURE is not None:
        cam.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)   # 0.25 = manual exposure on most Windows webcams
        cam.set(cv2.CAP_PROP_EXPOSURE, EXPOSURE)
    print(f"Camera running at {int(cam.get(cv2.CAP_PROP_FRAME_WIDTH))}x"
          f"{int(cam.get(cv2.CAP_PROP_FRAME_HEIGHT))} @ {cam.get(cv2.CAP_PROP_FPS):.0f}fps")
    return cam


def read_frame(cam):
    """Next frame, mirrored and brightened, or None if the webcam stopped."""
    ok, frame = cam.read()
    if not ok:
        return None
    if CAMERA_UPSIDE_DOWN:
        frame = cv2.rotate(frame, cv2.ROTATE_180)
    frame = cv2.flip(frame, 1)   # mirror, so moving left moves you left on screen
    if BRIGHTEN != 1.0:
        frame = cv2.convertScaleAbs(frame, alpha=BRIGHTEN)
    return frame

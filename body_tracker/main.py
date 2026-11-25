"""
Body tracker for the irl runner

it reads your webcam, finds your body with MediaPipe and then turns it into game input:
  lane  - 0 (left), 1 (middle), 2 (right), based on where your hips are (HIPS DONT LIE BAAABYYYY)
  jump  - True while your hips are above your standing height
  duck  - True while your shoulders are below your standing height

Sends that to the game around 30 times a second as JSON over UDP (localhost:4242).

Run:    python main.py            (optional: python main.py 1  to use camera 1)
Tests:  python test_controls.py
Keys in the window:  C = recalibrate,  F = fullscreen,  Q = quit
Settings: config.py
"""
import csv
import json
import socket
import sys
import time
from pathlib import Path

import cv2

import window
from camera import open_camera, read_frame
from config import DROPOUT_FRAMES, GAME_ADDRESS, LOG_FILE
from controls import Controls
from pose import PoseDetector, body_position


class FrameLogs:
    """Every frame as a CSV row, for tuning the thresholds from real data."""
    def __init__(self, path):
        self.start = time.monotonic()
        # line-buffered so a crash keeps the log
        self.writer = csv.writer(open(path, "w", newline="", buffering=1))
        self.writer.writerow(["t", "detected", "tracked", "hip_x", "hip_y", "shoulder_y",
                              "jump_amount", "jump_needed", "duck_amount", "lane", "jump", "duck"])

    def write(self, detected, controls, state):
        sm = controls.smooth or (0, 0, 0)
        self.writer.writerow([f"{time.monotonic() - self.start:.3f}", int(detected), int(state["tracked"]),
                              f"{sm[0]:.4f}", f"{sm[1]:.4f}", f"{sm[2]:.4f}",
                              f"{controls.jump_amount:.4f}", f"{controls.jump_needed:.4f}",
                              f"{controls.duck_amount:.3f}", state["lane"], int(state["jump"]), int(state["duck"])])


def run(camera_index=0):
    detector = PoseDetector()
    cam = open_camera(camera_index)
    window.open_window()
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    log = FrameLogs(Path(__file__).with_name(LOG_FILE)) if LOG_FILE else None
    controls = Controls()
    state = {"tracked": False, "lane": 1, "jump": False, "duck": False}
    lost_frames = 0

    while True:
        frame = read_frame(cam)
        if frame is None:
            print("Can't read the webcam. Try another camera index: python main.py 1")
            break

        landmarks = detector.detect(frame)
        if landmarks:
            lost_frames = 0
            state = controls.update(*body_position(landmarks))
        else:
            lost_frames += 1
            if lost_frames > DROPOUT_FRAMES:   # short dropouts keep the last state, long ones mean you left
                state = {"tracked": False, "lane": controls.lane, "jump": False, "duck": False}

        sock.sendto(json.dumps(state).encode(), GAME_ADDRESS)
        if log:
            log.write(landmarks is not None, controls, state)

        window.draw_overlay(frame, landmarks, controls, state)
        cv2.imshow(window.TITLE, frame)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        if key == ord("f"):
            window.toggle_fullscreen()
        if key == ord("c"):
            controls.recalibrate()

    cam.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    run(int(sys.argv[1]) if len(sys.argv) > 1 else 0)

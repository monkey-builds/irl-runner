"""Finds your shoulders and hips with MediaPipe."""
import time
import urllib.request
from pathlib import Path

import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

from config import DETECT_CONFIDENCE, DETECT_WIDTH, MODEL

MODEL_PATH = Path(__file__).with_name(f"pose_landmarker_{MODEL}.task")
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
             f"pose_landmarker_{MODEL}/float16/latest/pose_landmarker_{MODEL}.task")

# MediaPipe landmark numbers
L_SHOULDER, R_SHOULDER, L_HIP, R_HIP = 11, 12, 23, 24
KEY_POINTS = (L_SHOULDER, R_SHOULDER, L_HIP, R_HIP)


class PoseDetector:
    def __init__(self):
        if not MODEL_PATH.exists():
            print("Downloading pose model...")
            urllib.request.urlretrieve(MODEL_URL, MODEL_PATH)
        self.landmarker = vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=vision.RunningMode.VIDEO,
            min_pose_detection_confidence=DETECT_CONFIDENCE,
            min_pose_presence_confidence=DETECT_CONFIDENCE,
            min_tracking_confidence=DETECT_CONFIDENCE))
        self.start = time.monotonic()

    def detect(self, frame):
        """Landmarks of the first person found (0..1 coordinates), or None."""
        h, w = frame.shape[:2]
        small = cv2.resize(frame, (DETECT_WIDTH, int(DETECT_WIDTH * h / w)))
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=cv2.cvtColor(small, cv2.COLOR_BGR2RGB))
        result = self.landmarker.detect_for_video(image, int((time.monotonic() - self.start) * 1000))
        return result.pose_landmarks[0] if result.pose_landmarks else None


def body_position(landmarks):
    """(hip_x, hip_y, shoulder_y): the hip center and shoulder height the controls work from."""
    p = landmarks
    return ((p[L_HIP].x + p[R_HIP].x) / 2,
            (p[L_HIP].y + p[R_HIP].y) / 2,
            (p[L_SHOULDER].y + p[R_SHOULDER].y) / 2)

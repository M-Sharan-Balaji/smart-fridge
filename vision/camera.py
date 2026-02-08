from __future__ import annotations

import cv2
from dataclasses import dataclass
from typing import Optional

@dataclass
class Frame:
    bgr: "cv2.Mat"
    width: int
    height: int

class Camera:
    def __init__(self, index: int = 0, width: int = 960, height: int = 540) -> None:
        # CAP_DSHOW helps on many Windows machines
        self.cap = cv2.VideoCapture(index, cv2.CAP_DSHOW)
        if not self.cap.isOpened():
            self.cap = cv2.VideoCapture(index)

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)

    def read(self) -> Optional[Frame]:
        ok, frame = self.cap.read()
        if not ok or frame is None:
            return None
        h, w = frame.shape[:2]
        return Frame(bgr=frame, width=w, height=h)

    def release(self) -> None:
        try:
            self.cap.release()
        except Exception:
            pass

from __future__ import annotations

import cv2
import numpy as np
from dataclasses import dataclass


@dataclass
class BGSubtractor:
    """
    Simple running-average background model for a fixed camera.
    - Call update_background(frame) when idle (no item shown)
    - Call foreground_mask(frame) when user is presenting an item
    """
    alpha: float = 0.05
    bg: np.ndarray | None = None

    def reset(self) -> None:
        self.bg = None

    def update_background(self, bgr: np.ndarray) -> None:
        f = bgr.astype(np.float32)
        if self.bg is None:
            self.bg = f
        else:
            cv2.accumulateWeighted(f, self.bg, self.alpha)

    def foreground_mask(self, bgr: np.ndarray, diff_threshold: int, morph_kernel: int) -> np.ndarray:
        if self.bg is None:
            # If no background yet, treat everything as foreground
            gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
            return (gray > diff_threshold).astype(np.uint8) * 255

        bg8 = cv2.convertScaleAbs(self.bg)
        diff = cv2.absdiff(bgr, bg8)
        gray = cv2.cvtColor(diff, cv2.COLOR_BGR2GRAY)
        _, mask = cv2.threshold(gray, diff_threshold, 255, cv2.THRESH_BINARY)

        k = max(3, int(morph_kernel) | 1)  # odd
        kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k, k))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel, iterations=1)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel, iterations=2)
        return mask

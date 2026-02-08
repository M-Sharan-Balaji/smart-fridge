from __future__ import annotations

import cv2
import numpy as np
from dataclasses import dataclass
from typing import Optional, Tuple

from app.config import VisionSettings
from vision.fingerprint import dhash_hex, hsv_histogram, Fingerprint

@dataclass
class Detection:
    bbox: Tuple[int, int, int, int]  # x, y, w, h
    category: str
    fp: Fingerprint
    mask: np.ndarray

def _largest_contour_bbox(mask: np.ndarray, min_area: int) -> Optional[Tuple[int, int, int, int]]:
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    best = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(best)
    if area < min_area:
        return None
    x, y, w, h = cv2.boundingRect(best)
    return x, y, w, h

def _center_crop(bgr: np.ndarray, bbox: Tuple[int, int, int, int], frac: float) -> np.ndarray:
    x, y, w, h = bbox
    cx = x + w / 2.0
    cy = y + h / 2.0
    ww = w * frac
    hh = h * frac
    x1 = int(max(0, cx - ww / 2.0))
    y1 = int(max(0, cy - hh / 2.0))
    x2 = int(min(bgr.shape[1], cx + ww / 2.0))
    y2 = int(min(bgr.shape[0], cy + hh / 2.0))
    crop = bgr[y1:y2, x1:x2]
    if crop.size == 0:
        crop = bgr[y:y+h, x:x+w]
    return crop

def _classify_category(bbox: Tuple[int, int, int, int], settings: VisionSettings) -> str:
    _, _, w, h = bbox
    if w <= 0 or h <= 0:
        return "other"
    aspect = float(h) / max(1.0, float(w))  # tallness

    # Simple rules (tune later)
    if aspect >= settings.bottle_aspect_min:
        return "bottle"
    if aspect <= settings.container_aspect_max:
        return "container"
    if aspect <= settings.carton_aspect_max:
        return "carton_box"
    return "other"

def detect_item(bgr: np.ndarray, mask: np.ndarray, settings: VisionSettings) -> Optional[Detection]:
    bbox = _largest_contour_bbox(mask, settings.min_blob_area)
    if bbox is None:
        return None

    category = _classify_category(bbox, settings)
    crop = _center_crop(bgr, bbox, settings.center_crop_frac)

    gray = cv2.cvtColor(crop, cv2.COLOR_BGR2GRAY)
    fp = Fingerprint(
        dhash=dhash_hex(gray),
        hsv_hist=hsv_histogram(crop),
    )

    return Detection(bbox=bbox, category=category, fp=fp, mask=mask)

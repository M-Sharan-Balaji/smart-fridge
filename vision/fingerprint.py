from __future__ import annotations

import cv2
import numpy as np
from dataclasses import dataclass
from typing import Dict, Any

def dhash_hex(gray: np.ndarray, hash_size: int = 8) -> str:
    """
    Difference hash (dHash).
    Produces hash_size*hash_size bits (default 64 bits) returned as hex.
    """
    resized = cv2.resize(gray, (hash_size + 1, hash_size), interpolation=cv2.INTER_AREA)
    diff = resized[:, 1:] > resized[:, :-1]
    bits = diff.flatten().astype(np.uint8)

    value = 0
    for b in bits:
        value = (value << 1) | int(b)

    # 64 bits -> 16 hex chars when hash_size=8
    hex_len = (hash_size * hash_size) // 4
    return f"{value:0{hex_len}x}"

def dhash_distance(h1: str, h2: str) -> int:
    a = int(h1, 16)
    b = int(h2, 16)
    return (a ^ b).bit_count()

def hsv_histogram(bgr: np.ndarray, h_bins: int = 12, s_bins: int = 8, v_bins: int = 8) -> Dict[str, Any]:
    """
    Normalized HSV 3D histogram (flattened).
    Stored as JSON-able dict.
    """
    hsv = cv2.cvtColor(bgr, cv2.COLOR_BGR2HSV)
    hist = cv2.calcHist([hsv], [0, 1, 2], None, [h_bins, s_bins, v_bins], [0, 180, 0, 256, 0, 256])
    hist = cv2.normalize(hist, None).flatten()
    return {"h_bins": h_bins, "s_bins": s_bins, "v_bins": v_bins, "values": hist.tolist()}

def hist_correlation(h1: Dict[str, Any], h2: Dict[str, Any]) -> float:
    """
    Histogram correlation in [-1, 1]. Higher is more similar.
    """
    if (h1.get("h_bins"), h1.get("s_bins"), h1.get("v_bins")) != (h2.get("h_bins"), h2.get("s_bins"), h2.get("v_bins")):
        return -1.0
    a = np.array(h1["values"], dtype=np.float32)
    b = np.array(h2["values"], dtype=np.float32)
    return float(cv2.compareHist(a, b, cv2.HISTCMP_CORREL))

@dataclass
class Fingerprint:
    dhash: str
    hsv_hist: Dict[str, Any]

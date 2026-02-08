from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import json

BASE_DIR = Path(__file__).resolve().parents[1]
DATA_DIR = BASE_DIR / "data"
CAPTURES_DIR = DATA_DIR / "captures"
SETTINGS_PATH = DATA_DIR / "settings.json"
DB_PATH = DATA_DIR / "fridge.db"


@dataclass
class VisionSettings:
    bg_update_alpha: float = 0.05
    diff_threshold: int = 35
    morph_kernel: int = 7
    min_blob_area: int = 8000
    center_crop_frac: float = 0.6
    max_dhash_dist: int = 16
    min_hist_corr: float = 0.35
    bottle_aspect_min: float = 1.6
    carton_aspect_max: float = 1.4
    container_aspect_max: float = 0.9


def ensure_data_dirs() -> None:
    DATA_DIR.mkdir(exist_ok=True)
    CAPTURES_DIR.mkdir(exist_ok=True)


def load_settings() -> VisionSettings:
    ensure_data_dirs()

    if not SETTINGS_PATH.exists():
        s = VisionSettings()
        save_settings(s)
        return s

    try:
        with open(SETTINGS_PATH, "r", encoding="utf-8") as f:
            raw = json.load(f) or {}
    except Exception:
        # corrupted/empty settings file → reset to defaults
        s = VisionSettings()
        save_settings(s)
        return s

    defaults = VisionSettings().__dict__
    clean = {k: raw.get(k, defaults[k]) for k in defaults}
    return VisionSettings(**clean)


def save_settings(settings: VisionSettings) -> None:
    ensure_data_dirs()
    with open(SETTINGS_PATH, "w", encoding="utf-8") as f:
        json.dump(settings.__dict__, f, indent=2)

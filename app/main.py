from __future__ import annotations

import tkinter as tk
from tkinter import ttk

from app.config import ensure_data_dirs, load_settings
from db.repo import Repo
from ui.main_window import MainWindow
from vision.bg_subtract import BGSubtractor
from vision.camera import Camera


def main() -> None:
    ensure_data_dirs()
    settings = load_settings()

    repo = Repo()
    cam = Camera(index=0)
    bgsub = BGSubtractor(alpha=settings.bg_update_alpha)

    root = tk.Tk()
    root.geometry("1400x840")

    try:
        ttk.Style().theme_use("clam")
    except Exception:
        pass

    app = MainWindow(root=root, repo=repo, cam=cam, bgsub=bgsub, settings=settings)

    def _on_close() -> None:
        try:
            cam.release()
        finally:
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", _on_close)
    root.mainloop()


if __name__ == "__main__":
    main()

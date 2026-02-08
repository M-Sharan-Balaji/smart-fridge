from __future__ import annotations

from pathlib import Path
import os
import secrets

import cv2
import tkinter as tk
import ttkbootstrap as tb
from ttkbootstrap.constants import *

from PIL import Image, ImageTk

from app.config import CAPTURES_DIR, VisionSettings
from app.state import (
    SessionState,
    DoorState,
    on_door_open,
    on_door_close,
    on_removal_detected,
    on_verification_failed,
    on_verification_success,
)
from db.repo import Repo
from ui import dialogs
from vision.bg_subtract import BGSubtractor
from vision.camera import Camera
from vision.detect import detect_item
from vision.fingerprint import dhash_distance, hist_correlation

ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"


def generate_code(length: int = 6) -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(length))


class _MemLog:
    def __init__(self, max_lines: int = 400) -> None:
        self.max_lines = max_lines
        self.lines: list[str] = []

    def add(self, msg: str) -> None:
        self.lines.append(msg)
        if len(self.lines) > self.max_lines:
            self.lines = self.lines[-self.max_lines :]

    def tail(self, n: int = 200) -> list[str]:
        return self.lines[-n:]


class MainWindow(tb.Frame):
    def __init__(self, root: tk.Tk, repo: Repo, cam: Camera, bgsub: BGSubtractor, settings: VisionSettings) -> None:
        super().__init__(root, padding=16)
        self.root = root
        self.repo = repo
        self.cam = cam
        self.bgsub = bgsub
        self.settings = settings

        self.state = SessionState()
        self.mode = tk.StringVar(value="idle")

        # keep references so Tk doesn't GC images
        self._tkimg: ImageTk.PhotoImage | None = None
        self._brand_label: tb.Label | None = None
        self._brand_frames: list[ImageTk.PhotoImage] = []
        self._brand_idx: int = 0
        self._brand_job: str | None = None

        self.log = _MemLog()

        # for door-close alert context
        self._last_failed_code: str | None = None
        self._last_failed_owner: str | None = None
        self._last_failed_actor: str | None = None

        # UI refs created in _build_ui
        self.video_label: tb.Label | None = None
        self.status_lbl: tb.Label | None = None
        self.alerts_box: tk.Text | None = None
        self.log_box: tk.Text | None = None
        self.pill_mode: tb.Label | None = None
        self.pill_door: tb.Label | None = None

        self._build_ui()
        self._refresh_alerts()
        self.after(30, self._tick)

    # ---------- UI ----------
    def _build_ui(self) -> None:
        self.pack(fill=BOTH, expand=YES)

        # Top bar
        top = tb.Frame(self)
        top.pack(fill=X, pady=(0, 12))

        tb.Label(top, text="Smart Fridge Kiosk", font=("Segoe UI", 18, "bold")).pack(side=LEFT)

        self.pill_mode = tb.Label(top, text="IDLE", bootstyle="secondary", padding=(10, 4))
        self.pill_mode.pack(side=LEFT, padx=10)

        self.pill_door = tb.Label(top, text="DOOR: DISARMED", bootstyle="secondary", padding=(10, 4))
        self.pill_door.pack(side=LEFT)

        tb.Button(top, text="Reset BG", bootstyle="warning", command=self._reset_bg).pack(side=RIGHT, padx=(8, 0))
        tb.Button(top, text="Capture", bootstyle="primary", command=self._capture_now).pack(side=RIGHT)

        # Main split
        body = tb.Frame(self)
        body.pack(fill=BOTH, expand=YES)

        left = tb.Frame(body)
        left.pack(side=LEFT, fill=BOTH, expand=YES)

        right = tb.Frame(body)
        right.pack(side=RIGHT, fill=Y, padx=(12, 0))

        # -------- Camera card (video + banner) --------
        video_card = tb.Labelframe(left, text="Camera", padding=12)
        video_card.pack(fill=BOTH, expand=YES)

        cam_row = tb.Frame(video_card)
        cam_row.pack(fill=BOTH, expand=YES)

        cam_left = tb.Frame(cam_row)
        cam_left.pack(side=LEFT, fill=BOTH, expand=YES)

        cam_right = tb.Frame(cam_row, width=320)
        cam_right.pack(side=RIGHT, fill=Y, padx=(16, 0))
        cam_right.pack_propagate(False)

        self.video_label = tb.Label(cam_left)
        self.video_label.pack(fill=BOTH, expand=YES)

        # Banner label (fills panel)
        self._brand_label = tb.Label(cam_right)
        self._brand_label.pack(fill=BOTH, expand=True)

        # Load frames and start flip
        self._load_brand_frames(cam_right)

        self.status_lbl = tb.Label(
            left,
            text="Tip: Place item inside the green box and keep still, then press Capture.",
            bootstyle="secondary",
            wraplength=900,
        )
        self.status_lbl.pack(fill=X, pady=(10, 0))

        # -------- Right controls --------
        controls = tb.Labelframe(right, text="Actions", padding=12)
        controls.pack(fill=X)

        tb.Button(controls, text="Deposit", bootstyle="success", command=self._start_deposit).pack(fill=X, pady=6)
        tb.Button(controls, text="Retrieve", bootstyle="info", command=self._start_retrieve).pack(fill=X, pady=6)
        tb.Button(controls, text="Idle", bootstyle="secondary", command=self._set_idle).pack(fill=X, pady=6)

        tb.Separator(right).pack(fill=X, pady=12)

        door = tb.Labelframe(right, text="Door Session", padding=12)
        door.pack(fill=X)

        tb.Button(door, text="Door Open", bootstyle="primary-outline", command=self._door_open).pack(fill=X, pady=6)
        tb.Button(door, text="Door Close", bootstyle="danger-outline", command=self._door_close).pack(fill=X, pady=6)

        tb.Separator(right).pack(fill=X, pady=12)

        alerts = tb.Labelframe(right, text="Alerts", padding=12)
        alerts.pack(fill=X)

        self.alerts_box = tk.Text(alerts, height=8, width=44, bd=0, highlightthickness=0)
        self.alerts_box.pack(fill=X)
        self.alerts_box.configure(state="disabled")

        logs = tb.Labelframe(right, text="Event Log", padding=12)
        logs.pack(fill=BOTH, expand=YES, pady=(12, 0))

        self.log_box = tk.Text(logs, height=14, width=44, bd=0, highlightthickness=0)
        self.log_box.pack(fill=BOTH, expand=YES)
        self.log_box.configure(state="disabled")

        self._update_pills()

    # ---------- Banner (run1/run2 flip) ----------
    def _load_brand_frames(self, cam_right: tb.Frame) -> None:
        assets_dir = Path(__file__).resolve().parent / "assets"
        p1 = assets_dir / "run1.png"
        p2 = assets_dir / "run2.png"

        cam_right.update_idletasks()
        w = cam_right.winfo_width()
        h = cam_right.winfo_height()
        if w < 50:
            w = 320
        if h < 50:
            h = 600

        def load_cover(p: Path, target_w: int, target_h: int) -> ImageTk.PhotoImage | None:
            if not p.exists():
                return None
            pil = Image.open(p).convert("RGBA")
            sw, sh = pil.size
            scale = max(target_w / sw, target_h / sh)
            nw, nh = int(sw * scale), int(sh * scale)
            pil = pil.resize((nw, nh), Image.LANCZOS)
            left = (nw - target_w) // 2
            top = (nh - target_h) // 2
            pil = pil.crop((left, top, left + target_w, top + target_h))
            return ImageTk.PhotoImage(pil)

        f1 = load_cover(p1, w, h)
        f2 = load_cover(p2, w, h)

        self._brand_frames = [f for f in (f1, f2) if f is not None]
        self._brand_idx = 0

        if not self._brand_label:
            return

        if not self._brand_frames:
            self._brand_label.configure(
                text="Missing run1.png / run2.png in ui/assets",
                bootstyle="secondary",
                wraplength=300,
                justify="left",
            )
            return

        self._brand_label.configure(image=self._brand_frames[0])
        if len(self._brand_frames) >= 2:
            self._start_brand_flip(ms=450)

    def _start_brand_flip(self, ms: int = 450) -> None:
        if self._brand_job is not None:
            try:
                self.after_cancel(self._brand_job)
            except Exception:
                pass
            self._brand_job = None

        if not self._brand_label or len(self._brand_frames) < 2:
            return

        def step() -> None:
            if not self._brand_label:
                return
            self._brand_idx = (self._brand_idx + 1) % len(self._brand_frames)
            self._brand_label.configure(image=self._brand_frames[self._brand_idx])
            self._brand_job = self.after(ms, step)

        self._brand_job = self.after(ms, step)

    # ---------- Pills / log ----------
    def _update_pills(self) -> None:
        if not self.pill_mode or not self.pill_door:
            return

        mode = self.mode.get().upper()
        self.pill_mode.configure(
            text=mode,
            bootstyle={"IDLE": "secondary", "DEPOSIT": "success", "RETRIEVE": "info"}.get(mode, "secondary"),
        )
        self.pill_door.configure(
            text=f"DOOR: {self.state.door_state.name}",
            bootstyle="secondary" if self.state.door_state == DoorState.DISARMED else "warning",
        )

    def _log(self, msg: str) -> None:
        self.log.add(msg)
        self._refresh_log()

    def _refresh_log(self) -> None:
        if not self.log_box:
            return
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        for line in self.log.tail():
            self.log_box.insert("end", line + "\n")
        self.log_box.configure(state="disabled")

    def _refresh_alerts(self) -> None:
        if not self.alerts_box:
            return
        alerts = self.repo.list_alerts(20)
        self.alerts_box.configure(state="normal")
        self.alerts_box.delete("1.0", "end")
        for a in alerts:
            self.alerts_box.insert(
                "end",
                f"#{a['alert_id']} {a['ts']}  [{a['reason']}]\n"
                f"item={a['item_code']} owner={a['owner_user_id']} actor={a['actor_user_id']}\n\n"
            )
        self.alerts_box.configure(state="disabled")

    # ---------- Modes ----------
    def _set_idle(self) -> None:
        self.mode.set("idle")
        self._log("Mode set to IDLE.")
        self._update_pills()

    def _start_deposit(self) -> None:
        self.mode.set("deposit")
        self._log("Mode: DEPOSIT. Hold item in box, then Capture.")
        self._update_pills()

    def _start_retrieve(self) -> None:
        self.mode.set("retrieve")
        self._log("Mode: RETRIEVE. Hold item in box, then Capture.")
        self._update_pills()

    def _reset_bg(self) -> None:
        self.bgsub.reset()
        self._log("Background reset. Leave view empty in IDLE for ~2 seconds.")

    # ---------- Door ----------
    def _door_open(self) -> None:
        on_door_open(self.state)
        self.repo.add_event("door_open")
        self._log("Door opened → ARMED")
        self._update_pills()

    def _door_close(self) -> None:
        should_alert = on_door_close(self.state)
        self.repo.add_event("door_close")
        if should_alert:
            self.repo.add_alert(
                reason="unverified_removal_on_door_close",
                item_code=self._last_failed_code,
                owner_user_id=self._last_failed_owner,
                actor_user_id=self._last_failed_actor,
                meta={"note": "Door closed while verification pending."},
            )
            self._log("ALERT: Door closed during pending verification.")
        else:
            self._log("Door closed → DISARMED")
        self._refresh_alerts()
        self._update_pills()

    # ---------- Vision ----------
    def _capture_box(self, w: int, h: int) -> tuple[int, int, int, int]:
        box_w = int(w * 0.45)
        box_h = int(h * 0.72)
        x1 = (w - box_w) // 2
        y1 = (h - box_h) // 2
        return x1, y1, x1 + box_w, y1 + box_h

    def _capture_now(self) -> None:
        fr = self.cam.read()
        if fr is None:
            self._log("ERR: camera read failed.")
            return

        mask = self.bgsub.foreground_mask(fr.bgr, self.settings.diff_threshold, self.settings.morph_kernel)

        x1, y1, x2, y2 = self._capture_box(fr.width, fr.height)
        roi_bgr = fr.bgr[y1:y2, x1:x2]
        roi_mask = mask[y1:y2, x1:x2]

        det = detect_item(roi_bgr, roi_mask, self.settings)
        if det is None:
            self._log("No item detected. Try Reset BG + keep item fully in box.")
            return

        self._log(f"Detected: category={det.category} bbox={det.bbox}")

        if self.mode.get() == "deposit":
            self._do_deposit(det, roi_bgr)
        elif self.mode.get() == "retrieve":
            self._do_retrieve(det)

        self._refresh_alerts()

    def _do_deposit(self, det, roi_bgr) -> None:
        user_id = dialogs.ask_text(self.root, "Deposit", "User ID:")
        if not user_id:
            return
        pw = dialogs.ask_password(self.root, "Deposit", "Password:")
        if not pw:
            return

        if not self.repo.verify_user(user_id, pw):
            dialogs.error(self.root, "Deposit", "Invalid user ID or password.")
            self._log("Deposit denied: bad password.")
            return

        code = generate_code(6)

        os.makedirs(CAPTURES_DIR, exist_ok=True)
        photo_path = os.path.join(CAPTURES_DIR, f"{code}.jpg")
        cv2.imwrite(photo_path, roi_bgr)

        self.repo.create_item(
            item_code=code,
            owner_user_id=user_id,
            category=det.category,
            dhash_hex=det.fp.dhash,
            hsv_hist=det.fp.hsv_hist,
            photo_path=photo_path,
        )
        self.repo.add_event("deposit", item_code=code, actor_user_id=user_id, meta={"category": det.category})
        self._log(f"Deposited: code={code} owner={user_id} category={det.category}")

        dialogs.info(self.root, "Deposit", f"Write on sticker:\n\n{code}\n\nCategory: {det.category}")

    def _do_retrieve(self, det) -> None:
        on_removal_detected(self.state)

        code = dialogs.ask_text(self.root, "Retrieve", "Sticker code:")
        if not code:
            return
        actor = dialogs.ask_text(self.root, "Retrieve", "User ID:")
        if not actor:
            return
        pw = dialogs.ask_password(self.root, "Retrieve", "Password:")
        if not pw:
            return

        if not self.repo.verify_user(actor, pw):
            on_verification_failed(self.state, code, actor)
            dialogs.error(self.root, "Retrieve", "Invalid user ID or password.")
            self._remember_failure(code, None, actor)
            self._log("Retrieve failed: bad password.")
            self._update_pills()
            return

        item = self.repo.get_item(code)
        self.repo.add_event("retrieve_attempt", item_code=code, actor_user_id=actor, meta={"seen_category": det.category})

        if item is None:
            on_verification_failed(self.state, code, actor)
            dialogs.error(self.root, "Retrieve", "Code not found.")
            self.repo.add_alert("invalid_code_attempt", code, None, actor, meta={"seen_category": det.category})
            self._remember_failure(code, None, actor)
            self._log("Retrieve failed: code not found.")
            self._update_pills()
            return

        if item.status != "stored":
            on_verification_failed(self.state, code, actor)
            dialogs.error(self.root, "Retrieve", f"Item status is '{item.status}'.")
            self._remember_failure(code, item.owner_user_id, actor)
            self._log(f"Retrieve failed: status={item.status}.")
            self._update_pills()
            return

        if det.category != item.category:
            on_verification_failed(self.state, code, actor)
            dialogs.error(self.root, "Retrieve", f"Category mismatch.\nExpected: {item.category}\nSaw: {det.category}")
            self.repo.add_alert("category_mismatch", code, item.owner_user_id, actor, meta={"expected": item.category, "saw": det.category})
            self._remember_failure(code, item.owner_user_id, actor)
            self._log("Retrieve failed: category mismatch.")
            self._update_pills()
            return

        d_dist = dhash_distance(det.fp.dhash, item.dhash_hex)
        h_corr = hist_correlation(det.fp.hsv_hist, item.hsv_hist)
        self._log(f"Similarity: dHashDist={d_dist}, HistCorr={h_corr:.3f}")

        ok_fp = (d_dist <= self.settings.max_dhash_dist) or (h_corr >= self.settings.min_hist_corr)
        if not ok_fp:
            on_verification_failed(self.state, code, actor)
            dialogs.error(self.root, "Retrieve", "Visual mismatch. Keep item centered + still.")
            self.repo.add_alert("fingerprint_mismatch", code, item.owner_user_id, actor, meta={"dhash": d_dist, "hist": h_corr})
            self._remember_failure(code, item.owner_user_id, actor)
            self._log("Retrieve failed: fingerprint mismatch.")
            self._update_pills()
            return

        if actor != item.owner_user_id:
            self.repo.add_alert("non_owner_retrieval", code, item.owner_user_id, actor, meta={"note": "Correct item+code used by non-owner."})
            self._log("WARN: non-owner retrieval → alert created.")

        self.repo.mark_removed(code)
        self.repo.add_event("retrieve_success", item_code=code, actor_user_id=actor, meta={"ok": True})
        on_verification_success(self.state)

        dialogs.info(self.root, "Retrieve", f"Approved.\nItem removed: {code}")
        self._log("Retrieve success.")
        self._update_pills()

    def _remember_failure(self, code: str | None, owner: str | None, actor: str | None) -> None:
        self._last_failed_code = code
        self._last_failed_owner = owner
        self._last_failed_actor = actor

    # ---------- Loop ----------
    def _tick(self) -> None:
        fr = self.cam.read()
        if fr is not None:
            if self.mode.get() == "idle" and self.state.door_state == DoorState.DISARMED:
                self.bgsub.update_background(fr.bgr)

            display = fr.bgr.copy()
            x1, y1, x2, y2 = self._capture_box(fr.width, fr.height)
            cv2.rectangle(display, (x1, y1), (x2, y2), (0, 255, 0), 2)

            rgb = cv2.cvtColor(display, cv2.COLOR_BGR2RGB)
            im = Image.fromarray(rgb).resize((960, 540))
            self._tkimg = ImageTk.PhotoImage(im)

            if self.video_label:
                self.video_label.configure(image=self._tkimg)

            self._update_pills()

        self.after(30, self._tick)

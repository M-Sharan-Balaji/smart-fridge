from __future__ import annotations

import cv2
from app.config import load_settings
from vision.camera import Camera
from vision.bg_subtract import BGSubtractor
from vision.detect import detect_item


def main() -> None:
    s = load_settings()
    cam = Camera(index=0)
    bg = BGSubtractor(alpha=s.bg_update_alpha)

    print("Vision smoketest:")
    print("- Press 'b' to (re)capture background (hold NOTHING in view).")
    print("- Press 'c' to capture and run detection (hold item).")
    print("- Press 'q' to quit.")

    while True:
        fr = cam.read()
        if fr is None:
            continue

        disp = fr.bgr.copy()
        cv2.putText(disp, "Press b=background, c=capture detect, q=quit", (12, 28),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2)

        cv2.imshow("smoketest", disp)
        k = cv2.waitKey(1) & 0xFF

        if k == ord("q"):
            break
        if k == ord("b"):
            # Take a few frames to stabilize
            for _ in range(20):
                fr2 = cam.read()
                if fr2:
                    bg.update_background(fr2.bgr)
            print("Background updated.")
        if k == ord("c"):
            mask = bg.foreground_mask(fr.bgr, s.diff_threshold, s.morph_kernel)
            det = detect_item(fr.bgr, mask, s)
            if det is None:
                print("No detection. Try better background / hold item still.")
                continue
            print(f"Detected category={det.category} bbox={det.bbox} dhash={det.fp.dhash[:8]}...")

            # show mask + bbox
            x, y, w, h = det.bbox
            show = fr.bgr.copy()
            cv2.rectangle(show, (x, y), (x+w, y+h), (0, 255, 0), 2)
            cv2.imshow("mask", det.mask)
            cv2.imshow("det", show)

    cam.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()

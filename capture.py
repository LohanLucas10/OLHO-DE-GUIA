from __future__ import annotations

import cv2

import config


class VideoCapture:
    def __init__(self) -> None:
        self.cap: cv2.VideoCapture | None = None

    def open(self) -> None:
        self.cap = cv2.VideoCapture(config.CAMERA_INDEX)
        if not self.cap.isOpened():
            raise RuntimeError(f"Could not open webcam at index {config.CAMERA_INDEX}.")

        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)
        self.cap.set(cv2.CAP_PROP_FPS, config.TARGET_FPS)

    def read(self) -> tuple[bool, cv2.typing.MatLike | None]:
        if self.cap is None:
            raise RuntimeError("Webcam is not initialized. Call open() first.")

        ok, frame = self.cap.read()
        if not ok:
            return False, None
        return True, frame

    def release(self) -> None:
        if self.cap is not None:
            self.cap.release()
            self.cap = None

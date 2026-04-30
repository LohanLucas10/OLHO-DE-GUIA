from __future__ import annotations

from dataclasses import dataclass

import cv2
import mediapipe as mp

import config


@dataclass(slots=True)
class FaceDetectionResult:
    found_face: bool
    landmarks_px: list[tuple[int, int]]
    mesh_landmarks: object | None


class FaceMeshDetector:
    def __init__(self) -> None:
        self._mp_face_mesh = mp.solutions.face_mesh
        self._mesh = self._mp_face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=config.MAX_NUM_FACES,
            refine_landmarks=config.REFINE_LANDMARKS,
            min_detection_confidence=config.MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=config.MIN_TRACKING_CONFIDENCE,
        )

    def process(self, frame_bgr: cv2.typing.MatLike) -> FaceDetectionResult:
        h, w = frame_bgr.shape[:2]
        rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        result = self._mesh.process(rgb)

        if not result.multi_face_landmarks:
            return FaceDetectionResult(
                found_face=False,
                landmarks_px=[],
                mesh_landmarks=None,
            )

        face_landmarks = result.multi_face_landmarks[0]
        points = []
        for lm in face_landmarks.landmark:
            x = max(0, min(w - 1, int(lm.x * w)))
            y = max(0, min(h - 1, int(lm.y * h)))
            points.append((x, y))

        return FaceDetectionResult(
            found_face=True,
            landmarks_px=points,
            mesh_landmarks=face_landmarks,
        )

    def close(self) -> None:
        self._mesh.close()

    @property
    def face_mesh_module(self):
        return self._mp_face_mesh

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
import math

import config

# Face Mesh indices
LEFT_EYE = (33, 160, 158, 133, 153, 144)
RIGHT_EYE = (362, 385, 387, 263, 373, 380)
MOUTH_CORNERS = (78, 308)
MOUTH_OPEN_PAIR = (13, 14)
LEFT_EYE_OUTER = 33
RIGHT_EYE_OUTER = 263
NOSE_TIP = 1
CHIN = 152


@dataclass(slots=True)
class SignalsSnapshot:
    ear: float
    mar: float
    pitch_degrees: float
    blink_count: int
    blinks_per_minute: float
    eyes_closed: bool
    prolonged_eye_closure: bool
    low_blink_rate: bool
    blink_rate_reliable: bool
    yawn_active: bool
    yawn_event: bool
    head_drop_active: bool


def _distance(a: tuple[int, int], b: tuple[int, int]) -> float:
    return math.hypot(a[0] - b[0], a[1] - b[1])


def _safe_ratio(num: float, den: float) -> float:
    if den <= 1e-6:
        return 0.0
    return num / den


def compute_ear(landmarks: list[tuple[int, int]]) -> float:
    l1, l2, l3, l4, l5, l6 = LEFT_EYE
    r1, r2, r3, r4, r5, r6 = RIGHT_EYE

    left = _safe_ratio(
        _distance(landmarks[l2], landmarks[l6]) + _distance(landmarks[l3], landmarks[l5]),
        2.0 * _distance(landmarks[l1], landmarks[l4]),
    )
    right = _safe_ratio(
        _distance(landmarks[r2], landmarks[r6]) + _distance(landmarks[r3], landmarks[r5]),
        2.0 * _distance(landmarks[r1], landmarks[r4]),
    )
    return (left + right) / 2.0


def compute_mar(landmarks: list[tuple[int, int]]) -> float:
    cx1, cx2 = MOUTH_CORNERS
    oy1, oy2 = MOUTH_OPEN_PAIR
    return _safe_ratio(
        _distance(landmarks[oy1], landmarks[oy2]),
        _distance(landmarks[cx1], landmarks[cx2]),
    )


def compute_pitch_degrees(
    landmarks: list[tuple[int, int]],
    neutral_proxy: float,
) -> tuple[float, float]:
    left_eye = landmarks[LEFT_EYE_OUTER]
    right_eye = landmarks[RIGHT_EYE_OUTER]
    nose = landmarks[NOSE_TIP]
    chin = landmarks[CHIN]

    eye_mid_y = (left_eye[1] + right_eye[1]) * 0.5
    face_height = max(1.0, abs(chin[1] - eye_mid_y))
    current_proxy = (nose[1] - eye_mid_y) / face_height
    delta = current_proxy - neutral_proxy

    # Pixel-geometry proxy mapped to degrees for stable thresholding.
    pitch_degrees = max(-45.0, min(45.0, delta * 120.0))
    return pitch_degrees, current_proxy


class FatigueSignalAnalyzer:
    def __init__(self) -> None:
        self.blink_timestamps: deque[float] = deque()
        self.blink_count = 0

        self._eyes_closed = False
        self._closed_since: float | None = None

        self._yawn_started_at: float | None = None
        self._yawn_latched = False

        self._head_drop_started_at: float | None = None

        self._neutral_pitch_proxy: float | None = None
        self._started_at: float | None = None
        self._ear_samples: list[float] = []
        self._mar_samples: list[float] = []
        self._ear_threshold_dynamic = config.EAR_THRESHOLD
        self._mar_threshold_dynamic = config.MAR_THRESHOLD
        self._calibration_done = False
        self._ear_smooth: float | None = None
        self._mar_smooth: float | None = None

    def update(self, landmarks: list[tuple[int, int]], now_sec: float) -> SignalsSnapshot:
        if self._started_at is None:
            self._started_at = now_sec

        if len(landmarks) <= CHIN:
            return SignalsSnapshot(
                ear=0.0,
                mar=0.0,
                pitch_degrees=0.0,
                blink_count=self.blink_count,
                blinks_per_minute=0.0,
                eyes_closed=False,
                prolonged_eye_closure=False,
                low_blink_rate=False,
                blink_rate_reliable=False,
                yawn_active=False,
                yawn_event=False,
                head_drop_active=False,
            )

        ear = compute_ear(landmarks)
        mar = compute_mar(landmarks)
        if self._ear_smooth is None:
            self._ear_smooth = ear
        else:
            self._ear_smooth = (
                config.EAR_SMOOTH_ALPHA * ear + (1.0 - config.EAR_SMOOTH_ALPHA) * self._ear_smooth
            )
        if self._mar_smooth is None:
            self._mar_smooth = mar
        else:
            self._mar_smooth = (
                config.MAR_SMOOTH_ALPHA * mar + (1.0 - config.MAR_SMOOTH_ALPHA) * self._mar_smooth
            )

        ear_logic = self._ear_smooth
        mar_logic = self._mar_smooth
        self._update_calibration(ear=ear, mar=mar, now_sec=now_sec)

        if self._neutral_pitch_proxy is None:
            left_eye = landmarks[LEFT_EYE_OUTER]
            right_eye = landmarks[RIGHT_EYE_OUTER]
            nose = landmarks[NOSE_TIP]
            eye_mid_y = (left_eye[1] + right_eye[1]) * 0.5
            chin_y = landmarks[CHIN][1]
            face_height = max(1.0, abs(chin_y - eye_mid_y))
            self._neutral_pitch_proxy = (nose[1] - eye_mid_y) / face_height

        pitch_degrees, current_proxy = compute_pitch_degrees(landmarks, self._neutral_pitch_proxy)
        self._neutral_pitch_proxy = (
            (1.0 - config.HEAD_NEUTRAL_ALPHA) * self._neutral_pitch_proxy
            + config.HEAD_NEUTRAL_ALPHA * current_proxy
        )

        currently_closed = ear_logic < self._ear_threshold_dynamic
        opened_with_margin = ear_logic > (self._ear_threshold_dynamic + config.BLINK_EAR_DELTA)
        blink_event = self._eyes_closed and opened_with_margin
        # So volta a "aberto" depois da margem. Sem isso, um quadro parado entre os
        # dois limites fazia a piscada sumir da conta e o indice subir a toa.
        self._eyes_closed = currently_closed or (self._eyes_closed and not opened_with_margin)

        # Em segundos, e nao em quadros, para o alarme nao depender do FPS da camera.
        if not currently_closed:
            self._closed_since = None
        elif self._closed_since is None:
            self._closed_since = now_sec

        if blink_event:
            self.blink_count += 1
            self.blink_timestamps.append(now_sec)

        self._drop_old_blinks(now_sec)
        bpm = float(len(self.blink_timestamps))
        observation_seconds = now_sec - self._started_at
        blink_rate_reliable = observation_seconds >= config.BLINK_RELIABLE_AFTER_SECONDS
        low_blink_rate = blink_rate_reliable and (bpm < config.LOW_BLINKS_PER_MINUTE)

        yawn_active = False
        yawn_event = False
        yawn_start_threshold = self._mar_threshold_dynamic + config.YAWN_START_MARGIN
        yawn_end_threshold = self._mar_threshold_dynamic - config.YAWN_END_MARGIN
        if mar_logic > yawn_start_threshold or (
            self._yawn_started_at is not None and mar_logic > yawn_end_threshold
        ):
            if self._yawn_started_at is None:
                self._yawn_started_at = now_sec
                self._yawn_latched = False
            yawn_elapsed = now_sec - self._yawn_started_at
            if yawn_elapsed >= config.YAWN_MIN_SECONDS:
                yawn_active = True
                if not self._yawn_latched:
                    yawn_event = True
                    self._yawn_latched = True
        else:
            self._yawn_started_at = None
            self._yawn_latched = False

        head_drop_active = False
        if pitch_degrees > config.HEAD_DROP_DEGREES:
            if self._head_drop_started_at is None:
                self._head_drop_started_at = now_sec
            if (now_sec - self._head_drop_started_at) >= config.HEAD_DROP_MIN_SECONDS:
                head_drop_active = True
        else:
            self._head_drop_started_at = None

        prolonged_eye_closure = (
            self._closed_since is not None
            and (now_sec - self._closed_since) >= config.EYES_CLOSED_MIN_SECONDS
        )

        return SignalsSnapshot(
            ear=ear,
            mar=mar,
            pitch_degrees=pitch_degrees,
            blink_count=self.blink_count,
            blinks_per_minute=bpm,
            eyes_closed=currently_closed,
            prolonged_eye_closure=prolonged_eye_closure,
            low_blink_rate=low_blink_rate,
            blink_rate_reliable=blink_rate_reliable,
            yawn_active=yawn_active,
            yawn_event=yawn_event,
            head_drop_active=head_drop_active,
        )

    def _drop_old_blinks(self, now_sec: float) -> None:
        cutoff = now_sec - config.BLINK_WINDOW_SECONDS
        while self.blink_timestamps and self.blink_timestamps[0] < cutoff:
            self.blink_timestamps.popleft()

    def _update_calibration(self, ear: float, mar: float, now_sec: float) -> None:
        if self._started_at is None:
            return
        if self._calibration_done:
            return

        elapsed = now_sec - self._started_at
        if elapsed <= config.CALIBRATION_SECONDS:
            if ear > (config.EAR_THRESHOLD * 0.9):
                self._ear_samples.append(ear)
            if mar < (config.MAR_THRESHOLD * 0.95):
                self._mar_samples.append(mar)
            return

        if len(self._ear_samples) >= config.CALIBRATION_MIN_SAMPLES:
            ear_mean = sum(self._ear_samples) / len(self._ear_samples)
            candidate = ear_mean * config.EAR_CALIBRATION_FACTOR
            self._ear_threshold_dynamic = min(
                config.EAR_THRESHOLD_MAX,
                max(config.EAR_THRESHOLD_MIN, candidate),
            )

        if len(self._mar_samples) >= config.CALIBRATION_MIN_SAMPLES:
            mar_mean = sum(self._mar_samples) / len(self._mar_samples)
            candidate = mar_mean + config.MAR_CALIBRATION_OFFSET
            self._mar_threshold_dynamic = min(
                config.MAR_THRESHOLD_MAX,
                max(config.MAR_THRESHOLD_MIN, candidate),
            )

        self._calibration_done = True

    def debug_info(self, now_sec: float) -> dict[str, float | int | bool]:
        started = self._started_at if self._started_at is not None else now_sec
        elapsed = max(0.0, now_sec - started)
        return {
            "ear_threshold": self._ear_threshold_dynamic,
            "mar_threshold": self._mar_threshold_dynamic,
            "calibration_done": self._calibration_done,
            "calibration_elapsed": elapsed,
            "ear_samples": len(self._ear_samples),
            "mar_samples": len(self._mar_samples),
        }

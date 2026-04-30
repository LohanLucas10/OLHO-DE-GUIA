from __future__ import annotations

from dataclasses import dataclass

import config
from signals import SignalsSnapshot


@dataclass(slots=True)
class FatigueState:
    score: float
    level: str
    transitioned_to_danger: bool


class FatigueEngine:
    def __init__(self) -> None:
        self.score = 0.0
        self.level = "NORMAL"
        self._clear_start: float | None = None

    def update(self, signals: SignalsSnapshot, dt_sec: float, now_sec: float) -> FatigueState:
        gain = 0.0

        strong_signal_active = (
            signals.prolonged_eye_closure
            or signals.yawn_active
            or signals.head_drop_active
        )

        if signals.prolonged_eye_closure:
            gain += config.SCORE_ADD_EYES_CLOSED_PER_SEC * dt_sec
        if signals.low_blink_rate and signals.blink_rate_reliable:
            gain += config.SCORE_ADD_LOW_BLINK_PER_SEC * dt_sec
        if signals.yawn_active:
            gain += config.SCORE_ADD_YAWN_PER_SEC * dt_sec
        if signals.head_drop_active:
            gain += config.SCORE_ADD_HEAD_DROP_PER_SEC * dt_sec

        self.score += gain

        if strong_signal_active:
            self._clear_start = None
        else:
            if self._clear_start is None:
                self._clear_start = now_sec
            clear_time = now_sec - self._clear_start
            if clear_time >= config.SCORE_DECAY_AFTER_CLEAR_SECONDS:
                self.score -= config.SCORE_DECAY_PER_SEC * dt_sec

        self.score = max(config.FATIGUE_MIN, min(config.FATIGUE_MAX, self.score))

        previous_level = self.level
        if self.level == "NORMAL":
            if self.score > config.DANGER_LEVEL_SCORE:
                self.level = "DANGER"
            elif self.score > config.ALERT_LEVEL_SCORE:
                self.level = "ALERT"
        elif self.level == "ALERT":
            if self.score > config.DANGER_LEVEL_SCORE:
                self.level = "DANGER"
            elif self.score < config.ALERT_EXIT_SCORE:
                self.level = "NORMAL"
        else:
            if self.score < config.DANGER_EXIT_SCORE:
                if self.score < config.ALERT_EXIT_SCORE:
                    self.level = "NORMAL"
                else:
                    self.level = "ALERT"

        transitioned_to_danger = previous_level == "ALERT" and self.level == "DANGER"

        return FatigueState(
            score=self.score,
            level=self.level,
            transitioned_to_danger=transitioned_to_danger,
        )

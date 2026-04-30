from __future__ import annotations

import os
import time
import math

import cv2
import mediapipe as mp

import config
from utils import clamp, lerp

try:
    import pygame
except Exception:
    pygame = None

try:
    import winsound
except Exception:
    winsound = None


class AlertSound:
    def __init__(self) -> None:
        self._last_play = 0.0
        self._ready = False
        self._sound = None
        self._sound_path = os.path.join(os.path.dirname(__file__), config.ALERT_SOUND_PATH)
        self._init_audio()

    def _init_audio(self) -> None:
        if pygame is None:
            return
        if not os.path.isfile(self._sound_path):
            return
        try:
            if not pygame.mixer.get_init():
                pygame.mixer.init()
            self._sound = pygame.mixer.Sound(self._sound_path)
            self._sound.set_volume(config.ALERT_SOUND_VOLUME)
            self._ready = True
        except Exception:
            self._ready = False
            self._sound = None

    def play_once(self) -> None:
        now = time.perf_counter()
        if now - self._last_play < config.AUDIO_COOLDOWN_SECONDS:
            return
        self._last_play = now

        if self._ready and self._sound is not None:
            try:
                self._sound.play()
                return
            except Exception:
                pass

        self._play_fallback_beep()

    def _play_fallback_beep(self) -> None:
        if winsound is not None:
            try:
                for _ in range(max(1, config.ALERT_BEEP_REPEAT)):
                    for freq, duration_ms in config.ALERT_BEEP_PATTERN:
                        winsound.Beep(int(freq), int(duration_ms))
                        time.sleep(config.ALERT_BEEP_GAP_MS / 1000.0)
                return
            except Exception:
                pass
        print("\a", end="", flush=True)


def level_color(level: str) -> tuple[int, int, int]:
    if level == "DANGER":
        return config.DANGER_LABEL_COLOR
    if level == "ALERT":
        return config.ALERT_LABEL_COLOR
    return config.NORMAL_LABEL_COLOR


def level_label_ptbr(level: str) -> str:
    if level == "DANGER":
        return "PERIGO"
    if level == "ALERT":
        return "ALERTA"
    return "NORMAL"


def score_color(score: float) -> tuple[int, int, int]:
    if score < 50.0:
        t = clamp(score / 50.0, 0.0, 1.0)
        b = int(lerp(config.SCORE_BAR_GREEN[0], config.SCORE_BAR_YELLOW[0], t))
        g = int(lerp(config.SCORE_BAR_GREEN[1], config.SCORE_BAR_YELLOW[1], t))
        r = int(lerp(config.SCORE_BAR_GREEN[2], config.SCORE_BAR_YELLOW[2], t))
        return b, g, r
    t = clamp((score - 50.0) / 50.0, 0.0, 1.0)
    b = int(lerp(config.SCORE_BAR_YELLOW[0], config.SCORE_BAR_RED[0], t))
    g = int(lerp(config.SCORE_BAR_YELLOW[1], config.SCORE_BAR_RED[1], t))
    r = int(lerp(config.SCORE_BAR_YELLOW[2], config.SCORE_BAR_RED[2], t))
    return b, g, r


def draw_face_mesh(frame, face_landmarks, mp_face_mesh_module) -> None:
    if face_landmarks is None:
        return
    drawing = mp.solutions.drawing_utils
    style = drawing.DrawingSpec(
        color=config.SUBTLE_LANDMARK_COLOR,
        thickness=config.LINE_THICKNESS,
        circle_radius=0,
    )
    drawing.draw_landmarks(
        image=frame,
        landmark_list=face_landmarks,
        connections=mp_face_mesh_module.FACEMESH_TESSELATION,
        landmark_drawing_spec=None,
        connection_drawing_spec=style,
    )


def draw_no_face(frame) -> None:
    h, w = frame.shape[:2]
    text = "Rosto nao detectado"
    size, _ = cv2.getTextSize(text, config.FONT, 0.9, 2)
    x = (w - size[0]) // 2
    y = (h + size[1]) // 2
    cv2.putText(frame, text, (x, y), config.FONT, 0.9, config.NO_FACE_COLOR, 2, cv2.LINE_AA)


def draw_hud(
    frame,
    ear: float,
    blink_count: int,
    bpm: float,
    mar: float,
    pitch: float,
    score: float,
    level: str,
    fps: float,
    debug_mode: bool = False,
    debug_lines: list[str] | None = None,
) -> None:
    x0, y0 = 20, 20
    panel_w, panel_h = 430, 180

    overlay = frame.copy()
    cv2.rectangle(
        overlay,
        (x0, y0),
        (x0 + panel_w, y0 + panel_h),
        config.PANEL_COLOR,
        thickness=-1,
    )
    cv2.addWeighted(overlay, config.PANEL_ALPHA, frame, 1.0 - config.PANEL_ALPHA, 0, frame)

    y = y0 + 30
    cv2.putText(
        frame,
        f"EAR: {ear:.3f}",
        (x0 + 14, y),
        config.FONT,
        config.TEXT_SCALE,
        config.TEXT_COLOR,
        config.TEXT_THICKNESS,
        cv2.LINE_AA,
    )
    y += 28
    cv2.putText(
        frame,
        f"Piscadas: {blink_count} ({bpm:.1f}/min)",
        (x0 + 14, y),
        config.FONT,
        config.TEXT_SCALE,
        config.TEXT_COLOR,
        config.TEXT_THICKNESS,
        cv2.LINE_AA,
    )
    y += 28
    cv2.putText(
        frame,
        f"MAR: {mar:.3f}  Inclinacao: {pitch:.1f} graus",
        (x0 + 14, y),
        config.FONT,
        config.TEXT_SCALE,
        config.TEXT_COLOR,
        config.TEXT_THICKNESS,
        cv2.LINE_AA,
    )
    y += 30
    cv2.putText(
        frame,
        f"Nivel: {level_label_ptbr(level)}",
        (x0 + 14, y),
        config.FONT,
        0.72,
        level_color(level),
        2,
        cv2.LINE_AA,
    )

    bar_x = x0 + 14
    bar_y = y0 + panel_h - 30
    cv2.rectangle(
        frame,
        (bar_x, bar_y),
        (bar_x + config.SCORE_BAR_WIDTH, bar_y + config.SCORE_BAR_HEIGHT),
        config.SCORE_BAR_BG,
        thickness=-1,
    )
    fill_w = int((clamp(score, 0.0, 100.0) / 100.0) * config.SCORE_BAR_WIDTH)
    if fill_w > 0:
        cv2.rectangle(
            frame,
            (bar_x, bar_y),
            (bar_x + fill_w, bar_y + config.SCORE_BAR_HEIGHT),
            score_color(score),
            thickness=-1,
        )
    cv2.rectangle(
        frame,
        (bar_x, bar_y),
        (bar_x + config.SCORE_BAR_WIDTH, bar_y + config.SCORE_BAR_HEIGHT),
        (120, 120, 120),
        thickness=1,
    )
    cv2.putText(
        frame,
        f"Indice de Fadiga: {score:.1f}",
        (bar_x, bar_y - 8),
        config.FONT,
        0.55,
        config.TEXT_COLOR,
        1,
        cv2.LINE_AA,
    )

    h, w = frame.shape[:2]
    fps_text = f"{fps:.1f} FPS"
    size, _ = cv2.getTextSize(fps_text, config.FONT, 0.6, 2)
    cv2.putText(
        frame,
        fps_text,
        (w - size[0] - 16, 30),
        config.FONT,
        0.6,
        config.FPS_COLOR,
        2,
        cv2.LINE_AA,
    )

    cv2.putText(
        frame,
        config.BRAND_NAME,
        (16, h - 34),
        config.FONT,
        0.72,
        config.TEXT_COLOR,
        2,
        cv2.LINE_AA,
    )
    cv2.putText(
        frame,
        config.AUTHOR_TEXT,
        (16, h - 12),
        config.FONT,
        0.5,
        config.FPS_COLOR,
        1,
        cv2.LINE_AA,
    )

    if debug_mode:
        _draw_debug_panel(frame, debug_lines or [])


def _draw_debug_panel(frame, lines: list[str]) -> None:
    if not lines:
        return
    h, w = frame.shape[:2]
    panel_w = 380
    panel_h = 24 + (len(lines) * 22)
    x0 = w - panel_w - 20
    y0 = h - panel_h - 20

    overlay = frame.copy()
    cv2.rectangle(overlay, (x0, y0), (x0 + panel_w, y0 + panel_h), (10, 10, 10), thickness=-1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)
    cv2.rectangle(frame, (x0, y0), (x0 + panel_w, y0 + panel_h), (110, 110, 110), 1)

    y = y0 + 20
    cv2.putText(frame, "DEBUG (D)", (x0 + 10, y), config.FONT, 0.5, (230, 230, 230), 1, cv2.LINE_AA)
    for line in lines:
        y += 20
        cv2.putText(frame, line, (x0 + 10, y), config.FONT, 0.5, (220, 220, 220), 1, cv2.LINE_AA)


def draw_danger_pulse(frame, now_sec: float) -> None:
    phase = 0.5 * (1.0 + math.sin(2.0 * math.pi * config.DANGER_PULSE_HZ * now_sec))
    alpha = lerp(config.DANGER_PULSE_ALPHA_MIN, config.DANGER_PULSE_ALPHA_MAX, phase)

    overlay = frame.copy()
    h, w = frame.shape[:2]
    cv2.rectangle(
        overlay,
        (0, 0),
        (w - 1, h - 1),
        config.DANGER_BORDER_COLOR,
        thickness=config.DANGER_BORDER_THICKNESS,
    )
    cv2.addWeighted(overlay, alpha, frame, 1.0 - alpha, 0, frame)


def draw_big_alert_text(frame, level: str, now_sec: float) -> None:
    if level not in {"ALERT", "DANGER"}:
        return

    if level == "DANGER":
        text = config.BIG_ALERT_TEXT_DANGER
        text_color = config.BIG_ALERT_TEXT_COLOR_DANGER
        scale = config.BIG_ALERT_SCALE_DANGER
        thickness = 4
    else:
        text = config.BIG_ALERT_TEXT_ALERT
        text_color = config.BIG_ALERT_TEXT_COLOR_ALERT
        scale = config.BIG_ALERT_SCALE_ALERT
        thickness = 3

    h, w = frame.shape[:2]
    (tw, th), _ = cv2.getTextSize(text, config.FONT, scale, thickness)
    x = max(10, (w - tw) // 2)
    y = max(th + 20, int(h * config.BIG_ALERT_Y_RATIO))

    pad_x = config.BIG_ALERT_PAD_X
    pad_y = config.BIG_ALERT_PAD_Y
    overlay = frame.copy()
    cv2.rectangle(
        overlay,
        (x - pad_x, y - th - pad_y),
        (x + tw + pad_x, y + pad_y),
        config.BIG_ALERT_BG_COLOR,
        thickness=-1,
    )
    if level == "DANGER":
        blink = 0.5 * (1.0 + math.sin(2.0 * math.pi * config.BIG_ALERT_BLINK_HZ * now_sec))
        bg_alpha = lerp(config.BIG_ALERT_BG_ALPHA_MIN, config.BIG_ALERT_BG_ALPHA_MAX, blink)
        text_thickness = (
            config.BIG_ALERT_THICKNESS_MIN
            if blink < 0.5
            else config.BIG_ALERT_THICKNESS_MAX
        )
    else:
        bg_alpha = config.BIG_ALERT_BG_ALPHA
        text_thickness = thickness

    cv2.addWeighted(overlay, bg_alpha, frame, 1.0 - bg_alpha, 0, frame)

    cv2.putText(
        frame,
        text,
        (x, y),
        config.FONT,
        scale,
        text_color,
        text_thickness,
        cv2.LINE_AA,
    )

"""
Autor: Lohan Lucas
Ano: 2026
Olho De águia executa monitoramento em tempo real de fadiga do motorista a partir de sinais faciais da webcam.
"""

from __future__ import annotations

import os
import time

import cv2

import config
from alerts import AlertSound, draw_big_alert_text, draw_danger_pulse, draw_face_mesh, draw_hud, draw_no_face
from capture import VideoCapture
from detector import FaceMeshDetector
from fatigue_engine import FatigueEngine
from signals import FatigueSignalAnalyzer
from utils import EventLogger, FPSCounter


def run() -> None:
    cam = VideoCapture()
    detector = FaceMeshDetector()
    analyzer = FatigueSignalAnalyzer()
    fatigue = FatigueEngine()
    sound = AlertSound()
    fps_counter = FPSCounter(sample_size=30)
    logger = None
    if config.LOG_ENABLED:
        log_path = os.path.join(os.path.dirname(__file__), config.LOG_DIR, config.LOG_FILE)
        logger = EventLogger(log_path)

    cam.open()
    cv2.namedWindow(config.WINDOW_NAME, cv2.WINDOW_NORMAL)

    last_time = time.perf_counter()
    last_log_time = 0.0
    debug_mode = False

    try:
        while True:
            if cv2.getWindowProperty(config.WINDOW_NAME, cv2.WND_PROP_VISIBLE) < 1:
                break

            ok, frame = cam.read()
            if not ok or frame is None:
                key = cv2.waitKey(1) & 0xFF
                if key == ord("q"):
                    break
                time.sleep(0.01)
                continue
            if config.CAMERA_FLIP_HORIZONTAL:
                frame = cv2.flip(frame, 1)

            now = time.perf_counter()
            dt = max(1e-3, now - last_time)
            last_time = now

            detect = detector.process(frame)
            fps = fps_counter.tick()
            debug_lines: list[str] = []

            if detect.found_face:
                snapshot = analyzer.update(detect.landmarks_px, now)
                state = fatigue.update(snapshot, dt_sec=dt, now_sec=now)
                signal_flags = []
                if snapshot.prolonged_eye_closure:
                    signal_flags.append("olhos")
                if snapshot.low_blink_rate:
                    signal_flags.append("piscadas_baixas")
                if snapshot.yawn_active:
                    signal_flags.append("bocejo")
                if snapshot.head_drop_active:
                    signal_flags.append("cabeca")
                active_text = ", ".join(signal_flags) if signal_flags else "nenhum"
                info = analyzer.debug_info(now)
                debug_lines = [
                    f"EAR limiar: {info['ear_threshold']:.3f} | atual: {snapshot.ear:.3f}",
                    f"MAR limiar: {info['mar_threshold']:.3f} | atual: {snapshot.mar:.3f}",
                    f"Calibracao: {'ok' if info['calibration_done'] else 'em andamento'}",
                    f"Amostras EAR/MAR: {info['ear_samples']}/{info['mar_samples']}",
                    f"Sinais ativos: {active_text}",
                    f"Score: {state.score:.1f} | Nivel: {state.level}",
                ]

                draw_face_mesh(frame, detect.mesh_landmarks, detector.face_mesh_module)
                draw_hud(
                    frame=frame,
                    ear=snapshot.ear,
                    blink_count=snapshot.blink_count,
                    bpm=snapshot.blinks_per_minute,
                    mar=snapshot.mar,
                    pitch=snapshot.pitch_degrees,
                    score=state.score,
                    level=state.level,
                    fps=fps,
                    debug_mode=debug_mode,
                    debug_lines=debug_lines,
                )

                if state.level == "DANGER":
                    draw_danger_pulse(frame, now_sec=now)
                if state.level in {"ALERT", "DANGER"}:
                    draw_big_alert_text(frame, state.level, now_sec=now)
                if state.transitioned_to_danger:
                    sound.play_once()

                if logger is not None and (now - last_log_time) >= config.LOG_WRITE_EVERY_SECONDS:
                    logger.log(
                        score=state.score,
                        nivel=state.level,
                        rosto_detectado=True,
                        olhos_fechados_prolongado=snapshot.prolonged_eye_closure,
                        baixa_taxa_piscadas=snapshot.low_blink_rate,
                        bocejo=snapshot.yawn_active,
                        cabeca_caida=snapshot.head_drop_active,
                        ear=snapshot.ear,
                        mar=snapshot.mar,
                        pitch_graus=snapshot.pitch_degrees,
                        piscadas_por_min=snapshot.blinks_per_minute,
                    )
                    last_log_time = now
            else:
                info = analyzer.debug_info(now)
                debug_lines = [
                    f"EAR limiar: {info['ear_threshold']:.3f}",
                    f"MAR limiar: {info['mar_threshold']:.3f}",
                    f"Calibracao: {'ok' if info['calibration_done'] else 'em andamento'}",
                    f"Amostras EAR/MAR: {info['ear_samples']}/{info['mar_samples']}",
                    "Sinais ativos: sem rosto",
                    f"Score: {fatigue.score:.1f} | Nivel: {fatigue.level}",
                ]
                draw_no_face(frame)
                draw_hud(
                    frame=frame,
                    ear=0.0,
                    blink_count=analyzer.blink_count,
                    bpm=0.0,
                    mar=0.0,
                    pitch=0.0,
                    score=fatigue.score,
                    level=fatigue.level,
                    fps=fps,
                    debug_mode=debug_mode,
                    debug_lines=debug_lines,
                )
                if logger is not None and (now - last_log_time) >= config.LOG_WRITE_EVERY_SECONDS:
                    logger.log(
                        score=fatigue.score,
                        nivel=fatigue.level,
                        rosto_detectado=False,
                        olhos_fechados_prolongado=False,
                        baixa_taxa_piscadas=False,
                        bocejo=False,
                        cabeca_caida=False,
                        ear=0.0,
                        mar=0.0,
                        pitch_graus=0.0,
                        piscadas_por_min=0.0,
                    )
                    last_log_time = now

            cv2.imshow(config.WINDOW_NAME, frame)
            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            if key == ord("d"):
                debug_mode = not debug_mode
    except KeyboardInterrupt:
        pass
    finally:
        if logger is not None:
            logger.close()
        detector.close()
        cam.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    run()

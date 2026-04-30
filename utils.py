from __future__ import annotations

from collections import deque
import csv
from datetime import datetime
import os
import time


def clamp(value: float, low: float, high: float) -> float:
    if value < low:
        return low
    if value > high:
        return high
    return value


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


class FPSCounter:
    def __init__(self, sample_size: int = 30) -> None:
        self.sample_size = sample_size
        self._timestamps: deque[float] = deque(maxlen=sample_size)

    def tick(self) -> float:
        now = time.perf_counter()
        self._timestamps.append(now)
        if len(self._timestamps) < 2:
            return 0.0

        elapsed = self._timestamps[-1] - self._timestamps[0]
        if elapsed <= 1e-6:
            return 0.0
        return (len(self._timestamps) - 1) / elapsed


class EventLogger:
    def __init__(self, file_path: str) -> None:
        self.file_path = file_path
        self._file = None
        self._writer = None
        self._open()

    def _open(self) -> None:
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)
        file_exists = os.path.isfile(self.file_path)
        file_empty = (not file_exists) or os.path.getsize(self.file_path) == 0
        self._file = open(self.file_path, "a", newline="", encoding="utf-8")
        self._writer = csv.writer(self._file)
        if file_empty:
            self._writer.writerow(
                [
                    "timestamp_iso",
                    "score",
                    "nivel",
                    "rosto_detectado",
                    "olhos_fechados_prolongado",
                    "baixa_taxa_piscadas",
                    "bocejo",
                    "cabeca_caida",
                    "ear",
                    "mar",
                    "pitch_graus",
                    "piscadas_por_min",
                ]
            )
            self._file.flush()

    def log(
        self,
        score: float,
        nivel: str,
        rosto_detectado: bool,
        olhos_fechados_prolongado: bool,
        baixa_taxa_piscadas: bool,
        bocejo: bool,
        cabeca_caida: bool,
        ear: float,
        mar: float,
        pitch_graus: float,
        piscadas_por_min: float,
    ) -> None:
        if self._writer is None or self._file is None:
            return
        self._writer.writerow(
            [
                datetime.now().isoformat(timespec="seconds"),
                f"{score:.2f}",
                nivel,
                int(rosto_detectado),
                int(olhos_fechados_prolongado),
                int(baixa_taxa_piscadas),
                int(bocejo),
                int(cabeca_caida),
                f"{ear:.4f}",
                f"{mar:.4f}",
                f"{pitch_graus:.2f}",
                f"{piscadas_por_min:.2f}",
            ]
        )
        self._file.flush()

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None
            self._writer = None

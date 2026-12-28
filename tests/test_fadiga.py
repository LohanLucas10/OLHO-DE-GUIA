"""Testes da parte que decide se o motorista esta com sono.

Nao usam camera nem MediaPipe: um rosto de mentira, com os pontos no lugar
certo, passa pelo mesmo caminho que um rosto de verdade passaria.
"""

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import config
from fatigue_engine import FatigueEngine
from signals import LEFT_EYE, MOUTH_CORNERS, MOUTH_OPEN_PAIR, RIGHT_EYE
from signals import FatigueSignalAnalyzer, compute_ear, compute_mar

ABERTO, FECHADO = 0.30, 0.05


def rosto(ear=ABERTO, mar=0.05):
    pontos = [(0, 0)] * 478
    for olho, x in ((LEFT_EYE, 1000), (RIGHT_EYE, 3000)):
        canto1, cima1, cima2, canto2, baixo2, baixo1 = olho
        meia = round(ear * 1000 / 2)
        pontos[canto1], pontos[canto2] = (x, 1000), (x + 1000, 1000)
        pontos[cima1], pontos[baixo1] = (x + 300, 1000 - meia), (x + 300, 1000 + meia)
        pontos[cima2], pontos[baixo2] = (x + 700, 1000 - meia), (x + 700, 1000 + meia)
    pontos[1], pontos[152] = (2500, 2000), (2500, 4000)
    a, b = MOUTH_CORNERS
    pontos[a], pontos[b] = (2000, 3000), (3000, 3000)
    a, b = MOUTH_OPEN_PAIR
    meia = round(mar * 1000 / 2)
    pontos[a], pontos[b] = (2500, 3000 - meia), (2500, 3000 + meia)
    return pontos


class Motorista:
    def __init__(self, fps=30):
        self.analisa, self.motor = FatigueSignalAnalyzer(), FatigueEngine()
        self.dt, self.agora, self.alarmes = 1 / fps, 0.0, 0

    def fica(self, segundos, **cara):
        for _ in range(round(segundos / self.dt)):
            self.agora += self.dt
            self.sinais = self.analisa.update(rosto(**cara), self.agora)
            self.estado = self.motor.update(self.sinais, self.dt, self.agora)
            self.alarmes += self.estado.transitioned_to_danger
        return self

    def pisca_por(self, segundos):
        for _ in range(round(segundos / 4)):
            self.fica(3.8).fica(0.2, ear=FECHADO)
        return self


def test_medidas_do_olho_e_da_boca():
    assert compute_ear(rosto(ear=0.30)) == pytest.approx(0.30, abs=0.01)
    assert compute_mar(rosto(mar=0.80)) == pytest.approx(0.80, abs=0.01)


def test_piscar_normalmente_nao_dispara_nada():
    m = Motorista().pisca_por(60)
    assert m.sinais.blink_count >= 14
    assert m.estado.level == "NORMAL" and m.alarmes == 0


def test_olho_fechado_chega_em_perigo_e_toca_uma_vez():
    m = Motorista().pisca_por(16).fica(6, ear=FECHADO)
    assert m.estado.level == "DANGER"
    assert m.alarmes == 1


@pytest.mark.parametrize("fps", [10, 15, 30, 60])
def test_tempo_de_olho_fechado_nao_depende_do_fps(fps):
    m = Motorista(fps).pisca_por(16)
    inicio = m.agora
    while not m.sinais.prolonged_eye_closure:
        m.fica(m.dt, ear=FECHADO)
        assert m.agora - inicio < 2, "nao percebeu o olho fechado"
    assert m.agora - inicio == pytest.approx(config.EYES_CLOSED_MIN_SECONDS, abs=0.35)


def test_bocejo_longo_conta_e_falar_nao():
    m = Motorista().pisca_por(16)
    for _ in range(10):
        m.fica(0.3, mar=0.9).fica(0.3, mar=0.1)
    assert not m.sinais.yawn_active
    m.fica(3.5, mar=0.95)
    assert m.sinais.yawn_active


def test_indice_volta_ao_normal_depois_do_susto():
    m = Motorista().pisca_por(16).fica(6, ear=FECHADO).pisca_por(20)
    assert m.estado.level == "NORMAL"


def test_indice_fica_entre_zero_e_cem():
    m = Motorista().fica(30, ear=FECHADO, mar=0.95)
    assert m.estado.score <= config.FATIGUE_MAX
    m.pisca_por(60)
    assert m.estado.score >= config.FATIGUE_MIN

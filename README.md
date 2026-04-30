# VigilEye
Deteccao de fadiga em tempo real para motoristas, com visao computacional.

## Screenshot / Demo
![Demo placeholder](./assets/demo-placeholder.png)

> Substitua esta imagem por um screenshot ou GIF de uma execucao real.

## O Que O Sistema Detecta
- Fechamento prolongado dos olhos com Eye Aspect Ratio (EAR)
- Contagem de piscadas e taxa de piscadas por minuto
- Bocejo com Mouth Aspect Ratio (MAR) sustentado no tempo
- Queda de cabeca/cabecada por desvio de inclinacao em relacao ao neutro
- Indice de fadiga continuo com niveis: `NORMAL`, `ALERTA`, `PERIGO`

## Instalacao
```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# Linux/macOS
source .venv/bin/activate

pip install -r requirements.txt
```

## Como Executar
```bash
python main.py
```

Pressione `Q` para sair.

## Como Funciona
`main.py` abre o stream da webcam e processa cada frame em tempo real.
O MediaPipe Face Mesh extrai landmarks faciais para uma face.
`signals.py` converte esses landmarks em EAR, MAR, eventos de piscada e inclinacao.
Piscadas sao contadas por deteccao de borda no threshold, nao apenas por threshold bruto.
Bocejo e queda de cabeca exigem persistencia temporal (segundos), reduzindo falsos positivos.
`fatigue_engine.py` atualiza um `Indice de Fadiga` ponderado (0-100) a cada frame.
Se os sinais de fadiga somem, o decaimento do score comeca somente apos periodo limpo.
`alerts.py` desenha HUD ao vivo, barra de score, nivel de alerta e borda pulsante de perigo.
O alerta sonoro dispara uma vez na transicao `ALERTA -> PERIGO`.
Sem rosto detectado, o sistema mostra mensagem visual e congela o score.

## Ajuste Fino (`config.py`)
- `EAR_THRESHOLD` e `EYES_CLOSED_CONSEC_FRAMES`: sensibilidade de fechamento dos olhos
- `LOW_BLINKS_PER_MINUTE`: limite de aviso para baixa taxa de piscadas
- `MAR_THRESHOLD` e `YAWN_MIN_SECONDS`: rigidez para detectar bocejo
- `HEAD_DROP_DEGREES` e `HEAD_DROP_MIN_SECONDS`: limite para cabecada/queda de cabeca
- `SCORE_ADD_*` e `SCORE_DECAY_*`: comportamento do score e velocidade de recuperacao
- Constantes de UI (cores, alpha do painel, intensidade do pulso) para ajustar o visual

## Melhorias Futuras
1. Adicionar calibracao por usuario nos primeiros 10 segundos para baseline pessoal.
2. Adicionar preprocessamento opcional para modo noturno em baixa iluminacao.
3. Registrar eventos de fadiga com timestamp em CSV/JSON para analise posterior.
4. Expor thresholds em uma pequena UI local, sem precisar editar `config.py`.
5. Adicionar suavizacao temporal leve para reduzir oscilacoes rapidas de alerta.

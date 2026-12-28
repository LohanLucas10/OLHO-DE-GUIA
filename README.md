# VigilEye

O VigilEye fica olhando para o motorista pela webcam e tenta perceber o sono antes dele, juntando olho fechado, bocejo, cabeça caindo e poucas piscadas num índice que vai de 0 a 100. Quando esse índice passa de 75 a tela pulsa em vermelho e toca um alarme.

Dá para [testar no navegador](https://lohanlucas10.github.io/Portifolio/#vigileye), com um motorista em 3D ou com a sua própria câmera, sem instalar nada. A versão do site é uma adaptação em JavaScript, e o projeto original é este aqui, em Python com MediaPipe e OpenCV.

> **In English:** real-time driver drowsiness detection from a webcam, in Python with MediaPipe Face Mesh and OpenCV. Eye closure, yawning, head drop and blink rate feed a 0 to 100 fatigue score with hysteresis, so a normal blink never sets off the alarm. The decision logic is covered by tests that run without a camera.

## Como rodar

Precisa de webcam e Python de 3.10 a 3.12.

```bash
python -m venv .venv
source .venv/bin/activate      # no Windows: .venv\Scripts\activate
pip install -r requirements.txt
python main.py
```

Aperta `Q` para sair e `D` para ver os números por trás de cada decisão. Nos primeiros 12 segundos fica com o rosto normal, que é quando ele aprende como é o seu olho aberto.

Para rodar só os testes, sem câmera: `pip install pytest` e depois `python -m pytest`.

## Como ele decide

| Sinal | Como é medido | Quando conta | Peso no índice |
|---|---|---|---|
| Olho fechado | Eye Aspect Ratio, altura do olho dividida pela largura | 0,6 s seguidos | +22 por segundo |
| Cabeça caindo | nariz em relação aos olhos e ao queixo | mais de 15 graus por 1 s | +16 por segundo |
| Bocejo | Mouth Aspect Ratio, a mesma conta para a boca | 2,2 s seguidos | +8 por segundo |
| Poucas piscadas | contagem no último minuto | menos de 10 | +4 por segundo |

Achar o olho foi a parte tranquila, porque o MediaPipe já entrega os pontos do rosto. O que deu trabalho foi fazer o alarme não tocar a cada piscada, e isso saiu de três escolhas.

A primeira foi trocar o limite fixo por uma calibração, já que o tamanho do olho aberto muda muito de uma pessoa para outra. A segunda foi fazer o índice subir e descer aos poucos em vez de ligar e desligar, então um susto isolado passa sozinho. A terceira foi usar um limite para entrar em perigo (75) e outro para sair (68), senão o alarme ficaria indo e voltando com o valor parado em cima da linha.

## Onde está cada coisa

```text
main.py            abre a câmera e junta as partes
detector.py        MediaPipe, devolve os pontos do rosto
signals.py         transforma pontos em sinais (olho, boca, cabeça, piscadas)
fatigue_engine.py  transforma sinais em índice e nível
alerts.py          o que aparece na tela e o som
config.py          todos os limites e pesos, num lugar só
tests/             testes de signals.py e fatigue_engine.py
exemplos/          registro de uma sessão de verdade, em CSV
```

Se for ler um arquivo só, vai no `signals.py`.

## O que ainda falta

Não tem nenhum tratamento para pouca luz nem para óculos escuros, e de noite é justo quando o sono aperta. A posição neutra da cabeça se ajusta o tempo todo, então uma cabeça que cai bem devagar pode passar despercebida. E isto é um projeto de estudo, não um equipamento de segurança.

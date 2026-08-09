# PG Analog

Sintetizador monofônico inspirado na arquitetura e no painel do programador PG-200: dois DCOs, cross-mod, ruído, filtro ressonante, envelope ADSR, LFO, VCA e chorus. O áudio é gerado no **Arduino Nano ATmega328P** com Mozzi; o painel de performance roda em **Python/Tkinter** e controla o instrumento por USB serial.

> Este é um projeto original inspirado no fluxo de um sintetizador clássico. Não é uma emulação exata nem um produto Roland.

## Recursos

- DCO-1 e DCO-2 com saw, pulse e triangle
- DCO-2 com oitava, fine tune e nível independente
- cross-mod (DCO-2 modulando a fase do DCO-1)
- gerador de ruído
- VCF low-pass ressonante de 12 dB, modulado por envelope, LFO e keyboard tracking
- envelope ADSR e VCA
- vibrato e chorus com delay modulado
- teclado virtual e teclado do computador
- quatro patches: Brass, Strings, Bass e Space
- botão Panic e sincronização automática de todos os controles ao conectar

## Hardware

- Arduino Nano com ATmega328P (5 V / 16 MHz)
- 1 resistor de 3,9 kΩ
- 1 resistor de 499 kΩ (470 kΩ também funciona com pequena perda de precisão)
- 1 capacitor de 10 nF para o filtro PWM
- 1 capacitor eletrolítico de 10 µF para acoplamento
- caixa amplificada, amplificador ou interface de áudio com entrada de linha
- protoboard e jumpers

### Saída de áudio 2-pin PWM

O firmware usa o modo HiFi de 14 bits do Mozzi:

```text
Nano D9  (bits altos) ── 3,9 kΩ ──┐
                                  ├── AUDIO_PWM ── (+) 10 µF (−) ── saída de linha
Nano D10 (bits baixos) ── 499 kΩ ─┘
                                  │
                                 10 nF
                                  │
Nano GND ─────────────────────────┴────────────────────── GND da saída
```

Não ligue alto-falante diretamente aos pinos D9/D10. Use entrada de linha ou um amplificador. O negativo do capacitor eletrolítico fica voltado para a saída, pois o nó PWM possui offset DC.

## Instalação

### 1. Firmware

Instale o [PlatformIO](https://platformio.org/) e, na raiz do projeto:

```bash
pio run
pio run --target upload
```

Se o Nano clone usar o bootloader antigo, acrescente `board_build.mcu = atmega328p` e `board_upload.speed = 57600` ao ambiente em `platformio.ini`.

### 2. Painel Python

No Ubuntu/Debian:

```bash
sudo apt install python3-tk
python3 -m venv .venv
source .venv/bin/activate
pip install -r ui/requirements.txt
python3 ui/pg_analog.py
```

No Linux, o usuário precisa ter acesso à porta serial. Normalmente:

```bash
sudo usermod -aG dialout "$USER"
```

Depois, encerre a sessão e entre novamente.

## Uso

1. Conecte o circuito de áudio e o Arduino por USB.
2. Abra `python3 ui/pg_analog.py`.
3. Selecione `/dev/ttyUSB...` ou `/dev/ttyACM...` e clique em **CONNECT**.
4. Toque clicando no teclado ou usando **Z S X D C V G B H N J M ,**.
5. Use as setas para cima/baixo para mudar a oitava.
6. Arraste um knob verticalmente, use a roda para ajuste fino ou dê duplo clique para restaurar o padrão.

O Arduino reinicia quando a porta serial abre; por isso o painel espera 1,6 segundo e então envia o patch inteiro.

## Protocolo serial

Mensagens ASCII a 115200 baud, uma por linha, no formato `C:valor`.

| Código | Controle | Faixa |
|---|---|---:|
| F | frequência da nota | 32–2000 Hz |
| G | gate | 0/1 |
| V | master level | 0–255 |
| B / M | nível DCO-1 / DCO-2 | 0–127 |
| 1 / 2 | waveform DCO-1 / DCO-2 | 0 saw, 1 pulse, 2 triangle |
| D / O | detune / oitava DCO-2 | −50–50 cents / −1–1 |
| P / N | cross-mod / noise | 0–127 |
| C / R | cutoff / resonance | 80–3900 Hz / 0–100 |
| J / Y / K | ENV mod / LFO mod / key follow | −100–100 / 0–100 |
| L / X | LFO rate / pitch mod | 0,1–20 Hz / 0–100 cents |
| A / E / H / Q | attack / decay / sustain / release | ms / 0–255 / ms |
| S | chorus mix | 0–127 |
| ! | panic | qualquer valor |

## Estrutura

- `src/main.cpp`: motor de síntese e protocolo serial
- `ui/pg_analog.py`: painel desktop
- `platformio.ini`: alvo Arduino Nano e dependência Mozzi

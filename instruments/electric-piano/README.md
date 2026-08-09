# Electric Piano

Piano elétrico polifônico para Arduino Nano. O firmware usa Mozzi e síntese FM de duas operadoras para criar um timbre de *tines*, com ataque metálico sensível à velocidade, decaimento natural, tremolo e chorus. A interface Python/Tkinter permite tocar acordes pelo teclado do notebook ou pelas teclas na tela.

## Recursos

- 4 vozes com roubo da voz mais suave quando necessário
- síntese FM levemente inarmônica, sem amostras de áudio
- velocity ajustável pela interface
- decay e release independentes
- tremolo com profundidade e velocidade ajustáveis
- chorus por linha de atraso modulada
- presets Suitcase, Dyno e Mellow
- teclas do notebook e botão Panic

## Hardware

- Arduino Nano ATmega328P, 5 V / 16 MHz
- resistor de 3,9 kΩ no D9
- resistor de 499 kΩ no D10 (470 kΩ também funciona)
- capacitor de 10 nF no filtro PWM
- capacitor eletrolítico de 10 µF para acoplamento
- entrada de linha, caixa amplificada ou amplificador

```text
Nano D9  ── 3,9 kΩ ──┐
                     ├── AUDIO_PWM ── (+) 10 µF (−) ── saída de linha
Nano D10 ── 499 kΩ ──┘
                     │
                    10 nF
                     │
Nano GND ────────────┴────────────────────────────── GND
```

Não conecte um alto-falante diretamente aos pinos D9/D10.

## Compilar e enviar

Na pasta `instruments/electric-piano`:

```bash
pio run
pio run --target upload
```

## Abrir a interface

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r ui/requirements.txt
python3 ui/electric_piano.py
```

No Ubuntu/Debian, o Tkinter pode ser instalado com `sudo apt install python3-tk`. O usuário também precisa ter acesso à porta serial, normalmente por meio do grupo `dialout`.

1. Conecte o Arduino e abra a interface.
2. Selecione `/dev/ttyUSB...` ou `/dev/ttyACM...` e clique em **CONECTAR**.
3. Toque com `Z S X D C V G B H N J M , L . ; /`.
4. Use as setas para cima/baixo para mudar a oitava.

O Arduino reinicia ao abrir a serial; a interface aguarda 1,6 segundo e sincroniza os controles automaticamente.

## Protocolo serial

Mensagens ASCII a 115200 baud, uma por linha.

| Mensagem | Ação |
|---|---|
| `N:nota:velocity` | note-on MIDI, notas 24–108 e velocity 1–127 |
| `F:nota` | note-off MIDI |
| `V:valor` | volume, 0–255 |
| `B:valor` | brilho/FM, 0–127 |
| `D:ms` | decay, 500–10000 ms |
| `R:ms` | release, 40–3000 ms |
| `T:valor` | profundidade do tremolo, 0–127 |
| `L:valor` | velocidade do tremolo em décimos de Hz, 1–120 |
| `C:valor` | chorus, 0–127 |
| `!:0` | encerra imediatamente todas as vozes |

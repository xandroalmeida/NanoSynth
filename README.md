# Nano Instruments

Coleção de instrumentos digitais para microcontroladores. Cada pasta em `instruments/` é um projeto PlatformIO independente, com seu próprio firmware, interface e documentação.

## Instrumentos

| Instrumento | Pasta | Descrição |
|---|---|---|
| PG Analog | `instruments/pg-analog` | Sintetizador analógico virtual monofônico com dois DCOs, VCF, ADSR, LFO e chorus |
| Electric Piano | `instruments/electric-piano` | Piano elétrico FM polifônico de 4 vozes com dinâmica, tremolo e chorus |
| 32 Synth | `instruments/32-synth` | Projeto inicial de sintetizador para ESP32-WROOM-32 |

## Uso rápido

Entre na pasta do instrumento desejado. Por exemplo:

```bash
cd instruments/electric-piano
pio run
pio run --target upload
python3 -m venv .venv
source .venv/bin/activate
pip install -r ui/requirements.txt
python3 ui/electric_piano.py
```

Os instrumentos para Arduino Nano usam a saída PWM de 2 pinos do Mozzi. Consulte o `README.md` de cada subprojeto antes de montar o circuito.

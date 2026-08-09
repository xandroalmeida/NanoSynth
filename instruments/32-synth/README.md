# 32 Synth

Projeto inicial de sintetizador para uma placa ESP32-WROOM-32, usando o framework Arduino por meio do PlatformIO e a biblioteca Mozzi.

## Piano acústico experimental

O firmware implementa um piano acústico simplificado por síntese modal, sem amostras gravadas. Cada uma das dez vozes combina:

- duas fundamentais levemente desafinadas, simulando o conjunto de cordas;
- quatro parciais com inarmonicidade crescente;
- decaimentos independentes e mais curtos nos parciais agudos;
- um transiente curto de ruído para representar o impacto do martelo;
- filtragem global suave para aproximar a resposta da caixa harmônica.

Ao iniciar, o instrumento toca continuamente uma composição original de oito compassos, com melodia, acordes e baixo arpejado. A sequência reinicia automaticamente ao final.

Trata-se de uma aproximação otimizada para execução em tempo real, não de uma reprodução exata ou baseada em amostras de um piano específico.

## Saída de áudio

Conecte:

- `GPIO25` à entrada do filtro/acoplamento de áudio;
- `GND` ao terra do circuito analógico.

O modo HIFI de dois PWM do Mozzi não é suportado na ESP32. Não conecte os GPIOs 15 e 16 ao mixer ponderado de bits altos e baixos usado no Arduino Nano. Deixe a segunda entrada desse mixer desconectada e use somente a etapa de filtro/acoplamento compatível com uma saída analógica.

Não ligue alto-falante diretamente ao GPIO. Use uma entrada de alta impedância ou uma etapa de amplificação apropriada e não aplique tensões externas aos pinos da ESP32.

## Interface e protocolo serial

A interface desktop em `ui/piano_console.py` usa PySide6 e pyserial. Ela oferece teclado de três oitavas, velocity, pedal de sustain, demo e Panic. Consulte `ui/README.md` para instalação e execução.

Firmware e interface se comunicam por ASCII a 115200 baud. Toda mensagem termina com `\n`.

| Comando | Direção | Função |
| --- | --- | --- |
| `NOTE_ON <nota> <velocity>` | UI → ESP32 | Inicia nota MIDI 0–127 com velocity 0–127. Velocity zero equivale a Note Off. |
| `NOTE_OFF <nota>` | UI → ESP32 | Solta uma nota; o pedal pode sustentar a voz. |
| `SUSTAIN <0|1>` | UI → ESP32 | Desativa ou ativa o pedal. |
| `PANIC` | UI → ESP32 | Encerra imediatamente todas as vozes. |
| `LIVE` | UI → ESP32 | Interrompe a demo, limpa as vozes e entra no modo ao vivo. |
| `DEMO` | UI → ESP32 | Reinicia a composição interna. |
| `PING` | UI → ESP32 | Solicita identificação do firmware. |
| `STATUS` | UI → ESP32 | Solicita modo e estado do pedal. |
| `READY 32-SYNTH 1` | ESP32 → UI | Identifica firmware e versão do protocolo. |
| `MODE LIVE` / `MODE DEMO` | ESP32 → UI | Confirma mudança de modo. |
| `STATE ...` | ESP32 → UI | Resposta ao comando Status. |
| `ERR ...` | ESP32 → UI | Informa comando inválido ou linha excedida. |

A abertura da porta serial reinicia a ESP32. A interface aguarda 1,6 segundo, envia `LIVE`, `SUSTAIN 0`, `PANIC` e `PING`, e só então habilita o teclado. Também envia Panic antes de desconectar ou fechar.

## Compilação

Na raiz da coleção, execute:

```bash
pio run -d instruments/32-synth
```

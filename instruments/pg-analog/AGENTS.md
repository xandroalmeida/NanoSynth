# AGENTS.md — PG Analog

## Visão do instrumento

Sintetizador analógico virtual monofônico inspirado no fluxo de um programador
PG-200. O firmware combina dois DCOs, cross-mod, ruído, VCF StateVariable,
envelope ADSR, LFO, VCA e chorus. Não é uma emulação exata de um produto comercial.

Antes de aplicar estas instruções locais, leia e siga o arquivo
[`../../AGENTS.md`](../../AGENTS.md), inclusive quando o Codex for aberto
diretamente nesta pasta. Este arquivo acrescenta regras específicas para tudo
dentro de `instruments/pg-analog/`.

## Arquivos importantes

- `src/main.cpp`: motor Mozzi e parser serial.
- `ui/pg_analog.py`: interface Tkinter principal e teclado monofônico.
- `ui/index.html`: interface Web Serial antiga/experimental; ela não é a UI
  documentada. Verifique o protocolo antes de reutilizá-la.
- `platformio.ini`: ambiente `nanoatmega328` e Mozzi `^2.0.2`.
- `README.md`: montagem, uso e tabela autoritativa do protocolo público.

## Arquitetura do firmware

- `MOZZI_CONTROL_RATE` é 128 Hz.
- DCO-1 e DCO-2 usam `Oscil<512>`; o ruído usa a tabela de 8192 células.
- O VCF é `StateVariable<LOWPASS>` e recebe envelope, LFO e key follow.
- O envelope é uma máquina de estados `IDLE/ATTACK/DECAY/SUSTAIN/RELEASE`.
- O chorus usa um buffer de 256 bytes. Considere esse custo antes de adicionar
  buffers ou vozes; o ATmega328P possui apenas 2 KiB de RAM.
- O instrumento é intencionalmente monofônico. Transformá-lo em polifônico exige
  redesenho explícito, não apenas duplicar os osciladores.

## Protocolo e UI

Formato: `C:valor\n` em 115200 baud. Os códigos atuais são:

- Nota/gate: `F`, `G` e `!`.
- Mixer/osciladores: `V`, `B`, `M`, `1`, `2`, `D`, `O`, `P`, `N`.
- Filtro: `C`, `R`, `J`, `Y`, `K`.
- LFO/chorus: `L`, `X`, `S`.
- Envelope: `A`, `E`, `H`, `Q`.

Há colisões semânticas com o protocolo do Electric Piano; não compartilhe parsers
entre instrumentos presumindo que um mesmo código significa a mesma coisa.

Na UI, `DEFAULTS`, `COMMANDS` e `PRESETS` devem continuar consistentes com os
limites aplicados por `constrain()` no firmware. Teclas do notebook usam
`Z S X D C V G B H N J M ,`; setas alteram a oitava. Como o motor é monofônico,
o último pitch enviado é o que soa até o conjunto de teclas pressionadas esvaziar.

## Validação

Execute a partir da raiz da coleção:

```bash
python3 -m py_compile instruments/pg-analog/ui/pg_analog.py
pio run -d instruments/pg-analog
```

Depois de mudanças de DSP, confira o relatório de RAM e teste em hardware:
ataque/release, extremos do cutoff, ressonância alta, cross-mod, chorus e Panic.
Não confunda ausência de erro de compilação com estabilidade de tempo real.

Para upload, primeiro rode `pio device list` e use a porta detectada. Clones com
bootloader antigo podem exigir `board_upload.speed = 57600`, conforme o README.

## Cuidados ao modificar

- Preserve os limites do filtro: `kMaxFilterHz` evita valores inadequados para a
  taxa de áudio atual.
- `StateVariable` usa valores menores para maior ressonância; a conversão no
  firmware é deliberadamente invertida.
- O índice do chorus depende do overflow de `uint8_t` e de buffer com 256 células.
  Se mudar o tamanho, reescreva a aritmética circular.
- Não envie Serial dentro de `updateAudio()`.
- Ao criar preset, comece com `DEFAULTS` e sobrescreva apenas o necessário.
- Mantenha o comando Panic fechando gate, zerando envelope e limpando estado da UI.

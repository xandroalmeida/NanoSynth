# AGENTS.md — Electric Piano

## Visão do instrumento

Piano elétrico polifônico de quatro vozes para Arduino Nano. O timbre é sintetizado
por FM de duas operadoras: senoide portadora e moduladora em razão 2,01, com índice
de modulação dependente do envelope. Há velocity, decay, release, tremolo e chorus.

Antes de aplicar estas instruções locais, leia e siga o arquivo
[`../../AGENTS.md`](../../AGENTS.md), inclusive quando o Codex for aberto
diretamente nesta pasta. Este arquivo vale para tudo dentro de
`instruments/electric-piano/`.

## Arquivos importantes

- `src/main.cpp`: alocador de vozes, síntese FM, efeitos e parser serial.
- `ui/electric_piano.py`: interface Tkinter, presets e teclado polifônico.
- `platformio.ini`: ambiente `nanoatmega328` e dependência Mozzi.
- `README.md`: montagem, controles e protocolo serial público.

## Arquitetura do firmware

- `MOZZI_CONTROL_RATE` é 128 Hz; áudio usa a taxa padrão do Mozzi.
- `kVoiceCount` é 4. Cada `Voice` contém fases de 32 bits, increments, envelope,
  nota, velocity e flags `active`/`held`.
- `allocateVoice()` reutiliza primeiro a mesma nota, depois uma voz livre e por
  fim rouba preferencialmente uma voz solta ou com menor envelope.
- Note-on reinicia fases e envelope. Note-off apenas limpa `held`; o release é
  processado em `updateControl()`.
- `updateAudio()` faz FM, mistura vozes, aplica tremolo, chorus e volume.
- O chorus possui buffer de 192 bytes e aritmética modular explícita. Não dependa
  de overflow de `uint8_t` ao mudar seu tamanho.

As tabelas `SIN2048_DATA` residem em flash no AVR. Toda leitura deve passar por
`readSine()`/`FLASH_OR_RAM_READ`. Nunca substitua por acesso direto
`SIN2048_DATA[index]`, mesmo que compile no desktop ou no AVR.

## Protocolo e UI

Mensagens ASCII a 115200 baud, terminadas por newline:

- `N:nota:velocity`: note-on MIDI; firmware limita nota a 24–108 e velocity a 1–127.
- `F:nota`: note-off da nota MIDI.
- `V`, `B`, `D`, `R`, `T`, `L`, `C`: volume, brilho, decay, release, profundidade
  e taxa do tremolo, e chorus.
- `!:0`: encerra imediatamente todas as vozes.

Este protocolo é polifônico e não é compatível com o PG Analog. Na UI,
`held` guarda `token -> nota MIDI`; preserve essa associação para que uma mudança
de oitava durante uma nota não envie note-off para a nota errada. A proteção
contra auto-repeat do teclado está em `note_on()`.

Ao alterar um parâmetro, mantenha sincronizados:

- variáveis e limites globais do firmware;
- `applyCommand()`;
- `DEFAULTS`, `COMMANDS`, sliders e presets da UI;
- tabela do protocolo no README.

`velocity` é local à UI e viaja dentro de `N:nota:velocity`; não possui comando de
parâmetro global no firmware.

## Validação

Execute a partir da raiz:

```bash
python3 -m py_compile instruments/electric-piano/ui/electric_piano.py
pio run -d instruments/electric-piano
```

Testes manuais recomendados em hardware:

1. Toque uma nota e valide decay/release nos valores mínimo e máximo.
2. Segure quatro notas e toque uma quinta para verificar voice stealing.
3. Altere a oitava com notas pressionadas e confirme note-off correto.
4. Teste brilho máximo, tremolo e chorus simultaneamente procurando glitches.
5. Use Panic, desconecte e feche a janela verificando que nenhuma nota fica presa.

Após mudanças no caminho de áudio, registre RAM/flash reportadas pelo PlatformIO.
A referência atual é aproximadamente 1070 bytes de RAM e 8878 bytes de flash com
Mozzi 2.0.4; variações pequenas são normais.

## Cuidados ao modificar

- Não use `powf()` em `updateAudio()`; ele só é aceitável no note-on, fora do
  callback de áudio.
- Prefira inteiros de largura explícita e avalie overflow antes de mudar shifts.
- A soma pode saturar com acordes; alterações de ganho devem ser testadas com uma
  nota e com quatro vozes, não apenas visualmente no código.
- A frequência do tremolo é quantizada pelo acumulador de 8 bits. Documente se
  trocar resolução ou unidade.
- Não aumente polifonia ou buffers sem medir RAM e carga de CPU no Nano real.
- Preserve o atraso de conexão de 1,6 s da UI porque abrir a serial reinicia a placa.
- Presets devem partir de `DEFAULTS`, para não herdar estado de um preset anterior.

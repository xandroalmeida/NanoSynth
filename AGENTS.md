# AGENTS.md — Nano Instruments

## Escopo e objetivo

Este repositório é uma coleção de instrumentos digitais para Arduino Nano
ATmega328P usando Mozzi. Cada diretório em `instruments/` é um projeto PlatformIO
independente. Este arquivo vale para todo o repositório; leia também o
`AGENTS.md` do instrumento que estiver sendo alterado.

## Estrutura

- `instruments/pg-analog/`: sintetizador analógico virtual monofônico.
- `instruments/electric-piano/`: piano elétrico FM polifônico de quatro vozes.
- `NanoInstruments.code-workspace`: workspace VS Code com a coleção e os dois projetos.
- Cada instrumento possui seu próprio `platformio.ini`, `src/`, `ui/` e `README.md`.

Não recrie um projeto PlatformIO na raiz. Novos instrumentos devem ser criados
em `instruments/<nome-kebab-case>/` e permanecer autocontidos.

## Ambiente e comandos

Execute o PlatformIO com `-d` a partir da raiz ou entre na pasta do instrumento:

```bash
pio run -d instruments/pg-analog
pio run -d instruments/electric-piano
python3 -m py_compile instruments/pg-analog/ui/pg_analog.py
python3 -m py_compile instruments/electric-piano/ui/electric_piano.py
pio device list
```

Para upload, detecte a porta em cada sessão; não presuma que será sempre
`/dev/ttyACM0`:

```bash
pio run -d instruments/<instrumento> --target upload --upload-port /dev/ttyACM0
```

Upload altera hardware conectado. Só grave o instrumento pedido pelo usuário e
confirme no resultado do `avrdude` que a verificação da flash passou.

## Restrições de hardware e áudio

- Alvo: Arduino Nano ATmega328P, 16 MHz, 2 KiB de RAM e 30 KiB úteis de flash.
- Mozzi usa `MOZZI_OUTPUT_2PIN_PWM`, com áudio nos pinos D9 e D10.
- Nunca sugira ligar alto-falante diretamente aos pinos; a saída requer o filtro
  e o acoplamento descritos no README de cada instrumento.
- `updateAudio()` é caminho de tempo real: não use alocação dinâmica, Serial,
  `delay()`, ponto flutuante ou operações desnecessariamente caras nele.
- Leitura de tabelas Mozzi em flash deve usar `Oscil` ou
  `FLASH_OR_RAM_READ`; acesso direto a arrays `PROGMEM` falha no AVR.
- Evite buffers grandes e monitore RAM após toda mudança no DSP. Preserve margem
  para pilha; uma compilação bem-sucedida não garante áudio sem glitches.
- Mantenha `audioHook()` como trabalho principal de `loop()`.

## Firmware e interface

- O firmware C++ e a interface Python se comunicam por serial ASCII a 115200 baud.
- Toda mensagem termina com `\n`.
- Ao adicionar ou alterar comandos, atualize no mesmo trabalho: parser C++, mapa
  de comandos da UI, sincronização ao conectar e tabela do protocolo no README.
- A abertura da serial reinicia o Nano. As UIs esperam aproximadamente 1,6 s
  antes de sincronizar parâmetros; preserve esse comportamento.
- Sempre forneça Panic/all-notes-off e envie-o ao desconectar ou fechar a UI.
- Evite trabalho bloqueante no thread do Tkinter. Use `root.after()` para esperas.
- Não edite artefatos em `.pio/`, `.venv/` ou `__pycache__/`.

## Fluxo recomendado para mudanças

1. Leia o README e o `AGENTS.md` local do instrumento.
2. Entenda os dois lados do protocolo antes de editar.
3. Faça a menor mudança coerente em firmware, UI e documentação.
4. Rode `python3 -m py_compile` para UIs alteradas.
5. Rode `pio run -d instruments/<instrumento>` para cada firmware alterado.
6. Informe uso final de RAM/flash e quaisquer warnings relevantes.
7. Não faça upload apenas para validar; compile. Faça upload quando solicitado.

Os warnings de variáveis internas não usadas em `MozziGuts_impl_AVR.hpp` são
conhecidos na Mozzi 2.0.4. Não os “corrija” modificando a dependência em `.pio`.

## Convenções

- C++: constantes com prefixo `k`, estado interno em namespace anônimo, unidades
  no nome (`Ms`, `Hz`, `TenthsHz`) e aritmética inteira no caminho de áudio.
- Python: type hints, constantes visuais no topo, estado encapsulado na classe da
  aplicação e callbacks curtos.
- Textos visíveis e documentação são em português; identificadores de código
  permanecem em inglês.
- Preserve nomes de pastas em kebab-case e módulos Python em snake_case.
- Não misture motores ou dependências entre instrumentos sem uma justificativa
  clara; a independência dos subprojetos é uma decisão de arquitetura.

## Documentação e segurança

Atualize o README local quando mudar controles, teclas, protocolo, montagem ou
comandos. Não inclua produtos, marcas ou alegações de emulação exata sem base. O
PG Analog é apenas inspirado em uma arquitetura clássica.

Antes de operações destrutivas, preserve alterações do usuário. Diretórios `.pio`
são cache recriável, mas não precisam ser removidos durante trabalho normal.

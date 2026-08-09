# Interface

A interface usa PySide6 para desenhar um console skeuomórfico com painel de madeira, ferragens, LEDs, controles e teclado de três oitavas. A comunicação com a ESP32 usa serial ASCII a 115200 baud.

## Instalação

Na pasta do instrumento:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r ui/requirements.txt
```

## Execução

```bash
.venv/bin/python ui/piano_console.py
```

A lista mostra somente dispositivos seriais USB identificados por VID/PID, ocultando portas internas como `ttyS*`. Selecione a porta da placa, pressione **Conectar** e aguarde o LED indicar **AO VIVO**. A abertura da serial reinicia a ESP32; a interface espera 1,6 segundo antes de sincronizar e habilitar o teclado.

## Controles

- Clique nas teclas ou use as fileiras `Z` e `Q` do teclado do computador.
- Segure `Espaço` para acionar o pedal de sustain.
- **Velocity** regula a força das próximas notas.
- **Demo** inicia a composição interna da placa.
- **Panic** encerra imediatamente todas as vozes.

A interface envia Panic ao desconectar e ao fechar. O teclado permanece desabilitado enquanto a placa reinicia ou está desconectada.

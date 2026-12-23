from pathlib import Path

p = Path(r"C:\Users\s.dibenedetto\Desktop\jak\manual\src\02_fase2_firmware_consola.md")
s = p.read_text(encoding="utf-8")


def rep(old, new):
    global s
    assert s.count(old) == 1, old[:80]
    s = s.replace(old, new)


def rep_between(start, end, new):
    """Reemplaza desde `start` (incluido) hasta `end` (excluido)."""
    global s
    a = s.index(start)
    b = s.index(end, a)
    s = s[:a] + new + s[b:]


rep("> **Objetivo:** que el Arduino hable un \"idioma\" claro con la PC, y validar todo el hardware desde una consola Python: ver el CO₂ en vivo, clonar un botón del control del aire y re-emitirlo.",
    "> **Objetivo:** que el Arduino hable un \"idioma\" claro con la PC, y validar todo el hardware desde una consola Python: ver el CO₂ en vivo, aprender un botón de un control remoto NEC con el YS-IRTM y re-emitirlo.")

rep('| `hello` | Al arrancar | `fw`, `board`, `max_pulses` | `{"type":"hello","fw":"1.0.0","board":"uno","max_pulses":199}` |',
    '| `hello` | Al arrancar | `fw`, `board`, `ir` (módulo infrarrojo) | `{"type":"hello","fw":"2.0.0","board":"uno","ir":"YS-IRTM"}` |')
rep('| `ir_captured` | Al capturar en modo aprendizaje | `protocol` (`"RAW"`), `decoded`, `id`, `freq` (kHz), `data` (µs) | `{"type":"ir_captured","protocol":"RAW","decoded":"NEC","id":3,"freq":38,"data":[9000,4500,560,1690,560]}` |',
    '| `ir_captured` | Al recibir un código en modo aprendizaje | `protocol` (`"NEC"`), `id`, `code` (3 bytes), `hex` | `{"type":"ir_captured","protocol":"NEC","id":3,"code":[0,255,69],"hex":"00 FF 45"}` |')
rep('`{"type":"err","cmd":"ir_learn_start","id":3,"code":"ir_timeout","detail":"No se recibio ninguna senal a tiempo"}`',
    '`{"type":"err","cmd":"ir_learn_start","id":3,"code":"ir_timeout","detail":"No se recibio ningun codigo NEC a tiempo"}`')
rep('| `ir_send` | Emite una trama cruda | `id`, `freq` (opcional, 38 por defecto), `data` | `{"cmd":"ir_send","id":4,"freq":38,"data":[9000,4500,560,1690,560]}` | `ack` o `err` |',
    '| `ir_send` | Emite un código NEC con el YS-IRTM | `id`, `code` (3 bytes) | `{"cmd":"ir_send","id":4,"code":[0,255,69]}` | `ack` (el módulo confirmó con `F1`) o `err` |')
rep('''| `ir_timeout` | Nadie presionó el control en 15 s | Volver a intentar, más cerca del receptor |
| `ir_overflow` | La trama no entra en la memoria de la placa | Usar un **Arduino Mega** |
| `ir_too_long` | `ir_send` con más pulsos que `max_pulses` | Ídem |
| `ir_empty` | `ir_send` con menos de 3 pulsos | Bug del emisor |''',
    '''| `ir_timeout` | No llegó ningún código NEC en 15 s | Acercar el control a 5–30 cm. Si sigue igual, ese control **no es NEC** |
| `ir_module_timeout` | El YS-IRTM no respondió `F1` tras emitir | Revisar TXD/RXD cruzados, 5V y GND (ver Fase 1) |
| `bad_code` | `ir_send` sin exactamente 3 valores 0..255 en `code` | Bug del emisor |''')
rep('''1. **`data` alterna marca y espacio en microsegundos**, empezando y terminando con una marca (cantidad impar). Si llega par, el firmware descarta el último espacio.''',
    '''1. **`code` son los 3 bytes NEC** en decimal y en este orden: **dirección alta, dirección baja, comando** (`[0,255,69]` = `00 FF 45`). `hex` es la misma información para leer cómodo, y solo viaja del Arduino a la PC.''')

rep('''    participant R as KY-022
    participant L as LED IR + NPN
    Note over A: Arranque
    A->>P: {"type":"hello","fw":"1.0.0","board":"uno","max_pulses":199}''',
    '''    participant Y as YS-IRTM
    Note over A: Arranque
    A->>P: {"type":"hello","fw":"2.0.0","board":"uno","ir":"YS-IRTM"}''')
rep('''    U->>P: "Grabar botón Frío 24°"
    P->>A: {"cmd":"ir_learn_start","id":3}
    A-->>P: {"type":"ack","cmd":"ir_learn_start","id":3}
    U->>R: Presiona el botón del control físico
    R->>A: Pulsos demodulados (marca/espacio)
    A->>P: {"type":"ir_captured","protocol":"RAW","id":3,"freq":38,"data":[...µs]}
    P->>P: Guarda la trama en botones.json
    U->>P: "Emitir Frío 24°"
    P->>A: {"cmd":"ir_send","id":4,"freq":38,"data":[...µs]}
    A->>L: Portadora 38 kHz modulada con la trama
    L-->>U: ❄️ El aire responde con un "bip"
    A-->>P: {"type":"ack","cmd":"ir_send","id":4}''',
    '''    U->>P: "Grabar botón Encender TV"
    P->>A: {"cmd":"ir_learn_start","id":3}
    A-->>P: {"type":"ack","cmd":"ir_learn_start","id":3}
    U->>Y: Presiona el botón del control físico (NEC)
    Y->>A: UART 9600: 00 FF 45
    A->>P: {"type":"ir_captured","protocol":"NEC","id":3,"code":[0,255,69],"hex":"00 FF 45"}
    P->>P: Guarda el código en botones.json
    U->>P: "Emitir Encender TV"
    P->>A: {"cmd":"ir_send","id":4,"code":[0,255,69]}
    A->>Y: UART 9600: A1 F1 00 FF 45
    Y-->>U: 📺 La TV se enciende
    Y->>A: F1 (confirmación)
    A-->>P: {"type":"ack","cmd":"ir_send","id":4}''')

rep('''   - **IRremote** de Armin Joachimsmeyer (≥ 4.4; probado con **4.7.1**).''',
    '''   - **AltSoftSerial** de Paul Stoffregen (probado con **1.4**): el segundo UART para el YS-IRTM en Uno/Nano (en el Mega no se usa, pero conviene instalarla igual).''')
rep('arduino-cli lib install "Sensirion I2C SCD4x" "IRremote"', 'arduino-cli lib install "Sensirion I2C SCD4x" "AltSoftSerial"')
rep('''| Uno / Nano | 17,5 KB (54 %) | 1 104 B (53 %) | 944 B |
| Mega 2560 | 19,0 KB (7 %) | 3 737 B (45 %) | 4 455 B |
| Uno + LoRa | 20,7 KB (64 %) | 1 167 B (56 %) | 881 B |''',
    '''| Uno / Nano | 12,0 KB (37 %) | 824 B (40 %) | 1 224 B |
| Mega 2560 | 11,8 KB (4 %) | 787 B (9 %) | 7 405 B |
| Uno + LoRa | 15,1 KB (46 %) | 887 B (43 %) | 1 161 B |''')

rep_between("## 2.4 Memoria: el talón de Aquiles de los aires acondicionados", "## 2.5 El firmware completo",
    '''## 2.4 Cómo conversa el Arduino con el YS-IRTM

El Arduino hace de **traductor** entre dos idiomas: NDJSON legible con la PC (115 200 baudios) y bytes crudos con el YS-IRTM (9 600 baudios).

```mermaid
stateDiagram-v2
    direction LR
    [*] --> Reposo
    Reposo --> Reposo: llegan 3 bytes del módulo → se descartan
    Reposo --> Aprendiendo: ir_learn_start → ack
    Aprendiendo --> Reposo: llegan 3 bytes → ir_captured
    Aprendiendo --> Reposo: 15 s sin código → err ir_timeout
    Aprendiendo --> Reposo: ir_learn_cancel → ack
    Reposo --> Emitiendo: ir_send
    Emitiendo --> Reposo: módulo responde F1 → ack
    Emitiendo --> Reposo: 500 ms sin F1 → err ir_module_timeout
```

| Detalle | Cómo lo resuelve el firmware |
| :--- | :--- |
| Los 3 bytes de un código llegan **sin separador** | Se cuentan de a 3, y si pasan más de **30 ms** entre bytes se descarta lo acumulado (código cortado o ruido) |
| El módulo **escucha todo el tiempo** (aunque nadie lo pidió) | Fuera del modo aprendizaje, los bytes se leen y se descartan: el buffer nunca se llena |
| El receptor del módulo puede **"escuchar su propio LED"** al emitir | Durante 300 ms después de un `ir_send` se ignora cualquier código recibido |
| Mantener apretado un botón NEC genera **códigos de repetición** | El firmware se queda con el **primer** código completo y sale del modo aprendizaje |
| Algunos clones **no devuelven `F1`** | `IR_REQUIRE_MODULE_ACK = false` en `config.h` informa `ack` sin esperar confirmación |

🔧 **Nota de ingeniería — memoria de sobra.** Con el YS-IRTM, un código IR ocupa **3 bytes** en lugar de los 200–750 pulsos de una trama cruda. El Uno queda con más de 1 200 bytes libres para la pila, y ya no hace falta un Mega por motivos de memoria. El Mega sigue soportado y es cómodo si vas a sumar periféricos, porque tiene UART por hardware de sobra.

''')

rep("| `config.h` | Pines, tiempos y **todo lo que depende de la placa** (buffers, unidades) |",
    "| `config.h` | Parámetros del YS-IRTM, tiempos y **todo lo que depende de la placa** (qué UART se usa) |")
rep('''🔧 **Nota de ingeniería — un parser que no guarda la línea.** Un `ir_send` de un aire puede traer 450 números: ~2,5 KB de texto. **No entra en la RAM de un Uno.** ArduinoJson necesitaría guardar el documento completo. Este parser es una pequeña **máquina de estados**: mira un carácter, actualiza su estado (¿estoy en una clave? ¿en un número? ¿dentro de `data`?) y cuando termina un número dentro de `data` lo escribe directamente en el buffer de emisión ya convertido. Memoria usada por el parser: ~70 bytes, sin importar el largo de la línea.''',
    '''🔧 **Nota de ingeniería — un parser que no guarda la línea.** ArduinoJson funcionaría (un `ir_send` NEC ocupa ~45 caracteres), pero necesita reservar un documento en RAM y suma ~6 KB de flash. Este parser es una pequeña **máquina de estados**: mira un carácter, actualiza su estado (¿estoy en una clave? ¿en un número? ¿dentro de `code`?) y, cuando termina un número dentro de `code`, lo valida (0..255) y lo guarda. Memoria usada: ~70 bytes, sin importar el largo de la línea. Además, si se pierden bytes y llega una línea cortada, se **resincroniza** sola en la siguiente `{`.''')
rep('''- **Sin `delay()` en el `loop`**: el sensor se consulta cada 1 s comparando con `millis()`, así el puerto serie y el receptor IR se atienden continuamente.
- **No hay I²C mientras llega un comando** (`lineInProgress()`): el buffer de recepción serie del AVR es de 64 bytes. Una lectura I²C lenta en el medio de un `ir_send` de 2 KB podría desbordarlo.
- **El receptor IR solo escucha en modo aprendizaje** (`IrReceiver.stop()` al arrancar): evita interrupciones de Timer2 innecesarias y que el Arduino "escuche su propio eco" al emitir.''',
    '''- **Sin `delay()` en el `loop`**: el sensor se consulta cada 1 s comparando con `millis()`, así el puerto USB y el YS-IRTM se atienden continuamente.
- **No hay I²C mientras llega un comando** (`lineInProgress()`): el buffer de recepción serie del AVR es de 64 bytes y no queremos perder caracteres durante una lectura I²C.
- **Una sola variable `irModule`** para las dos placas: en el Uno es un `AltSoftSerial` y en el Mega una referencia a `Serial1`. Ambos tienen la misma interfaz (`begin`, `available`, `read`, `write`), así que el resto del código no sabe ni le importa cuál es.''')

rep("Conectado: firmware 1.0.0 en placa 'uno' (máx. 199 pulsos IR)", "Conectado: firmware 2.0.0 en placa 'uno' (infrarrojo: YS-IRTM)")
rep('''Nombre del botón (ej. 'Aire Living - Frío 24'): Aire Living - Apagar
👉 Apuntá el control al receptor KY-022 (a 5–30 cm) y presioná el botón UNA vez...
✓ ¡Señal capturada! 199 pulsos · protocolo detectado: UNKNOWN
  Primeros pulsos (µs): [3050, 1600, 500, 1050, 500, 300, 500, 300]
  Guardado en botones.json.
> 3
  1. Aire Living - Apagar  (199 pulsos)''',
    '''Nombre del botón (ej. 'Aire Living - Frío 24'): TV Living - Encender
👉 Apuntá el control al módulo YS-IRTM (a 5–30 cm) y presioná el botón UNA vez.
✓ ¡Código capturado! NEC 00 FF 45
  Guardado en botones.json.
> 3
  1. TV Living - Encender  (NEC 00 FF 45)''')

rep("🏆 **Hito desbloqueado — Fase 2:** desde la terminal apagás y prendés el aire acondicionado del living, y ves el CO₂ subir cuando te acercás a respirarle al sensor (probá: 30 segundos a 20 cm y sube a 1 000+ ppm).",
    "🏆 **Hito desbloqueado — Fase 2:** desde la terminal apagás y prendés un equipo NEC (la TV o el ventilador del living), y ves el CO₂ subir cuando te acercás a respirarle al sensor (probá: 30 segundos a 20 cm y sube a 1 000+ ppm).")
rep('''- **Tramas largas en un Uno:** si `decoded` muestra un protocolo de *pulse distance* (por ejemplo `PulseDistance`), IRremote puede reenviarlo con `sendPulseDistanceWidthFromArray` usando muy poca RAM. Agregale al contrato un comando `ir_send_pd` con los parámetros decodificados.''',
    '''- **Más velocidad o varios módulos:** el YS-IRTM acepta `A1 F3 bb 00 00` para cambiar los baudios y `A1 F2 nn 00 00` para cambiar su dirección. Con direcciones distintas podés poner **dos módulos en el mismo bus** (uno por ambiente) y agregar un campo `module` al comando `ir_send`.''')
rep('''- [ ] La consola graba un botón y `botones.json` contiene la trama.''', '''- [ ] La consola graba un botón y `botones.json` contiene `"code": [..., ..., ...]`.''')
rep('''- [ ] Si el aire no responde con un Uno pero sí registra la captura, probaste con un Mega antes de seguir.''',
    '''- [ ] Si un control da siempre `ir_timeout`, lo anotaste como "no NEC" (no es una falla del sistema).''')

p.write_text(s, encoding="utf-8")
print("phase2 ok")

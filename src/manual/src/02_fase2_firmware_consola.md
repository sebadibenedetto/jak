
---

# Fase 2 — Firmware base y aplicación de consola (MVP)

> **Objetivo:** que el Arduino hable un "idioma" claro con la PC, y validar todo el hardware desde una consola Python: ver el CO₂ en vivo, aprender un botón de un control remoto NEC con el YS-IRTM y re-emitirlo.

## 2.1 El contrato de mensajes serie (NDJSON)

Este es **el documento más importante del proyecto**. El firmware (C++), el backend (Python) y el frontend (TypeScript) usan exactamente estos nombres de campo. Si en algún momento algo "no aparece en pantalla", lo primero que hay que hacer es comparar contra esta sección.

**Transporte:** USB serie, **115 200 baudios, 8N1**. Cada mensaje es **un objeto JSON en una sola línea terminada en `\n`** (formato *NDJSON*, *newline-delimited JSON*).

### Arduino → PC

| `type` | Cuándo | Campos | Ejemplo exacto |
| :--- | :--- | :--- | :--- |
| `hello` | Al arrancar | `fw`, `board`, `ir` (módulo infrarrojo) | `{"type":"hello","fw":"2.0.0","board":"uno","ir":"YS-IRTM"}` |
| `telemetry` | Cada ~5 s (SCD40) | `co2` (ppm, entero), `temp` (°C), `hum` (%) | `{"type":"telemetry","co2":620,"temp":23.4,"hum":48.2}` |
| `telemetry` (LoRa) | Al recibir un nodo | `node`, `temp`, `hum`, `rssi` (dBm) | `{"type":"telemetry","node":"dormitorio","temp":21.4,"hum":55.2,"rssi":-87}` |
| `ir_captured` | Al recibir un código en modo aprendizaje | `protocol` (`"NEC"`), `id`, `code` (3 bytes), `hex` | `{"type":"ir_captured","protocol":"NEC","id":3,"code":[0,255,69],"hex":"00 FF 45"}` |
| `ack` | Comando aceptado o ejecutado | `cmd`, `id` | `{"type":"ack","cmd":"ir_send","id":4}` |
| `err` | Algo falló | `cmd` (opcional), `id` (opcional), `code`, `detail` | `{"type":"err","cmd":"ir_learn_start","id":3,"code":"ir_timeout","detail":"No se recibio ningun codigo NEC a tiempo"}` |

### PC → Arduino

| `cmd` | Qué hace | Campos | Ejemplo exacto | Respuestas |
| :--- | :--- | :--- | :--- | :--- |
| `ping` | Prueba de vida | `id` | `{"cmd":"ping","id":1}` | `ack` |
| `ir_learn_start` | Escucha durante 15 s | `id` | `{"cmd":"ir_learn_start","id":3}` | `ack`, y después `ir_captured` **o** `err` (con el mismo `id`) |
| `ir_learn_cancel` | Cancela el aprendizaje | `id` | `{"cmd":"ir_learn_cancel","id":5}` | `ack` |
| `ir_send` | Emite un código NEC con el YS-IRTM | `id`, `code` (3 bytes) | `{"cmd":"ir_send","id":4,"code":[0,255,69]}` | `ack` (el módulo confirmó con `F1`) o `err` |

### Códigos de error

| `code` | Significado | Qué hacer |
| :--- | :--- | :--- |
| `bad_json` | Línea mal formada o sin `cmd` | Revisar el emisor (¿falta el `\n`?) |
| `unknown_cmd` | Comando inexistente | Revisar el nombre |
| `ir_timeout` | No llegó ningún código NEC en 15 s | Acercar el control a 5–30 cm. Si sigue igual, ese control **no es NEC** |
| `ir_module_timeout` | El YS-IRTM no respondió `F1` tras emitir | Revisar TXD/RXD cruzados, 5V y GND (ver Fase 1) |
| `bad_code` | `ir_send` sin exactamente 3 valores 0..255 en `code` | Bug del emisor |
| `sensor_error` | El SCD40 no responde por I²C | Revisar cableado SDA/SCL/5V/GND |
| `lora_error` | El módulo LoRa no se detectó | Revisar SPI y la alimentación de 3,3 V |

**Reglas del contrato:**

1. **`code` son los 3 bytes NEC** en decimal y en este orden: **dirección alta, dirección baja, comando** (`[0,255,69]` = `00 FF 45`). `hex` es la misma información para leer cómodo, y solo viaja del Arduino a la PC.
2. El campo **`id`** lo elige la PC y el Arduino lo **devuelve tal cual**: así la PC sabe a qué pedido corresponde cada respuesta, aunque en el medio lleguen 3 telemetrías.
3. Los receptores **ignoran campos desconocidos**: podés agregar campos nuevos sin romper versiones anteriores.

🔧 **Nota de ingeniería — ¿por qué NDJSON y no un protocolo binario?** Un protocolo binario sería más compacto, pero NDJSON se puede **leer con el Monitor Serie del IDE**, se puede **escribir a mano** para probar (`{"cmd":"ping","id":1}` + Enter) y Python lo parsea con `json.loads`. A 115 200 baudios entran ~11 500 caracteres por segundo: una telemetría de 50 bytes cada 5 s ocupa el 0,1 % del canal. La legibilidad gana por goleada.

## 2.2 Diagrama de secuencia completo

```mermaid
sequenceDiagram
    autonumber
    participant U as Usuario / Consola
    participant P as PC (Python)
    participant A as Arduino
    participant S as SCD40
    participant Y as YS-IRTM
    Note over A: Arranque
    A->>P: {"type":"hello","fw":"2.0.0","board":"uno","ir":"YS-IRTM"}
    loop cada ~5 s
        A->>S: I²C getDataReadyStatus / readMeasurement
        S-->>A: co2, temp, hum
        A->>P: {"type":"telemetry","co2":620,"temp":23.4,"hum":48.2}
    end
    U->>P: "Grabar botón Encender TV"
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
    A-->>P: {"type":"ack","cmd":"ir_send","id":4}
```

## 2.3 Preparar el entorno de Arduino

1. **Arduino IDE 2.x** → *Herramientas → Gestor de librerías*:
   - **Sensirion I2C SCD4x** (≥ 1.0, instala también *Sensirion Core*).
   - **AltSoftSerial** de Paul Stoffregen (probado con **1.4**): el segundo UART para el YS-IRTM en Uno/Nano (en el Mega no se usa, pero conviene instalarla igual).
   - (Opcional) **LoRa** de Sandeep Mistry (probado con 0.8.0).
2. Abrí la carpeta `firmware/central_confort/` (el IDE abre las 4 pestañas).
3. *Herramientas → Placa*: Arduino Uno, Nano o Mega 2560. Subí el sketch.

Con **arduino-cli** (útil para automatizar):

```bash
arduino-cli lib install "Sensirion I2C SCD4x" "AltSoftSerial"
arduino-cli compile --fqbn arduino:avr:uno firmware/central_confort
arduino-cli upload  --fqbn arduino:avr:uno -p COM3 firmware/central_confort
```

Resultado de compilación verificado para este manual:

| Placa | Flash | SRAM global | SRAM libre para la pila |
| :--- | :-: | :-: | :-: |
| Uno / Nano | 12,0 KB (37 %) | 824 B (40 %) | 1 224 B |
| Mega 2560 | 11,8 KB (4 %) | 787 B (9 %) | 7 405 B |
| Uno + LoRa | 15,1 KB (46 %) | 887 B (43 %) | 1 161 B |

## 2.4 Cómo conversa el Arduino con el YS-IRTM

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

## 2.5 El firmware completo

El firmware se divide en cuatro archivos con responsabilidades claras:

| Archivo | Responsabilidad |
| :--- | :--- |
| `config.h` | Parámetros del YS-IRTM, tiempos y **todo lo que depende de la placa** (qué UART se usa) |
| `CommandParser.h/.cpp` | Parser JSON *en streaming*: lee comandos carácter a carácter sin guardar la línea |
| `central_confort.ino` | Sensor, IR, despacho de comandos y emisión de mensajes |

### `config.h`

{{include:firmware/central_confort/config.h|cpp}}

### `CommandParser.h`

{{include:firmware/central_confort/CommandParser.h|cpp}}

🔧 **Nota de ingeniería — un parser que no guarda la línea.** ArduinoJson funcionaría (un `ir_send` NEC ocupa ~45 caracteres), pero necesita reservar un documento en RAM y suma ~6 KB de flash. Este parser es una pequeña **máquina de estados**: mira un carácter, actualiza su estado (¿estoy en una clave? ¿en un número? ¿dentro de `code`?) y, cuando termina un número dentro de `code`, lo valida (0..255) y lo guarda. Memoria usada: ~70 bytes, sin importar el largo de la línea. Además, si se pierden bytes y llega una línea cortada, se **resincroniza** sola en la siguiente `{`.

### `CommandParser.cpp`

{{include:firmware/central_confort/CommandParser.cpp|cpp}}

### `central_confort.ino`

{{include:firmware/central_confort/central_confort.ino|cpp}}

🔧 **Notas de ingeniería sobre el sketch:**

- **`F("...")`**: guarda los textos en la **flash** (32 KB) en lugar de la SRAM (2 KB). Sin `F()`, cada `Serial.print("...")` constante gastaría RAM.
- **Sin `String`**: la clase `String` de Arduino pide memoria dinámica (*heap*) y en un AVR la fragmenta con el tiempo. Todo se imprime campo por campo.
- **Sin `delay()` en el `loop`**: el sensor se consulta cada 1 s comparando con `millis()`, así el puerto USB y el YS-IRTM se atienden continuamente.
- **No hay I²C mientras llega un comando** (`lineInProgress()`): el buffer de recepción serie del AVR es de 64 bytes y no queremos perder caracteres durante una lectura I²C.
- **Una sola variable `irModule`** para las dos placas: en el Uno es un `AltSoftSerial` y en el Mega una referencia a `Serial1`. Ambos tienen la misma interfaz (`begin`, `available`, `read`, `write`), así que el resto del código no sabe ni le importa cuál es.

## 2.6 Aplicación de consola en Python (MVP)

Instalación (Python 3.11 o superior):

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate   ·   Linux: source .venv/bin/activate
pip install pyserial
python consola/consola.py --list           # ¿en qué puerto está el Arduino?
python consola/consola.py --port COM3      # o /dev/ttyACM0
```

### `consola/consola.py`

{{include:consola/consola.py|python}}

### Una sesión típica

```text
Conectado: firmware 2.0.0 en placa 'uno' (infrarrojo: YS-IRTM)

=== Central de Confort — Consola MVP ===
  1. Ver lecturas en vivo
  2. Grabar un botón del control remoto
  3. Emitir un botón guardado
  4. Ping al Arduino
  0. Salir
> 1
20:14:05  CO₂   642 ppm  |   23.4 °C  |   48.2 %HR  →  🟢 Aire óptimo
20:14:10  CO₂   648 ppm  |   23.4 °C  |   48.1 %HR  →  🟢 Aire óptimo
^C
> 2
Nombre del botón (ej. 'Aire Living - Frío 24'): TV Living - Encender
👉 Apuntá el control al módulo YS-IRTM (a 5–30 cm) y presioná el botón UNA vez.
✓ ¡Código capturado! NEC 00 FF 45
  Guardado en botones.json.
> 3
  1. TV Living - Encender  (NEC 00 FF 45)
¿Qué botón emitimos? 1
✓ Señal emitida. ¿Respondió el equipo? (pitido, display, LED)
```

🔧 **Nota de ingeniería — el `id` y el hilo lector.** La consola usa un **hilo** que lee el puerto sin parar y encola los mensajes. El menú, en cambio, espera "la respuesta con mi `id`". Sin el `id`, si justo llega una telemetría entre tu `ir_send` y su `ack`, confundirías una con otra. Es el mismo patrón que vas a ver, más robusto y asincrónico, en el `ArduinoSerialAdapter` de la Fase 4.

🏆 **Hito desbloqueado — Fase 2:** desde la terminal apagás y prendés un equipo NEC (la TV o el ventilador del living), y ves el CO₂ subir cuando te acercás a respirarle al sensor (probá: 30 segundos a 20 cm y sube a 1 000+ ppm).

🚀 **Desafío opcional:**
- **Calibración de temperatura:** compará la lectura del SCD40 con un termómetro confiable durante una hora y ajustá `scd4x.setTemperatureOffset()` en `initSensor()` (requiere detener la medición periódica antes de llamarla).
- **Más velocidad o varios módulos:** el YS-IRTM acepta `A1 F3 bb 00 00` para cambiar los baudios y `A1 F2 nn 00 00` para cambiar su dirección. Con direcciones distintas podés poner **dos módulos en el mismo bus** (uno por ambiente) y agregar un campo `module` al comando `ir_send`.

✅ **Checklist de pruebas — Fase 2**

- [ ] Al abrir el Monitor Serie (115 200) aparece `{"type":"hello",...}`.
- [ ] Cada ~5 s llega una `telemetry` con `co2`, `temp` y `hum` razonables (400–1 000 ppm, 15–30 °C).
- [ ] Escribir `{"cmd":"ping","id":1}` en el Monitor Serie devuelve `{"type":"ack","cmd":"ping","id":1}`.
- [ ] Escribir `hola` devuelve un `err` con `code` `bad_json`, o es ignorado (no hay `{`).
- [ ] La consola graba un botón y `botones.json` contiene `"code": [..., ..., ...]`.
- [ ] Re-emitir el botón **hace responder al equipo real** a 3 m o más de distancia.
- [ ] Si un control da siempre `ir_timeout`, lo anotaste como "no NEC" (no es una falla del sistema).

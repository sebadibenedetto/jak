
---

# Fase 2 — Firmware base y aplicación de consola (MVP)

> **Objetivo:** que el Arduino hable un "idioma" claro con la PC, y validar todo el hardware desde una consola Python: ver el CO₂ en vivo, clonar un botón del control del aire y re-emitirlo.

## 2.1 El contrato de mensajes serie (NDJSON)

Este es **el documento más importante del proyecto**. El firmware (C++), el backend (Python) y el frontend (TypeScript) usan exactamente estos nombres de campo. Si en algún momento algo "no aparece en pantalla", lo primero que hay que hacer es comparar contra esta sección.

**Transporte:** USB serie, **115 200 baudios, 8N1**. Cada mensaje es **un objeto JSON en una sola línea terminada en `\n`** (formato *NDJSON*, *newline-delimited JSON*).

### Arduino → PC

| `type` | Cuándo | Campos | Ejemplo exacto |
| :--- | :--- | :--- | :--- |
| `hello` | Al arrancar | `fw`, `board`, `max_pulses` | `{"type":"hello","fw":"1.0.0","board":"uno","max_pulses":199}` |
| `telemetry` | Cada ~5 s (SCD40) | `co2` (ppm, entero), `temp` (°C), `hum` (%) | `{"type":"telemetry","co2":620,"temp":23.4,"hum":48.2}` |
| `telemetry` (LoRa) | Al recibir un nodo | `node`, `temp`, `hum`, `rssi` (dBm) | `{"type":"telemetry","node":"dormitorio","temp":21.4,"hum":55.2,"rssi":-87}` |
| `ir_captured` | Al capturar en modo aprendizaje | `protocol` (`"RAW"`), `decoded`, `id`, `freq` (kHz), `data` (µs) | `{"type":"ir_captured","protocol":"RAW","decoded":"NEC","id":3,"freq":38,"data":[9000,4500,560,1690,560]}` |
| `ack` | Comando aceptado o ejecutado | `cmd`, `id` | `{"type":"ack","cmd":"ir_send","id":4}` |
| `err` | Algo falló | `cmd` (opcional), `id` (opcional), `code`, `detail` | `{"type":"err","cmd":"ir_learn_start","id":3,"code":"ir_timeout","detail":"No se recibio ninguna senal a tiempo"}` |

### PC → Arduino

| `cmd` | Qué hace | Campos | Ejemplo exacto | Respuestas |
| :--- | :--- | :--- | :--- | :--- |
| `ping` | Prueba de vida | `id` | `{"cmd":"ping","id":1}` | `ack` |
| `ir_learn_start` | Escucha durante 15 s | `id` | `{"cmd":"ir_learn_start","id":3}` | `ack`, y después `ir_captured` **o** `err` (con el mismo `id`) |
| `ir_learn_cancel` | Cancela el aprendizaje | `id` | `{"cmd":"ir_learn_cancel","id":5}` | `ack` |
| `ir_send` | Emite una trama cruda | `id`, `freq` (opcional, 38 por defecto), `data` | `{"cmd":"ir_send","id":4,"freq":38,"data":[9000,4500,560,1690,560]}` | `ack` o `err` |

### Códigos de error

| `code` | Significado | Qué hacer |
| :--- | :--- | :--- |
| `bad_json` | Línea mal formada o sin `cmd` | Revisar el emisor (¿falta el `\n`?) |
| `unknown_cmd` | Comando inexistente | Revisar el nombre |
| `ir_timeout` | Nadie presionó el control en 15 s | Volver a intentar, más cerca del receptor |
| `ir_overflow` | La trama no entra en la memoria de la placa | Usar un **Arduino Mega** |
| `ir_too_long` | `ir_send` con más pulsos que `max_pulses` | Ídem |
| `ir_empty` | `ir_send` con menos de 3 pulsos | Bug del emisor |
| `sensor_error` | El SCD40 no responde por I²C | Revisar cableado SDA/SCL/5V/GND |
| `lora_error` | El módulo LoRa no se detectó | Revisar SPI y la alimentación de 3,3 V |

**Reglas del contrato:**

1. **`data` alterna marca y espacio en microsegundos**, empezando y terminando con una marca (cantidad impar). Si llega par, el firmware descarta el último espacio.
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
    participant R as KY-022
    participant L as LED IR + NPN
    Note over A: Arranque
    A->>P: {"type":"hello","fw":"1.0.0","board":"uno","max_pulses":199}
    loop cada ~5 s
        A->>S: I²C getDataReadyStatus / readMeasurement
        S-->>A: co2, temp, hum
        A->>P: {"type":"telemetry","co2":620,"temp":23.4,"hum":48.2}
    end
    U->>P: "Grabar botón Frío 24°"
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
    A-->>P: {"type":"ack","cmd":"ir_send","id":4}
```

## 2.3 Preparar el entorno de Arduino

1. **Arduino IDE 2.x** → *Herramientas → Gestor de librerías*:
   - **Sensirion I2C SCD4x** (≥ 1.0, instala también *Sensirion Core*).
   - **IRremote** de Armin Joachimsmeyer (≥ 4.4; probado con **4.7.1**).
   - (Opcional) **LoRa** de Sandeep Mistry (probado con 0.8.0).
2. Abrí la carpeta `firmware/central_confort/` (el IDE abre las 4 pestañas).
3. *Herramientas → Placa*: Arduino Uno, Nano o Mega 2560. Subí el sketch.

Con **arduino-cli** (útil para automatizar):

```bash
arduino-cli lib install "Sensirion I2C SCD4x" "IRremote"
arduino-cli compile --fqbn arduino:avr:uno firmware/central_confort
arduino-cli upload  --fqbn arduino:avr:uno -p COM3 firmware/central_confort
```

Resultado de compilación verificado para este manual:

| Placa | Flash | SRAM global | SRAM libre para la pila |
| :--- | :-: | :-: | :-: |
| Uno / Nano | 17,5 KB (54 %) | 1 104 B (53 %) | 944 B |
| Mega 2560 | 19,0 KB (7 %) | 3 737 B (45 %) | 4 455 B |
| Uno + LoRa | 20,7 KB (64 %) | 1 167 B (56 %) | 881 B |

## 2.4 Memoria: el talón de Aquiles de los aires acondicionados

Un control de TV manda ~34 pulsos (NEC: 32 bits). Un control de **aire acondicionado** manda **todo el estado** en cada botón (modo, temperatura, ventilador, swing, hora), así que suele mandar **100 a 450 pulsos**, a veces en dos tramas separadas por 20–40 ms.

| Placa | SRAM | Pulsos máx. que capturamos | Resolución | Silencio que corta la trama |
| :--- | :-: | :-: | :--- | :-: |
| Uno / Nano | 2 KB | **199** | 1 byte por pulso (múltiplos de 50 µs, máx. 12,75 ms) | 12 ms |
| Mega 2560 | 8 KB | **749** | 2 bytes por pulso (µs exactos) | 40 ms |

🔧 **Nota de ingeniería — ¿por qué el Uno no alcanza para algunos aires?**
Necesitamos **dos** buffers: el de captura (lo llena la interrupción de IRremote) y el de emisión (lo llena el parser con el comando `ir_send`). Con 200 entradas de 1 byte cada uno ya usamos 400 bytes; sumá el stack, el bus I²C, el serie (64 + 64 bytes) y los objetos de las librerías, y el Uno queda con ~940 bytes libres. Subir a 400 pulsos dejaría al AVR sin pila, y en un microcontrolador sin MMU eso no da un error: **corrompe memoria en silencio**. Además, en 8 bits la duración máxima representable es 255 × 50 µs = 12,75 ms, así que el silencio de ~30 ms entre la primera y la segunda trama de un Gree o un Daikin no se puede representar: el Uno solo captura la primera mitad.

**Regla práctica:**
- Si al grabar ves `ir_overflow`, o el aire hace "bip" pero ignora la orden → **pasate al Mega** (es el mismo código: `config.h` detecta la placa y ajusta todo solo).
- Si tu aire usa un protocolo conocido (`decoded` distinto de `UNKNOWN`), queda abierta la puerta del 🚀 Desafío de esta fase.

## 2.5 El firmware completo

El firmware se divide en cuatro archivos con responsabilidades claras:

| Archivo | Responsabilidad |
| :--- | :--- |
| `config.h` | Pines, tiempos y **todo lo que depende de la placa** (buffers, unidades) |
| `CommandParser.h/.cpp` | Parser JSON *en streaming*: lee comandos carácter a carácter sin guardar la línea |
| `central_confort.ino` | Sensor, IR, despacho de comandos y emisión de mensajes |

### `config.h`

{{include:firmware/central_confort/config.h|cpp}}

### `CommandParser.h`

{{include:firmware/central_confort/CommandParser.h|cpp}}

🔧 **Nota de ingeniería — un parser que no guarda la línea.** Un `ir_send` de un aire puede traer 450 números: ~2,5 KB de texto. **No entra en la RAM de un Uno.** ArduinoJson necesitaría guardar el documento completo. Este parser es una pequeña **máquina de estados**: mira un carácter, actualiza su estado (¿estoy en una clave? ¿en un número? ¿dentro de `data`?) y cuando termina un número dentro de `data` lo escribe directamente en el buffer de emisión ya convertido. Memoria usada por el parser: ~70 bytes, sin importar el largo de la línea.

### `CommandParser.cpp`

{{include:firmware/central_confort/CommandParser.cpp|cpp}}

### `central_confort.ino`

{{include:firmware/central_confort/central_confort.ino|cpp}}

🔧 **Notas de ingeniería sobre el sketch:**

- **`F("...")`**: guarda los textos en la **flash** (32 KB) en lugar de la SRAM (2 KB). Sin `F()`, cada `Serial.print("...")` constante gastaría RAM.
- **Sin `String`**: la clase `String` de Arduino pide memoria dinámica (*heap*) y en un AVR la fragmenta con el tiempo. Todo se imprime campo por campo.
- **Sin `delay()` en el `loop`**: el sensor se consulta cada 1 s comparando con `millis()`, así el puerto serie y el receptor IR se atienden continuamente.
- **No hay I²C mientras llega un comando** (`lineInProgress()`): el buffer de recepción serie del AVR es de 64 bytes. Una lectura I²C lenta en el medio de un `ir_send` de 2 KB podría desbordarlo.
- **El receptor IR solo escucha en modo aprendizaje** (`IrReceiver.stop()` al arrancar): evita interrupciones de Timer2 innecesarias y que el Arduino "escuche su propio eco" al emitir.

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
Conectado: firmware 1.0.0 en placa 'uno' (máx. 199 pulsos IR)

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
Nombre del botón (ej. 'Aire Living - Frío 24'): Aire Living - Apagar
👉 Apuntá el control al receptor KY-022 (a 5–30 cm) y presioná el botón UNA vez...
✓ ¡Señal capturada! 199 pulsos · protocolo detectado: UNKNOWN
  Primeros pulsos (µs): [3050, 1600, 500, 1050, 500, 300, 500, 300]
  Guardado en botones.json.
> 3
  1. Aire Living - Apagar  (199 pulsos)
¿Qué botón emitimos? 1
✓ Señal emitida. ¿Respondió el equipo? (pitido, display, LED)
```

🔧 **Nota de ingeniería — el `id` y el hilo lector.** La consola usa un **hilo** que lee el puerto sin parar y encola los mensajes. El menú, en cambio, espera "la respuesta con mi `id`". Sin el `id`, si justo llega una telemetría entre tu `ir_send` y su `ack`, confundirías una con otra. Es el mismo patrón que vas a ver, más robusto y asincrónico, en el `ArduinoSerialAdapter` de la Fase 4.

🏆 **Hito desbloqueado — Fase 2:** desde la terminal apagás y prendés el aire acondicionado del living, y ves el CO₂ subir cuando te acercás a respirarle al sensor (probá: 30 segundos a 20 cm y sube a 1 000+ ppm).

🚀 **Desafío opcional:**
- **Calibración de temperatura:** compará la lectura del SCD40 con un termómetro confiable durante una hora y ajustá `scd4x.setTemperatureOffset()` en `initSensor()` (requiere detener la medición periódica antes de llamarla).
- **Tramas largas en un Uno:** si `decoded` muestra un protocolo de *pulse distance* (por ejemplo `PulseDistance`), IRremote puede reenviarlo con `sendPulseDistanceWidthFromArray` usando muy poca RAM. Agregale al contrato un comando `ir_send_pd` con los parámetros decodificados.

✅ **Checklist de pruebas — Fase 2**

- [ ] Al abrir el Monitor Serie (115 200) aparece `{"type":"hello",...}`.
- [ ] Cada ~5 s llega una `telemetry` con `co2`, `temp` y `hum` razonables (400–1 000 ppm, 15–30 °C).
- [ ] Escribir `{"cmd":"ping","id":1}` en el Monitor Serie devuelve `{"type":"ack","cmd":"ping","id":1}`.
- [ ] Escribir `hola` devuelve un `err` con `code` `bad_json`, o es ignorado (no hay `{`).
- [ ] La consola graba un botón y `botones.json` contiene la trama.
- [ ] Re-emitir el botón **hace responder al equipo real** a 3 m o más de distancia.
- [ ] Si el aire no responde con un Uno pero sí registra la captura, probaste con un Mega antes de seguir.


---

# Fase 1 — Armado y documentación del hardware

> **Objetivo:** tener todo el hardware conectado sobre una protoboard, con cada cable justificado. Al final de esta fase todavía no hay firmware "de verdad": solo comprobamos que el transceptor infrarrojo habla con el Arduino y que nada se calienta.

## 1.1 Lista de materiales (BOM)

### Componentes principales

| # | Componente | Cant. | Función | Qué revisar al comprarlo |
| :-- | :--- | :-: | :--- | :--- |
| 1 | **Arduino Uno R3** o **Nano** (ATmega328P) | 1 | Cerebro del nodo | Original o clon con CH340: ambos sirven. |
| 1b | **Arduino Mega 2560** (alternativa) | — | Igual, con 4 UART por hardware y 8 KB de SRAM | Útil si vas a sumar muchos periféricos (LoRa, display, más sensores). |
| 2 | **Módulo SCD40** (Sensirion) | 1 | CO₂ NDIR + temperatura + humedad | Que diga **SCD40/SCD41** (NDIR fotoacústico) y no "eCO₂" (los SGP30/CCS811 *estiman* el CO₂, no lo miden). Que el módulo acepte 5 V (casi todos: el chip admite 2,4–5,5 V). |
| 3 | **Transceptor IR serie YS-IRTM** ("NEC Infrared Codec Module") | 1 | Recibe **y** emite infrarrojo; se comunica por **UART** | 4 pines `GND · RXD · TXD · 5V`. Trae su propio microcontrolador, receptor de 38 kHz y LED emisor. **Solo trabaja con el protocolo NEC** (ver 1.2). |
| 4 | Cable **USB** de datos | 1 | Alimentación + comunicación serie con la PC | ¡Que sea de **datos**! Muchos cables de carga no tienen los hilos D+/D−. |

### Componentes pasivos y de armado

| # | Componente | Cant. | Uso |
| :-- | :--- | :-: | :--- |
| 5 | Capacitor cerámico **100 nF** | 2 | Desacople junto al SCD40 y al YS-IRTM (opcional pero recomendado) |
| 6 | Capacitor electrolítico **47–100 µF / 16 V** | 1 | Reserva local junto al YS-IRTM para los picos del LED (opcional) |
| 7 | Protoboard de 830 puntos | 1 | Prototipo |
| 8 | Cables Dupont macho-macho y macho-hembra | 15 | Conexiones |
| 9 | Placa perforada + headers hembra | 1 | Versión definitiva (Fase 6) |
| 10 | (Opcional) **LED IR 940 nm** + cable de 1–2 m | 1 | Extender el emisor hacia el equipo si el módulo queda lejos (ver Desafío) |

> 🧹 **Lo que ya no hace falta:** con el YS-IRTM desaparecen el KY-022, el KY-005, el transistor NPN, las resistencias de base y limitadora, y la librería IRremote. El módulo resuelve internamente la etapa de potencia del LED y la demodulación de 38 kHz.

### Opcionales (puente LoRa)

| Componente | Uso | Nota |
| :--- | :--- | :--- |
| Módulo **SX1276 / RFM95W 915 MHz** | Recibir lecturas de tus nodos LoRa | **Es de 3,3 V**: no lo conectes directo a 5 V |
| Regulador **AMS1117-3.3** + 2 capacitores 10 µF | Alimentar el LoRa | El pin 3V3 del Uno entrega solo ~50 mA y el SX1276 pide ~120 mA al transmitir |
| Conversor de nivel lógico 4 canales (BSS138) | MOSI, SCK, NSS y RESET de 5 V → 3,3 V | MISO y DIO0 (3,3 V → 5 V) el AVR los lee bien sin conversor |
| Antena 915 MHz (¼ λ ≈ 8,2 cm) | — | Nunca alimentes el módulo sin antena |

## 1.2 Fichas técnicas resumidas

| Módulo | Alimentación | Protocolo | Consumo típico | Precauciones |
| :--- | :--- | :--- | :--- | :--- |
| **Arduino Uno/Nano** | 5 V por USB | — | ~45 mA | Pines: máx. **20 mA recomendados** por pin |
| **SCD40** | 2,4–5,5 V (usamos **5 V**) | **I²C**, dirección `0x62`, hasta 100 kHz | ~15 mA promedio, picos de ~115 mA a 5 V | Bus I²C corto (< 50 cm con Dupont). Necesita **aire libre alrededor** y alejarse del aire acondicionado |
| **YS-IRTM** | **5 V** | **UART TTL 5 V, 9600 8N1** (fábrica). IR: **NEC**, 38 kHz | ~5 mA en reposo; picos de decenas de mA al emitir | **TXD/RXD cruzados**. Lógica de 5 V: ideal para Arduino AVR. Alcance típico 5–8 m con línea de vista |
| **SX1276 (opcional)** | **3,3 V** | **SPI** | 10 mA RX / 120 mA TX | 5 V en VCC o en sus pines lo destruye |

### El YS-IRTM por dentro: un "control remoto con puerto serie"

```mermaid
flowchart LR
    subgraph YS["Módulo YS-IRTM"]
        RX38["Receptor IR 38 kHz<br/>(demodula)"] --> MCU["Microcontrolador<br/>decodificador/codificador NEC"]
        MCU --> DRV["Etapa de potencia<br/>+ LED IR 940 nm"]
        MCU <--> UART["UART 9600 8N1<br/>TXD · RXD"]
    end
    CTRL["🎮 Control remoto NEC"] -. "infrarrojo" .-> RX38
    DRV -. "infrarrojo" .-> EQ["📺 TV · ventilador · tira LED"]
    UART <--> ARD["Arduino"]
```

**Su "protocolo" serie** (bytes crudos, no texto):

| Dirección | Bytes | Significado |
| :--- | :--- | :--- |
| Arduino → módulo | `A1 F1 xx yy zz` | Emitir el código NEC `xx yy zz`. `A1` = dirección del módulo (de fábrica), `F1` = "emitir" |
| Módulo → Arduino | `F1` | Confirmación: "lo emití" |
| Módulo → Arduino | `xx yy zz` | "Recibí del aire este código NEC" (cada vez que alguien aprieta un botón cerca) |
| Arduino → módulo | `A1 F2 nn 00 00` | Cambiar la dirección del módulo a `nn` (responde `F2`) |
| Arduino → módulo | `A1 F3 bb 00 00` | Cambiar velocidad: `01`=4800, `02`=9600, `03`=19200, `04`=57600 (responde `F3`) |

`xx yy zz` son los 3 bytes **útiles** de NEC: **dirección alta**, **dirección baja** (identifican al equipo) y **comando** (identifica el botón). El cuarto byte de NEC (el comando invertido, que sirve de control de errores) lo agrega y verifica el propio módulo. `FA` es una dirección universal por si olvidás la que configuraste.

🔧 **Nota de ingeniería — la gran limitación: solo NEC.** NEC es el protocolo más común en controles "de 1 botón = 1 orden": TVs genéricas, decodificadores, ventiladores, tiras y lámparas LED, equipos de audio, proyectores económicos. Pero **la mayoría de los aires acondicionados** (Samsung, LG, BGH, Surrey, Gree, Daikin, Midea…) **no usan NEC**: mandan en cada botón todo el estado del equipo (modo, temperatura, ventilador, swing, hora) en tramas propietarias de 100 a 450 pulsos. El YS-IRTM **ignora** esas tramas: no las puede aprender ni emitir.

| Equipo | ¿Funciona con el YS-IRTM? | Cómo saberlo |
| :--- | :--- | :--- |
| TV, decodificador, proyector | Casi siempre | Con el **Hito de esta fase**: si al apretar un botón llegan 3 bytes, es NEC |
| Ventilador de techo/pie con control IR | Frecuentemente | Ídem |
| Tiras/lámparas LED con control de 24/44 teclas | Sí (son NEC típicos) | Ídem |
| **Aire acondicionado split** | **Rara vez** | Si no llega nada al apretar botones, no es NEC |

Esta decisión de diseño está tomada a conciencia: **hardware más simple** (sin transistor ni cálculos) y **firmware más liviano** (sin buffers de tramas largas), a cambio de controlar solo equipos NEC. Si tu aire no es NEC, la automatización Verano/Invierno de la Fase 4 sigue funcionando con cualquier equipo NEC (un ventilador o un caloventor con control remoto, por ejemplo), y el resto del sistema (CO₂, alertas, dashboard, LoRa) no cambia en nada.

🔧 **Nota de ingeniería — ¿Por qué un SCD40 y no un MQ-135?**
Los sensores MQ-x miden "gases reductores" en general y se calibran a ojo; los SGP30/CCS811 **calculan** un "eCO₂" a partir de compuestos orgánicos volátiles. El SCD40 usa **espectroscopía fotoacústica NDIR**: dispara luz infrarroja de la longitud de onda que absorbe *específicamente* el CO₂ y mide la presión acústica resultante. Es una medición física real (±50 ppm + 5 %), que es justamente lo que necesitás para decidir "abrí la ventana".

### Ubicación física del SCD40

```mermaid
flowchart TB
    subgraph BIEN["✅ Buenas ubicaciones"]
        B1["Pared interior, a 1–1,5 m de altura<br/>(altura de la cabeza sentado)"]
        B2["Lejos ≥ 1,5 m de personas sentadas<br/>(no 'respirarle' encima)"]
        B3["Gabinete con ranuras: aire circulando"]
    end
    subgraph MAL["❌ Malas ubicaciones"]
        M1["En el chorro del aire acondicionado<br/>(mide aire 'nuevo' que no es el de la sala)"]
        M2["Al lado de la ventana o la puerta"]
        M3["Cerca de la cocina o la estufa<br/>(combustión = CO₂ local)"]
        M4["Al sol o pegado al regulador del Arduino<br/>(calor → temperatura falsa)"]
    end
```

🔧 **Nota de ingeniería — el autocalentamiento.** El regulador de 5 V y el ATmega disipan algo de calor. Si el SCD40 queda pegado a la placa, la temperatura que informa puede subir 1–2 °C. Por eso: (1) separalo al menos 5 cm con los cables, y (2) el SCD40 tiene un **offset de temperatura** configurable (4 °C por defecto) que podés ajustar comparando con un termómetro de referencia (ver Desafío de la Fase 2).

## 1.3 Diagramas y tablas de cableado

### Vista general de conexiones

![Cableado en protoboard](img/hardware_breadboard.svg)

*Figura 1.1 — Vista de protoboard. Colores: rojo = 5 V, negro = GND, azul = SDA, amarillo = SCL, verde = TXD del módulo → D8, naranja = RXD del módulo ← D9.*

```mermaid
flowchart LR
    USB["🔌 USB de la PC<br/>5 V · 500 mA"] --> V5
    subgraph ARD["Arduino Uno / Nano"]
        V5["5V"]
        GND["GND"]
        SDA["A4 · SDA"]
        SCL["A5 · SCL"]
        D8["D8 · RX AltSoftSerial"]
        D9["D9 · TX AltSoftSerial"]
    end
    subgraph SCD["SCD40"]
        S_VCC["VCC"]
        S_GND["GND"]
        S_SDA["SDA"]
        S_SCL["SCL"]
    end
    subgraph YS["YS-IRTM"]
        Y_5V["5V"]
        Y_GND["GND"]
        Y_TXD["TXD"]
        Y_RXD["RXD"]
    end
    V5 -- "5 V" --> S_VCC
    GND -- "GND" --> S_GND
    SDA <-- "datos I²C" --> S_SDA
    SCL -- "reloj I²C" --> S_SCL
    V5 -- "5 V" --> Y_5V
    GND -- "GND" --> Y_GND
    Y_TXD -- "UART 9600: códigos recibidos" --> D8
    D9 -- "UART 9600: A1 F1 xx yy zz" --> Y_RXD
```

### Tabla estricta pin a pin — Arduino Uno y Nano

> Todas las masas (GND) se unen en un único riel. Un módulo sin GND común con el Arduino **no tiene referencia** y sus señales son basura.

| Módulo | Pin del módulo | Componente intermedio | Pin del Arduino Uno / Nano | Tensión | Color sugerido |
| :--- | :--- | :--- | :--- | :-: | :--- |
| SCD40 | VCC | (100 nF a GND, opcional) | **5V** | 5 V | Rojo |
| SCD40 | GND | — | **GND** | 0 V | Negro |
| SCD40 | SDA | — (pull-ups del módulo) | **A4** (SDA) | 5 V lógico | Azul |
| SCD40 | SCL | — (pull-ups del módulo) | **A5** (SCL) | 5 V lógico | Amarillo |
| YS-IRTM | 5V | (100 nF + 47–100 µF a GND, opcional) | **5V** | 5 V | Rojo |
| YS-IRTM | GND | — | **GND** | 0 V | Negro |
| YS-IRTM | **TXD** (sale del módulo) | — | **D8** (RX de AltSoftSerial, fijo) | 5 V lógico | Verde |
| YS-IRTM | **RXD** (entra al módulo) | — | **D9** (TX de AltSoftSerial, fijo) | 5 V lógico | Naranja |

### Tabla estricta pin a pin — Arduino Mega 2560

| Módulo | Pin del módulo | Componente intermedio | Pin del Arduino Mega | Tensión |
| :--- | :--- | :--- | :--- | :-: |
| SCD40 | VCC / GND | — | **5V** / **GND** | 5 V / 0 V |
| SCD40 | SDA | — | **20** (SDA) | 5 V lógico |
| SCD40 | SCL | — | **21** (SCL) | 5 V lógico |
| YS-IRTM | 5V / GND | — | **5V** / **GND** | 5 V / 0 V |
| YS-IRTM | **TXD** | — | **19** (RX1, `Serial1`) | 5 V lógico |
| YS-IRTM | **RXD** | — | **18** (TX1, `Serial1`) | 5 V lógico |

🔧 **Nota de ingeniería — "TX con RX": el error número uno.** En un UART, lo que uno **transmite** el otro lo **recibe**. Por eso el **TXD del módulo va al RX del Arduino** (D8) y el **RXD del módulo al TX del Arduino** (D9). Si los conectás "nombre con nombre" (TXD con TX), nadie escucha a nadie y no se rompe nada: simplemente no funciona. Es lo primero que hay que revisar si el firmware informa `ir_module_timeout`.

🔧 **Nota de ingeniería — ¿por qué AltSoftSerial y no SoftwareSerial, ni el Serial "de verdad"?**

- El **UART por hardware** del Uno (pines 0 y 1) ya lo usa el **USB** para hablar con la PC. Compartirlo mezclaría los bytes crudos del YS-IRTM con el NDJSON del backend.
- **SoftwareSerial** genera cada bit "a mano" **deshabilitando las interrupciones** ~1 ms por byte a 9600 baudios. Durante ese milisegundo el Arduino puede perder caracteres del USB (115 200 baudios ≈ 11 caracteres por ms) y del bus I²C.
- **AltSoftSerial** usa el **Timer1** con *input capture* y *output compare*: el hardware del timer mide y genera los bits, y las interrupciones quedan habilitadas casi todo el tiempo. El costo: los pines son fijos (**D8 = RX, D9 = TX**) y el **PWM del pin 10** deja de estar disponible.
- En el **Mega** no hace falta nada de esto: tiene **cuatro** UART por hardware y usamos `Serial1` (pines 18/19).

### ¿Hace falta un conversor de nivel o resistencias?

No. El YS-IRTM es un módulo de **5 V** con lógica de **5 V**, exactamente igual que el Arduino Uno, Nano y Mega. Las conexiones son directas. (Si en el futuro lo conectaras a una placa de 3,3 V, ahí sí haría falta un divisor en la línea TXD → RX.)

### Ubicación física del YS-IRTM

| Para… | El módulo necesita… |
| :--- | :--- |
| **Aprender** un botón | Que acerques el control a **5–30 cm** del receptor (el "domo" negro) |
| **Emitir** hacia un equipo | **Línea de vista** al receptor del equipo, o una pared clara donde rebote. Alcance típico de 5 a 8 m |
| Funcionar en el gabinete | Una **ventana** frente al LED y al receptor: el infrarrojo no atraviesa madera ni plástico opaco (el acrílico ahumado sí deja pasar 940 nm) |

## 1.4 Consumo total por USB

| Consumidor | Promedio | Pico |
| :--- | :-: | :-: |
| Arduino Uno | 45 mA | 50 mA |
| SCD40 (medición periódica) | 15 mA | 115 mA |
| YS-IRTM (reposo / emitiendo) | ~5 mA | < 100 mA |
| **Total** | **≈ 65 mA** | **≈ 265 mA** |

Bien por debajo de los 500 mA que entrega cualquier puerto USB 2.0.

## 1.5 Prueba rápida del YS-IRTM (antes del firmware final)

Cargá este sketch mínimo: reenvía al Monitor Serie todo lo que el módulo recibe, y al escribir `e` emite el último código escuchado. Es la forma más rápida de saber **si tus controles son NEC**.

```cpp
// Prueba del YS-IRTM en Uno/Nano: TXD del módulo → D8, RXD del módulo → D9.
#include <AltSoftSerial.h>

AltSoftSerial irModule;  // RX = D8, TX = D9
uint8_t lastCode[3] = {0, 0, 0};
uint8_t received = 0;

void setup() {
  Serial.begin(115200);
  irModule.begin(9600);
  Serial.println(F("Apunta un control al YS-IRTM y presiona botones. Escribi 'e' para re-emitir."));
}

void loop() {
  while (irModule.available() > 0) {
    lastCode[received++] = irModule.read();
    if (received == 3) {
      received = 0;
      Serial.print(F("Codigo NEC recibido: "));
      for (uint8_t index = 0; index < 3; index++) {
        if (lastCode[index] < 0x10) Serial.print('0');
        Serial.print(lastCode[index], HEX);
        Serial.print(' ');
      }
      Serial.println();
    }
  }
  if (Serial.available() > 0 && Serial.read() == 'e') {
    const uint8_t frame[5] = {0xA1, 0xF1, lastCode[0], lastCode[1], lastCode[2]};
    irModule.write(frame, sizeof(frame));
    Serial.println(F("Emitido. El modulo deberia responder F1."));
  }
}
```

## 1.6 Integración opcional con nodos LoRa (915 MHz)

Ya tenés nodos LoRa con sensores de temperatura en otros ambientes. En lugar de sumarles Wi-Fi, el Arduino de la central agrega un módulo LoRa y actúa de **puente**: escucha los paquetes de radio y los reenvía al backend **por el mismo cable USB**, con el mismo formato que la telemetría del SCD40 más un campo `node`.

```mermaid
sequenceDiagram
    participant N as Nodo LoRa "dormitorio"
    participant R as SX1276 (central)
    participant A as Arduino central
    participant B as Backend Python
    N->>R: Paquete de radio N=dormitorio#59;T=21.4#59;H=55.2
    R->>A: SPI: parsePacket() + read()
    A->>A: Valida el nombre del nodo y parsea T y H
    A->>B: {"type":"telemetry","node":"dormitorio","temp":21.4,"hum":55.2,"rssi":-87}
    B->>B: Guarda la lectura con source = "dormitorio"
```

**Cableado del SX1276 / RFM95W (siempre a 3,3 V):**

| Pin del módulo LoRa | Intermedio | Uno / Nano | Mega | Tensión |
| :--- | :--- | :-: | :-: | :-: |
| VCC | Regulador **AMS1117-3.3** (entrada desde 5V) | 5V → 3V3 | 5V → 3V3 | **3,3 V** |
| GND | — | GND | GND | 0 V |
| MOSI | Conversor de nivel (5 V → 3,3 V) | D11 | 51 | 3,3 V |
| SCK | Conversor de nivel | D13 | 52 | 3,3 V |
| NSS | Conversor de nivel | D10 | D10 | 3,3 V |
| RESET | Conversor de nivel | **D7** | D7 | 3,3 V |
| MISO | Directo (3,3 V es "alto" para el AVR) | D12 | 50 | 3,3 V |
| DIO0 | Directo | D2 | D2 | 3,3 V |

**Formato de paquete que deben enviar tus nodos** (texto plano, corto a propósito):

```text
N=dormitorio;T=21.4;H=55.2
```

- `N` = nombre del nodo: solo letras, números, `_` o `-` (así se usa directo como clave en la base y nunca rompe el JSON).
- `T` = temperatura en °C, `H` = humedad en % (opcional).
- Frecuencia 915 MHz y *sync word* `0x12` (la red privada por defecto): ajustalos en `config.h` para que coincidan con tus nodos.

Para activar el puente: descomentá `#define ENABLE_LORA` en `config.h` e instalá la librería **LoRa** (Sandeep Mistry) desde el gestor de librerías.

⚠️ **RESET va a D7 (no a D9):** en el Uno/Nano, D8 y D9 quedan reservados para hablar con el YS-IRTM (AltSoftSerial). El pin D10 (NSS) pierde su PWM por la misma librería, pero sigue funcionando como salida digital, que es lo único que necesita el LoRa.

🔧 **Nota de ingeniería — ¿por qué texto y no JSON en el aire?** El tiempo en el aire de LoRa crece con cada byte, y con SF9–SF10 un paquete de 60 bytes puede tardar 300–400 ms. `N=dormitorio;T=21.4;H=55.2` ocupa 26 bytes y se parsea en el Arduino con `strtok_r`, sin librerías. El JSON "de verdad" lo arma el puente, que tiene el cable USB a 115 200 baudios.

🏆 **Hito desbloqueado — Fase 1:** con el sketch de prueba de 1.5, al apretar un botón del control de la TV aparece en el Monitor Serie algo como `Codigo NEC recibido: 00 FF 45`. Al escribir `e`, la TV responde. Ninguna pieza está tibia al tacto después de un minuto.

🚀 **Desafío opcional:**
- **Inventario NEC de la casa:** probá todos los controles y anotá cuáles responden. Esa lista define qué vas a poder automatizar.
- **Extender el emisor:** si el módulo queda lejos del equipo, se puede llevar el LED IR del YS-IRTM con un cable de 1–2 m (desoldándolo y respetando la polaridad: pata larga = ánodo). Probalo primero con la cámara del celular.

✅ **Checklist de pruebas — Fase 1**

- [ ] Todas las masas (GND) están unidas en un único riel.
- [ ] El SCD40 y el YS-IRTM reciben 5 V entre VCC/5V y GND (medido con multímetro).
- [ ] TXD del módulo va a **D8** y RXD a **D9** (cruzados). En el Mega: TXD → 19 y RXD → 18.
- [ ] El sketch de prueba muestra 3 bytes al apretar un botón de un control NEC.
- [ ] Escribir `e` hace responder al equipo, y la **cámara del celular** ve destellar el LED del módulo.
- [ ] Sé qué equipos de la casa son NEC (y por lo tanto controlables).
- [ ] (Opcional) El módulo LoRa está alimentado desde 3,3 V, **nunca** desde 5 V, y su RESET va a D7.


---

# Fase 1 — Armado y documentación del hardware

> **Objetivo:** tener todo el hardware conectado sobre una protoboard, con cada cable justificado y cada valor de resistencia calculado. Al final de esta fase todavía no hay firmware "de verdad": solo comprobamos que nada se calienta y que el LED IR emite.

## 1.1 Lista de materiales (BOM)

### Componentes principales

| # | Componente | Cant. | Función | Qué revisar al comprarlo |
| :-- | :--- | :-: | :--- | :--- |
| 1 | **Arduino Uno R3** o **Nano** (ATmega328P) | 1 | Cerebro del nodo | Original o clon con CH340: ambos sirven. Si tus aires tienen tramas muy largas, preferí directamente el **Mega 2560** (ver 2.4). |
| 1b | **Arduino Mega 2560** (alternativa recomendada) | — | Igual, con 8 KB de SRAM | Ideal para aires acondicionados con tramas de 200–450 pulsos. |
| 2 | **Módulo SCD40** (Sensirion) | 1 | CO₂ NDIR + temperatura + humedad | Que diga **SCD40/SCD41** (NDIR fotoacústico) y no "eCO₂" (los SGP30/CCS811 *estiman* el CO₂, no lo miden). Que el módulo acepte 5 V (casi todos: el chip admite 2,4–5,5 V). |
| 3 | **KY-022** (receptor HX1838 / VS1838B) | 1 | Captura señales IR de 38 kHz | Que sea el módulo de 3 pines con LED indicador. |
| 4 | **KY-005** o **LED IR 940 nm de 5 mm** (TSAL6200, IR333-A o similar) | 1–2 | Emisor IR | Longitud de onda **940 nm** (la de los controles). Si podés, comprá un TSAL6200 suelto: tiene hoja de datos clara (1 A pulsado). |
| 5 | **Transistor NPN 2N2222A** (TO-92) | 1 | Etapa de potencia del LED IR | Alternativa: **BC337** (800 mA). El **BC547** sirve solo bajando la corriente (ver 1.4). |
| 6 | Cable **USB** de datos | 1 | Alimentación + comunicación serie | ¡Que sea de **datos**! Muchos cables de carga no tienen los hilos D+/D−. |

### Componentes pasivos y de armado

| # | Componente | Cant. | Uso |
| :-- | :--- | :-: | :--- |
| 7 | Resistencia **1 kΩ** ¼ W | 1 | Base del transistor (limita la corriente del pin) |
| 8 | Resistencia **33 Ω** ¼ W (o ½ W) | 1 | Limitadora del LED IR (~100 mA pulsados) |
| 9 | Capacitor electrolítico **100 µF / 16 V** | 1 | Reserva de energía local para los pulsos del LED |
| 10 | Capacitor cerámico **100 nF** | 2 | Desacople junto al SCD40 y al KY-022 (opcional pero recomendado) |
| 11 | Protoboard de 830 puntos | 1 | Prototipo |
| 12 | Cables Dupont macho-macho y macho-hembra | 20 | Conexiones |
| 13 | Placa perforada + headers hembra | 1 | Versión definitiva (Fase 6) |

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
| **Arduino Uno/Nano** | 5 V por USB | — | ~45 mA | Pines: máx. **20 mA recomendados** (40 mA absoluto) por pin |
| **SCD40** | 2,4–5,5 V (usamos **5 V**) | **I²C**, dirección `0x62`, hasta 100 kHz | ~15 mA promedio, picos de ~115 mA a 5 V | Bus I²C corto (< 50 cm con Dupont). Necesita **aire libre alrededor** y alejarse del aire acondicionado |
| **KY-022** | 2,7–5,5 V | **Digital**, salida activa en bajo, señal **ya demodulada** | ~1,5 mA | El orden de pines varía entre fabricantes: **leé la serigrafía** (S, +, −) |
| **LED IR 940 nm** (TSAL6200) | Vf ≈ 1,35 V @ 100 mA | **PWM/IR**: portadora de 38 kHz modulada | 100 mA pulsados (1 A máx. en pulsos de 100 µs) | Nunca en continua a 100 mA: solo en ráfagas (como hace un control remoto) |
| **2N2222A** | — | — | Ic máx. 600 mA, hFE ≥ 75 a 150 mA | Pinout TO-92 más común: **E-B-C** mirando la cara plana. **Verificalo en la hoja de datos de tu fabricante** |
| **SX1276 (opcional)** | **3,3 V** | **SPI** | 10 mA RX / 120 mA TX | 5 V en VCC o en sus pines lo destruye |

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

*Figura 1.1 — Vista de protoboard. Colores: rojo = 5 V, negro = GND, azul = SDA, amarillo = SCL, verde = señal.*

```mermaid
flowchart LR
    subgraph USB["🔌 USB de la PC (5 V, 500 mA)"]
    end
    USB --> ARD
    subgraph ARD["Arduino Uno / Nano / Mega"]
        V5["5V"]
        GND["GND"]
        SDA["SDA<br/>(A4 · Mega 20)"]
        SCL["SCL<br/>(A5 · Mega 21)"]
        D4["D4"]
        D3["D3"]
    end
    subgraph SCD["SCD40"]
        S_VCC["VCC"]
        S_GND["GND"]
        S_SDA["SDA"]
        S_SCL["SCL"]
    end
    subgraph KY["KY-022"]
        K_S["S"]
        K_P["+"]
        K_N["−"]
    end
    subgraph IR["Etapa emisora IR"]
        RB["R base 1 kΩ"]
        Q["2N2222A"]
        RL["R 33 Ω"]
        LED["LED IR 940 nm"]
        C["C 100 µF"]
    end
    V5 -- "5 V" --> S_VCC
    GND -- "GND" --> S_GND
    SDA <-- "datos I²C" --> S_SDA
    SCL -- "reloj I²C" --> S_SCL
    V5 -- "5 V" --> K_P
    GND -- "GND" --> K_N
    K_S -- "señal IR demodulada" --> D4
    D3 -- "PWM 38 kHz" --> RB --> Q
    V5 -- "5 V" --> RL --> LED --> Q
    Q -- "emisor" --> GND
    V5 --- C --- GND
```

### Tabla estricta pin a pin — Arduino Uno y Nano

> Todas las masas (GND) se unen en un único riel. Un módulo sin GND común con el Arduino **no tiene referencia** y sus señales son basura.

| Módulo | Pin del módulo | Componente intermedio | Pin del Arduino Uno / Nano | Tensión | Color sugerido |
| :--- | :--- | :--- | :--- | :-: | :--- |
| SCD40 | VCC | — | **5V** | 5 V | Rojo |
| SCD40 | GND | — | **GND** | 0 V | Negro |
| SCD40 | SDA | — (pull-ups del módulo) | **A4** (SDA) | 5 V lógico | Azul |
| SCD40 | SCL | — (pull-ups del módulo) | **A5** (SCL) | 5 V lógico | Amarillo |
| KY-022 | + | — | **5V** | 5 V | Rojo |
| KY-022 | − | — | **GND** | 0 V | Negro |
| KY-022 | S | — | **D4** | 5 V lógico (activo en bajo) | Verde |
| Etapa IR | Base del 2N2222A | Resistencia **1 kΩ** en serie | **D3** | 5 V lógico | Verde |
| Etapa IR | Emisor del 2N2222A | — | **GND** | 0 V | Negro |
| Etapa IR | Colector del 2N2222A | → **cátodo** (K, pata corta) del LED IR | — | — | — |
| Etapa IR | **Ánodo** (A, pata larga) del LED IR | Resistencia **33 Ω** en serie | **5V** | 5 V | Rojo |
| Etapa IR | Capacitor 100 µF (+) / (−) | Lo más cerca posible de la R de 33 Ω | **5V** / **GND** | 5 V | Rojo / Negro |

### Tabla estricta pin a pin — Arduino Mega 2560

| Módulo | Pin del módulo | Componente intermedio | Pin del Arduino Mega | Tensión |
| :--- | :--- | :--- | :--- | :-: |
| SCD40 | VCC / GND | — | **5V** / **GND** | 5 V / 0 V |
| SCD40 | SDA | — | **20** (SDA) | 5 V lógico |
| SCD40 | SCL | — | **21** (SCL) | 5 V lógico |
| KY-022 | + / − | — | **5V** / **GND** | 5 V / 0 V |
| KY-022 | S | — | **D4** | 5 V lógico |
| Etapa IR | Base | **1 kΩ** | **D3** | 5 V lógico |
| Etapa IR | Emisor / LED+33 Ω / 100 µF | igual que en el Uno | **GND** / **5V** | 0 V / 5 V |

🔧 **Nota de ingeniería — ¿por qué D3 y D4 y no otros?** La librería IRremote usa el **Timer2** del ATmega328 para muestrear el receptor cada 50 µs, y genera la portadora de 38 kHz **por software** en el pin que le digas. Cualquier pin digital sirve, pero elegimos D3/D4 para dejar libres los pines SPI (10–13) por si sumás el módulo LoRa, y el D2 (interrupción externa) para la línea DIO0 del LoRa.

### Etapa de potencia del emisor IR

```mermaid
flowchart TB
    P5["+5 V"] --> RL["R limitadora 33 Ω"]
    RL --> A["Ánodo LED IR 940 nm"]
    A --> K["Cátodo LED IR"]
    K --> C["Colector (C) 2N2222A"]
    PIN["Pin D3 Arduino<br/>(0 / 5 V, 38 kHz)"] --> RB["R de base 1 kΩ"]
    RB --> B["Base (B) 2N2222A"]
    C -. "conduce solo cuando<br/>la base recibe corriente" .-> E["Emisor (E) 2N2222A"]
    B -.-> E
    E --> G["GND común"]
    P5 --- CAP["C 100 µF<br/>(reserva local)"] --- G
```

**Paso a paso del circuito** (es un *interruptor del lado bajo*, *low-side switch*):

1. El pin **D3** genera ráfagas de 38 kHz (≈ 26 µs por ciclo, ~30 % del tiempo en alto).
2. Cuando D3 está en **5 V**, circula una corriente pequeña por la **resistencia de base** hacia la base del NPN.
3. Esa corriente "abre" el transistor: el camino **colector → emisor** pasa a conducir casi sin caída (≈ 0,2 V).
4. Entonces fluye una corriente grande desde **+5 V → 33 Ω → LED → colector → emisor → GND**, y el LED destella.
5. Cuando D3 vuelve a **0 V**, la base no recibe corriente, el transistor se "cierra" y el LED se apaga.

El Arduino solo maneja ~4 mA (la base); los ~100 mA del LED los toma el transistor directamente de los 5 V.

### Cálculos: por qué 33 Ω y 1 kΩ

**Resistencia limitadora del LED** (objetivo: ~100 mA pulsados, el valor típico de un control remoto real):

$$R_L = \frac{V_{CC} - V_F - V_{CE(sat)}}{I_{LED}} = \frac{5\,\text{V} - 1{,}35\,\text{V} - 0{,}2\,\text{V}}{0{,}100\,\text{A}} \approx 34{,}5\,\Omega \;\Rightarrow\; \textbf{33 Ω}$$

Con 33 Ω la corriente real es ≈ 105 mA. Potencia pico en la resistencia: $I^2 R = 0{,}105^2 \times 33 \approx 0{,}36$ W, pero solo durante ~30 % de cada ciclo de portadora y solo durante las marcas de la trama (≈ 50 ms por botón). La potencia media es de unos pocos milivatios: **una de ¼ W sobra**; si tenés de ½ W, mejor margen.

**Resistencia de base** (objetivo: saturar el transistor sin exigirle al pin del Arduino):

$$I_B = \frac{V_{pin} - V_{BE}}{R_B} = \frac{5\,\text{V} - 0{,}8\,\text{V}}{1\,000\,\Omega} \approx 4{,}2\,\text{mA}$$

Ganancia forzada: $\beta_{forzada} = I_C / I_B = 105 / 4{,}2 \approx 25$. Como el 2N2222A tiene $h_{FE} \geq 75$ en ese rango, con β forzada de 25 queda **bien saturado** (cae ~0,2 V y casi no se calienta). Y el pin entrega 4,2 mA, muy lejos de su límite de 20 mA.

| Transistor | Ic máx. | R limitadora recomendada | Corriente LED | Comentario |
| :--- | :-: | :-: | :-: | :--- |
| **2N2222A** | 600 mA | 33 Ω | ~105 mA | Recomendado |
| **BC337-40** | 800 mA | 33 Ω | ~105 mA | Excelente alternativa (pinout C-B-E: ¡verificar!) |
| **BC547** | 100 mA | 47 Ω | ~72 mA | Funciona, con menos alcance |

🔧 **Nota de ingeniería — ¿por qué no conectar el LED IR directo al pin?**
Tres razones, de la más obvia a la más sutil:

1. **Límite del pin:** el ATmega328P admite 20 mA recomendados por pin (40 mA es el máximo *absoluto*, el que lo daña). Con 20 mA, el LED emite ~5 veces menos potencia que con 100 mA.
2. **Ley de la inversa del cuadrado:** la irradiancia cae con $1/d^2$. Con 5× menos potencia, el alcance baja a $1/\sqrt{5} \approx 45\,\%$. Pasás de cruzar el living (5–8 m) a tener que apuntar desde 2 m.
3. **Caída de tensión del pin:** a 20 mA la salida del AVR ya no está en 5 V sino en ~4,5 V; a 40 mA cae a ~4 V y el chip se calienta. Tu "señal" se degrada justo cuando más la necesitás.

El transistor resuelve las tres: el pin entrega 4 mA cómodos y el LED recibe 100 mA de los 5 V de la fuente.

🔧 **Nota de ingeniería — el capacitor de 100 µF.** Cada destello pide 100 mA en microsegundos. El cable USB tiene resistencia e inductancia, así que esos picos hacen "temblar" los 5 V, y el SCD40 (que también tiene picos propios) comparte esa línea. El capacitor, ubicado al lado de la etapa IR, entrega esos picos localmente y la PC solo ve el consumo promedio. Es la misma idea que el tanque de agua de un edificio.

⚠️ **Si usás un módulo KY-005:** suele traer el LED sin resistencia y con pines `S` (ánodo), `−` (cátodo) y uno central sin conexión. Verificalo con el multímetro en modo diodo (con la punta roja en el ánodo, el LED IR marca ≈ 1,1 V). Conectá `S` a la resistencia de 33 Ω y `−` al colector. **No** conectes el KY-005 "como viene" a D3 y GND: eso es exactamente el caso "LED directo al pin".

## 1.4 Consumo total por USB

| Consumidor | Promedio | Pico |
| :--- | :-: | :-: |
| Arduino Uno | 45 mA | 50 mA |
| SCD40 (medición periódica) | 15 mA | 115 mA |
| KY-022 | 1,5 mA | 2 mA |
| LED IR (solo al emitir) | < 30 mA | 105 mA |
| **Total** | **≈ 90 mA** | **≈ 270 mA** |

Bien por debajo de los 500 mA que entrega cualquier puerto USB 2.0.

## 1.5 Integración opcional con nodos LoRa (915 MHz)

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
| RESET | Conversor de nivel | D9 | D9 | 3,3 V |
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

🔧 **Nota de ingeniería — ¿por qué texto y no JSON en el aire?** El tiempo en el aire de LoRa crece con cada byte, y con SF9–SF10 un paquete de 60 bytes puede tardar 300–400 ms. `N=dormitorio;T=21.4;H=55.2` ocupa 26 bytes y se parsea en el Arduino con `strtok_r`, sin librerías. El JSON "de verdad" lo arma el puente, que tiene el cable USB a 115 200 baudios.

🏆 **Hito desbloqueado — Fase 1:** con el sketch de ejemplo **IRremote → SendDemo** cargado (pin de envío 3), apuntá la **cámara del celular** al LED IR: vas a ver destellos violetas. Ninguna pieza está tibia al tacto después de un minuto.

🚀 **Desafío opcional:** con un osciloscopio (o un analizador lógico de 8 USD), medí la señal en el colector durante un envío: deberías ver ráfagas de 38 kHz y la tensión colector-emisor cayendo a ~0,2 V en cada pulso. Si ves 1 V o más, el transistor no está saturado: revisá la resistencia de base.

✅ **Checklist de pruebas — Fase 1**

- [ ] Todas las masas (GND) están unidas en un único riel.
- [ ] El SCD40 recibe 5 V entre VCC y GND (medido con multímetro).
- [ ] El KY-022 recibe 5 V y su LED indicador parpadea al apuntarle un control remoto.
- [ ] El ánodo del LED IR va a la resistencia de 33 Ω y el cátodo al colector (no al revés).
- [ ] El pinout del transistor está verificado contra **su** hoja de datos.
- [ ] La cámara del celular ve el destello del LED IR con *SendDemo*.
- [ ] (Opcional) El módulo LoRa está alimentado desde 3,3 V, **nunca** desde 5 V.

# 🌿 Central de Confort y Salud Ambiental

### Manual completo de ingeniería y desarrollo — Arduino + Python + React con Clean Architecture

> **Para quién es este manual.** Para alguien que ya soldó, ya programó un Arduino, ya jugó con LoRa y ahora quiere construir *algo que use todos los días* en su casa. No vamos a explicarte qué es un `void loop()`, pero sí vamos a explicarte **por qué** cada decisión es la que es: por qué un transceptor infrarrojo serie en lugar de generar la portadora a mano, por qué histéresis en las alertas, por qué el dominio no importa FastAPI. La idea es que al terminar no solo tengas el sistema andando, sino que puedas modificarlo sin miedo.

---

## Índice

- [Sección 0 — Visión general y hoja de ruta](#sección-0--visión-general-y-hoja-de-ruta)
- [Fase 1 — Armado y documentación del hardware](#fase-1--armado-y-documentación-del-hardware)
- [Fase 2 — Firmware base y aplicación de consola (MVP)](#fase-2--firmware-base-y-aplicación-de-consola-mvp)
- [Fase 3 — Arquitectura de software (Clean Architecture)](#fase-3--arquitectura-de-software-clean-architecture)
- [Fase 4 — Backend en Python, paso a paso](#fase-4--backend-en-python-paso-a-paso)
- [Fase 5 — Frontend web (React + TypeScript + PWA)](#fase-5--frontend-web-react--typescript--pwa)
- [Fase 6 — Despliegue, seguridad y mantenimiento](#fase-6--despliegue-seguridad-y-mantenimiento)
- [Anexo A — Auditoría final de calidad](#anexo-a--auditoría-final-de-calidad)
- [Anexo B — Matriz de trazabilidad](#anexo-b--matriz-de-trazabilidad)
- [Anexo C — Solución de problemas frecuentes](#anexo-c--solución-de-problemas-frecuentes)

### Cómo leer los bloques especiales

| Bloque | Qué significa |
| :--- | :--- |
| 🔧 **Nota de ingeniería** | El *por qué* técnico de una decisión. Si te salteás estas, el sistema igual funciona; si las leés, entendés cómo cambiarlo. |
| 🏆 **Hito desbloqueado** | Una prueba concreta y visible para confirmar que la etapa quedó bien antes de seguir. |
| 🚀 **Desafío opcional** | Ideas para ir más allá si te quedaste con ganas. |
| ✅ **Checklist de pruebas** | Al final de cada fase: si todo está tildado, avanzás. |

### El repositorio que acompaña al manual

Todo el código de este manual existe como archivos reales, compilados y probados, en la misma carpeta:

```text
jak/
├── firmware/central_confort/   ← Sketch Arduino (Fase 2)
├── consola/consola.py          ← MVP de consola (Fase 2)
├── backend/                    ← FastAPI con Clean Architecture (Fases 3–4)
├── frontend/                   ← React + TypeScript + Vite, PWA (Fase 5)
├── deploy/                     ← systemd, servicio de Windows, respaldos (Fase 6)
└── manual/                     ← Este manual, sus imágenes y su script de armado
```

Los bloques de código que vas a leer **se insertan automáticamente desde esos archivos** (ver `manual/build_manual.py`). Por eso lo que leés es exactamente lo que se compiló y se testeó: no hay versiones "simplificadas para el manual".

---

# Sección 0 — Visión general y hoja de ruta

## 0.1 Qué vas a tener al final

Imaginá un martes a la noche. Están los dos en el living, la estufa prendida, ventanas cerradas. Sin que nadie lo note, el CO₂ trepa a 1 100 ppm: empiezan los bostezos y la sensación de "cabeza pesada". En ese momento **los dos celulares vibran**:

> 🟡 CO₂ en 1100 ppm: conviene ventilar 5 minutos.

Abren la ventana, el semáforo de la app pasa a verde y llega:

> 🟢 Aire recuperado: CO₂ en 840 ppm.

En verano, la misma central **enciende el ventilador del living** cuando la temperatura pasa de 25 °C y lo apaga al llegar a 23 °C, pero **nunca dos veces en menos de 10 minutos**. Y desde el colectivo de vuelta a casa, cualquiera de los dos puede tocar "Encender" en el celular para prender la TV o el ventilador.

> ⚠️ **Sobre los aires acondicionados:** el transceptor infrarrojo elegido (**YS-IRTM**) solo habla el protocolo **NEC**, el de la mayoría de TVs, ventiladores, tiras LED y equipos de audio. Casi todos los aires split usan protocolos propios que este módulo **no puede aprender ni emitir**. La Fase 1 te enseña a comprobar en 2 minutos qué equipos de tu casa son compatibles.

Concretamente, el sistema terminado:

| Capacidad | Cómo la resuelve |
| :--- | :--- |
| Mide CO₂ real (NDIR), temperatura y humedad | Sensor **SCD40** sobre I²C en un **Arduino** |
| Aprende botones de controles remotos **NEC** | Transceptor serie **YS-IRTM** + modo aprendizaje |
| Opera esos equipos a distancia | El mismo **YS-IRTM** emite el código guardado |
| Avisa a ambos celulares | **Bot de Telegram**, con histéresis y cooldown |
| Automatiza el clima sin ciclos cortos | Reglas Verano/Invierno con **banda muerta** y **tiempo mínimo entre ciclos** |
| Mide otros ambientes | Puente **LoRa 915 MHz** opcional (tus nodos actuales) |
| Se usa desde cualquier celular, también fuera de casa | **PWA** + **Tailscale** o **Cloudflare Tunnel**, sin abrir puertos |
| Solo entran ustedes dos | **Google OAuth 2.0** + lista blanca de emails |

## 0.2 Arquitectura global

```mermaid
flowchart LR
    subgraph HOGAR["🏠 Departamento"]
        direction LR
        subgraph NODO["Nodo sensor/actuador (100 % Arduino)"]
            SCD["SCD40<br/>CO₂ · T · HR"] -- I²C --> ARD["Arduino Uno / Nano / Mega"]
            ARD <-- "UART 9600" --> YS["YS-IRTM<br/>transceptor IR (NEC)"]
            LORA["Módulo LoRa 915 MHz<br/>(opcional)"] -- SPI --> ARD
        end
        REMOTOS["Nodos LoRa existentes<br/>(dormitorio, estudio)"] -. "915 MHz" .-> LORA
        ARD == "USB Serial<br/>NDJSON 115200" ==> BE["Backend Python<br/>FastAPI + asyncio"]
        BE <--> DB[("SQLite<br/>historial y config")]
        YS -. "infrarrojo NEC" .-> AA["📺 TV · 🌀 ventilador<br/>💡 tiras LED · 🔊 audio"]
    end
    BE <== "HTTPS + WebSocket<br/>(Tailscale / Cloudflare Tunnel)" ==> FE["📱 Frontend web PWA<br/>celulares y PC"]
    BE -- "HTTPS saliente" --> TG["Telegram Bot API"]
    TG --> FE
    FE -- "Login" --> GO["Google OAuth 2.0"]
```

Leé el diagrama de izquierda a derecha y vas a ver la **regla de oro** del proyecto:

> **Los celulares nunca hablan con el Arduino.** Hablan con el backend, y el backend es el único que habla con el Arduino.

🔧 **Nota de ingeniería — ¿por qué un Arduino "tonto" y un backend "inteligente"?**
Un Arduino Uno tiene 2 KB de RAM: no le alcanza para guardar historial, ni para TLS, ni para atender a dos celulares a la vez. Pero es **excelente** en lo que una PC hace mal: hablar con módulos electrónicos simples (I²C, UART a 5 V, SPI) y atenderlos en tiempo real sin un sistema operativo que lo interrumpa. Dividimos el trabajo según las fortalezas de cada uno: el Arduino es un **periférico de tiempo real** con un contrato de mensajes simple; la PC tiene la memoria, la base de datos, la seguridad y las reglas de negocio. Además, si mañana cambiás el Arduino de lugar o de modelo, ninguna regla de negocio se toca.

## 0.3 Mapa de fases

El proyecto está pensado para varios meses de fines de semana, con algo que funciona al final de cada etapa. Nunca vas a pasar tres semanas escribiendo código sin ver un resultado.

```mermaid
flowchart TD
    F0["Sección 0<br/>Visión y plan"] --> F1["Fase 1 · Hardware<br/>Armado y cableado"]
    F1 --> F2["Fase 2 · Firmware + Consola<br/>MVP en la terminal"]
    F2 --> F3["Fase 3 · Arquitectura<br/>Clean Architecture"]
    F3 --> F4["Fase 4 · Backend Python<br/>API + alertas + reglas"]
    F4 --> F5["Fase 5 · Frontend web<br/>PWA en los celulares"]
    F5 --> F6["Fase 6 · Producción<br/>Seguridad, acceso remoto, 24/7"]
    F2 -. "el contrato NDJSON<br/>es la base de todo" .-> F4
    F4 -. "la API REST + WS<br/>es la base de la UI" .-> F5
```

| Fase | Objetivo | Resultado visible | Depende de | Tiempo estimado |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Montar y cablear el hardware sin dudas eléctricas | El Monitor Serie muestra el código NEC del control de la TV | — | 1 fin de semana |
| 2 | Firmware + consola Python | Leés el CO₂ en la terminal y apagás el aire desde la PC | 1 | 1–2 fines de semana |
| 3 | Diseñar la arquitectura | Árbol de carpetas y diagrama de capas claros | 2 | 1 tarde |
| 4 | Backend completo | Las alertas llegan a Telegram; la API responde | 2, 3 | 3–4 fines de semana |
| 5 | Frontend PWA | La app en la pantalla de inicio de ambos celulares | 4 | 3–4 fines de semana |
| 6 | Producción | Funciona 24/7, desde la calle, con login de Google | 5 | 1–2 fines de semana |

🔧 **Nota de ingeniería — ¿por qué una consola antes de la web?**
Si construís la web directamente y "la TV no responde", ¿de quién es la culpa? ¿Del YS-IRTM, del cableado TX/RX, del firmware, del parser serie, del backend, del WebSocket o del botón de React? Con la consola de la Fase 2 eliminás seis sospechosos de golpe: si la consola apaga la TV, **el hardware y el firmware están bien**, y cualquier problema posterior es de software de alto nivel. Es el mismo principio que medir con el multímetro por tramos.

🏆 **Hito desbloqueado — Sección 0:** podés explicarle a tu pareja, en un minuto y con el diagrama de arriba, qué va a hacer el sistema y por qué los celulares nunca se conectan al Arduino.

🚀 **Desafío opcional:** anotá en una hoja qué tres equipos IR de la casa te gustaría controlar y qué "molestias de aire" notan hoy (dolor de cabeza a la mañana, ventanas empañadas). Al final del proyecto, vas a poder comparar con datos reales.

✅ **Checklist de pruebas — Sección 0**

- [ ] Entiendo el rol de cada bloque del diagrama de arquitectura.
- [ ] Sé qué fase viene después y qué la desbloquea.
- [ ] Tengo una PC (Windows o Linux) que puede quedar encendida, o planeo migrar a una Raspberry Pi más adelante.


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

**`firmware/central_confort/config.h`**

```cpp
// =============================================================================
//  config.h — Configuración central del firmware "Central de Confort"
//  Todo lo que depende del cableado o de la placa vive acá: si cambiás un pin,
//  lo cambiás en un solo lugar.
// =============================================================================
#pragma once

#include <Arduino.h>

// ----------------------------------------------------------------------------
//  Versión del firmware (se informa en el mensaje "hello")
// ----------------------------------------------------------------------------
#define FIRMWARE_VERSION "2.0.0"
#define IR_MODULE_NAME "YS-IRTM"

// ----------------------------------------------------------------------------
//  Transceptor infrarrojo serie YS-IRTM (UART TTL 5 V, 9600 8N1, protocolo NEC)
//
//  Cableado cruzado: TXD del módulo → RX del Arduino, RXD del módulo → TX.
//
//   Placa       UART usada           RX (← TXD módulo)   TX (→ RXD módulo)
//   Uno/Nano    AltSoftSerial        D8 (fijo)            D9 (fijo)
//   Mega 2560   Serial1 (hardware)   19 (RX1)             18 (TX1)
//
//  AltSoftSerial usa el Timer1 y fija los pines 8/9 (además, el pin 10 pierde
//  su PWM, aunque sigue sirviendo como salida digital, p. ej. el NSS del LoRa).
// ----------------------------------------------------------------------------
constexpr unsigned long IR_MODULE_BAUD = 9600;   // valor de fábrica del YS-IRTM
constexpr uint8_t IR_MODULE_ADDRESS = 0xA1;      // dirección de fábrica (0xFA = universal)
constexpr uint8_t IR_CMD_TRANSMIT = 0xF1;        // "emitir código NEC"; el módulo responde 0xF1
constexpr uint8_t NEC_CODE_BYTES = 3;            // dirección alta, dirección baja, comando

// Algunos clones no devuelven el byte de confirmación 0xF1. Si el tuyo es uno
// de ellos, poné false: el firmware informará "ack" sin esperar confirmación.
constexpr bool IR_REQUIRE_MODULE_ACK = true;

#if defined(__AVR_ATmega2560__) || defined(__AVR_ATmega1280__)
#define BOARD_NAME "mega"
#define IR_USE_HARDWARE_SERIAL1 1
#else
#if defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328__)
#define BOARD_NAME "uno"  // también Nano (mismo microcontrolador)
#else
#define BOARD_NAME "avr"
#endif
#define IR_USE_HARDWARE_SERIAL1 0
#endif

// ----------------------------------------------------------------------------
//  Tiempos
// ----------------------------------------------------------------------------
constexpr unsigned long SERIAL_BAUD = 115200;          // enlace USB con la PC
constexpr unsigned long SENSOR_POLL_MS = 1000;         // cada cuánto preguntamos "¿hay dato?"
constexpr unsigned long SENSOR_RETRY_MS = 10000;       // reintento si el SCD40 no responde
constexpr unsigned long IR_LEARN_TIMEOUT_MS = 15000;   // ventana para presionar el control
constexpr unsigned long IR_ACK_TIMEOUT_MS = 500;       // espera del 0xF1 tras emitir
constexpr unsigned long IR_FRAME_GAP_MS = 30;          // silencio que separa dos códigos recibidos
constexpr unsigned long IR_IGNORE_AFTER_SEND_MS = 300; // descarta el "eco" propio y las repeticiones

// ----------------------------------------------------------------------------
//  Puente LoRa (opcional). Descomentá la línea para compilar el soporte.
//  Requiere la librería "LoRa" (Sandeep Mistry) y un módulo SX1276/RFM95
//  alimentado a 3,3 V con conversor de nivel lógico (ver Fase 1).
//  Nota: RESET pasa a D7 porque D9 lo usa AltSoftSerial (TX hacia el YS-IRTM).
// ----------------------------------------------------------------------------
// #define ENABLE_LORA

#if defined(ENABLE_LORA)
constexpr long LORA_FREQUENCY_HZ = 915E6;
constexpr uint8_t PIN_LORA_NSS = 10;
constexpr uint8_t PIN_LORA_RESET = 7;
constexpr uint8_t PIN_LORA_DIO0 = 2;
constexpr long LORA_SPI_FREQUENCY_HZ = 1E6;  // 1 MHz: margen para el conversor de nivel
constexpr uint8_t LORA_SYNC_WORD = 0x12;      // red privada (default de la librería): debe coincidir con tus nodos
#endif
```

### `CommandParser.h`

**`firmware/central_confort/CommandParser.h`**

```cpp
// =============================================================================
//  CommandParser.h — Parser JSON "en streaming" para los comandos PC → Arduino
//
//  Procesa carácter por carácter, sin guardar la línea completa ni crear un
//  documento JSON en memoria (útil en los 2 KB de SRAM de un Uno). Extrae solo
//  lo que el contrato necesita: "cmd", "id" y el arreglo "code" (bytes NEC).
//
//  Formato soportado (subconjunto de JSON suficiente para nuestro contrato):
//    {"cmd":"ir_send","id":7,"code":[0,255,69]}
// =============================================================================
#pragma once

#include <Arduino.h>

class CommandParser {
 public:
  static constexpr uint8_t MAX_CODE_BYTES = 8;  // el contrato usa 3; margen para el futuro

  CommandParser();

  // Procesa un carácter. Devuelve true cuando se completó una línea con un
  // objeto JSON: en ese momento se pueden consultar los getters. Luego llamar
  // a reset() antes de seguir alimentando caracteres.
  bool feed(char character);
  void reset();

  const char* command() const { return command_; }
  bool hasId() const { return hasId_; }
  long id() const { return id_; }
  const uint8_t* code() const { return code_; }
  uint8_t codeLength() const { return codeLength_; }
  bool codeInvalid() const { return codeInvalid_; }  // algún valor fuera de 0..255 o sobran bytes
  bool malformed() const { return malformed_; }
  // true si estamos a mitad de una línea (ya llegó '{' pero no '\n').
  bool lineInProgress() const { return sawObject_; }

 private:
  static constexpr uint8_t KEY_SIZE = 12;
  static constexpr uint8_t TEXT_SIZE = 24;

  void appendTextChar(char character);
  void finishString();
  void finishNumber();

  char key_[KEY_SIZE];
  char text_[TEXT_SIZE];
  char command_[TEXT_SIZE];
  uint8_t textLength_;

  int8_t objectDepth_;
  int8_t arrayDepth_;
  bool sawObject_;
  bool expectKey_;
  bool inString_;
  bool escapeNext_;
  bool inNumber_;
  bool inFraction_;
  bool negative_;
  bool inCodeArray_;
  uint32_t number_;

  bool hasId_;
  long id_;
  uint8_t code_[MAX_CODE_BYTES];
  uint8_t codeLength_;
  bool codeInvalid_;
  bool malformed_;
};
```

🔧 **Nota de ingeniería — un parser que no guarda la línea.** ArduinoJson funcionaría (un `ir_send` NEC ocupa ~45 caracteres), pero necesita reservar un documento en RAM y suma ~6 KB de flash. Este parser es una pequeña **máquina de estados**: mira un carácter, actualiza su estado (¿estoy en una clave? ¿en un número? ¿dentro de `code`?) y, cuando termina un número dentro de `code`, lo valida (0..255) y lo guarda. Memoria usada: ~70 bytes, sin importar el largo de la línea. Además, si se pierden bytes y llega una línea cortada, se **resincroniza** sola en la siguiente `{`.

### `CommandParser.cpp`

**`firmware/central_confort/CommandParser.cpp`**

```cpp
// =============================================================================
//  CommandParser.cpp — Implementación del parser en streaming
// =============================================================================
#include "CommandParser.h"

#include <string.h>

CommandParser::CommandParser() {
  reset();
}

void CommandParser::reset() {
  key_[0] = '\0';
  text_[0] = '\0';
  command_[0] = '\0';
  textLength_ = 0;
  objectDepth_ = 0;
  arrayDepth_ = 0;
  sawObject_ = false;
  expectKey_ = false;
  inString_ = false;
  escapeNext_ = false;
  inNumber_ = false;
  inFraction_ = false;
  negative_ = false;
  inCodeArray_ = false;
  number_ = 0;
  hasId_ = false;
  id_ = 0;
  codeLength_ = 0;
  codeInvalid_ = false;
  malformed_ = false;
}

bool CommandParser::feed(char character) {
  if (character == '\r') {
    return false;
  }

  // ---- Fin de línea: el comando está completo ------------------------------
  if (character == '\n') {
    if (inNumber_) {
      finishNumber();
    }
    if (!sawObject_) {
      reset();  // línea vacía o basura sin '{': la ignoramos en silencio
      return false;
    }
    if (inString_ || objectDepth_ != 0 || arrayDepth_ != 0) {
      malformed_ = true;
    }
    return true;
  }

  // ---- Dentro de un string -------------------------------------------------
  if (inString_) {
    if (escapeNext_) {
      escapeNext_ = false;
      appendTextChar(character);
    } else if (character == '\\') {
      escapeNext_ = true;
    } else if (character == '"') {
      inString_ = false;
      finishString();
    } else {
      appendTextChar(character);
    }
    return false;
  }

  // ---- Dentro de un número -------------------------------------------------
  if (inNumber_) {
    if (character >= '0' && character <= '9') {
      if (!inFraction_ && number_ < 1000000UL) {
        number_ = number_ * 10 + static_cast<uint32_t>(character - '0');
      }
      return false;
    }
    if (character == '.') {
      inFraction_ = true;  // ignoramos decimales: id y bytes son enteros
      return false;
    }
    finishNumber();  // cualquier otro carácter cierra el número y se procesa abajo
  }

  // ---- Estructura JSON -----------------------------------------------------
  switch (character) {
    case '{':
      // El contrato no usa objetos anidados: un '{' a mitad de un objeto significa
      // que la línea anterior se cortó (se perdieron bytes). Resincronizamos.
      if (objectDepth_ > 0) {
        reset();
      }
      objectDepth_++;
      sawObject_ = true;
      expectKey_ = true;
      break;
    case '}':
      objectDepth_--;
      expectKey_ = false;
      break;
    case '[':
      arrayDepth_++;
      if (objectDepth_ == 1 && arrayDepth_ == 1 && strcmp(key_, "code") == 0) {
        inCodeArray_ = true;
      }
      break;
    case ']':
      arrayDepth_--;
      if (arrayDepth_ <= 0) {
        arrayDepth_ = 0;
        inCodeArray_ = false;
      }
      break;
    case ',':
      if (arrayDepth_ == 0) {
        expectKey_ = true;
      }
      break;
    case ':':
      expectKey_ = false;
      break;
    case '"':
      inString_ = true;
      textLength_ = 0;
      text_[0] = '\0';
      break;
    case ' ':
    case '\t':
      break;
    default:
      if ((character >= '0' && character <= '9') || character == '-') {
        inNumber_ = true;
        inFraction_ = false;
        negative_ = (character == '-');
        number_ = negative_ ? 0 : static_cast<uint32_t>(character - '0');
      }
      // Literales true/false/null: no los usamos, se ignoran.
      break;
  }
  return false;
}

void CommandParser::appendTextChar(char character) {
  if (textLength_ < TEXT_SIZE - 1) {
    text_[textLength_++] = character;
    text_[textLength_] = '\0';
  }
}

void CommandParser::finishString() {
  if (expectKey_) {
    strncpy(key_, text_, KEY_SIZE - 1);
    key_[KEY_SIZE - 1] = '\0';
    expectKey_ = false;
    return;
  }
  if (objectDepth_ == 1 && arrayDepth_ == 0 && strcmp(key_, "cmd") == 0) {
    strncpy(command_, text_, TEXT_SIZE - 1);
    command_[TEXT_SIZE - 1] = '\0';
  }
}

void CommandParser::finishNumber() {
  inNumber_ = false;
  if (inCodeArray_) {
    // Cada elemento de "code" debe ser un byte (0..255) y no puede sobrar ninguno.
    if (negative_ || number_ > 255 || codeLength_ >= MAX_CODE_BYTES) {
      codeInvalid_ = true;
      return;
    }
    code_[codeLength_++] = static_cast<uint8_t>(number_);
    return;
  }
  if (objectDepth_ != 1 || arrayDepth_ != 0) {
    return;
  }
  if (strcmp(key_, "id") == 0) {
    id_ = negative_ ? -static_cast<long>(number_) : static_cast<long>(number_);
    hasId_ = true;
  }
}
```

### `central_confort.ino`

**`firmware/central_confort/central_confort.ino`**

```cpp
// =============================================================================
//  Central de Confort y Salud Ambiental — Firmware v2.0.0
//  Placas: Arduino Uno / Nano / Mega 2560 (100 % Arduino, sin Wi-Fi)
//  Infrarrojo: transceptor serie YS-IRTM (protocolo NEC, UART 9600 baudios)
//
//  Responsabilidades (y nada más):
//    1. Leer CO2 / temperatura / humedad del SCD40 y publicarlos.
//    2. Aprender códigos NEC: el YS-IRTM decodifica el control y nos manda 3 bytes.
//    3. Emitir códigos NEC: le pedimos al YS-IRTM "A1 F1 xx yy zz".
//    4. (Opcional) Reenviar telemetría de nodos LoRa.
//
//  Contrato serie con la PC: NDJSON a 115200 baudios (un objeto JSON por línea).
//    Arduino → PC : hello | telemetry | ir_captured | ack | err
//    PC → Arduino : ping | ir_learn_start | ir_learn_cancel | ir_send
//  La lógica "inteligente" (alertas, reglas, horarios) vive en el backend.
// =============================================================================
#include "config.h"

#include <Wire.h>
#include <SensirionI2cScd4x.h>

#if !IR_USE_HARDWARE_SERIAL1
#include <AltSoftSerial.h>  // UART por Timer1: RX = D8, TX = D9 (fijos)
#endif

#include "CommandParser.h"

#if defined(ENABLE_LORA)
#include <SPI.h>
#include <LoRa.h>
#endif

// -----------------------------------------------------------------------------
//  Estado global
// -----------------------------------------------------------------------------
SensirionI2cScd4x scd4x;
bool sensorReady = false;
unsigned long lastSensorPollMs = 0;
unsigned long lastSensorRetryMs = 0;

#if IR_USE_HARDWARE_SERIAL1
HardwareSerial& irModule = Serial1;  // Mega: UART por hardware (pines 18/19)
#else
AltSoftSerial irModule;              // Uno/Nano: segundo UART sin bloquear interrupciones
#endif

CommandParser parser;

// Recepción de bytes desde el YS-IRTM (cada código NEC llega como 3 bytes seguidos).
uint8_t irRxBuffer[NEC_CODE_BYTES];
uint8_t irRxCount = 0;
unsigned long irLastByteMs = 0;
unsigned long irIgnoreUntilMs = 0;

bool learning = false;
unsigned long learnDeadlineMs = 0;
bool learnHasId = false;
long learnRequestId = 0;

#if defined(ENABLE_LORA)
bool loraReady = false;
#endif

// -----------------------------------------------------------------------------
//  Emisión de mensajes (Arduino → PC)
//  Se escribe con Serial.print directo: sin String ni buffers intermedios.
// -----------------------------------------------------------------------------
void printIdField(bool hasId, long id) {
  if (hasId) {
    Serial.print(F(",\"id\":"));
    Serial.print(id);
  }
}


void sendHello() {
  Serial.println(F("{\"type\":\"hello\",\"fw\":\"" FIRMWARE_VERSION "\",\"board\":\"" BOARD_NAME
                   "\",\"ir\":\"" IR_MODULE_NAME "\"}"));
}

void sendAck(const char* command, bool hasId, long id) {
  Serial.print(F("{\"type\":\"ack\",\"cmd\":\""));
  Serial.print(command);
  Serial.print('"');
  printIdField(hasId, id);
  Serial.println('}');
}

// "command" puede ser nullptr para errores no asociados a un comando.
void sendError(const char* command, bool hasId, long id, const __FlashStringHelper* code,
               const __FlashStringHelper* detail) {
  Serial.print(F("{\"type\":\"err\""));
  if (command != nullptr && command[0] != '\0') {
    Serial.print(F(",\"cmd\":\""));
    Serial.print(command);
    Serial.print('"');
  }
  printIdField(hasId, id);
  Serial.print(F(",\"code\":\""));
  Serial.print(code);
  Serial.print(F("\",\"detail\":\""));
  Serial.print(detail);
  Serial.println(F("\"}"));
}

void sendTelemetry(uint16_t co2, float temperature, float humidity) {
  Serial.print(F("{\"type\":\"telemetry\",\"co2\":"));
  Serial.print(co2);
  Serial.print(F(",\"temp\":"));
  Serial.print(temperature, 1);
  Serial.print(F(",\"hum\":"));
  Serial.print(humidity, 1);
  Serial.println('}');
}

// -----------------------------------------------------------------------------
//  Sensor SCD40
// -----------------------------------------------------------------------------
void initSensor() {
  Wire.begin();
  scd4x.begin(Wire, SCD40_I2C_ADDR_62);
  delay(30);
  scd4x.wakeUp();                   // puede fallar si ya estaba despierto: es normal
  scd4x.stopPeriodicMeasurement();  // estado conocido tras un reset del Arduino
  scd4x.reinit();

  int16_t error = scd4x.startPeriodicMeasurement();  // un dato nuevo cada ~5 s
  sensorReady = (error == 0);
  if (!sensorReady) {
    sendError(nullptr, false, 0, F("sensor_error"), F("SCD40 no responde: revisar SDA/SCL/VCC/GND"));
  }
}

void pollSensor(unsigned long nowMs) {
  if (!sensorReady) {
    if (nowMs - lastSensorRetryMs >= SENSOR_RETRY_MS) {
      lastSensorRetryMs = nowMs;
      initSensor();
    }
    return;
  }
  if (nowMs - lastSensorPollMs < SENSOR_POLL_MS) {
    return;
  }
  lastSensorPollMs = nowMs;

  bool dataReady = false;
  if (scd4x.getDataReadyStatus(dataReady) != 0) {
    sensorReady = false;
    lastSensorRetryMs = nowMs;
    sendError(nullptr, false, 0, F("sensor_error"), F("Fallo I2C al consultar el SCD40"));
    return;
  }
  if (!dataReady) {
    return;
  }

  uint16_t co2 = 0;
  float temperature = 0.0f;
  float humidity = 0.0f;
  if (scd4x.readMeasurement(co2, temperature, humidity) != 0) {
    sendError(nullptr, false, 0, F("sensor_error"), F("Lectura invalida del SCD40"));
    return;
  }
  if (co2 == 0) {
    return;  // el primer dato tras el arranque puede venir en 0: se descarta
  }
  sendTelemetry(co2, temperature, humidity);
}

// -----------------------------------------------------------------------------
//  Infrarrojo (YS-IRTM): recepción y aprendizaje
//
//  El módulo decodifica NEC por su cuenta y, por cada botón recibido, escribe
//  3 bytes en su TXD: dirección alta, dirección baja y comando. No hay
//  separador: delimitamos cada código por cantidad (3) y por silencio (30 ms).
//  Mientras NO estamos aprendiendo, esos bytes se leen y se descartan.
// -----------------------------------------------------------------------------
void printHexByte(uint8_t value) {
  const char digits[] = "0123456789ABCDEF";
  Serial.print(digits[value >> 4]);
  Serial.print(digits[value & 0x0F]);
}

void emitCapturedCode(const uint8_t* code) {
  Serial.print(F("{\"type\":\"ir_captured\",\"protocol\":\"NEC\""));
  printIdField(learnHasId, learnRequestId);
  Serial.print(F(",\"code\":["));
  for (uint8_t index = 0; index < NEC_CODE_BYTES; index++) {
    if (index > 0) {
      Serial.print(',');
    }
    Serial.print(code[index]);
  }
  Serial.print(F("],\"hex\":\""));
  for (uint8_t index = 0; index < NEC_CODE_BYTES; index++) {
    if (index > 0) {
      Serial.print(' ');
    }
    printHexByte(code[index]);
  }
  Serial.println(F("\"}"));
}

void startLearning(bool hasId, long id) {
  learning = true;
  learnHasId = hasId;
  learnRequestId = id;
  learnDeadlineMs = millis() + IR_LEARN_TIMEOUT_MS;
  irRxCount = 0;  // descartamos restos de códigos anteriores
  sendAck("ir_learn_start", hasId, id);
}

void stopLearning() {
  learning = false;
}

void onIrCodeReceived(const uint8_t* code) {
  if (!learning || static_cast<long>(millis() - irIgnoreUntilMs) < 0) {
    return;  // nadie lo pidió, o es el eco de nuestra propia emisión
  }
  emitCapturedCode(code);
  stopLearning();
}

void pollIrModule(unsigned long nowMs) {
  // Si pasó demasiado tiempo desde el último byte, el código anterior quedó
  // incompleto (ruido o byte perdido): empezamos de nuevo.
  if (irRxCount > 0 && nowMs - irLastByteMs > IR_FRAME_GAP_MS) {
    irRxCount = 0;
  }
  while (irModule.available() > 0) {
    irRxBuffer[irRxCount++] = static_cast<uint8_t>(irModule.read());
    irLastByteMs = nowMs;
    if (irRxCount == NEC_CODE_BYTES) {
      onIrCodeReceived(irRxBuffer);
      irRxCount = 0;
    }
  }
}

void pollLearningTimeout(unsigned long nowMs) {
  if (learning && static_cast<long>(nowMs - learnDeadlineMs) >= 0) {
    stopLearning();
    sendError("ir_learn_start", learnHasId, learnRequestId, F("ir_timeout"),
              F("No se recibio ningun codigo NEC a tiempo"));
  }
}

// -----------------------------------------------------------------------------
//  Infrarrojo (YS-IRTM): emisión
//  Trama hacia el módulo: [dirección A1] [F1 = emitir] [byte 1] [byte 2] [byte 3]
//  El módulo agrega el byte de comando invertido de NEC y responde 0xF1.
// -----------------------------------------------------------------------------
bool transmitNec(const uint8_t* code) {
  irRxCount = 0;
  while (irModule.available() > 0) {
    irModule.read();  // limpiamos restos antes de esperar la confirmación
  }
  const uint8_t frame[5] = {IR_MODULE_ADDRESS, IR_CMD_TRANSMIT, code[0], code[1], code[2]};
  irModule.write(frame, sizeof(frame));
  if (!IR_REQUIRE_MODULE_ACK) {
    return true;
  }
  const unsigned long startMs = millis();
  while (millis() - startMs < IR_ACK_TIMEOUT_MS) {
    if (irModule.available() > 0 && irModule.read() == IR_CMD_TRANSMIT) {
      return true;
    }
  }
  return false;
}

void handleIrSend() {
  const char* command = parser.command();
  if (parser.codeInvalid() || parser.codeLength() != NEC_CODE_BYTES) {
    sendError(command, parser.hasId(), parser.id(), F("bad_code"),
              F("code debe ser [addr_hi, addr_lo, cmd] con valores 0..255"));
    return;
  }
  const bool sent = transmitNec(parser.code());
  // El receptor del propio módulo puede "escucharse": ignoramos lo que llegue enseguida.
  irIgnoreUntilMs = millis() + IR_IGNORE_AFTER_SEND_MS;
  if (sent) {
    sendAck(command, parser.hasId(), parser.id());
  } else {
    sendError(command, parser.hasId(), parser.id(), F("ir_module_timeout"),
              F("El YS-IRTM no confirmo: revisar TXD/RXD cruzados, 5V y GND"));
  }
}

// -----------------------------------------------------------------------------
//  Despacho de comandos (PC → Arduino)
// -----------------------------------------------------------------------------
void dispatchCommand() {
  const char* command = parser.command();

  if (parser.malformed() || command[0] == '\0') {
    sendError(command, parser.hasId(), parser.id(), F("bad_json"), F("Linea JSON invalida o sin cmd"));
    return;
  }
  if (strcmp(command, "ping") == 0) {
    sendAck(command, parser.hasId(), parser.id());
  } else if (strcmp(command, "ir_learn_start") == 0) {
    startLearning(parser.hasId(), parser.id());
  } else if (strcmp(command, "ir_learn_cancel") == 0) {
    stopLearning();
    sendAck(command, parser.hasId(), parser.id());
  } else if (strcmp(command, "ir_send") == 0) {
    handleIrSend();
  } else {
    sendError(command, parser.hasId(), parser.id(), F("unknown_cmd"), F("Comando desconocido"));
  }
}

void pollSerial() {
  while (Serial.available() > 0) {
    const char character = static_cast<char>(Serial.read());
    if (parser.feed(character)) {
      dispatchCommand();
      parser.reset();
    }
  }
}


// -----------------------------------------------------------------------------
//  Puente LoRa opcional
//  Paquete de texto esperado desde cada nodo:  N=dormitorio;T=21.4;H=55.2
//  Se reenvía como: {"type":"telemetry","node":"dormitorio","temp":21.4,"hum":55.2,"rssi":-87}
// -----------------------------------------------------------------------------
#if defined(ENABLE_LORA)
void initLora() {
  LoRa.setPins(PIN_LORA_NSS, PIN_LORA_RESET, PIN_LORA_DIO0);
  LoRa.setSPIFrequency(LORA_SPI_FREQUENCY_HZ);
  loraReady = LoRa.begin(LORA_FREQUENCY_HZ);
  if (loraReady) {
    LoRa.setSyncWord(LORA_SYNC_WORD);
  } else {
    sendError(nullptr, false, 0, F("lora_error"), F("Modulo LoRa no detectado"));
  }
}

bool isSafeNodeChar(char character) {
  return (character >= 'a' && character <= 'z') || (character >= 'A' && character <= 'Z') ||
         (character >= '0' && character <= '9') || character == '_' || character == '-';
}

void pollLora() {
  if (!loraReady || LoRa.parsePacket() == 0) {
    return;
  }
  char packet[48];
  uint8_t length = 0;
  while (LoRa.available() && length < sizeof(packet) - 1) {
    packet[length++] = static_cast<char>(LoRa.read());
  }
  packet[length] = '\0';
  while (LoRa.available()) {
    LoRa.read();  // descartar excedente
  }

  char node[16] = "";
  char temperature[8] = "";
  char humidity[8] = "";
  char* context = nullptr;
  for (char* field = strtok_r(packet, ";", &context); field != nullptr; field = strtok_r(nullptr, ";", &context)) {
    if (field[0] == '\0' || field[1] != '=') {
      continue;
    }
    const char* value = field + 2;
    if (field[0] == 'N') {
      strncpy(node, value, sizeof(node) - 1);
      node[sizeof(node) - 1] = '\0';
    } else if (field[0] == 'T') {
      strncpy(temperature, value, sizeof(temperature) - 1);
      temperature[sizeof(temperature) - 1] = '\0';
    } else if (field[0] == 'H') {
      strncpy(humidity, value, sizeof(humidity) - 1);
      humidity[sizeof(humidity) - 1] = '\0';
    }
  }
  if (node[0] == '\0' || temperature[0] == '\0') {
    return;
  }
  for (uint8_t index = 0; node[index] != '\0'; index++) {
    if (!isSafeNodeChar(node[index])) {
      return;  // nombre con caracteres raros: no lo reenviamos (protege el JSON)
    }
  }
  const float temperatureValue = atof(temperature);
  Serial.print(F("{\"type\":\"telemetry\",\"node\":\""));
  Serial.print(node);
  Serial.print(F("\",\"temp\":"));
  Serial.print(temperatureValue, 1);
  if (humidity[0] != '\0') {
    Serial.print(F(",\"hum\":"));
    Serial.print(atof(humidity), 1);
  }
  Serial.print(F(",\"rssi\":"));
  Serial.print(LoRa.packetRssi());
  Serial.println('}');
}
#endif

// -----------------------------------------------------------------------------
//  setup / loop
// -----------------------------------------------------------------------------
void setup() {
  Serial.begin(SERIAL_BAUD);
  irModule.begin(IR_MODULE_BAUD);
  initSensor();
#if defined(ENABLE_LORA)
  initLora();
#endif
  sendHello();
}

void loop() {
  const unsigned long nowMs = millis();
  pollSerial();
  pollIrModule(nowMs);
  pollLearningTimeout(nowMs);
  // Mientras llega un comando no hacemos I2C: el buffer de recepción serie
  // del AVR es de solo 64 bytes y no queremos perder caracteres.
  if (!parser.lineInProgress()) {
    pollSensor(nowMs);
#if defined(ENABLE_LORA)
    pollLora();
#endif
  }
}
```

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

**`consola/consola.py`**

```python
#!/usr/bin/env python3
"""
Consola MVP — Central de Confort y Salud Ambiental (Fase 2).

Valida el hardware ANTES de construir la web:
  1. Ver lecturas en vivo de CO2, temperatura y humedad.
  2. Grabar un botón de un control remoto físico (protocolo NEC) en un JSON local.
  3. Re-emitir un botón guardado y comprobar que el equipo responde.

Uso:
  python consola.py --port COM3            (Windows)
  python consola.py --port /dev/ttyACM0    (Linux / Raspberry Pi)
  python consola.py --list                 (lista los puertos disponibles)

Dependencia única: pyserial  (pip install pyserial)
"""
from __future__ import annotations

import argparse
import itertools
import json
import queue
import sys
import threading
import time
from pathlib import Path
from typing import Any

import serial
from serial.tools import list_ports

BAUD_RATE = 115200
DEFAULT_BUTTONS_FILE = Path(__file__).with_name("botones.json")
LEARN_TIMEOUT_S = 20.0  # algo más que el timeout del firmware (15 s)
ACK_TIMEOUT_S = 5.0


class ArduinoLink:
    """Conexión NDJSON con el Arduino: un hilo lee líneas y las encola."""

    def __init__(self, port: str, baud_rate: int = BAUD_RATE) -> None:
        # Abrir el puerto reinicia el Arduino (DTR): esperamos el "hello".
        self._serial = serial.Serial(port, baud_rate, timeout=0.2)
        self._messages: queue.Queue[dict[str, Any]] = queue.Queue()
        self._ids = itertools.count(1)
        self._running = True
        self._write_lock = threading.Lock()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()
        self.hello: dict[str, Any] | None = None

    # ------------------------------------------------------------------ lectura
    def _read_loop(self) -> None:
        buffer = b""
        while self._running:
            try:
                chunk = self._serial.read(256)
            except serial.SerialException as exc:
                print(f"\n[!] Se perdió la conexión serie: {exc}")
                self._running = False
                return
            if not chunk:
                continue
            buffer += chunk
            while b"\n" in buffer:
                raw_line, buffer = buffer.split(b"\n", 1)
                line = raw_line.decode("utf-8", errors="replace").strip()
                if not line:
                    continue
                try:
                    message = json.loads(line)
                except json.JSONDecodeError:
                    print(f"\n[?] Línea no JSON ignorada: {line[:80]}")
                    continue
                if isinstance(message, dict):
                    self._messages.put(message)

    def wait_hello(self, timeout_s: float = 4.0) -> None:
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            message = self.next_message(timeout_s=0.3)
            if message and message.get("type") == "hello":
                self.hello = message
                return

    def next_message(self, timeout_s: float) -> dict[str, Any] | None:
        try:
            return self._messages.get(timeout=timeout_s)
        except queue.Empty:
            return None

    def drain(self) -> None:
        while not self._messages.empty():
            self._messages.get_nowait()

    # ---------------------------------------------------------------- escritura
    def send(self, command: str, **fields: Any) -> int:
        request_id = next(self._ids)
        payload = {"cmd": command, "id": request_id, **fields}
        line = json.dumps(payload, separators=(",", ":")) + "\n"
        with self._write_lock:
            self._serial.write(line.encode("ascii"))
            self._serial.flush()
        return request_id

    def wait_reply(self, request_id: int, accepted_types: set[str], timeout_s: float) -> dict[str, Any] | None:
        """Espera un mensaje con ese id; muestra la telemetría que llegue mientras tanto."""
        deadline = time.monotonic() + timeout_s
        while time.monotonic() < deadline:
            message = self.next_message(timeout_s=0.2)
            if message is None:
                continue
            if message.get("id") == request_id and message.get("type") in accepted_types | {"err"}:
                return message
        return None

    def close(self) -> None:
        self._running = False
        self._reader.join(timeout=1)
        self._serial.close()


# ---------------------------------------------------------------------- botones
def load_buttons(path: Path) -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def save_buttons(path: Path, buttons: dict[str, dict[str, Any]]) -> None:
    path.write_text(json.dumps(buttons, indent=2, ensure_ascii=False), encoding="utf-8")


def format_hex(code: list[int]) -> str:
    return " ".join(f"{byte:02X}" for byte in code)


# ------------------------------------------------------------------ indicadores
def co2_label(ppm: int) -> str:
    if ppm < 1000:
        return "🟢 Aire óptimo"
    if ppm < 1400:
        return "🟡 Conviene ventilar 5 minutos"
    return "🔴 ¡Ventilá ya!"


# ------------------------------------------------------------------------ menús
def show_live_readings(link: ArduinoLink) -> None:
    print("\nLecturas en vivo (el SCD40 entrega un dato cada ~5 s). Ctrl+C para volver.\n")
    link.drain()
    try:
        while True:
            message = link.next_message(timeout_s=1.0)
            if message is None:
                continue
            kind = message.get("type")
            stamp = time.strftime("%H:%M:%S")
            if kind == "telemetry" and "node" not in message:
                ppm = int(message["co2"])
                print(f"{stamp}  CO₂ {ppm:5d} ppm  |  {message['temp']:5.1f} °C  |  "
                      f"{message['hum']:5.1f} %HR  →  {co2_label(ppm)}")
            elif kind == "telemetry":
                humidity = message.get("hum")
                humidity_text = f"{humidity:5.1f} %HR" if humidity is not None else "   -- %HR"
                print(f"{stamp}  [LoRa {message['node']}] {message['temp']:5.1f} °C | "
                      f"{humidity_text} | RSSI {message.get('rssi')} dBm")
            elif kind == "err":
                print(f"{stamp}  [ERROR] {message.get('code')}: {message.get('detail')}")
    except KeyboardInterrupt:
        print()


def learn_button(link: ArduinoLink, buttons_file: Path) -> None:
    name = input("\nNombre del botón (ej. 'Aire Living - Frío 24'): ").strip()
    if not name:
        print("Nombre vacío: cancelado.")
        return
    link.drain()
    request_id = link.send("ir_learn_start")
    ack = link.wait_reply(request_id, {"ack"}, ACK_TIMEOUT_S)
    if ack is None or ack.get("type") != "ack":
        print(f"El Arduino no aceptó el modo aprendizaje: {ack}")
        return
    print("👉 Apuntá el control al módulo YS-IRTM (a 5–30 cm) y presioná el botón UNA vez.")
    reply = link.wait_reply(request_id, {"ir_captured"}, LEARN_TIMEOUT_S)
    if reply is None:
        print("No llegó respuesta del Arduino.")
        return
    if reply["type"] == "err":
        print(f"✗ {reply.get('code')}: {reply.get('detail')}")
        return

    code: list[int] = reply["code"]
    print(f"✓ ¡Código capturado! NEC {reply.get('hex') or format_hex(code)}")
    buttons = load_buttons(buttons_file)
    buttons[name] = {"protocol": "NEC", "code": code}
    save_buttons(buttons_file, buttons)
    print(f"  Guardado en {buttons_file.name}.")


def send_button(link: ArduinoLink, buttons_file: Path) -> None:
    buttons = load_buttons(buttons_file)
    if not buttons:
        print("\nTodavía no grabaste ningún botón (opción 2).")
        return
    names = list(buttons)
    print()
    for index, name in enumerate(names, start=1):
        print(f"  {index}. {name}  (NEC {format_hex(buttons[name]['code'])})")
    choice = input("¿Qué botón emitimos? ").strip()
    if not choice.isdigit() or not 1 <= int(choice) <= len(names):
        print("Opción inválida.")
        return
    button = buttons[names[int(choice) - 1]]
    link.drain()
    request_id = link.send("ir_send", code=button["code"])
    reply = link.wait_reply(request_id, {"ack"}, ACK_TIMEOUT_S)
    if reply and reply["type"] == "ack":
        print("✓ Señal emitida. ¿Respondió el equipo? (pitido, display, LED)")
    else:
        print(f"✗ Falló la emisión: {reply}")


def ping(link: ArduinoLink) -> None:
    started = time.perf_counter()
    request_id = link.send("ping")
    reply = link.wait_reply(request_id, {"ack"}, ACK_TIMEOUT_S)
    elapsed_ms = (time.perf_counter() - started) * 1000
    print(f"\nRespuesta: {reply}  ({elapsed_ms:.0f} ms)")


def main() -> int:
    parser = argparse.ArgumentParser(description="Consola de pruebas de la Central de Confort")
    parser.add_argument("--port", help="Puerto serie (COM3 o /dev/ttyACM0)")
    parser.add_argument("--list", action="store_true", help="Listar puertos serie y salir")
    parser.add_argument("--file", type=Path, default=DEFAULT_BUTTONS_FILE, help="JSON de botones")
    args = parser.parse_args()

    if args.list or not args.port:
        print("Puertos disponibles:")
        for port in list_ports.comports():
            print(f"  {port.device:15s} {port.description}")
        return 0 if args.list else 1

    link = ArduinoLink(args.port)
    link.wait_hello()
    if link.hello:
        print(f"Conectado: firmware {link.hello['fw']} en placa '{link.hello['board']}' "
              f"(infrarrojo: {link.hello.get('ir', '?')})")
    else:
        print("⚠ No llegó el saludo 'hello'. ¿Puerto correcto? ¿115200 baudios? Seguimos igual.")

    actions = {"1": show_live_readings, "4": ping}
    try:
        while True:
            print("\n=== Central de Confort — Consola MVP ===")
            print("  1. Ver lecturas en vivo")
            print("  2. Grabar un botón del control remoto")
            print("  3. Emitir un botón guardado")
            print("  4. Ping al Arduino")
            print("  0. Salir")
            option = input("> ").strip()
            if option == "0":
                break
            if option == "2":
                learn_button(link, args.file)
            elif option == "3":
                send_button(link, args.file)
            elif option in actions:
                actions[option](link)
            else:
                print("Opción inválida.")
    except (KeyboardInterrupt, EOFError):
        print()
    finally:
        link.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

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


---

# Fase 3 — Arquitectura de software (Clean Architecture)

> **Objetivo:** antes de escribir la app web, decidir **dónde vive cada cosa** y **quién puede depender de quién**. Una tarde de diseño acá te ahorra meses de "no puedo cambiar X sin romper Y".

## 3.1 El problema que resolvemos

Imaginá el código "rápido": una ruta de FastAPI que abre el puerto serie, lee el CO₂, hace un `INSERT` en SQLite, compara con 1 000 y llama a Telegram. Funciona. Ahora:

- Querés **probar la lógica de alertas** sin el Arduino enchufado → no podés: la lógica está mezclada con `pyserial`.
- Querés pasar del USB al **módulo Ethernet W5500** o a **MQTT** → tocás las rutas, las alertas, las reglas de clima.
- Querés migrar de SQLite a **PostgreSQL** → lo mismo.

Clean Architecture ordena el código en **anillos concéntricos** con una sola regla.

## 3.2 La Regla de Dependencia

> **Las dependencias del código fuente apuntan siempre hacia adentro.** Lo de adentro no sabe que existe lo de afuera.

```mermaid
flowchart TB
    subgraph EXT["🌐 Mundo exterior"]
        direction LR
        USB["Arduino (USB)"]
        SQL[("SQLite")]
        TGM["Telegram"]
        GGL["Google"]
        WEB["Navegador"]
    end
    subgraph PRES["presentation/ — FastAPI, WebSocket, Composition Root"]
        API["Routers REST"]
        WSR["/ws"]
        MAIN["main.py + container.py"]
    end
    subgraph INFRA["infrastructure/ — Adaptadores concretos"]
        ASA["ArduinoSerialAdapter"]
        REPO["Sqlite*Repository"]
        TNA["TelegramNotifierAdapter"]
        GAV["GoogleAuthVerifier"]
    end
    subgraph APP["application/ — Casos de uso + DTOs"]
        UC["ProcessTelemetry · EvaluateCO2Alerts<br/>EvaluateClimateAutomation · SendIRCommand<br/>StartIRLearning · SaveLearnedCommand"]
    end
    subgraph DOM["domain/ — Entidades, Value Objects, Puertos"]
        ENT["SensorReading · Appliance · RemoteCommand<br/>AlertRule · ClimateRule"]
        VO["CO2Level · TemperatureRange · IRSignal"]
        PORTS["ISerialGateway · IRepository<br/>INotifier · IAuthVerifier"]
    end
    WEB --> API & WSR
    API --> UC
    MAIN --> INFRA
    UC --> ENT & VO & PORTS
    ASA -. "implementa" .-> PORTS
    REPO -. "implementa" .-> PORTS
    TNA -. "implementa" .-> PORTS
    GAV -. "implementa" .-> PORTS
    ASA <--> USB
    REPO <--> SQL
    TNA --> TGM
    GAV --> GGL
```

| Capa | Conoce a | **No** conoce a | Ejemplo |
| :--- | :--- | :--- | :--- |
| `domain` | Nada (solo Python estándar) | FastAPI, SQLite, pyserial, httpx | `ClimateRule.decide()` |
| `application` | `domain` (+ Pydantic para los DTOs del contrato) | FastAPI, SQLite, pyserial | `EvaluateCO2Alerts` |
| `infrastructure` | `domain`, `application.dto` | FastAPI | `ArduinoSerialAdapter` |
| `presentation` | Todas | — | Routers, `container.py` |

## 3.3 Puertos y Adaptadores (inversión de dependencias)

¿Cómo hace un caso de uso de `application` para mandar un IR si **no puede importar** `pyserial`? Define lo que necesita como una **interfaz abstracta** (un *puerto*) en el dominio, y alguien de afuera la **implementa** (un *adaptador*):

```mermaid
classDiagram
    direction LR
    class ISerialGateway {
        <<interface>>
        +is_connected bool
        +learn_ir() IRSignal
        +send_ir(signal)
        +cancel_learning()
    }
    class SendIRCommand {
        -gateway: ISerialGateway
        +execute(command_id)
    }
    class ArduinoSerialAdapter {
        +send_ir(signal)
    }
    class SimulatedGateway {
        +send_ir(signal)
    }
    class FakeGateway {
        +sent: list
        +send_ir(signal)
    }
    SendIRCommand --> ISerialGateway : usa
    ArduinoSerialAdapter ..|> ISerialGateway : USB real
    SimulatedGateway ..|> ISerialGateway : desarrollo sin hardware
    FakeGateway ..|> ISerialGateway : tests
```

El caso de uso recibe *algo que cumple* `ISerialGateway`. En producción es el Arduino por USB; en desarrollo es un simulador; en los tests es un *fake* que anota lo que se le pidió. **El código del caso de uso es el mismo en los tres casos.**

🔧 **Nota de ingeniería — "cambiar mañana el USB por Ethernet/MQTT".** El día que quieras poner el nodo lejos de la PC con un **W5500**, escribís `infrastructure/hardware/ethernet_gateway.py` que implemente `ISerialGateway` (abrir un socket TCP en lugar de un puerto COM: ¡el mismo NDJSON!) y cambiás **una línea** en `container.py`. Lo mismo para PostgreSQL: nuevos `Postgres*Repository`, una línea en el contenedor. Ni las alertas, ni las reglas de clima, ni los tests se enteran.

## 3.4 El Composition Root

Si nadie de adentro conoce a los de afuera, ¿quién los conecta? Un único lugar en el borde exterior: el **Composition Root** (`presentation/container.py`). Es el único archivo que importa *todo* y arma el grafo de objetos:

```mermaid
flowchart LR
    S[".env → Settings"] --> C["build_container()"]
    C --> GW["gateway = ArduinoSerialAdapter<br/>o SimulatedGateway"]
    C --> DB["Database(SQLite)"]
    DB --> R["Sqlite*Repository"]
    C --> N["TelegramNotifierAdapter"]
    C --> H["ConnectionHub (WebSocket)"]
    GW & R & N & H --> UC["Casos de uso"]
    UC --> APPST["app.state.container"]
```

## 3.5 Árbol de directorios completo

### Backend

```text
backend/
├── .env.example                      # plantilla de configuración (copiar a .env)
├── pyproject.toml                    # config de pytest
├── requirements.txt / requirements-dev.txt
├── domain/                           # 🟢 Núcleo: Python puro
│   ├── exceptions.py                 # DomainError, HardwareError, AccessDeniedError
│   ├── entities/
│   │   ├── sensor_reading.py         # SensorReading
│   │   ├── appliance.py              # Appliance (equipo + último estado)
│   │   ├── remote_command.py         # RemoteCommand (botón aprendido)
│   │   ├── alert_rule.py             # AlertRule + AlertState
│   │   └── climate_rule.py           # ClimateRule (+ decide(): deadband y anti-short-cycling)
│   ├── value_objects/
│   │   ├── co2_level.py              # CO2Level + AirQuality
│   │   ├── temperature_range.py      # TemperatureRange (objetivo ± banda)
│   │   └── ir_signal.py              # IRSignal (código NEC: 3 bytes)
│   └── ports/
│       ├── serial_gateway.py         # ISerialGateway
│       ├── repositories.py           # IReadingRepository, IApplianceRepository, ...
│       └── services.py               # INotifier, IAuthVerifier, IClock, IEventPublisher
├── application/                      # 🔵 Casos de uso
│   ├── dto/
│   │   ├── serial_messages.py        # Contrato NDJSON 1:1 (Fase 2)
│   │   └── api_models.py             # DTOs REST/WebSocket (1:1 con el frontend)
│   └── use_cases/
│       ├── process_telemetry.py      # ProcessTelemetry
│       ├── evaluate_co2_alerts.py    # EvaluateCO2Alerts (histéresis + cooldown)
│       ├── evaluate_climate_automation.py
│       ├── send_ir_command.py        # SendIRCommand
│       └── ir_learning.py            # StartIRLearning, TestCapturedSignal, SaveLearnedCommand
├── infrastructure/                   # 🟠 Adaptadores
│   ├── config/settings.py, clock.py
│   ├── hardware/arduino_serial_adapter.py, simulated_gateway.py
│   ├── persistence/database.py, sqlite_repositories.py
│   ├── notifications/telegram_notifier.py
│   └── auth/google_auth_verifier.py, session_manager.py
├── presentation/                     # 🔴 Borde: HTTP, WebSocket, Composition Root
│   ├── main.py                       # create_app(), errores → HTTP, PWA estática
│   ├── container.py                  # Composition Root
│   ├── api/dependencies.py           # require_user (middleware de autenticación)
│   ├── api/routers/auth.py, telemetry.py, appliances.py, settings.py
│   └── websockets/connection_hub.py, routes.py
├── scripts/backup_db.py              # respaldo en caliente de SQLite (Fase 6)
└── tests/
    ├── fakes.py                      # Dobles de los puertos
    ├── test_evaluate_co2_alerts.py
    ├── test_evaluate_climate_automation.py
    ├── test_arduino_serial_adapter.py
    └── test_api_integration.py
```

### Frontend

```text
frontend/
├── index.html                        # etiquetas PWA para Android/iOS
├── package.json · tsconfig.json · vite.config.ts
├── public/
│   ├── manifest.webmanifest          # PWA
│   ├── sw.js                         # service worker mínimo
│   └── icons/                        # 192, 512, maskable, apple-touch, svg
├── scripts/generate_icons.py
└── src/
    ├── main.tsx
    ├── domain/                       # 🟢 Modelos e interfaces (sin React, sin fetch)
    │   ├── models.ts                 # Reading, Appliance, CapturedSignal... (1:1 con el backend)
    │   ├── airQuality.ts             # Reglas de presentación del semáforo
    │   └── ports.ts                  # TelemetryRepository, ApplianceRepository, LiveChannel...
    ├── application/                  # 🔵 Casos de uso del cliente (hooks)
    │   ├── services.tsx              # Composition Root del frontend
    │   ├── useAuth.tsx · useLiveData.tsx · useIrLearning.ts · useAsync.ts
    ├── infrastructure/               # 🟠 Adaptadores
    │   ├── httpClient.ts · apiRepositories.ts
    │   ├── webSocketChannel.ts       # reconexión con backoff
    │   └── googleIdentity.ts         # botón "Continuar con Google"
    └── presentation/                 # 🔴 React
        ├── App.tsx
        ├── pages/        LoginPage · DashboardPage · RemoteControlPage · IRSetupWizardPage · SettingsPage
        ├── components/   AirQualityLight · MetricCard · HistoryChart · Layout · Toast
        └── styles/global.css         # mobile-first
```

🔧 **Nota de ingeniería — ¿no es mucho para un proyecto hogareño?** Es una pregunta justa. La respuesta: el costo de Clean Architecture es **escribir interfaces** (unas 150 líneas en total); el beneficio es que los tests de las Fases 4 corren en 2 segundos **sin el Arduino conectado**, que podés desarrollar la web en la notebook con `SERIAL_PORT=simulator`, y que dentro de un año vas a encontrar cualquier cosa en 10 segundos porque cada archivo hace una sola cosa.

🏆 **Hito desbloqueado — Fase 3:** podés señalar en el árbol dónde iría el código para "mandar las alertas también por email" (respuesta: un `EmailNotifierAdapter` en `infrastructure/notifications/` que implemente `INotifier`, y una línea en `container.py`).

🚀 **Desafío opcional:** agregá a los tests una prueba de arquitectura que recorra `domain/` con `ast` y falle si algún archivo importa `fastapi`, `sqlite3`, `serial` o `httpx`. Así la regla de dependencia queda **custodiada automáticamente**.

✅ **Checklist de pruebas — Fase 3**

- [ ] Puedo explicar la regla de dependencia con un ejemplo propio.
- [ ] Sé qué es un puerto y qué es un adaptador, y nombro uno de cada uno del proyecto.
- [ ] Sé qué archivo cambiaría para pasar de USB a Ethernet (y cuál **no** cambiaría).
- [ ] Creé las carpetas `backend/` y `frontend/` con el árbol de arriba.


---

# Fase 4 — Backend en Python, paso a paso

> **Objetivo:** construir el corazón del sistema **de adentro hacia afuera**: primero el dominio (sin dependencias), después los casos de uso, después los adaptadores, y recién al final FastAPI. Al terminar, las alertas llegan a Telegram y la API está lista para la web.

**Stack:** Python **3.11+**, **FastAPI**, **Pydantic v2**, **SQLite** (módulo estándar `sqlite3`), **WebSockets**, **asyncio** para tareas de fondo, **pyserial**, **httpx**, **google-auth**, **PyJWT**, **pytest**.

```bash
cd backend
python -m venv ../.venv && source ../.venv/bin/activate    # Windows: ..\.venv\Scripts\activate
pip install -r requirements-dev.txt
```

**`backend/requirements.txt`**

```text
fastapi>=0.115
uvicorn[standard]>=0.30
pydantic>=2.7
pydantic-settings>=2.3
pyserial>=3.5
httpx>=0.27
google-auth>=2.30
requests>=2.32
PyJWT>=2.8
```

🔧 **Nota de ingeniería — ¿asyncio o APScheduler?** Nuestras tareas de fondo son dos: escuchar el puerto serie (continuo) y purgar historial viejo (cada 6 h). Ambas se resuelven con `asyncio.create_task` y un `while True: ... await asyncio.sleep(...)`: cero dependencias extra. Si en el futuro querés "encender el aire a las 18:30 de lunes a viernes", **APScheduler** (`AsyncIOScheduler`) se enchufa en el `lifespan` de `main.py` en 5 líneas.

---

## 4.1 Capa `domain/` — el núcleo sin dependencias

### Excepciones del dominio

**`backend/domain/exceptions.py`**

```python
"""Excepciones del dominio: describen problemas de negocio, no de frameworks."""


class DomainError(Exception):
    """Base de todos los errores del dominio."""


class InvalidValueError(DomainError):
    """Un valor viola una regla del dominio (ej. umbral de CO2 incoherente)."""


class NotFoundError(DomainError):
    """La entidad pedida no existe."""


class AccessDeniedError(DomainError):
    """La identidad no está autorizada a usar el sistema."""


class HardwareError(DomainError):
    """El dispositivo físico no pudo cumplir la orden.

    `code` replica los códigos del contrato serie (ir_timeout, ir_module_timeout,
    disconnected) para que el frontend pueda mostrar mensajes humanos.
    """

    def __init__(self, code: str, detail: str = "") -> None:
        super().__init__(f"{code}: {detail}" if detail else code)
        self.code = code
        self.detail = detail
```

### Value Objects

Un *Value Object* es un valor con reglas: **no puede existir en estado inválido**. Un `CO2Level(-5)` o un `IRSignal` con un byte de valor 300 explotan al construirse, así que el resto del código nunca tiene que volver a validar.

**`backend/domain/value_objects/co2_level.py`**

```python
"""Value Object CO2Level: una concentración de CO2 válida y su clasificación."""
from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from domain.exceptions import InvalidValueError

SCD40_MAX_PPM = 40_000  # rango de salida del sensor según la hoja de datos


class AirQuality(str, Enum):
    GOOD = "good"
    WARNING = "warning"
    CRITICAL = "critical"

    @property
    def severity(self) -> int:
        return {AirQuality.GOOD: 0, AirQuality.WARNING: 1, AirQuality.CRITICAL: 2}[self]


@dataclass(frozen=True)
class CO2Level:
    ppm: int

    def __post_init__(self) -> None:
        if not isinstance(self.ppm, int) or not 0 <= self.ppm <= SCD40_MAX_PPM:
            raise InvalidValueError(f"CO2 fuera de rango: {self.ppm!r} ppm")

    def classify(self, warning_ppm: int, critical_ppm: int) -> AirQuality:
        if self.ppm >= critical_ppm:
            return AirQuality.CRITICAL
        if self.ppm >= warning_ppm:
            return AirQuality.WARNING
        return AirQuality.GOOD
```

**`backend/domain/value_objects/temperature_range.py`**

```python
"""Value Object TemperatureRange: temperatura objetivo + banda muerta (deadband)."""
from __future__ import annotations

from dataclasses import dataclass

from domain.exceptions import InvalidValueError


@dataclass(frozen=True)
class TemperatureRange:
    target_celsius: float
    deadband_celsius: float

    def __post_init__(self) -> None:
        if not 10.0 <= self.target_celsius <= 32.0:
            raise InvalidValueError("La temperatura objetivo debe estar entre 10 y 32 °C")
        if not 0.2 <= self.deadband_celsius <= 5.0:
            raise InvalidValueError("La banda muerta debe estar entre 0,2 y 5 °C")

    @property
    def lower_celsius(self) -> float:
        return self.target_celsius - self.deadband_celsius

    @property
    def upper_celsius(self) -> float:
        return self.target_celsius + self.deadband_celsius

    def is_above(self, temperature_celsius: float) -> bool:
        return temperature_celsius >= self.upper_celsius

    def is_below(self, temperature_celsius: float) -> bool:
        return temperature_celsius <= self.lower_celsius
```

**`backend/domain/value_objects/ir_signal.py`**

```python
"""Value Object IRSignal: un código infrarrojo NEC tal como lo maneja el YS-IRTM.

El transceptor YS-IRTM trabaja con 3 bytes "útiles" del protocolo NEC:
  * address_high y address_low: identifican al equipo (marca/modelo),
  * command: identifica el botón.
El cuarto byte de NEC (comando invertido) lo calcula y verifica el propio módulo.
"""
from __future__ import annotations

from dataclasses import dataclass

from domain.exceptions import InvalidValueError

PROTOCOL_NEC = "NEC"


@dataclass(frozen=True)
class IRSignal:
    address_high: int
    address_low: int
    command: int
    protocol: str = PROTOCOL_NEC

    def __post_init__(self) -> None:
        if self.protocol != PROTOCOL_NEC:
            raise InvalidValueError("El YS-IRTM solo admite el protocolo NEC")
        for name in ("address_high", "address_low", "command"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 255:
                raise InvalidValueError(f"{name} debe ser un byte (0..255), llegó {value!r}")

    @classmethod
    def from_bytes(cls, code: list[int] | tuple[int, ...]) -> "IRSignal":
        if len(code) != 3:
            raise InvalidValueError("Un código NEC del YS-IRTM tiene exactamente 3 bytes")
        return cls(address_high=code[0], address_low=code[1], command=code[2])

    @property
    def code(self) -> tuple[int, int, int]:
        """Los 3 bytes en el orden del contrato serie: [addr_hi, addr_lo, cmd]."""
        return (self.address_high, self.address_low, self.command)

    @property
    def hex(self) -> str:
        """Representación legible, igual a la que imprime el firmware: "00 FF 45"."""
        return " ".join(f"{byte:02X}" for byte in self.code)
```

### Entidades

**`backend/domain/entities/sensor_reading.py`**

```python
"""Entidad SensorReading: una medición de un ambiente en un instante."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from domain.value_objects.co2_level import CO2Level

MAIN_SOURCE = "main"  # el SCD40 conectado al Arduino principal


@dataclass(frozen=True)
class SensorReading:
    source: str                  # "main" o el nombre del nodo LoRa ("dormitorio")
    timestamp: datetime
    temperature_celsius: float
    humidity_percent: float | None = None
    co2: CO2Level | None = None  # solo el SCD40 mide CO2
    rssi_dbm: int | None = None  # solo los nodos LoRa

    @property
    def is_main(self) -> bool:
        return self.source == MAIN_SOURCE
```

**`backend/domain/entities/appliance.py`**

```python
"""Entidad Appliance: un equipo controlable por infrarrojo (ej. "Aire Living")."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from domain.exceptions import InvalidValueError


@dataclass
class Appliance:
    id: int | None
    name: str
    room: str
    last_command_name: str | None = None
    last_command_at: datetime | None = None

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        self.room = self.room.strip()
        if not self.name or len(self.name) > 40:
            raise InvalidValueError("El nombre del equipo debe tener entre 1 y 40 caracteres")
        if not self.room or len(self.room) > 40:
            raise InvalidValueError("El ambiente debe tener entre 1 y 40 caracteres")

    def register_command(self, command_name: str, sent_at: datetime) -> None:
        """Último estado conocido: el IR es unidireccional, recordamos qué mandamos."""
        self.last_command_name = command_name
        self.last_command_at = sent_at
```

**`backend/domain/entities/remote_command.py`**

```python
"""Entidad RemoteCommand: un botón aprendido de un control remoto."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from domain.exceptions import InvalidValueError
from domain.value_objects.ir_signal import IRSignal


@dataclass
class RemoteCommand:
    id: int | None
    appliance_id: int
    name: str
    signal: IRSignal
    created_at: datetime

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name or len(self.name) > 30:
            raise InvalidValueError("El nombre del botón debe tener entre 1 y 30 caracteres")
```

**`backend/domain/entities/alert_rule.py`**

```python
"""Entidades de alertas de CO2: la regla (configuración) y su estado (memoria).

Separar regla y estado permite cambiar umbrales desde la web sin "olvidar"
si ya avisamos hace 5 minutos.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from domain.exceptions import InvalidValueError
from domain.value_objects.co2_level import AirQuality


@dataclass(frozen=True)
class AlertRule:
    enabled: bool = True
    warning_ppm: int = 1000
    critical_ppm: int = 1400
    reset_ppm: int = 850        # histéresis: recién por debajo de esto "se rearma"
    cooldown_minutes: int = 30  # tiempo mínimo entre avisos (recordatorios)
    notify_recovery: bool = True

    def __post_init__(self) -> None:
        if not 400 <= self.reset_ppm < self.warning_ppm < self.critical_ppm <= 5000:
            raise InvalidValueError("Debe cumplirse 400 ≤ rearme < advertencia < crítico ≤ 5000 ppm")
        if not 1 <= self.cooldown_minutes <= 1440:
            raise InvalidValueError("El cooldown debe estar entre 1 y 1440 minutos")


@dataclass
class AlertState:
    level: AirQuality = AirQuality.GOOD
    last_notified_at: datetime | None = None
    last_notified_level: AirQuality | None = None
```

La entidad más interesante: **`ClimateRule.decide()`** contiene toda la lógica de **banda muerta** y **anti-short-cycling** como una función pura. Recibe una temperatura y la hora, y devuelve qué hacer. No manda IR, no toca la base: por eso se testea trivialmente.

**`backend/domain/entities/climate_rule.py`**

```python
"""Entidad ClimateRule: automatización Verano (frío) / Invierno (calor)."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from enum import Enum

from domain.exceptions import InvalidValueError
from domain.value_objects.temperature_range import TemperatureRange


class ClimateMode(str, Enum):
    COOL = "cool"  # verano: enciende si hace calor
    HEAT = "heat"  # invierno: enciende si hace frío


class ClimateAction(str, Enum):
    TURN_ON = "turn_on"
    TURN_OFF = "turn_off"


@dataclass
class ClimateRule:
    id: int | None
    name: str
    mode: ClimateMode
    enabled: bool
    sensor_source: str               # "main" o un nodo LoRa (aire en otra habitación)
    temperature: TemperatureRange
    on_command_id: int               # ej. "Frío 24°"
    off_command_id: int              # ej. "Apagar"
    min_cycle_minutes: int = 10      # anti-short-cycling del compresor
    # --- estado (memoria de la regla) ---
    is_on: bool = False
    last_switch_at: datetime | None = None

    def __post_init__(self) -> None:
        self.name = self.name.strip()
        if not self.name:
            raise InvalidValueError("La regla necesita un nombre")
        if not 3 <= self.min_cycle_minutes <= 120:
            raise InvalidValueError("El tiempo mínimo entre ciclos debe estar entre 3 y 120 minutos")

    def decide(self, temperature_celsius: float, now: datetime) -> ClimateAction | None:
        """Devuelve la acción a tomar (o None). Pura lógica: sin IR, sin base de datos."""
        if not self.enabled:
            return None

        if self.mode is ClimateMode.COOL:
            wants_on = self.temperature.is_above(temperature_celsius)
            wants_off = self.temperature.is_below(temperature_celsius)
        else:
            wants_on = self.temperature.is_below(temperature_celsius)
            wants_off = self.temperature.is_above(temperature_celsius)

        if wants_on and not self.is_on:
            action = ClimateAction.TURN_ON
        elif wants_off and self.is_on:
            action = ClimateAction.TURN_OFF
        else:
            return None  # dentro de la banda muerta, o ya está en el estado deseado

        if self.last_switch_at is not None:
            elapsed_minutes = (now - self.last_switch_at).total_seconds() / 60
            if elapsed_minutes < self.min_cycle_minutes:
                return None  # protegemos el compresor: esperamos
        return action

    def apply(self, action: ClimateAction, now: datetime) -> None:
        self.is_on = action is ClimateAction.TURN_ON
        self.last_switch_at = now
```

### Puertos

**`backend/domain/ports/serial_gateway.py`**

```python
"""Puerto ISerialGateway: lo que el negocio necesita del hardware, sin saber cómo.

Hoy lo implementa un Arduino por USB con un transceptor YS-IRTM (NEC); mañana
podría ser Ethernet W5500, MQTT u otro módulo infrarrojo.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from collections.abc import Awaitable, Callable
from typing import Any

from domain.value_objects.ir_signal import IRSignal

# El adaptador entrega cada mensaje de telemetría ya parseado (dict del contrato NDJSON).
TelemetryHandler = Callable[[dict[str, Any]], Awaitable[None]]
StatusHandler = Callable[[dict[str, Any]], Awaitable[None]]


class ISerialGateway(ABC):
    @property
    @abstractmethod
    def is_connected(self) -> bool:
        raise NotImplementedError

    @property
    @abstractmethod
    def device_info(self) -> dict[str, Any]:
        """Datos del saludo 'hello' (fw, board, ir) + estado de conexión."""

    @abstractmethod
    def set_handlers(self, on_telemetry: TelemetryHandler, on_status: StatusHandler) -> None:
        raise NotImplementedError

    @abstractmethod
    async def start(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def stop(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def learn_ir(self) -> IRSignal:
        """Espera a que el usuario presione un botón y devuelve el código NEC recibido.

        Lanza HardwareError(code='ir_timeout' | 'disconnected' | 'timeout').
        """

    @abstractmethod
    async def cancel_learning(self) -> None:
        raise NotImplementedError

    @abstractmethod
    async def send_ir(self, signal: IRSignal) -> None:
        """Emite la señal. Lanza HardwareError si el Arduino la rechaza o no responde."""
```

**`backend/domain/ports/repositories.py`**

```python
"""Puertos de persistencia (IRepository): el dominio pide, la infraestructura decide cómo guardar."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime

from domain.entities.alert_rule import AlertRule, AlertState
from domain.entities.appliance import Appliance
from domain.entities.climate_rule import ClimateRule
from domain.entities.remote_command import RemoteCommand
from domain.entities.sensor_reading import SensorReading


@dataclass(frozen=True)
class HistoryPoint:
    """Promedio de un intervalo (bucket) del historial."""

    timestamp: datetime
    co2: float | None
    temperature_celsius: float | None
    humidity_percent: float | None


class IReadingRepository(ABC):
    @abstractmethod
    def add(self, reading: SensorReading) -> None:
        raise NotImplementedError

    @abstractmethod
    def latest_by_source(self) -> list[SensorReading]:
        raise NotImplementedError

    @abstractmethod
    def history(self, source: str, since: datetime, bucket_seconds: int) -> list[HistoryPoint]:
        raise NotImplementedError

    @abstractmethod
    def purge_older_than(self, cutoff: datetime) -> int:
        raise NotImplementedError


class IApplianceRepository(ABC):
    @abstractmethod
    def list(self) -> list[Appliance]:
        raise NotImplementedError

    @abstractmethod
    def get(self, appliance_id: int) -> Appliance | None:
        raise NotImplementedError

    @abstractmethod
    def save(self, appliance: Appliance) -> Appliance:
        """Inserta (id None) o actualiza. Devuelve la entidad con id."""

    @abstractmethod
    def delete(self, appliance_id: int) -> bool:
        raise NotImplementedError


class ICommandRepository(ABC):
    @abstractmethod
    def list(self, appliance_id: int | None = None) -> list[RemoteCommand]:
        raise NotImplementedError

    @abstractmethod
    def get(self, command_id: int) -> RemoteCommand | None:
        raise NotImplementedError

    @abstractmethod
    def find_by_name(self, appliance_id: int, name: str) -> RemoteCommand | None:
        raise NotImplementedError

    @abstractmethod
    def save(self, command: RemoteCommand) -> RemoteCommand:
        raise NotImplementedError

    @abstractmethod
    def delete(self, command_id: int) -> bool:
        raise NotImplementedError


class IClimateRuleRepository(ABC):
    @abstractmethod
    def list(self) -> list[ClimateRule]:
        raise NotImplementedError

    @abstractmethod
    def get(self, rule_id: int) -> ClimateRule | None:
        raise NotImplementedError

    @abstractmethod
    def save(self, rule: ClimateRule) -> ClimateRule:
        raise NotImplementedError

    @abstractmethod
    def delete(self, rule_id: int) -> bool:
        raise NotImplementedError


class ISettingsRepository(ABC):
    @abstractmethod
    def get_alert_rule(self) -> AlertRule:
        raise NotImplementedError

    @abstractmethod
    def save_alert_rule(self, rule: AlertRule) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_alert_state(self) -> AlertState:
        raise NotImplementedError

    @abstractmethod
    def save_alert_state(self, state: AlertState) -> None:
        raise NotImplementedError

    @abstractmethod
    def get_telegram_chat_ids(self) -> list[str]:
        raise NotImplementedError

    @abstractmethod
    def save_telegram_chat_ids(self, chat_ids: list[str]) -> None:
        raise NotImplementedError
```

**`backend/domain/ports/services.py`**

```python
"""Puertos de servicios externos: notificaciones, autenticación, reloj y eventos en vivo."""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime
from typing import Any


class INotifier(ABC):
    @abstractmethod
    async def notify(self, message: str) -> None:
        """Envía un aviso a las personas del hogar (Telegram, email)."""


@dataclass(frozen=True)
class UserIdentity:
    email: str
    name: str
    picture: str | None = None


class IAuthVerifier(ABC):
    @abstractmethod
    def verify(self, credential: str) -> UserIdentity:
        """Valida la credencial del proveedor externo y la lista blanca.

        Lanza AccessDeniedError si la credencial es inválida o el email no está autorizado.
        """


class IClock(ABC):
    @abstractmethod
    def now(self) -> datetime:
        """Fecha/hora actual con zona horaria (UTC). Inyectable para tests."""


class IEventPublisher(ABC):
    @abstractmethod
    async def publish(self, event: dict[str, Any]) -> None:
        """Difunde un evento en vivo (WebSocket) a los clientes conectados."""
```

🔧 **Nota de ingeniería — `IClock`, el puerto más subestimado.** Las alertas dependen del tiempo ("¿pasaron 30 minutos?"). Si el código llamara a `datetime.now()` directamente, para testear el cooldown tendrías que esperar 30 minutos reales. Con un puerto `IClock`, el test usa un `FakeClock` y hace `clock.advance(minutes=30)` en un microsegundo.

---

## 4.2 Capa `application/` — DTOs y casos de uso

### DTOs del contrato serie (1:1 con la Fase 2)

**`backend/application/dto/serial_messages.py`**

```python
"""DTOs del contrato NDJSON (Fase 2). Espejo 1:1 de lo que emite y recibe el firmware.

Si cambiás un nombre de campo acá, tenés que cambiarlo también en:
  - firmware/central_confort/central_confort.ino   (C++)
  - frontend/src/domain/models.ts                   (TypeScript)
"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# ----------------------------------------------------------- Arduino → PC


class _Incoming(BaseModel):
    model_config = ConfigDict(extra="ignore")  # tolerante: campos nuevos no rompen


class HelloMessage(_Incoming):
    type: Literal["hello"]
    fw: str
    board: str
    ir: str = "YS-IRTM"          # módulo infrarrojo conectado al Arduino


class TelemetryMessage(_Incoming):
    type: Literal["telemetry"]
    co2: int | None = None       # ppm (solo SCD40 principal)
    temp: float                  # °C
    hum: float | None = None     # %HR
    node: str | None = None      # presente solo si viene de un nodo LoRa
    rssi: int | None = None      # dBm (solo LoRa)


class IrCapturedMessage(_Incoming):
    type: Literal["ir_captured"]
    protocol: Literal["NEC"]
    id: int | None = None
    code: list[int] = Field(min_length=3, max_length=3)  # [addr_hi, addr_lo, cmd], 0..255
    hex: str = ""                # "00 FF 45" (informativo, para logs y consola)


class AckMessage(_Incoming):
    type: Literal["ack"]
    cmd: str
    id: int | None = None


class ErrMessage(_Incoming):
    type: Literal["err"]
    cmd: str | None = None
    id: int | None = None
    code: str
    detail: str = ""


# ----------------------------------------------------------- PC → Arduino


class _Outgoing(BaseModel):
    def to_line(self) -> bytes:
        return (self.model_dump_json(exclude_none=True) + "\n").encode("ascii")


class PingCommand(_Outgoing):
    cmd: Literal["ping"] = "ping"
    id: int


class IrLearnStartCommand(_Outgoing):
    cmd: Literal["ir_learn_start"] = "ir_learn_start"
    id: int


class IrLearnCancelCommand(_Outgoing):
    cmd: Literal["ir_learn_cancel"] = "ir_learn_cancel"
    id: int


class IrSendCommand(_Outgoing):
    cmd: Literal["ir_send"] = "ir_send"
    id: int
    code: list[int] = Field(min_length=3, max_length=3)
```

### DTOs de la API (1:1 con el frontend)

**`backend/application/dto/api_models.py`**

```python
"""DTOs de la API REST/WebSocket: lo que viaja entre backend y frontend.

Se usan nombres snake_case idénticos a los del contrato serie (co2, temp, hum)
para que el frontend (frontend/src/domain/models.ts) los replique 1:1.
"""
from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

from domain.entities import Appliance, ClimateRule, RemoteCommand, SensorReading
from domain.entities.alert_rule import AlertRule
from domain.ports.repositories import HistoryPoint

AirQualityLevel = Literal["good", "warning", "critical"]


class ReadingDTO(BaseModel):
    source: str
    timestamp: datetime
    co2: int | None
    temp: float
    hum: float | None
    rssi: int | None
    air_quality: AirQualityLevel | None = None

    @classmethod
    def from_entity(cls, reading: SensorReading, air_quality: str | None = None) -> "ReadingDTO":
        return cls(
            source=reading.source,
            timestamp=reading.timestamp,
            co2=reading.co2.ppm if reading.co2 else None,
            temp=reading.temperature_celsius,
            hum=reading.humidity_percent,
            rssi=reading.rssi_dbm,
            air_quality=air_quality,  # type: ignore[arg-type]
        )


class HistoryPointDTO(BaseModel):
    timestamp: datetime
    co2: float | None
    temp: float | None
    hum: float | None

    @classmethod
    def from_point(cls, point: HistoryPoint) -> "HistoryPointDTO":
        return cls(
            timestamp=point.timestamp,
            co2=point.co2,
            temp=point.temperature_celsius,
            hum=point.humidity_percent,
        )


class DeviceStatusDTO(BaseModel):
    connected: bool
    fw: str | None = None
    board: str | None = None
    ir: str | None = None
    port: str | None = None


class ApplianceIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    room: str = Field(min_length=1, max_length=40)


class CommandDTO(BaseModel):
    id: int
    appliance_id: int
    name: str
    protocol: str
    code: list[int]
    hex: str
    created_at: datetime

    @classmethod
    def from_entity(cls, command: RemoteCommand) -> "CommandDTO":
        assert command.id is not None
        return cls(
            id=command.id,
            appliance_id=command.appliance_id,
            name=command.name,
            protocol=command.signal.protocol,
            code=list(command.signal.code),
            hex=command.signal.hex,
            created_at=command.created_at,
        )


class ApplianceDTO(BaseModel):
    id: int
    name: str
    room: str
    last_command_name: str | None
    last_command_at: datetime | None
    commands: list[CommandDTO] = []

    @classmethod
    def from_entity(cls, appliance: Appliance, commands: list[RemoteCommand]) -> "ApplianceDTO":
        assert appliance.id is not None
        return cls(
            id=appliance.id,
            name=appliance.name,
            room=appliance.room,
            last_command_name=appliance.last_command_name,
            last_command_at=appliance.last_command_at,
            commands=[CommandDTO.from_entity(command) for command in commands],
        )


class CapturedSignalDTO(BaseModel):
    capture_id: str
    protocol: str
    code: list[int]   # [addr_hi, addr_lo, cmd]
    hex: str          # "00 FF 45"


class TestCaptureIn(BaseModel):
    capture_id: str


class SaveCommandIn(BaseModel):
    name: str = Field(min_length=1, max_length=30)
    capture_id: str
    replace_existing: bool = False


class AlertRuleDTO(BaseModel):
    enabled: bool
    warning_ppm: int = Field(ge=400, le=5000)
    critical_ppm: int = Field(ge=400, le=5000)
    reset_ppm: int = Field(ge=400, le=5000)
    cooldown_minutes: int = Field(ge=1, le=1440)
    notify_recovery: bool

    @classmethod
    def from_entity(cls, rule: AlertRule) -> "AlertRuleDTO":
        return cls(**rule.__dict__)

    def to_entity(self) -> AlertRule:
        return AlertRule(**self.model_dump())


class TelegramSettingsDTO(BaseModel):
    chat_ids: list[str] = Field(default_factory=list, max_length=10)
    bot_configured: bool = False


class ClimateRuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=40)
    mode: Literal["cool", "heat"]
    enabled: bool
    sensor_source: str = "main"
    target_celsius: float = Field(ge=10, le=32)
    deadband_celsius: float = Field(ge=0.2, le=5)
    on_command_id: int
    off_command_id: int
    min_cycle_minutes: int = Field(ge=3, le=120)


class ClimateRuleDTO(ClimateRuleIn):
    id: int
    is_on: bool
    last_switch_at: datetime | None

    @classmethod
    def from_entity(cls, rule: ClimateRule) -> "ClimateRuleDTO":
        assert rule.id is not None
        return cls(
            id=rule.id,
            name=rule.name,
            mode=rule.mode.value,
            enabled=rule.enabled,
            sensor_source=rule.sensor_source,
            target_celsius=rule.temperature.target_celsius,
            deadband_celsius=rule.temperature.deadband_celsius,
            on_command_id=rule.on_command_id,
            off_command_id=rule.off_command_id,
            min_cycle_minutes=rule.min_cycle_minutes,
            is_on=rule.is_on,
            last_switch_at=rule.last_switch_at,
        )


class UserDTO(BaseModel):
    email: str
    name: str
    picture: str | None = None


class GoogleLoginIn(BaseModel):
    credential: str = Field(min_length=10)


class AuthConfigDTO(BaseModel):
    google_client_id: str
    dev_login_enabled: bool
```

### Caso de uso `EvaluateCO2Alerts` — histéresis y cooldown

El problema del spec: el CO₂ oscila 999 ↔ 1 001 ppm y un sistema ingenuo te manda 40 notificaciones en una hora. La solución es una **máquina de estados con histéresis**:

```mermaid
stateDiagram-v2
    direction LR
    [*] --> BUENO
    BUENO --> ADVERTENCIA: co2 ≥ 1000<br/>🔔 aviso 🟡
    BUENO --> CRITICO: co2 ≥ 1400<br/>🔔 aviso 🔴
    ADVERTENCIA --> CRITICO: co2 ≥ 1400<br/>🔔 aviso 🔴 (aunque no pasó el cooldown)
    CRITICO --> ADVERTENCIA: co2 < 1000<br/>(sin aviso)
    ADVERTENCIA --> BUENO: co2 < 850 (rearme)<br/>🔔 aviso 🟢 "recuperado"
    CRITICO --> BUENO: co2 < 850 (rearme)<br/>🔔 aviso 🟢 "recuperado"
    ADVERTENCIA --> ADVERTENCIA: 850 ≤ co2 < 1400<br/>⏰ recordatorio cada 30 min
    CRITICO --> CRITICO: co2 ≥ 1000<br/>⏰ recordatorio cada 30 min
```

| Mecanismo | Qué evita | Valor por defecto |
| :--- | :--- | :--- |
| **Histéresis de rearme** | Que 999 ↔ 1 001 genere avisos repetidos: entre 850 y 1 000 se **mantiene** el estado | `reset_ppm = 850` |
| **Histéresis de bajada** | Que 1 399 ↔ 1 401 alterne crítico/advertencia: de crítico solo se baja con < 1 000 | `warning_ppm` |
| **Cooldown** | Bombardeo si el aire sigue mal durante horas: **un recordatorio cada N minutos** | `cooldown_minutes = 30` |
| **Escalada inmediata** | Perder un aviso importante: si empeora (🟡 → 🔴), avisa al instante | — |

**`backend/application/use_cases/evaluate_co2_alerts.py`**

```python
"""Caso de uso EvaluateCO2Alerts: máquina de estados con histéresis y cooldown.

Reglas (con los valores por defecto 1000 / 1400 / 850 ppm y 30 min):
  * Subir de nivel (BUENO→ADVERTENCIA→CRÍTICO) cambia el estado al instante.
    Se avisa si el nivel es más grave que el último avisado o si ya pasó el cooldown.
  * Bajar de CRÍTICO a ADVERTENCIA exige caer por debajo del umbral de advertencia
    (no alcanza con 1399 ppm): evita el "ping-pong" en el límite.
  * Volver a BUENO exige caer por debajo de reset_ppm (850). Entre 850 y 1000 se
    mantiene el estado anterior: esa franja es la histéresis.
  * Mientras el aire siga mal, se manda un recordatorio cada `cooldown_minutes`.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from domain.entities.alert_rule import AlertRule, AlertState
from domain.ports import IClock, IEventPublisher, INotifier, ISettingsRepository
from domain.value_objects.co2_level import AirQuality, CO2Level

logger = logging.getLogger(__name__)

MESSAGES = {
    AirQuality.WARNING: "🟡 CO₂ en {ppm} ppm: conviene ventilar 5 minutos.",
    AirQuality.CRITICAL: "🔴 CO₂ en {ppm} ppm: ¡ventilá ya! El aire está muy cargado.",
}
REMINDER_PREFIX = "⏰ Recordatorio: "
RECOVERY_MESSAGE = "🟢 Aire recuperado: CO₂ en {ppm} ppm."


@dataclass(frozen=True)
class AlertOutcome:
    previous_level: AirQuality
    level: AirQuality
    notified: bool
    message: str | None = None


class EvaluateCO2Alerts:
    def __init__(
        self,
        settings: ISettingsRepository,
        notifier: INotifier,
        events: IEventPublisher,
        clock: IClock,
    ) -> None:
        self._settings = settings
        self._notifier = notifier
        self._events = events
        self._clock = clock

    async def execute(self, co2: CO2Level) -> AlertOutcome:
        rule = self._settings.get_alert_rule()
        state = self._settings.get_alert_state()
        previous_level = state.level

        if not rule.enabled:
            return AlertOutcome(previous_level, previous_level, notified=False)

        new_level = self._next_level(rule, state.level, co2)
        message = self._message_for(rule, state, previous_level, new_level, co2)

        state.level = new_level
        notified = False
        if message is not None:
            notified = await self._send(message)
            state.last_notified_at = self._clock.now()
            state.last_notified_level = None if new_level is AirQuality.GOOD else new_level
        self._settings.save_alert_state(state)

        if new_level is not previous_level:
            await self._events.publish(
                {"type": "alert", "level": new_level.value, "previous": previous_level.value, "co2": co2.ppm}
            )
        return AlertOutcome(previous_level, new_level, notified, message)

    # ------------------------------------------------------------------ lógica
    @staticmethod
    def _next_level(rule: AlertRule, current: AirQuality, co2: CO2Level) -> AirQuality:
        measured = co2.classify(rule.warning_ppm, rule.critical_ppm)
        if measured.severity > current.severity:
            return measured  # subir es inmediato
        if co2.ppm < rule.reset_ppm:
            return AirQuality.GOOD  # recién acá se "rearma" la alerta
        if current is AirQuality.CRITICAL and co2.ppm < rule.warning_ppm:
            return AirQuality.WARNING
        return current  # zona de histéresis: mantenemos el estado

    def _message_for(
        self,
        rule: AlertRule,
        state: AlertState,
        previous: AirQuality,
        new: AirQuality,
        co2: CO2Level,
    ) -> str | None:
        if new is AirQuality.GOOD:
            if previous is not AirQuality.GOOD and rule.notify_recovery and state.last_notified_level:
                return RECOVERY_MESSAGE.format(ppm=co2.ppm)
            return None

        cooldown_elapsed = self._cooldown_elapsed(rule, state)
        last_severity = state.last_notified_level.severity if state.last_notified_level else -1

        if new.severity > last_severity:
            return MESSAGES[new].format(ppm=co2.ppm)  # novedad: más grave que lo ya avisado
        if cooldown_elapsed:
            return REMINDER_PREFIX + MESSAGES[new].format(ppm=co2.ppm)
        return None

    def _cooldown_elapsed(self, rule: AlertRule, state: AlertState) -> bool:
        if state.last_notified_at is None:
            return True
        elapsed_minutes = (self._clock.now() - state.last_notified_at).total_seconds() / 60
        return elapsed_minutes >= rule.cooldown_minutes

    async def _send(self, message: str) -> bool:
        try:
            await self._notifier.notify(message)
            return True
        except Exception:  # noqa: BLE001 — una caída de Telegram no debe frenar la telemetría
            logger.exception("No se pudo enviar la notificación")
            return False
```

### Caso de uso `EvaluateClimateAutomation` — banda muerta y protección del equipo

```mermaid
flowchart TD
    T["Nueva lectura de temperatura"] --> E{"¿Regla habilitada<br/>y del mismo sensor?"}
    E -- no --> X["Nada"]
    E -- sí --> M{"Modo"}
    M -- "❄️ Verano" --> C1{"T ≥ objetivo + banda<br/>y está apagado?"}
    M -- "🔥 Invierno" --> H1{"T ≤ objetivo − banda<br/>y está apagado?"}
    C1 -- sí --> ON["Quiere ENCENDER"]
    H1 -- sí --> ON
    C1 -- no --> C2{"T ≤ objetivo − banda<br/>y está encendido?"}
    H1 -- no --> H2{"T ≥ objetivo + banda<br/>y está encendido?"}
    C2 -- sí --> OFF["Quiere APAGAR"]
    H2 -- sí --> OFF
    C2 -- no --> X
    H2 -- no --> X
    ON --> G{"¿Pasaron ≥ min_cycle_minutes<br/>desde el último cambio?"}
    OFF --> G
    G -- no --> W["⏳ Esperar (protege el compresor)"]
    G -- sí --> IR["Emitir IR → guardar estado → avisar por Telegram"]
```

**Ejemplo con objetivo 24 °C, banda ±1 °C, mínimo 10 min (modo verano):**

| Hora | Temp. | Estado | Decisión | Por qué |
| :-: | :-: | :-: | :--- | :--- |
| 14:00 | 24,6 °C | apagado | — | Dentro de la banda (23–25 °C) |
| 14:05 | 25,2 °C | apagado | **ENCENDER** | ≥ 25 °C |
| 14:09 | 22,5 °C | encendido | ⏳ esperar | Solo pasaron 4 min |
| 14:16 | 22,8 °C | encendido | **APAGAR** | ≤ 23 °C y pasaron 11 min |
| 14:17 | 25,5 °C | apagado | ⏳ esperar | Pasó 1 min desde el apagado |

🔧 **Nota de ingeniería — *short-cycling*.** La regla sirve para cualquier equipo NEC (ventilador, caloventor con control IR), pero el caso extremo es un compresor: el de un aire es un motor que arranca contra la presión del refrigerante. Cada arranque consume una corriente de pico de 3 a 7 veces la nominal y calienta el bobinado; además, al apagarse, las presiones de alta y baja necesitan unos minutos para igualarse. Si lo encendés de nuevo antes, arranca "cuesta arriba". Los equipos modernos tienen su propia demora de 3 minutos, pero **ciclos cortos y repetidos** (prender 2 minutos, apagar 2 minutos) igual acortan su vida útil y gastan más energía. La banda muerta reduce cuántas veces *queremos* cambiar, y el tiempo mínimo garantiza que, aunque la lectura salte, nunca cambiamos más de una vez cada 10 minutos.

**`backend/application/use_cases/evaluate_climate_automation.py`**

```python
"""Caso de uso EvaluateClimateAutomation: aplica reglas Verano/Invierno con anti-short-cycling.

La decisión (banda muerta + tiempo mínimo entre ciclos) vive en la entidad
ClimateRule. Este caso de uso orquesta: busca reglas, dispara el IR y persiste.
"""
from __future__ import annotations

import logging
from dataclasses import dataclass

from application.use_cases.send_ir_command import SendIRCommand
from domain.entities import ClimateAction, SensorReading
from domain.exceptions import DomainError
from domain.ports import IClimateRuleRepository, IClock, INotifier

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AutomationDecision:
    rule_id: int
    action: ClimateAction
    executed: bool
    error: str | None = None


class EvaluateClimateAutomation:
    def __init__(
        self,
        rules: IClimateRuleRepository,
        send_command: SendIRCommand,
        notifier: INotifier,
        clock: IClock,
    ) -> None:
        self._rules = rules
        self._send_command = send_command
        self._notifier = notifier
        self._clock = clock

    async def execute(self, reading: SensorReading) -> list[AutomationDecision]:
        decisions: list[AutomationDecision] = []
        now = self._clock.now()

        for rule in self._rules.list():
            if rule.sensor_source != reading.source:
                continue
            action = rule.decide(reading.temperature_celsius, now)
            if action is None:
                continue
            assert rule.id is not None

            command_id = rule.on_command_id if action is ClimateAction.TURN_ON else rule.off_command_id
            try:
                await self._send_command.execute(command_id, origin="automation")
            except DomainError as exc:
                # No marcamos el cambio: se reintentará con la próxima lectura.
                logger.warning("Regla %s no pudo ejecutar %s: %s", rule.name, action.value, exc)
                decisions.append(AutomationDecision(rule.id, action, executed=False, error=str(exc)))
                continue

            rule.apply(action, now)
            self._rules.save(rule)
            decisions.append(AutomationDecision(rule.id, action, executed=True))

            verb = "encendí" if action is ClimateAction.TURN_ON else "apagué"
            await self._safe_notify(
                f"🤖 {rule.name}: {verb} el equipo ({reading.temperature_celsius:.1f} °C, "
                f"objetivo {rule.temperature.target_celsius:.1f} °C)."
            )
        return decisions

    async def _safe_notify(self, message: str) -> None:
        try:
            await self._notifier.notify(message)
        except Exception:  # noqa: BLE001
            logger.exception("No se pudo notificar la automatización")
```

### Casos de uso `SendIRCommand`, `ProcessTelemetry` y aprendizaje IR

**`backend/application/use_cases/send_ir_command.py`**

```python
"""Caso de uso SendIRCommand: dispara un botón guardado y registra el último estado."""
from __future__ import annotations

from dataclasses import dataclass

from domain.entities import Appliance, RemoteCommand
from domain.exceptions import NotFoundError
from domain.ports import IApplianceRepository, IClock, ICommandRepository, IEventPublisher, ISerialGateway


@dataclass(frozen=True)
class SendResult:
    appliance: Appliance
    command: RemoteCommand


class SendIRCommand:
    def __init__(
        self,
        gateway: ISerialGateway,
        appliances: IApplianceRepository,
        commands: ICommandRepository,
        events: IEventPublisher,
        clock: IClock,
    ) -> None:
        self._gateway = gateway
        self._appliances = appliances
        self._commands = commands
        self._events = events
        self._clock = clock

    async def execute(self, command_id: int, origin: str = "user") -> SendResult:
        command = self._commands.get(command_id)
        if command is None:
            raise NotFoundError(f"No existe el comando {command_id}")
        appliance = self._appliances.get(command.appliance_id)
        if appliance is None:
            raise NotFoundError(f"No existe el equipo {command.appliance_id}")

        await self._gateway.send_ir(command.signal)  # HardwareError se propaga al llamador

        now = self._clock.now()
        appliance.register_command(command.name, now)
        self._appliances.save(appliance)
        await self._events.publish(
            {
                "type": "command_sent",
                "appliance_id": appliance.id,
                "command_id": command.id,
                "command_name": command.name,
                "origin": origin,  # "user" o "automation"
                "at": now.isoformat(),
            }
        )
        return SendResult(appliance, command)
```

**`backend/application/use_cases/process_telemetry.py`**

```python
"""Caso de uso ProcessTelemetry: valida, guarda, difunde y dispara las evaluaciones."""
from __future__ import annotations

import logging
from typing import Any

from application.dto.api_models import ReadingDTO
from application.dto.serial_messages import TelemetryMessage
from application.use_cases.evaluate_climate_automation import EvaluateClimateAutomation
from application.use_cases.evaluate_co2_alerts import EvaluateCO2Alerts
from domain.entities import MAIN_SOURCE, SensorReading
from domain.exceptions import InvalidValueError
from domain.ports import IClock, IEventPublisher, IReadingRepository, ISettingsRepository
from domain.value_objects import CO2Level

logger = logging.getLogger(__name__)


class ProcessTelemetry:
    def __init__(
        self,
        readings: IReadingRepository,
        settings: ISettingsRepository,
        evaluate_alerts: EvaluateCO2Alerts,
        evaluate_climate: EvaluateClimateAutomation,
        events: IEventPublisher,
        clock: IClock,
    ) -> None:
        self._readings = readings
        self._settings = settings
        self._evaluate_alerts = evaluate_alerts
        self._evaluate_climate = evaluate_climate
        self._events = events
        self._clock = clock

    async def execute(self, raw_message: dict[str, Any]) -> SensorReading | None:
        try:
            message = TelemetryMessage.model_validate(raw_message)
            co2 = CO2Level(message.co2) if message.co2 is not None else None
        except (ValueError, InvalidValueError) as exc:
            logger.warning("Telemetría descartada %s: %s", raw_message, exc)
            return None

        reading = SensorReading(
            source=message.node or MAIN_SOURCE,
            timestamp=self._clock.now(),
            temperature_celsius=message.temp,
            humidity_percent=message.hum,
            co2=co2,
            rssi_dbm=message.rssi,
        )
        self._readings.add(reading)

        air_quality = None
        if reading.co2 is not None:
            rule = self._settings.get_alert_rule()
            air_quality = reading.co2.classify(rule.warning_ppm, rule.critical_ppm).value
        await self._events.publish(
            {"type": "telemetry", **ReadingDTO.from_entity(reading, air_quality).model_dump(mode="json")}
        )

        if reading.co2 is not None:
            await self._evaluate_alerts.execute(reading.co2)
        await self._evaluate_climate.execute(reading)
        return reading
```

El aprendizaje IR usa un **borrador en memoria**: el código NEC capturado no se guarda en la base hasta que el usuario lo prueba y lo confirma (Wizard, paso 3).

```mermaid
sequenceDiagram
    autonumber
    participant UI as Wizard (celular)
    participant API as FastAPI
    participant UC as StartIRLearning
    participant GW as ArduinoSerialAdapter
    participant AR as Arduino
    participant WS as WebSocket (todos)
    UI->>API: POST /api/ir/learn
    API->>UC: execute()
    UC->>WS: {"type":"ir_learning","status":"listening"}
    UC->>GW: learn_ir()
    GW->>AR: {"cmd":"ir_learn_start","id":7}
    AR-->>GW: {"type":"ack","cmd":"ir_learn_start","id":7}
    Note over AR: El usuario presiona el control
    Note over AR: El YS-IRTM entrega 00 FF 45 por UART
    AR-->>GW: {"type":"ir_captured","protocol":"NEC","id":7,"code":[0,255,69],"hex":"00 FF 45"}
    GW-->>UC: IRSignal(0x00, 0xFF, 0x45)
    UC->>UC: drafts.put() → capture_id
    UC->>WS: {"type":"ir_learning","status":"captured","hex":"00 FF 45"}
    API-->>UI: {"capture_id":"Xy3…","protocol":"NEC","code":[0,255,69],"hex":"00 FF 45"}
    UI->>API: POST /api/ir/test {"capture_id"}
    API->>GW: send_ir(borrador)
    UI->>API: POST /api/appliances/1/commands {"name":"Modo Noche","capture_id"}
    API->>API: SaveLearnedCommand → SQLite
```

**`backend/application/use_cases/ir_learning.py`**

```python
"""Casos de uso del asistente de seteo IR: StartIRLearning, TestCapturedSignal, SaveLearnedCommand.

Flujo (wizard paso 3):
  1. StartIRLearning   → el Arduino escucha; al capturar, la señal queda en un
                         "borrador" en memoria con un capture_id.
  2. TestCapturedSignal → emite el borrador (sin guardarlo) para probar el equipo.
  3. SaveLearnedCommand → persiste el borrador como botón de un electrodoméstico.

Los borradores expiran a los 10 minutos: nunca se guarda en la base algo que no
se confirmó.
"""
from __future__ import annotations

import asyncio
import secrets
from dataclasses import dataclass
from datetime import datetime, timedelta

from domain.entities import RemoteCommand
from domain.exceptions import HardwareError, InvalidValueError, NotFoundError
from domain.ports import IApplianceRepository, IClock, ICommandRepository, IEventPublisher, ISerialGateway
from domain.value_objects import IRSignal

DRAFT_TTL = timedelta(minutes=10)


@dataclass(frozen=True)
class CapturedDraft:
    capture_id: str
    signal: IRSignal
    captured_at: datetime


class CaptureDraftStore:
    """Memoria temporal de capturas pendientes de confirmar (compartida por los 3 casos de uso)."""

    def __init__(self, clock: IClock) -> None:
        self._clock = clock
        self._drafts: dict[str, CapturedDraft] = {}

    def put(self, signal: IRSignal) -> CapturedDraft:
        self._purge()
        draft = CapturedDraft(secrets.token_urlsafe(8), signal, self._clock.now())
        self._drafts[draft.capture_id] = draft
        return draft

    def get(self, capture_id: str) -> CapturedDraft:
        self._purge()
        draft = self._drafts.get(capture_id)
        if draft is None:
            raise NotFoundError("La captura expiró o no existe: volvé a escuchar")
        return draft

    def discard(self, capture_id: str) -> None:
        self._drafts.pop(capture_id, None)

    def _purge(self) -> None:
        limit = self._clock.now() - DRAFT_TTL
        for capture_id in [key for key, draft in self._drafts.items() if draft.captured_at < limit]:
            del self._drafts[capture_id]


class StartIRLearning:
    def __init__(self, gateway: ISerialGateway, drafts: CaptureDraftStore, events: IEventPublisher) -> None:
        self._gateway = gateway
        self._drafts = drafts
        self._events = events
        self._lock = asyncio.Lock()  # un solo aprendizaje a la vez en todo el hogar

    async def execute(self) -> CapturedDraft:
        if self._lock.locked():
            raise HardwareError("busy", "Ya hay una captura en curso")
        async with self._lock:
            await self._events.publish({"type": "ir_learning", "status": "listening"})
            try:
                signal = await self._gateway.learn_ir()
            except HardwareError as exc:
                await self._events.publish(
                    {"type": "ir_learning", "status": "failed", "code": exc.code, "detail": exc.detail}
                )
                raise
            draft = self._drafts.put(signal)
            await self._events.publish(
                {
                    "type": "ir_learning",
                    "status": "captured",
                    "capture_id": draft.capture_id,
                    "hex": signal.hex,
                }
            )
            return draft


class TestCapturedSignal:
    __test__ = False  # evita que pytest la confunda con una clase de tests

    def __init__(self, gateway: ISerialGateway, drafts: CaptureDraftStore) -> None:
        self._gateway = gateway
        self._drafts = drafts

    async def execute(self, capture_id: str) -> None:
        draft = self._drafts.get(capture_id)
        await self._gateway.send_ir(draft.signal)


class SaveLearnedCommand:
    def __init__(
        self,
        appliances: IApplianceRepository,
        commands: ICommandRepository,
        drafts: CaptureDraftStore,
        clock: IClock,
    ) -> None:
        self._appliances = appliances
        self._commands = commands
        self._drafts = drafts
        self._clock = clock

    def execute(self, appliance_id: int, name: str, capture_id: str, replace_existing: bool) -> RemoteCommand:
        if self._appliances.get(appliance_id) is None:
            raise NotFoundError(f"No existe el equipo {appliance_id}")
        draft = self._drafts.get(capture_id)

        existing = self._commands.find_by_name(appliance_id, name.strip())
        if existing is not None and not replace_existing:
            raise InvalidValueError(f"Ya existe un botón llamado '{name.strip()}' en este equipo")

        command = RemoteCommand(
            id=existing.id if existing else None,
            appliance_id=appliance_id,
            name=name,
            signal=draft.signal,
            created_at=self._clock.now(),
        )
        saved = self._commands.save(command)
        self._drafts.discard(capture_id)
        return saved
```

---

## 4.3 Capa `infrastructure/` — los adaptadores

### Configuración

**`backend/infrastructure/config/settings.py`**

```python
"""Configuración por variables de entorno (.env). Nada de secretos en el código."""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BACKEND_DIR / ".env", env_file_encoding="utf-8", extra="ignore")

    # --- Hardware ---------------------------------------------------------
    serial_port: str = "auto"          # "auto", "COM3", "/dev/ttyACM0" o "simulator"
    serial_baud: int = 115200

    # --- Persistencia -----------------------------------------------------
    database_path: Path = BACKEND_DIR / "data" / "central.db"
    history_retention_days: int = 400

    # --- Seguridad --------------------------------------------------------
    google_client_id: str = ""
    allowed_emails: str = ""            # "ana@gmail.com,juan@gmail.com"
    session_secret: str = Field(default="", min_length=0)
    session_hours: int = 24 * 30
    cookie_secure: bool = True          # False solo en desarrollo por http://localhost
    dev_login_enabled: bool = False     # atajo local sin Google: ¡nunca en producción!
    cors_origins: str = "http://localhost:5173"

    # --- Notificaciones ---------------------------------------------------
    telegram_bot_token: str = ""
    telegram_chat_ids: str = ""         # valor inicial; luego se edita desde la web

    # --- Frontend compilado (opcional: el backend sirve la PWA) -----------
    frontend_dist: Path = BACKEND_DIR.parent / "frontend" / "dist"

    @field_validator("allowed_emails")
    @classmethod
    def _normalize_emails(cls, value: str) -> str:
        return ",".join(email.strip().lower() for email in value.split(",") if email.strip())

    @property
    def allowed_email_set(self) -> frozenset[str]:
        return frozenset(email for email in self.allowed_emails.split(",") if email)

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def initial_chat_ids(self) -> list[str]:
        return [chat.strip() for chat in self.telegram_chat_ids.split(",") if chat.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
```

**`backend/infrastructure/config/clock.py`**

```python
"""Reloj del sistema (adaptador de IClock)."""
from __future__ import annotations

from datetime import UTC, datetime

from domain.ports import IClock


class SystemClock(IClock):
    def now(self) -> datetime:
        return datetime.now(UTC)
```

### `ArduinoSerialAdapter` — reconexión, colas y correlación por `id`

```mermaid
stateDiagram-v2
    [*] --> Buscando
    Buscando --> Abriendo: puerto encontrado (VID USB)
    Buscando --> Esperando: no hay Arduino
    Abriendo --> Conectado: llega "hello" o responde "ping"
    Abriendo --> Esperando: error al abrir
    Conectado --> Esperando: USB desenchufado / error de lectura
    Esperando --> Buscando: backoff 1 s → 2 s → 4 s … máx. 30 s
```

🔧 **Nota de ingeniería — hilos y asyncio juntos.** `pyserial` es **bloqueante**: `read()` espera bytes. Si lo llamáramos en el *event loop* de FastAPI, congelaríamos toda la API. La solución: un **hilo** dedicado lee el puerto y entrega cada línea al event loop con `loop.call_soon_threadsafe()`, que es la forma segura de "pasarle la pelota" de un hilo a asyncio. Las escrituras, en cambio, van por `asyncio.to_thread()` y con un `Lock` que garantiza **un comando a la vez** (el Uno tiene un buffer de recepción de 64 bytes y no lee el puerto mientras emite IR).

**`backend/infrastructure/hardware/arduino_serial_adapter.py`**

```python
"""ArduinoSerialAdapter: implementación de ISerialGateway sobre USB/pyserial.

Diseño:
  * pyserial es bloqueante → un hilo lector dedicado convierte bytes en líneas
    y las entrega al event loop de asyncio con `call_soon_threadsafe`.
  * Una orden a la vez: el ciclo completo "escribir comando → esperar ack" se
    serializa con un asyncio.Lock. El Uno tiene un buffer serie de 64 bytes y
    mientras espera la confirmación del YS-IRTM (hasta 500 ms) no lee el puerto:
    si le mandáramos otro ir_send en ese momento, perdería caracteres.
  * Correlación de respuestas por `id` (ack / err / ir_captured).
  * Reconexión automática con backoff si se desenchufa el USB.
"""
from __future__ import annotations

import asyncio
import itertools
import json
import logging
import threading
import time
from typing import Any

import serial
from serial.tools import list_ports

from application.dto.serial_messages import (
    AckMessage,
    ErrMessage,
    HelloMessage,
    IrCapturedMessage,
    IrLearnCancelCommand,
    IrLearnStartCommand,
    IrSendCommand,
    PingCommand,
)
from domain.exceptions import HardwareError
from domain.ports import ISerialGateway, StatusHandler, TelemetryHandler
from domain.value_objects import IRSignal

logger = logging.getLogger(__name__)

ACK_TIMEOUT_S = 4.0
LEARN_TIMEOUT_S = 20.0           # firmware: 15 s + margen
HELLO_WAIT_S = 3.0               # el Arduino se reinicia al abrir el puerto (DTR)
RECONNECT_MIN_S = 1.0
RECONNECT_MAX_S = 30.0
ARDUINO_USB_VIDS = {0x2341, 0x2A03, 0x1A86, 0x0403, 0x10C4}  # Arduino, clones CH340, FTDI, CP210x


def find_arduino_port() -> str | None:
    """Busca un puerto cuyo VID USB coincida con placas Arduino o conversores comunes."""
    for port in list_ports.comports():
        if port.vid in ARDUINO_USB_VIDS:
            return port.device
    return None


class ArduinoSerialAdapter(ISerialGateway):
    def __init__(self, port: str = "auto", baud_rate: int = 115200) -> None:
        self._configured_port = port
        self._baud_rate = baud_rate
        self._serial: serial.Serial | None = None
        self._port_in_use: str | None = None
        self._hello: HelloMessage | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._supervisor: asyncio.Task[None] | None = None
        self._reader_thread: threading.Thread | None = None
        self._disconnected = asyncio.Event()
        self._write_lock = asyncio.Lock()
        self._command_lock = asyncio.Lock()
        # Cada pedido tiene su cola: ir_learn_start recibe 2 respuestas (ack y luego ir_captured).
        self._pending: dict[int, asyncio.Queue[dict[str, Any]]] = {}
        self._ids = itertools.count(1)
        self._running = False
        self._on_telemetry: TelemetryHandler | None = None
        self._on_status: StatusHandler | None = None

    # ------------------------------------------------------------ propiedades
    @property
    def is_connected(self) -> bool:
        return self._serial is not None and self._serial.is_open and not self._disconnected.is_set()

    @property
    def device_info(self) -> dict[str, Any]:
        info: dict[str, Any] = {"connected": self.is_connected, "port": self._port_in_use}
        if self._hello is not None:
            info.update(fw=self._hello.fw, board=self._hello.board, ir=self._hello.ir)
        return info

    def set_handlers(self, on_telemetry: TelemetryHandler, on_status: StatusHandler) -> None:
        self._on_telemetry = on_telemetry
        self._on_status = on_status

    # ------------------------------------------------------------ ciclo de vida
    async def start(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._running = True
        self._supervisor = asyncio.create_task(self._supervise(), name="arduino-supervisor")

    async def stop(self) -> None:
        self._running = False
        if self._supervisor is not None:
            self._supervisor.cancel()
            try:
                await self._supervisor
            except asyncio.CancelledError:
                pass
        self._close_port()

    async def _supervise(self) -> None:
        """Mantiene viva la conexión: abre, espera desconexión, reintenta con backoff."""
        delay = RECONNECT_MIN_S
        while self._running:
            try:
                await self._open()
                delay = RECONNECT_MIN_S
                await self._emit_status()
                await self._disconnected.wait()
            except (serial.SerialException, OSError, HardwareError) as exc:
                logger.warning("Arduino no disponible (%s). Reintento en %.0f s", exc, delay)
            self._close_port()
            await self._emit_status()
            await asyncio.sleep(delay)
            delay = min(delay * 2, RECONNECT_MAX_S)

    async def _open(self) -> None:
        port = self._configured_port
        if port == "auto":
            port = await asyncio.to_thread(find_arduino_port)
            if port is None:
                raise HardwareError("not_found", "No se encontró ningún Arduino por USB")
        self._disconnected.clear()
        self._hello = None
        self._serial = await asyncio.to_thread(serial.Serial, port, self._baud_rate, timeout=0.2)
        self._port_in_use = port
        self._reader_thread = threading.Thread(target=self._read_loop, name="arduino-reader", daemon=True)
        self._reader_thread.start()
        logger.info("Puerto %s abierto, esperando saludo del firmware...", port)

        deadline = time.monotonic() + HELLO_WAIT_S
        while self._hello is None and time.monotonic() < deadline:
            await asyncio.sleep(0.1)
        if self._hello is None:
            # El Arduino pudo no reiniciarse (algunos clones / Mega con capacitor): probamos ping.
            await self._request(PingCommand(id=next(self._ids)), ACK_TIMEOUT_S)
        logger.info("Arduino listo en %s: %s", port, self.device_info)

    def _close_port(self) -> None:
        self._disconnected.set()
        if self._serial is not None:
            try:
                self._serial.close()
            except serial.SerialException:
                pass
        self._serial = None
        for replies in self._pending.values():
            replies.put_nowait({"type": "err", "code": "disconnected", "detail": "Se perdió la conexión con el Arduino"})
        self._pending.clear()

    # ------------------------------------------------------------ lectura (hilo)
    def _read_loop(self) -> None:
        serial_port = self._serial
        buffer = bytearray()
        while self._running and serial_port is not None and serial_port.is_open:
            try:
                chunk = serial_port.read(512)
            except (serial.SerialException, OSError, TypeError):
                break
            if not chunk:
                continue
            buffer.extend(chunk)
            while (newline := buffer.find(b"\n")) >= 0:
                line = bytes(buffer[:newline]).decode("utf-8", errors="replace").strip()
                del buffer[: newline + 1]
                if line and self._loop is not None:
                    self._loop.call_soon_threadsafe(self._handle_line, line)
        if self._loop is not None and self._running:
            self._loop.call_soon_threadsafe(self._disconnected.set)

    def _handle_line(self, line: str) -> None:
        try:
            message = json.loads(line)
        except json.JSONDecodeError:
            logger.debug("Línea no JSON ignorada: %s", line[:120])
            return
        if not isinstance(message, dict):
            return

        kind = message.get("type")
        if kind == "hello":
            self._hello = HelloMessage.model_validate(message)
            return
        if kind == "telemetry":
            if self._on_telemetry is not None:
                asyncio.ensure_future(self._on_telemetry(message))
            return
        if kind in {"ack", "err", "ir_captured"}:
            request_id = message.get("id")
            replies = self._pending.get(request_id) if isinstance(request_id, int) else None
            if replies is not None:
                replies.put_nowait(message)
            elif kind == "err":
                logger.warning("Error del Arduino: %s", message)
            return
        logger.debug("Mensaje desconocido: %s", message)

    async def _emit_status(self) -> None:
        if self._on_status is not None:
            await self._on_status(self.device_info)

    # ------------------------------------------------------------ escritura
    async def _write(self, payload: bytes) -> None:
        if not self.is_connected or self._serial is None:
            raise HardwareError("disconnected", "El Arduino no está conectado")
        async with self._write_lock:
            try:
                await asyncio.to_thread(self._write_blocking, payload)
            except (serial.SerialException, OSError) as exc:
                self._disconnected.set()
                raise HardwareError("disconnected", str(exc)) from exc

    def _write_blocking(self, payload: bytes) -> None:
        assert self._serial is not None
        self._serial.write(payload)
        self._serial.flush()

    async def _request(
        self, command: PingCommand | IrLearnStartCommand | IrLearnCancelCommand | IrSendCommand, timeout_s: float
    ) -> dict[str, Any]:
        """Envía y espera la PRIMERA respuesta con ese id (ack o err)."""
        replies: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._pending[command.id] = replies
        try:
            async with self._command_lock:
                await self._write(command.to_line())
                return await self._next_reply(
                    replies, timeout_s, "timeout", f"El Arduino no respondió a '{command.cmd}'"
                )
        finally:
            self._pending.pop(command.id, None)

    @staticmethod
    async def _next_reply(
        replies: asyncio.Queue[dict[str, Any]], timeout_s: float, timeout_code: str, timeout_detail: str
    ) -> dict[str, Any]:
        try:
            reply = await asyncio.wait_for(replies.get(), timeout_s)
        except TimeoutError as exc:
            raise HardwareError(timeout_code, timeout_detail) from exc
        if reply.get("type") == "err":
            error = ErrMessage.model_validate(reply)
            raise HardwareError(error.code, error.detail)
        return reply

    # ------------------------------------------------------------ casos IR
    async def learn_ir(self) -> IRSignal:
        request_id = next(self._ids)
        # El Arduino responde con el MISMO id dos veces: primero ack y, cuando el
        # usuario presiona el botón, ir_captured con el código NEC (o err ir_timeout).
        replies: asyncio.Queue[dict[str, Any]] = asyncio.Queue()
        self._pending[request_id] = replies
        try:
            async with self._command_lock:  # solo el arranque; la espera de la captura no bloquea otros envíos
                await self._write(IrLearnStartCommand(id=request_id).to_line())
                AckMessage.model_validate(
                    await self._next_reply(replies, ACK_TIMEOUT_S, "timeout", "El Arduino no confirmó el aprendizaje")
                )
            reply = await self._next_reply(
                replies, LEARN_TIMEOUT_S, "ir_timeout", "No se recibió ninguna señal a tiempo"
            )
        except asyncio.CancelledError:
            await self.cancel_learning()
            raise
        finally:
            self._pending.pop(request_id, None)

        captured = IrCapturedMessage.model_validate(reply)
        return IRSignal.from_bytes(captured.code)

    async def cancel_learning(self) -> None:
        if self.is_connected:
            try:
                await self._request(IrLearnCancelCommand(id=next(self._ids)), ACK_TIMEOUT_S)
            except HardwareError as exc:
                logger.debug("Cancelación de aprendizaje falló: %s", exc)

    async def send_ir(self, signal: IRSignal) -> None:
        command = IrSendCommand(id=next(self._ids), code=list(signal.code))
        await self._request(command, ACK_TIMEOUT_S)
```

### `SimulatedGateway` — desarrollar sin hardware

Con `SERIAL_PORT=simulator` en el `.env`, el backend usa un Arduino imaginario que genera CO₂ creciente, un nodo LoRa "dormitorio" y códigos NEC sintéticos, como si hubiera un YS-IRTM conectado. Ideal para trabajar en la Fase 5 desde la notebook, en un bar.

**`backend/infrastructure/hardware/simulated_gateway.py`**

```python
"""SimulatedGateway: un "Arduino de mentira" para desarrollar la web sin hardware.

Se activa con SERIAL_PORT=simulator. Genera telemetría realista (CO2 que sube
con la gente en casa y baja al ventilar) y simula el aprendizaje IR de un YS-IRTM (códigos NEC).
Es la prueba viviente de Puertos y Adaptadores: el resto del sistema no se entera.
"""
from __future__ import annotations

import asyncio
import math
import random
from typing import Any

from domain.exceptions import HardwareError
from domain.ports import ISerialGateway, StatusHandler, TelemetryHandler
from domain.value_objects import IRSignal

TELEMETRY_INTERVAL_S = 5.0
LORA_INTERVAL_S = 30.0
LEARN_DELAY_S = 2.5


def fake_nec_code() -> IRSignal:
    """Código NEC sintético: dirección 00 FF (típica de controles genéricos) y un botón al azar."""
    return IRSignal(address_high=0x00, address_low=0xFF, command=random.randint(0, 255))


class SimulatedGateway(ISerialGateway):
    def __init__(self) -> None:
        self._on_telemetry: TelemetryHandler | None = None
        self._on_status: StatusHandler | None = None
        self._tasks: list[asyncio.Task[None]] = []
        self._co2 = 650.0
        self._tick = 0

    @property
    def is_connected(self) -> bool:
        return True

    @property
    def device_info(self) -> dict[str, Any]:
        return {"connected": True, "fw": "sim", "board": "simulator", "ir": "YS-IRTM (simulado)", "port": "simulator"}

    def set_handlers(self, on_telemetry: TelemetryHandler, on_status: StatusHandler) -> None:
        self._on_telemetry = on_telemetry
        self._on_status = on_status

    async def start(self) -> None:
        self._tasks = [
            asyncio.create_task(self._main_sensor_loop()),
            asyncio.create_task(self._lora_loop()),
        ]
        if self._on_status:
            await self._on_status(self.device_info)

    async def stop(self) -> None:
        for task in self._tasks:
            task.cancel()
        await asyncio.gather(*self._tasks, return_exceptions=True)

    async def _main_sensor_loop(self) -> None:
        while True:
            self._tick += 1
            # Ciclo de ~20 min: acumula CO2 y "alguien ventila" al pasar 1500 ppm.
            self._co2 += random.uniform(5, 25)
            if self._co2 > 1500:
                self._co2 = 600
            temperature = 23.5 + 1.5 * math.sin(self._tick / 60) + random.uniform(-0.1, 0.1)
            humidity = 48 + 4 * math.cos(self._tick / 80) + random.uniform(-0.3, 0.3)
            if self._on_telemetry:
                await self._on_telemetry(
                    {"type": "telemetry", "co2": int(self._co2), "temp": round(temperature, 1), "hum": round(humidity, 1)}
                )
            await asyncio.sleep(TELEMETRY_INTERVAL_S)

    async def _lora_loop(self) -> None:
        while True:
            await asyncio.sleep(LORA_INTERVAL_S)
            if self._on_telemetry:
                await self._on_telemetry(
                    {
                        "type": "telemetry",
                        "node": "dormitorio",
                        "temp": round(21 + random.uniform(-0.4, 0.4), 1),
                        "hum": round(55 + random.uniform(-1, 1), 1),
                        "rssi": random.randint(-95, -70),
                    }
                )

    async def learn_ir(self) -> IRSignal:
        await asyncio.sleep(LEARN_DELAY_S)  # "el usuario presiona el botón"
        if random.random() < 0.1:
            raise HardwareError("ir_timeout", "No se recibió ninguna señal a tiempo (simulado)")
        return fake_nec_code()

    async def cancel_learning(self) -> None:
        return None

    async def send_ir(self, signal: IRSignal) -> None:
        await asyncio.sleep(0.12)  # una trama NEC dura ~68 ms + la confirmación del módulo
```

### Persistencia SQLite

```mermaid
erDiagram
    APPLIANCES ||--o{ COMMANDS : "tiene"
    COMMANDS ||--o{ CLIMATE_RULES : "on_command_id / off_command_id"
    READINGS {
        int id PK
        text source "main | dormitorio"
        int ts "epoch UTC"
        int co2 "ppm, nullable"
        real temp
        real hum
        int rssi
    }
    APPLIANCES {
        int id PK
        text name
        text room
        text last_command_name
        text last_command_at
    }
    COMMANDS {
        int id PK
        int appliance_id FK
        text name "único por equipo"
        int freq
        text pulses "JSON"
    }
    CLIMATE_RULES {
        int id PK
        text mode "cool | heat"
        real target_celsius
        real deadband_celsius
        int min_cycle_minutes
        int is_on
        text last_switch_at
    }
    SETTINGS {
        text key PK
        text value "JSON"
    }
```

**`backend/infrastructure/persistence/database.py`**

```python
"""Conexión SQLite y esquema. Repositorio "puro" (sqlite3 de la librería estándar).

¿Por qué no SQLAlchemy? Para un hogar alcanza y sobra con SQL plano: cero
dependencias, un único archivo .db fácil de respaldar, y si mañana migrás a
PostgreSQL solo reescribís esta carpeta (los puertos no cambian).
"""
from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS readings (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    source      TEXT    NOT NULL,
    ts          INTEGER NOT NULL,          -- epoch en segundos (UTC)
    co2         INTEGER,
    temp        REAL    NOT NULL,
    hum         REAL,
    rssi        INTEGER
);
CREATE INDEX IF NOT EXISTS idx_readings_source_ts ON readings(source, ts);

CREATE TABLE IF NOT EXISTS appliances (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT NOT NULL,
    room               TEXT NOT NULL,
    last_command_name  TEXT,
    last_command_at    TEXT
);

CREATE TABLE IF NOT EXISTS commands (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    appliance_id  INTEGER NOT NULL REFERENCES appliances(id) ON DELETE CASCADE,
    name          TEXT    NOT NULL,
    protocol      TEXT    NOT NULL DEFAULT 'NEC',
    code          TEXT    NOT NULL,        -- JSON: [0,255,69] = addr_hi, addr_lo, cmd
    created_at    TEXT    NOT NULL,
    UNIQUE (appliance_id, name)
);

CREATE TABLE IF NOT EXISTS climate_rules (
    id                 INTEGER PRIMARY KEY AUTOINCREMENT,
    name               TEXT    NOT NULL,
    mode               TEXT    NOT NULL CHECK (mode IN ('cool', 'heat')),
    enabled            INTEGER NOT NULL,
    sensor_source      TEXT    NOT NULL,
    target_celsius     REAL    NOT NULL,
    deadband_celsius   REAL    NOT NULL,
    on_command_id      INTEGER NOT NULL REFERENCES commands(id) ON DELETE CASCADE,
    off_command_id     INTEGER NOT NULL REFERENCES commands(id) ON DELETE CASCADE,
    min_cycle_minutes  INTEGER NOT NULL,
    is_on              INTEGER NOT NULL DEFAULT 0,
    last_switch_at     TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key    TEXT PRIMARY KEY,
    value  TEXT NOT NULL                   -- JSON
);
"""


class Database:
    """Una conexión compartida protegida por lock (SQLite + un solo proceso = simple y robusto)."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._lock = threading.RLock()
        self._connection = sqlite3.connect(path, check_same_thread=False, isolation_level=None)
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA journal_mode=WAL")   # lecturas y escrituras concurrentes
        self._connection.execute("PRAGMA foreign_keys=ON")
        self._connection.execute("PRAGMA synchronous=NORMAL")
        self._connection.executescript(SCHEMA)

    @contextmanager
    def transaction(self) -> Iterator[sqlite3.Connection]:
        with self._lock:
            self._connection.execute("BEGIN")
            try:
                yield self._connection
                self._connection.execute("COMMIT")
            except BaseException:
                self._connection.execute("ROLLBACK")
                raise

    def query(self, sql: str, parameters: tuple[object, ...] = ()) -> list[sqlite3.Row]:
        with self._lock:
            return self._connection.execute(sql, parameters).fetchall()

    def close(self) -> None:
        with self._lock:
            self._connection.close()
```

**`backend/infrastructure/persistence/sqlite_repositories.py`**

```python
"""Implementaciones SQLite de los puertos de persistencia."""
from __future__ import annotations

import json
import sqlite3
from datetime import UTC, datetime

from domain.entities import AlertRule, AlertState, Appliance, ClimateMode, ClimateRule, RemoteCommand, SensorReading
from domain.ports import (
    HistoryPoint,
    IApplianceRepository,
    IClimateRuleRepository,
    ICommandRepository,
    IReadingRepository,
    ISettingsRepository,
)
from domain.value_objects import AirQuality, CO2Level, IRSignal, TemperatureRange
from infrastructure.persistence.database import Database


def _to_iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _from_iso(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


# ----------------------------------------------------------------- lecturas
class SqliteReadingRepository(IReadingRepository):
    def __init__(self, database: Database) -> None:
        self._db = database

    def add(self, reading: SensorReading) -> None:
        with self._db.transaction() as connection:
            connection.execute(
                "INSERT INTO readings (source, ts, co2, temp, hum, rssi) VALUES (?, ?, ?, ?, ?, ?)",
                (
                    reading.source,
                    int(reading.timestamp.timestamp()),
                    reading.co2.ppm if reading.co2 else None,
                    reading.temperature_celsius,
                    reading.humidity_percent,
                    reading.rssi_dbm,
                ),
            )

    def latest_by_source(self) -> list[SensorReading]:
        rows = self._db.query(
            """
            SELECT r.* FROM readings r
            JOIN (SELECT source, MAX(id) AS max_id FROM readings GROUP BY source) last
              ON r.id = last.max_id
            ORDER BY r.source
            """
        )
        return [self._to_entity(row) for row in rows]

    def history(self, source: str, since: datetime, bucket_seconds: int) -> list[HistoryPoint]:
        rows = self._db.query(
            """
            SELECT (ts / ?) * ? AS bucket, AVG(co2) AS co2, AVG(temp) AS temp, AVG(hum) AS hum
            FROM readings
            WHERE source = ? AND ts >= ?
            GROUP BY bucket
            ORDER BY bucket
            """,
            (bucket_seconds, bucket_seconds, source, int(since.timestamp())),
        )
        return [
            HistoryPoint(
                timestamp=datetime.fromtimestamp(row["bucket"], UTC),
                co2=round(row["co2"], 0) if row["co2"] is not None else None,
                temperature_celsius=round(row["temp"], 2) if row["temp"] is not None else None,
                humidity_percent=round(row["hum"], 1) if row["hum"] is not None else None,
            )
            for row in rows
        ]

    def purge_older_than(self, cutoff: datetime) -> int:
        with self._db.transaction() as connection:
            cursor = connection.execute("DELETE FROM readings WHERE ts < ?", (int(cutoff.timestamp()),))
            return cursor.rowcount

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> SensorReading:
        return SensorReading(
            source=row["source"],
            timestamp=datetime.fromtimestamp(row["ts"], UTC),
            temperature_celsius=row["temp"],
            humidity_percent=row["hum"],
            co2=CO2Level(row["co2"]) if row["co2"] is not None else None,
            rssi_dbm=row["rssi"],
        )


# ----------------------------------------------------------- electrodomésticos
class SqliteApplianceRepository(IApplianceRepository):
    def __init__(self, database: Database) -> None:
        self._db = database

    def list(self) -> list[Appliance]:
        return [self._to_entity(row) for row in self._db.query("SELECT * FROM appliances ORDER BY room, name")]

    def get(self, appliance_id: int) -> Appliance | None:
        rows = self._db.query("SELECT * FROM appliances WHERE id = ?", (appliance_id,))
        return self._to_entity(rows[0]) if rows else None

    def save(self, appliance: Appliance) -> Appliance:
        values = (appliance.name, appliance.room, appliance.last_command_name, _to_iso(appliance.last_command_at))
        with self._db.transaction() as connection:
            if appliance.id is None:
                cursor = connection.execute(
                    "INSERT INTO appliances (name, room, last_command_name, last_command_at) VALUES (?, ?, ?, ?)",
                    values,
                )
                appliance.id = cursor.lastrowid
            else:
                connection.execute(
                    "UPDATE appliances SET name = ?, room = ?, last_command_name = ?, last_command_at = ? WHERE id = ?",
                    (*values, appliance.id),
                )
        return appliance

    def delete(self, appliance_id: int) -> bool:
        with self._db.transaction() as connection:
            return connection.execute("DELETE FROM appliances WHERE id = ?", (appliance_id,)).rowcount > 0

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> Appliance:
        return Appliance(
            id=row["id"],
            name=row["name"],
            room=row["room"],
            last_command_name=row["last_command_name"],
            last_command_at=_from_iso(row["last_command_at"]),
        )


# ---------------------------------------------------------------- comandos
class SqliteCommandRepository(ICommandRepository):
    def __init__(self, database: Database) -> None:
        self._db = database

    def list(self, appliance_id: int | None = None) -> list[RemoteCommand]:
        if appliance_id is None:
            rows = self._db.query("SELECT * FROM commands ORDER BY appliance_id, id")
        else:
            rows = self._db.query("SELECT * FROM commands WHERE appliance_id = ? ORDER BY id", (appliance_id,))
        return [self._to_entity(row) for row in rows]

    def get(self, command_id: int) -> RemoteCommand | None:
        rows = self._db.query("SELECT * FROM commands WHERE id = ?", (command_id,))
        return self._to_entity(rows[0]) if rows else None

    def find_by_name(self, appliance_id: int, name: str) -> RemoteCommand | None:
        rows = self._db.query(
            "SELECT * FROM commands WHERE appliance_id = ? AND name = ? COLLATE NOCASE", (appliance_id, name)
        )
        return self._to_entity(rows[0]) if rows else None

    def save(self, command: RemoteCommand) -> RemoteCommand:
        values = (
            command.appliance_id,
            command.name,
            command.signal.protocol,
            json.dumps(list(command.signal.code)),
            _to_iso(command.created_at),
        )
        with self._db.transaction() as connection:
            if command.id is None:
                cursor = connection.execute(
                    "INSERT INTO commands (appliance_id, name, protocol, code, created_at) VALUES (?, ?, ?, ?, ?)",
                    values,
                )
                command.id = cursor.lastrowid
            else:
                connection.execute(
                    "UPDATE commands SET appliance_id = ?, name = ?, protocol = ?, code = ?, created_at = ? WHERE id = ?",
                    (*values, command.id),
                )
        return command

    def delete(self, command_id: int) -> bool:
        with self._db.transaction() as connection:
            return connection.execute("DELETE FROM commands WHERE id = ?", (command_id,)).rowcount > 0

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> RemoteCommand:
        return RemoteCommand(
            id=row["id"],
            appliance_id=row["appliance_id"],
            name=row["name"],
            signal=IRSignal.from_bytes(json.loads(row["code"])),
            created_at=_from_iso(row["created_at"]) or datetime.now(UTC),
        )


# ------------------------------------------------------------ reglas de clima
class SqliteClimateRuleRepository(IClimateRuleRepository):
    def __init__(self, database: Database) -> None:
        self._db = database

    def list(self) -> list[ClimateRule]:
        return [self._to_entity(row) for row in self._db.query("SELECT * FROM climate_rules ORDER BY id")]

    def get(self, rule_id: int) -> ClimateRule | None:
        rows = self._db.query("SELECT * FROM climate_rules WHERE id = ?", (rule_id,))
        return self._to_entity(rows[0]) if rows else None

    def save(self, rule: ClimateRule) -> ClimateRule:
        values = (
            rule.name,
            rule.mode.value,
            int(rule.enabled),
            rule.sensor_source,
            rule.temperature.target_celsius,
            rule.temperature.deadband_celsius,
            rule.on_command_id,
            rule.off_command_id,
            rule.min_cycle_minutes,
            int(rule.is_on),
            _to_iso(rule.last_switch_at),
        )
        with self._db.transaction() as connection:
            if rule.id is None:
                cursor = connection.execute(
                    """INSERT INTO climate_rules (name, mode, enabled, sensor_source, target_celsius,
                       deadband_celsius, on_command_id, off_command_id, min_cycle_minutes, is_on, last_switch_at)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    values,
                )
                rule.id = cursor.lastrowid
            else:
                connection.execute(
                    """UPDATE climate_rules SET name = ?, mode = ?, enabled = ?, sensor_source = ?,
                       target_celsius = ?, deadband_celsius = ?, on_command_id = ?, off_command_id = ?,
                       min_cycle_minutes = ?, is_on = ?, last_switch_at = ? WHERE id = ?""",
                    (*values, rule.id),
                )
        return rule

    def delete(self, rule_id: int) -> bool:
        with self._db.transaction() as connection:
            return connection.execute("DELETE FROM climate_rules WHERE id = ?", (rule_id,)).rowcount > 0

    @staticmethod
    def _to_entity(row: sqlite3.Row) -> ClimateRule:
        return ClimateRule(
            id=row["id"],
            name=row["name"],
            mode=ClimateMode(row["mode"]),
            enabled=bool(row["enabled"]),
            sensor_source=row["sensor_source"],
            temperature=TemperatureRange(row["target_celsius"], row["deadband_celsius"]),
            on_command_id=row["on_command_id"],
            off_command_id=row["off_command_id"],
            min_cycle_minutes=row["min_cycle_minutes"],
            is_on=bool(row["is_on"]),
            last_switch_at=_from_iso(row["last_switch_at"]),
        )


# ------------------------------------------------------------- configuración
class SqliteSettingsRepository(ISettingsRepository):
    def __init__(self, database: Database, initial_chat_ids: list[str] | None = None) -> None:
        self._db = database
        if initial_chat_ids and self._get("telegram_chat_ids") is None:
            self._set("telegram_chat_ids", initial_chat_ids)

    def _get(self, key: str) -> object | None:
        rows = self._db.query("SELECT value FROM settings WHERE key = ?", (key,))
        return json.loads(rows[0]["value"]) if rows else None

    def _set(self, key: str, value: object) -> None:
        with self._db.transaction() as connection:
            connection.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value)),
            )

    def get_alert_rule(self) -> AlertRule:
        stored = self._get("alert_rule")
        return AlertRule(**stored) if isinstance(stored, dict) else AlertRule()

    def save_alert_rule(self, rule: AlertRule) -> None:
        self._set("alert_rule", rule.__dict__)

    def get_alert_state(self) -> AlertState:
        stored = self._get("alert_state")
        if not isinstance(stored, dict):
            return AlertState()
        last_level = stored.get("last_notified_level")
        return AlertState(
            level=AirQuality(stored["level"]),
            last_notified_at=_from_iso(stored.get("last_notified_at")),
            last_notified_level=AirQuality(last_level) if last_level else None,
        )

    def save_alert_state(self, state: AlertState) -> None:
        self._set(
            "alert_state",
            {
                "level": state.level.value,
                "last_notified_at": _to_iso(state.last_notified_at),
                "last_notified_level": state.last_notified_level.value if state.last_notified_level else None,
            },
        )

    def get_telegram_chat_ids(self) -> list[str]:
        stored = self._get("telegram_chat_ids")
        return [str(chat) for chat in stored] if isinstance(stored, list) else []

    def save_telegram_chat_ids(self, chat_ids: list[str]) -> None:
        self._set("telegram_chat_ids", [chat.strip() for chat in chat_ids if chat.strip()])
```

🔧 **Nota de ingeniería — ¿cuánto crece la base?** Una lectura cada 5 s son 17 280 filas por día y ~6,3 millones por año (~300 MB). Por eso hay una **purga automática** (`HISTORY_RETENTION_DAYS=400`) y el historial se consulta agregado en *buckets* (10 min para 24 h, 1 h para 7 días): el celular recibe 150 puntos, no 17 000.

### Notificaciones: Telegram

**Guía rápida para crear el bot (5 minutos):**

1. En Telegram, abrí un chat con **@BotFather** y enviá `/newbot`.
2. Elegí un nombre ("Central de Confort") y un usuario terminado en `bot` (`confort_casa_bot`).
3. BotFather te responde con un **token** del tipo `123456:ABC-DEF...`. Va en `TELEGRAM_BOT_TOKEN` del `.env`. **Es una contraseña: no la compartas ni la subas a git.**
4. Cada persona abre el chat con el bot y le envía `/start` (un bot no puede escribirle a quien nunca le habló).
5. Para conocer cada `chat_id`, abrí en el navegador `https://api.telegram.org/bot<TOKEN>/getUpdates` y buscá `"chat":{"id":123456789`. También sirve crear un **grupo** con los dos y el bot: el id del grupo es negativo (`-100…`).
6. Cargá los ids en **Ajustes → Telegram** y tocá *Enviar mensaje de prueba*.

**`backend/infrastructure/notifications/telegram_notifier.py`**

```python
"""TelegramNotifierAdapter: envía mensajes a uno o varios chats con la Bot API (HTTPS saliente).

No requiere abrir puertos: el backend "llama" a Telegram, nunca al revés.
"""
from __future__ import annotations

import logging
from collections.abc import Callable

import httpx

from domain.ports import INotifier

logger = logging.getLogger(__name__)

TELEGRAM_API = "https://api.telegram.org"


class TelegramNotifierAdapter(INotifier):
    def __init__(
        self,
        bot_token: str,
        chat_ids_provider: Callable[[], list[str]],
        client: httpx.AsyncClient | None = None,
    ) -> None:
        self._bot_token = bot_token
        self._chat_ids_provider = chat_ids_provider  # se lee en cada envío: cambios en la web aplican al instante
        self._client = client or httpx.AsyncClient(timeout=10)

    @property
    def is_configured(self) -> bool:
        return bool(self._bot_token)

    async def notify(self, message: str) -> None:
        if not self._bot_token:
            logger.info("Telegram sin configurar. Mensaje: %s", message)
            return
        chat_ids = self._chat_ids_provider()
        if not chat_ids:
            logger.info("Sin chats de Telegram configurados. Mensaje: %s", message)
            return
        url = f"{TELEGRAM_API}/bot{self._bot_token}/sendMessage"
        failures: list[str] = []
        for chat_id in chat_ids:
            try:
                response = await self._client.post(url, json={"chat_id": chat_id, "text": message})
                if response.status_code != 200:
                    failures.append(f"{chat_id}: HTTP {response.status_code} {response.text[:120]}")
            except httpx.HTTPError as exc:
                failures.append(f"{chat_id}: {exc.__class__.__name__}")
        if failures:
            raise RuntimeError("Telegram falló para " + "; ".join(failures))

    async def aclose(self) -> None:
        await self._client.aclose()
```

### Autenticación: Google + sesión propia

**`backend/infrastructure/auth/google_auth_verifier.py`**

```python
"""Adaptadores de autenticación.

GoogleAuthVerifier valida el `id_token` (JWT firmado por Google) que el
frontend obtiene con "Continuar con Google":
  * firma (claves públicas de Google), expiración y emisor,
  * audiencia == nuestro GOOGLE_CLIENT_ID (el token fue emitido PARA esta app),
  * email verificado y presente en ALLOWED_EMAILS (lista blanca del hogar).
"""
from __future__ import annotations

import logging

from google.auth.transport import requests as google_requests
from google.oauth2 import id_token

from domain.exceptions import AccessDeniedError
from domain.ports import IAuthVerifier, UserIdentity

logger = logging.getLogger(__name__)

GOOGLE_ISSUERS = {"accounts.google.com", "https://accounts.google.com"}


class GoogleAuthVerifier(IAuthVerifier):
    def __init__(self, client_id: str, allowed_emails: frozenset[str]) -> None:
        if not client_id:
            logger.warning("GOOGLE_CLIENT_ID vacío: el login con Google no funcionará")
        self._client_id = client_id
        self._allowed_emails = allowed_emails
        self._request = google_requests.Request()  # cachea las claves públicas de Google

    def verify(self, credential: str) -> UserIdentity:
        try:
            claims = id_token.verify_oauth2_token(
                credential, self._request, self._client_id, clock_skew_in_seconds=10
            )
        except ValueError as exc:
            raise AccessDeniedError(f"Token de Google inválido: {exc}") from exc

        if claims.get("iss") not in GOOGLE_ISSUERS:
            raise AccessDeniedError("Emisor del token desconocido")
        email = str(claims.get("email", "")).lower()
        if not email or not claims.get("email_verified", False):
            raise AccessDeniedError("La cuenta de Google no tiene un email verificado")
        if email not in self._allowed_emails:
            logger.warning("Intento de acceso de un email no autorizado: %s", email)
            raise AccessDeniedError(f"{email} no está en la lista de cuentas autorizadas")
        return UserIdentity(email=email, name=str(claims.get("name", email)), picture=claims.get("picture"))


class DevAuthVerifier(IAuthVerifier):
    """Solo para desarrollo local (DEV_LOGIN_ENABLED=true): acepta cualquier email de la lista blanca."""

    def __init__(self, allowed_emails: frozenset[str]) -> None:
        self._allowed_emails = allowed_emails

    def verify(self, credential: str) -> UserIdentity:
        email = credential.strip().lower()
        if email not in self._allowed_emails:
            raise AccessDeniedError(f"{email} no está en la lista de cuentas autorizadas")
        return UserIdentity(email=email, name=email.split("@")[0].title())
```

**`backend/infrastructure/auth/session_manager.py`**

```python
"""Sesiones propias: JWT HS256 firmado con SESSION_SECRET, guardado en cookie HttpOnly.

¿Por qué no reutilizar el id_token de Google como sesión? Dura solo 1 hora y
pertenece a Google. Tras validarlo UNA vez, emitimos nuestra propia sesión
(30 días por defecto) que el navegador envía sola y JavaScript no puede leer.
"""
from __future__ import annotations

from datetime import datetime, timedelta

import jwt

from domain.exceptions import AccessDeniedError
from domain.ports import IClock, UserIdentity

SESSION_COOKIE = "cc_session"
ALGORITHM = "HS256"
ISSUER = "central-confort"


class SessionManager:
    def __init__(self, secret: str, lifetime: timedelta, allowed_emails: frozenset[str], clock: IClock) -> None:
        if len(secret) < 32:
            raise ValueError("SESSION_SECRET debe tener al menos 32 caracteres (ver Fase 6)")
        self._secret = secret
        self._lifetime = lifetime
        self._allowed_emails = allowed_emails
        self._clock = clock

    @property
    def max_age_seconds(self) -> int:
        return int(self._lifetime.total_seconds())

    def issue(self, user: UserIdentity) -> str:
        now: datetime = self._clock.now()
        payload = {
            "iss": ISSUER,
            "sub": user.email,
            "name": user.name,
            "picture": user.picture,
            "iat": int(now.timestamp()),
            "exp": int((now + self._lifetime).timestamp()),
        }
        return jwt.encode(payload, self._secret, algorithm=ALGORITHM)

    def read(self, token: str | None) -> UserIdentity:
        if not token:
            raise AccessDeniedError("Sesión ausente")
        try:
            payload = jwt.decode(token, self._secret, algorithms=[ALGORITHM], issuer=ISSUER)
        except jwt.PyJWTError as exc:
            raise AccessDeniedError("Sesión inválida o vencida") from exc
        email = str(payload.get("sub", "")).lower()
        # Si sacás a alguien de ALLOWED_EMAILS, pierde acceso aunque tenga una sesión vigente.
        if email not in self._allowed_emails:
            raise AccessDeniedError("La cuenta ya no está autorizada")
        return UserIdentity(email=email, name=str(payload.get("name", email)), picture=payload.get("picture"))
```

---

## 4.4 Capa `presentation/` — FastAPI, WebSocket y Composition Root

### Composition Root

**`backend/presentation/container.py`**

```python
"""Composition Root: el ÚNICO lugar que conoce todas las piezas concretas y las enchufa.

Cambiar USB por Ethernet/MQTT, o SQLite por PostgreSQL, es cambiar una línea acá.
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import timedelta

from application.use_cases import (
    CaptureDraftStore,
    EvaluateClimateAutomation,
    EvaluateCO2Alerts,
    ProcessTelemetry,
    SaveLearnedCommand,
    SendIRCommand,
    StartIRLearning,
    TestCapturedSignal,
)
from domain.ports import IAuthVerifier, IClock, ISerialGateway
from infrastructure.auth.google_auth_verifier import DevAuthVerifier, GoogleAuthVerifier
from infrastructure.auth.session_manager import SessionManager
from infrastructure.config.clock import SystemClock
from infrastructure.config.settings import Settings
from infrastructure.hardware.arduino_serial_adapter import ArduinoSerialAdapter
from infrastructure.hardware.simulated_gateway import SimulatedGateway
from infrastructure.notifications.telegram_notifier import TelegramNotifierAdapter
from infrastructure.persistence.database import Database
from infrastructure.persistence.sqlite_repositories import (
    SqliteApplianceRepository,
    SqliteClimateRuleRepository,
    SqliteCommandRepository,
    SqliteReadingRepository,
    SqliteSettingsRepository,
)
from presentation.websockets.connection_hub import ConnectionHub


@dataclass
class Container:
    settings: Settings
    clock: IClock
    database: Database
    hub: ConnectionHub
    gateway: ISerialGateway
    notifier: TelegramNotifierAdapter
    readings: SqliteReadingRepository
    appliances: SqliteApplianceRepository
    commands: SqliteCommandRepository
    climate_rules: SqliteClimateRuleRepository
    settings_repo: SqliteSettingsRepository
    google_verifier: IAuthVerifier
    dev_verifier: IAuthVerifier | None
    sessions: SessionManager
    drafts: CaptureDraftStore
    process_telemetry: ProcessTelemetry
    evaluate_alerts: EvaluateCO2Alerts
    evaluate_climate: EvaluateClimateAutomation
    send_command: SendIRCommand
    start_learning: StartIRLearning
    test_capture: TestCapturedSignal
    save_learned: SaveLearnedCommand


def build_gateway(settings: Settings) -> ISerialGateway:
    if settings.serial_port.lower() == "simulator":
        return SimulatedGateway()
    return ArduinoSerialAdapter(settings.serial_port, settings.serial_baud)


def build_container(settings: Settings, gateway: ISerialGateway | None = None) -> Container:
    clock = SystemClock()
    database = Database(settings.database_path)
    hub = ConnectionHub()
    gateway = gateway or build_gateway(settings)

    readings = SqliteReadingRepository(database)
    appliances = SqliteApplianceRepository(database)
    commands = SqliteCommandRepository(database)
    climate_rules = SqliteClimateRuleRepository(database)
    settings_repo = SqliteSettingsRepository(database, settings.initial_chat_ids)

    notifier = TelegramNotifierAdapter(settings.telegram_bot_token, settings_repo.get_telegram_chat_ids)
    allowed = settings.allowed_email_set

    evaluate_alerts = EvaluateCO2Alerts(settings_repo, notifier, hub, clock)
    send_command = SendIRCommand(gateway, appliances, commands, hub, clock)
    evaluate_climate = EvaluateClimateAutomation(climate_rules, send_command, notifier, clock)
    process_telemetry = ProcessTelemetry(readings, settings_repo, evaluate_alerts, evaluate_climate, hub, clock)
    drafts = CaptureDraftStore(clock)

    return Container(
        settings=settings,
        clock=clock,
        database=database,
        hub=hub,
        gateway=gateway,
        notifier=notifier,
        readings=readings,
        appliances=appliances,
        commands=commands,
        climate_rules=climate_rules,
        settings_repo=settings_repo,
        google_verifier=GoogleAuthVerifier(settings.google_client_id, allowed),
        dev_verifier=DevAuthVerifier(allowed) if settings.dev_login_enabled else None,
        sessions=SessionManager(settings.session_secret, timedelta(hours=settings.session_hours), allowed, clock),
        drafts=drafts,
        process_telemetry=process_telemetry,
        evaluate_alerts=evaluate_alerts,
        evaluate_climate=evaluate_climate,
        send_command=send_command,
        start_learning=StartIRLearning(gateway, drafts, hub),
        test_capture=TestCapturedSignal(gateway, drafts),
        save_learned=SaveLearnedCommand(appliances, commands, drafts, clock),
    )
```

### Middleware de autenticación

**`backend/presentation/api/dependencies.py`**

```python
"""Dependencias de FastAPI: acceso al contenedor y "middleware" de autenticación."""
from __future__ import annotations

from typing import Annotated

from fastapi import Depends, HTTPException, Request, WebSocket, status

from domain.exceptions import AccessDeniedError
from domain.ports import UserIdentity
from infrastructure.auth.session_manager import SESSION_COOKIE
from presentation.container import Container


def get_container(request: Request) -> Container:
    return request.app.state.container


ContainerDep = Annotated[Container, Depends(get_container)]


def require_user(request: Request, container: ContainerDep) -> UserIdentity:
    """Protege un router entero: sin cookie de sesión válida → 401."""
    try:
        return container.sessions.read(request.cookies.get(SESSION_COOKIE))
    except AccessDeniedError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail=str(exc)) from exc


CurrentUser = Annotated[UserIdentity, Depends(require_user)]


def websocket_user(websocket: WebSocket) -> UserIdentity | None:
    container: Container = websocket.app.state.container
    try:
        return container.sessions.read(websocket.cookies.get(SESSION_COOKIE))
    except AccessDeniedError:
        return None
```

### Routers REST

| Método | Ruta | Descripción | Auth |
| :--- | :--- | :--- | :-: |
| GET | `/api/auth/config` | `google_client_id` para el botón | Pública |
| POST | `/api/auth/google` | Valida `id_token`, emite cookie | Pública |
| POST | `/api/auth/logout` · GET `/api/auth/me` | Sesión | ✔ / ✔ |
| GET | `/api/status` | Estado del Arduino | ✔ |
| GET | `/api/readings/latest` | Última lectura por ambiente | ✔ |
| GET | `/api/readings/history?source=main&range=24h` | Historial agregado | ✔ |
| GET/POST/PUT/DELETE | `/api/appliances[/{id}]` | Equipos | ✔ |
| POST | `/api/commands/{id}/send` | **Disparar un botón** | ✔ |
| POST | `/api/ir/learn` · `/api/ir/test` · `/api/ir/cancel` | Wizard IR | ✔ |
| POST | `/api/appliances/{id}/commands` | Guardar botón aprendido | ✔ |
| GET/PUT | `/api/settings/alerts` · `/api/settings/telegram` | Configuración | ✔ |
| CRUD | `/api/settings/climate-rules` | Reglas de clima | ✔ |
| WS | `/ws` | Stream en vivo | ✔ (cookie) |

**`backend/presentation/api/routers/auth.py`**

```python
"""Router de autenticación: Google → validación → allowlist → cookie de sesión."""
from __future__ import annotations

from fastapi import APIRouter, HTTPException, Response, status

from application.dto.api_models import AuthConfigDTO, GoogleLoginIn, UserDTO
from domain.exceptions import AccessDeniedError
from domain.ports import UserIdentity
from infrastructure.auth.session_manager import SESSION_COOKIE
from presentation.api.dependencies import ContainerDep, CurrentUser

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _set_session_cookie(response: Response, container: ContainerDep, user: UserIdentity) -> None:
    response.set_cookie(
        SESSION_COOKIE,
        container.sessions.issue(user),
        max_age=container.sessions.max_age_seconds,
        httponly=True,            # JavaScript no puede leerla (mitiga XSS)
        secure=container.settings.cookie_secure,  # solo por HTTPS
        samesite="strict",        # no viaja en pedidos de otros sitios (mitiga CSRF)
        path="/",
    )


@router.get("/config", response_model=AuthConfigDTO)
def auth_config(container: ContainerDep) -> AuthConfigDTO:
    """Público: el frontend necesita el client_id para dibujar el botón de Google."""
    return AuthConfigDTO(
        google_client_id=container.settings.google_client_id,
        dev_login_enabled=container.dev_verifier is not None,
    )


@router.post("/google", response_model=UserDTO)
def login_with_google(body: GoogleLoginIn, response: Response, container: ContainerDep) -> UserDTO:
    try:
        user = container.google_verifier.verify(body.credential)
    except AccessDeniedError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    _set_session_cookie(response, container, user)
    return UserDTO(email=user.email, name=user.name, picture=user.picture)


@router.post("/dev", response_model=UserDTO)
def login_dev(body: GoogleLoginIn, response: Response, container: ContainerDep) -> UserDTO:
    """Atajo de desarrollo: 'credential' es directamente el email. Deshabilitado por defecto."""
    if container.dev_verifier is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND)
    try:
        user = container.dev_verifier.verify(body.credential)
    except AccessDeniedError as exc:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail=str(exc)) from exc
    _set_session_cookie(response, container, user)
    return UserDTO(email=user.email, name=user.name, picture=user.picture)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(response: Response) -> None:
    response.delete_cookie(SESSION_COOKIE, path="/")


@router.get("/me", response_model=UserDTO)
def me(user: CurrentUser) -> UserDTO:
    return UserDTO(email=user.email, name=user.name, picture=user.picture)
```

**`backend/presentation/api/routers/telemetry.py`**

```python
"""Router de telemetría: última lectura por ambiente, historial y estado del Arduino."""
from __future__ import annotations

from datetime import timedelta
from typing import Literal

from fastapi import APIRouter, Depends

from application.dto.api_models import DeviceStatusDTO, HistoryPointDTO, ReadingDTO
from presentation.api.dependencies import ContainerDep, require_user

router = APIRouter(prefix="/api", tags=["telemetry"], dependencies=[Depends(require_user)])

# rango → (ventana, tamaño del bucket). 24 h en buckets de 10 min = 144 puntos;
# 7 días en buckets de 1 h = 168 puntos: livianos para un celular.
RANGES = {"24h": (timedelta(hours=24), 600), "7d": (timedelta(days=7), 3600)}


@router.get("/status", response_model=DeviceStatusDTO)
def device_status(container: ContainerDep) -> DeviceStatusDTO:
    return DeviceStatusDTO(**container.gateway.device_info)


@router.get("/readings/latest", response_model=list[ReadingDTO])
def latest_readings(container: ContainerDep) -> list[ReadingDTO]:
    rule = container.settings_repo.get_alert_rule()
    return [
        ReadingDTO.from_entity(
            reading,
            reading.co2.classify(rule.warning_ppm, rule.critical_ppm).value if reading.co2 else None,
        )
        for reading in container.readings.latest_by_source()
    ]


@router.get("/readings/history", response_model=list[HistoryPointDTO])
def readings_history(
    container: ContainerDep, source: str = "main", range: Literal["24h", "7d"] = "24h"  # noqa: A002
) -> list[HistoryPointDTO]:
    window, bucket_seconds = RANGES[range]
    since = container.clock.now() - window
    return [HistoryPointDTO.from_point(point) for point in container.readings.history(source, since, bucket_seconds)]
```

**`backend/presentation/api/routers/appliances.py`**

```python
"""Router de electrodomésticos, botones (control remoto universal) y seteo IR (wizard)."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from application.dto.api_models import (
    ApplianceDTO,
    ApplianceIn,
    CapturedSignalDTO,
    CommandDTO,
    SaveCommandIn,
    TestCaptureIn,
)
from domain.entities import Appliance
from presentation.api.dependencies import ContainerDep, require_user

router = APIRouter(prefix="/api", tags=["appliances"], dependencies=[Depends(require_user)])


def _appliance_dto(container: ContainerDep, appliance: Appliance) -> ApplianceDTO:
    assert appliance.id is not None
    return ApplianceDTO.from_entity(appliance, container.commands.list(appliance.id))


# ------------------------------------------------------------ electrodomésticos
@router.get("/appliances", response_model=list[ApplianceDTO])
def list_appliances(container: ContainerDep) -> list[ApplianceDTO]:
    return [_appliance_dto(container, appliance) for appliance in container.appliances.list()]


@router.post("/appliances", response_model=ApplianceDTO, status_code=status.HTTP_201_CREATED)
def create_appliance(body: ApplianceIn, container: ContainerDep) -> ApplianceDTO:
    appliance = container.appliances.save(Appliance(id=None, name=body.name, room=body.room))
    return _appliance_dto(container, appliance)


@router.put("/appliances/{appliance_id}", response_model=ApplianceDTO)
def update_appliance(appliance_id: int, body: ApplianceIn, container: ContainerDep) -> ApplianceDTO:
    appliance = container.appliances.get(appliance_id)
    if appliance is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Equipo inexistente")
    updated = Appliance(
        id=appliance.id,
        name=body.name,
        room=body.room,
        last_command_name=appliance.last_command_name,
        last_command_at=appliance.last_command_at,
    )
    return _appliance_dto(container, container.appliances.save(updated))


@router.delete("/appliances/{appliance_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_appliance(appliance_id: int, container: ContainerDep) -> None:
    if not container.appliances.delete(appliance_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Equipo inexistente")


# ------------------------------------------------------------ botones
@router.post("/commands/{command_id}/send", response_model=ApplianceDTO)
async def send_command(command_id: int, container: ContainerDep) -> ApplianceDTO:
    result = await container.send_command.execute(command_id)
    return _appliance_dto(container, result.appliance)


@router.delete("/commands/{command_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_command(command_id: int, container: ContainerDep) -> None:
    if not container.commands.delete(command_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Botón inexistente")


# ------------------------------------------------------------ seteo IR (wizard paso 3)
@router.post("/ir/learn", response_model=CapturedSignalDTO)
async def learn_signal(container: ContainerDep) -> CapturedSignalDTO:
    """Bloquea hasta capturar (≤ 20 s). El progreso también se difunde por WebSocket."""
    draft = await container.start_learning.execute()
    return CapturedSignalDTO(
        capture_id=draft.capture_id,
        protocol=draft.signal.protocol,
        code=list(draft.signal.code),
        hex=draft.signal.hex,
    )


@router.post("/ir/cancel", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_learning(container: ContainerDep) -> None:
    await container.gateway.cancel_learning()


@router.post("/ir/test", status_code=status.HTTP_204_NO_CONTENT)
async def test_signal(body: TestCaptureIn, container: ContainerDep) -> None:
    await container.test_capture.execute(body.capture_id)


@router.post(
    "/appliances/{appliance_id}/commands", response_model=CommandDTO, status_code=status.HTTP_201_CREATED
)
def save_learned_command(appliance_id: int, body: SaveCommandIn, container: ContainerDep) -> CommandDTO:
    command = container.save_learned.execute(appliance_id, body.name, body.capture_id, body.replace_existing)
    return CommandDTO.from_entity(command)
```

**`backend/presentation/api/routers/settings.py`**

```python
"""Router de configuración: alertas de CO2, Telegram y reglas de clima Verano/Invierno."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status

from application.dto.api_models import AlertRuleDTO, ClimateRuleDTO, ClimateRuleIn, TelegramSettingsDTO
from domain.entities import ClimateMode, ClimateRule
from domain.exceptions import InvalidValueError
from domain.value_objects import TemperatureRange
from presentation.api.dependencies import ContainerDep, require_user

router = APIRouter(prefix="/api/settings", tags=["settings"], dependencies=[Depends(require_user)])


# ------------------------------------------------------------ alertas de CO2
@router.get("/alerts", response_model=AlertRuleDTO)
def get_alert_rule(container: ContainerDep) -> AlertRuleDTO:
    return AlertRuleDTO.from_entity(container.settings_repo.get_alert_rule())


@router.put("/alerts", response_model=AlertRuleDTO)
def update_alert_rule(body: AlertRuleDTO, container: ContainerDep) -> AlertRuleDTO:
    rule = body.to_entity()  # valida rearme < advertencia < crítico (InvalidValueError → 422)
    container.settings_repo.save_alert_rule(rule)
    return AlertRuleDTO.from_entity(rule)


# ------------------------------------------------------------ Telegram
@router.get("/telegram", response_model=TelegramSettingsDTO)
def get_telegram(container: ContainerDep) -> TelegramSettingsDTO:
    return TelegramSettingsDTO(
        chat_ids=container.settings_repo.get_telegram_chat_ids(),
        bot_configured=container.notifier.is_configured,
    )


@router.put("/telegram", response_model=TelegramSettingsDTO)
def update_telegram(body: TelegramSettingsDTO, container: ContainerDep) -> TelegramSettingsDTO:
    for chat_id in body.chat_ids:
        if not chat_id.strip().lstrip("-").isdigit():
            raise InvalidValueError(f"'{chat_id}' no parece un chat_id de Telegram (debe ser numérico)")
    container.settings_repo.save_telegram_chat_ids(body.chat_ids)
    return get_telegram(container)


@router.post("/telegram/test", status_code=status.HTTP_204_NO_CONTENT)
async def test_telegram(container: ContainerDep) -> None:
    if not container.notifier.is_configured:
        raise HTTPException(status.HTTP_409_CONFLICT, "Falta TELEGRAM_BOT_TOKEN en el .env del servidor")
    try:
        await container.notifier.notify("👋 Prueba desde la Central de Confort: ¡las alertas llegan bien!")
    except RuntimeError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, str(exc)) from exc


# ------------------------------------------------------------ reglas de clima
def _rule_from_body(body: ClimateRuleIn, container: ContainerDep, existing: ClimateRule | None) -> ClimateRule:
    for command_id in (body.on_command_id, body.off_command_id):
        if container.commands.get(command_id) is None:
            raise InvalidValueError(f"El botón {command_id} no existe")
    return ClimateRule(
        id=existing.id if existing else None,
        name=body.name,
        mode=ClimateMode(body.mode),
        enabled=body.enabled,
        sensor_source=body.sensor_source,
        temperature=TemperatureRange(body.target_celsius, body.deadband_celsius),
        on_command_id=body.on_command_id,
        off_command_id=body.off_command_id,
        min_cycle_minutes=body.min_cycle_minutes,
        is_on=existing.is_on if existing else False,
        last_switch_at=existing.last_switch_at if existing else None,
    )


@router.get("/climate-rules", response_model=list[ClimateRuleDTO])
def list_climate_rules(container: ContainerDep) -> list[ClimateRuleDTO]:
    return [ClimateRuleDTO.from_entity(rule) for rule in container.climate_rules.list()]


@router.post("/climate-rules", response_model=ClimateRuleDTO, status_code=status.HTTP_201_CREATED)
def create_climate_rule(body: ClimateRuleIn, container: ContainerDep) -> ClimateRuleDTO:
    rule = container.climate_rules.save(_rule_from_body(body, container, None))
    return ClimateRuleDTO.from_entity(rule)


@router.put("/climate-rules/{rule_id}", response_model=ClimateRuleDTO)
def update_climate_rule(rule_id: int, body: ClimateRuleIn, container: ContainerDep) -> ClimateRuleDTO:
    existing = container.climate_rules.get(rule_id)
    if existing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Regla inexistente")
    rule = container.climate_rules.save(_rule_from_body(body, container, existing))
    return ClimateRuleDTO.from_entity(rule)


@router.delete("/climate-rules/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_climate_rule(rule_id: int, container: ContainerDep) -> None:
    if not container.climate_rules.delete(rule_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Regla inexistente")
```

### WebSocket

**Eventos que viajan por `/ws`:**

| `type` | Cuándo | Campos |
| :--- | :--- | :--- |
| `device_status` | Al conectar y cuando el Arduino se conecta/desconecta | `connected`, `fw`, `board`, `ir`, `port` |
| `telemetry` | Cada lectura | `source`, `timestamp`, `co2`, `temp`, `hum`, `rssi`, `air_quality` |
| `alert` | Cambio de nivel de CO₂ | `level`, `previous`, `co2` |
| `ir_learning` | Progreso del wizard | `status` (`listening`/`captured`/`failed`), `hex` (al capturar), `code`/`detail` (al fallar) |
| `command_sent` | Alguien (o una regla) usó un botón | `appliance_id`, `command_id`, `command_name`, `origin`, `at` |

**`backend/presentation/websockets/connection_hub.py`**

```python
"""ConnectionHub: adaptador de IEventPublisher que difunde eventos a todos los WebSockets."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket

from domain.ports import IEventPublisher

logger = logging.getLogger(__name__)


class ConnectionHub(IEventPublisher):
    def __init__(self) -> None:
        self._clients: set[WebSocket] = set()
        self._lock = asyncio.Lock()

    @property
    def client_count(self) -> int:
        return len(self._clients)

    async def connect(self, websocket: WebSocket) -> None:
        await websocket.accept()
        async with self._lock:
            self._clients.add(websocket)

    async def disconnect(self, websocket: WebSocket) -> None:
        async with self._lock:
            self._clients.discard(websocket)

    async def publish(self, event: dict[str, Any]) -> None:
        if not self._clients:
            return
        text = json.dumps(event, default=str)
        async with self._lock:
            clients = list(self._clients)
        results = await asyncio.gather(*(client.send_text(text) for client in clients), return_exceptions=True)
        for client, result in zip(clients, results, strict=True):
            if isinstance(result, Exception):
                logger.debug("Cliente WebSocket caído: %s", result)
                await self.disconnect(client)
```

**`backend/presentation/websockets/routes.py`**

```python
"""Endpoint WebSocket /ws: stream en vivo de telemetría, alertas, aprendizaje IR y estado."""
from __future__ import annotations

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, status

from presentation.api.dependencies import websocket_user
from presentation.container import Container

router = APIRouter()


@router.websocket("/ws")
async def live_stream(websocket: WebSocket) -> None:
    if websocket_user(websocket) is None:
        # La cookie HttpOnly viaja sola en el handshake (mismo origen): sin sesión, afuera.
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return
    container: Container = websocket.app.state.container
    await container.hub.connect(websocket)
    try:
        await websocket.send_json({"type": "device_status", **container.gateway.device_info})
        while True:
            # El cliente solo manda "ping" para mantener viva la conexión a través de proxies.
            message = await websocket.receive_text()
            if message == "ping":
                await websocket.send_text('{"type":"pong"}')
    except WebSocketDisconnect:
        pass
    finally:
        await container.hub.disconnect(websocket)
```

### `main.py`

**`backend/presentation/main.py`**

```python
"""Punto de entrada FastAPI.

Ejecutar desde la carpeta backend/:
    uvicorn presentation.main:app --host 127.0.0.1 --port 8000
"""
from __future__ import annotations

import asyncio
import logging
import mimetypes
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from typing import Any

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from domain.exceptions import AccessDeniedError, HardwareError, InvalidValueError, NotFoundError
from domain.ports import ISerialGateway
from infrastructure.config.settings import Settings, get_settings
from presentation.api.routers import appliances, auth, settings as settings_router, telemetry
from presentation.container import Container, build_container
from presentation.websockets import routes as websocket_routes

logger = logging.getLogger("central")
mimetypes.add_type("application/manifest+json", ".webmanifest")  # PWA: tipo correcto del manifest

MAINTENANCE_INTERVAL_S = 6 * 3600

# Errores de hardware → código HTTP. El "code" viaja intacto para que la UI muestre un mensaje humano.
HARDWARE_STATUS = {
    "ir_timeout": 408,
    "busy": 409,
    "bad_code": 422,
    "ir_module_timeout": 502,
    "disconnected": 503,
    "not_found": 503,
    "timeout": 504,
}


async def maintenance_loop(container: Container) -> None:
    """Tarea de fondo: purga el historial viejo para que la base no crezca sin límite."""
    while True:
        cutoff = container.clock.now() - timedelta(days=container.settings.history_retention_days)
        deleted = await asyncio.to_thread(container.readings.purge_older_than, cutoff)
        if deleted:
            logger.info("Mantenimiento: %d lecturas antiguas eliminadas", deleted)
        await asyncio.sleep(MAINTENANCE_INTERVAL_S)


def create_app(settings: Settings | None = None, gateway: ISerialGateway | None = None) -> FastAPI:
    settings = settings or get_settings()
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        container = build_container(settings, gateway)
        app.state.container = container

        async def on_status(info: dict[str, Any]) -> None:
            await container.hub.publish({"type": "device_status", **info})

        container.gateway.set_handlers(container.process_telemetry.execute, on_status)
        await container.gateway.start()
        maintenance = asyncio.create_task(maintenance_loop(container))
        logger.info("Central de Confort lista (puerto serie: %s)", settings.serial_port)
        try:
            yield
        finally:
            maintenance.cancel()
            with suppress(asyncio.CancelledError):
                await maintenance
            await container.gateway.stop()
            await container.notifier.aclose()
            container.database.close()

    app = FastAPI(title="Central de Confort y Salud Ambiental", version="1.0.0", lifespan=lifespan)

    if settings.cors_origin_list:
        app.add_middleware(
            CORSMiddleware,
            allow_origins=settings.cors_origin_list,
            allow_credentials=True,
            allow_methods=["GET", "POST", "PUT", "DELETE"],
            allow_headers=["Content-Type"],
        )

    # ---- Traducción de errores de dominio a HTTP (la capa de dominio no conoce HTTP) ----
    @app.exception_handler(NotFoundError)
    async def _not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse({"code": "not_found", "detail": str(exc)}, status_code=404)

    @app.exception_handler(InvalidValueError)
    async def _invalid(_: Request, exc: InvalidValueError) -> JSONResponse:
        return JSONResponse({"code": "invalid", "detail": str(exc)}, status_code=422)

    @app.exception_handler(AccessDeniedError)
    async def _denied(_: Request, exc: AccessDeniedError) -> JSONResponse:
        return JSONResponse({"code": "access_denied", "detail": str(exc)}, status_code=403)

    @app.exception_handler(HardwareError)
    async def _hardware(_: Request, exc: HardwareError) -> JSONResponse:
        return JSONResponse(
            {"code": exc.code, "detail": exc.detail}, status_code=HARDWARE_STATUS.get(exc.code, 502)
        )

    app.include_router(auth.router)
    app.include_router(telemetry.router)
    app.include_router(appliances.router)
    app.include_router(settings_router.router)
    app.include_router(websocket_routes.router)

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        return {"status": "ok"}

    # ---- PWA compilada (npm run build) servida por el mismo backend: un solo origen ----
    dist = settings.frontend_dist
    if dist.is_dir():
        app.mount("/assets", StaticFiles(directory=dist / "assets"), name="assets")

        @app.get("/{path:path}", include_in_schema=False)
        def spa(path: str) -> FileResponse:
            candidate = (dist / path).resolve()
            if path and candidate.is_file() and dist.resolve() in candidate.parents:
                return FileResponse(candidate)  # manifest, íconos, service worker
            return FileResponse(dist / "index.html")  # rutas del cliente (/control, /ajustes)

    return app


app = create_app()
```

### Probarlo

```bash
cd backend
cp .env.example .env          # completá ALLOWED_EMAILS, SESSION_SECRET y, para empezar, SERIAL_PORT=simulator
uvicorn presentation.main:app --reload --port 8000
# Documentación interactiva de la API: http://127.0.0.1:8000/docs
```

**`backend/.env.example`**

```bash
# =====================================================================
#  Central de Confort — configuración del backend
#  Copiá este archivo como .env y completá los valores. NUNCA subas .env a git.
# =====================================================================

# --- Hardware --------------------------------------------------------
# "auto" busca el Arduino por USB; o fijalo: COM3 (Windows), /dev/ttyACM0 (Linux)
# "simulator" genera datos falsos para desarrollar sin hardware.
SERIAL_PORT=auto
SERIAL_BAUD=115200

# --- Base de datos ---------------------------------------------------
DATABASE_PATH=./data/central.db
HISTORY_RETENTION_DAYS=400

# --- Seguridad (Fase 6) ----------------------------------------------
# Client ID de "Aplicación web" creado en Google Cloud Console.
GOOGLE_CLIENT_ID=1234567890-abcdefg.apps.googleusercontent.com
# Lista blanca: solo estas cuentas pueden entrar (separadas por coma).
ALLOWED_EMAILS=ana@gmail.com,juan@gmail.com
# Generalo con:  python -c "import secrets; print(secrets.token_urlsafe(48))"
SESSION_SECRET=cambiame-por-un-secreto-largo-y-aleatorio-de-48-caracteres
SESSION_HOURS=720
# true en producción (HTTPS vía Tailscale/Cloudflare). false solo para http://localhost
COOKIE_SECURE=false
# Atajo de login sin Google para desarrollo local. ¡false en producción!
DEV_LOGIN_ENABLED=false
# Origen del servidor de desarrollo de Vite (vacío en producción: mismo origen)
CORS_ORIGINS=http://localhost:5173

# --- Telegram --------------------------------------------------------
TELEGRAM_BOT_TOKEN=
# Valor inicial; después se editan desde la pantalla Ajustes.
TELEGRAM_CHAT_IDS=
```

---

## 4.5 Pruebas unitarias con *mocks* de los puertos

Acá se cobra la inversión de la Fase 3: **ningún test necesita el Arduino, SQLite ni Internet**.

### Los dobles de prueba

**`backend/tests/fakes.py`**

```python
"""Dobles de prueba (mocks/fakes) de los puertos: SIN Arduino, SIN SQLite, SIN Telegram."""
from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from domain.entities import AlertRule, AlertState, Appliance, ClimateRule, RemoteCommand
from domain.exceptions import HardwareError
from domain.ports import (
    IApplianceRepository,
    IClimateRuleRepository,
    IClock,
    ICommandRepository,
    IEventPublisher,
    INotifier,
    ISerialGateway,
    ISettingsRepository,
    StatusHandler,
    TelemetryHandler,
)
from domain.value_objects import IRSignal


class FakeClock(IClock):
    def __init__(self, start: datetime | None = None) -> None:
        self.current = start or datetime(2026, 1, 15, 20, 0, tzinfo=UTC)

    def now(self) -> datetime:
        return self.current

    def advance(self, minutes: float) -> None:
        self.current += timedelta(minutes=minutes)


class RecordingNotifier(INotifier):
    def __init__(self) -> None:
        self.messages: list[str] = []

    async def notify(self, message: str) -> None:
        self.messages.append(message)


class RecordingEvents(IEventPublisher):
    def __init__(self) -> None:
        self.events: list[dict[str, Any]] = []

    async def publish(self, event: dict[str, Any]) -> None:
        self.events.append(event)


class InMemorySettings(ISettingsRepository):
    def __init__(self, rule: AlertRule | None = None) -> None:
        self.rule = rule or AlertRule()
        self.state = AlertState()
        self.chat_ids: list[str] = []

    def get_alert_rule(self) -> AlertRule:
        return self.rule

    def save_alert_rule(self, rule: AlertRule) -> None:
        self.rule = rule

    def get_alert_state(self) -> AlertState:
        return AlertState(self.state.level, self.state.last_notified_at, self.state.last_notified_level)

    def save_alert_state(self, state: AlertState) -> None:
        self.state = state

    def get_telegram_chat_ids(self) -> list[str]:
        return self.chat_ids

    def save_telegram_chat_ids(self, chat_ids: list[str]) -> None:
        self.chat_ids = chat_ids


class InMemoryAppliances(IApplianceRepository):
    def __init__(self, *appliances: Appliance) -> None:
        self.items = {appliance.id: appliance for appliance in appliances if appliance.id is not None}

    def list(self) -> list[Appliance]:
        return list(self.items.values())

    def get(self, appliance_id: int) -> Appliance | None:
        return self.items.get(appliance_id)

    def save(self, appliance: Appliance) -> Appliance:
        if appliance.id is None:
            appliance.id = max(self.items, default=0) + 1
        self.items[appliance.id] = appliance
        return appliance

    def delete(self, appliance_id: int) -> bool:
        return self.items.pop(appliance_id, None) is not None


class InMemoryCommands(ICommandRepository):
    def __init__(self, *commands: RemoteCommand) -> None:
        self.items = {command.id: command for command in commands if command.id is not None}

    def list(self, appliance_id: int | None = None) -> list[RemoteCommand]:
        return [command for command in self.items.values() if appliance_id in (None, command.appliance_id)]

    def get(self, command_id: int) -> RemoteCommand | None:
        return self.items.get(command_id)

    def find_by_name(self, appliance_id: int, name: str) -> RemoteCommand | None:
        for command in self.items.values():
            if command.appliance_id == appliance_id and command.name.lower() == name.lower():
                return command
        return None

    def save(self, command: RemoteCommand) -> RemoteCommand:
        if command.id is None:
            command.id = max(self.items, default=0) + 1
        self.items[command.id] = command
        return command

    def delete(self, command_id: int) -> bool:
        return self.items.pop(command_id, None) is not None


class InMemoryClimateRules(IClimateRuleRepository):
    def __init__(self, *rules: ClimateRule) -> None:
        self.items = {rule.id: rule for rule in rules if rule.id is not None}

    def list(self) -> list[ClimateRule]:
        return list(self.items.values())

    def get(self, rule_id: int) -> ClimateRule | None:
        return self.items.get(rule_id)

    def save(self, rule: ClimateRule) -> ClimateRule:
        if rule.id is None:
            rule.id = max(self.items, default=0) + 1
        self.items[rule.id] = rule
        return rule

    def delete(self, rule_id: int) -> bool:
        return self.items.pop(rule_id, None) is not None


class FakeGateway(ISerialGateway):
    """Arduino de mentira: registra lo que se emite y puede simular fallas."""

    def __init__(self) -> None:
        self.sent: list[IRSignal] = []
        self.fail_with: HardwareError | None = None
        self.next_capture: IRSignal = IRSignal(0x00, 0xFF, 0x45)

    @property
    def is_connected(self) -> bool:
        return True

    @property
    def device_info(self) -> dict[str, Any]:
        return {"connected": True, "fw": "test", "board": "fake", "ir": "YS-IRTM", "port": None}

    def set_handlers(self, on_telemetry: TelemetryHandler, on_status: StatusHandler) -> None:
        self.on_telemetry = on_telemetry

    async def start(self) -> None:
        return None

    async def stop(self) -> None:
        return None

    async def learn_ir(self) -> IRSignal:
        if self.fail_with:
            raise self.fail_with
        return self.next_capture

    async def cancel_learning(self) -> None:
        return None

    async def send_ir(self, signal: IRSignal) -> None:
        if self.fail_with:
            raise self.fail_with
        self.sent.append(signal)
```

### Test 1 — `EvaluateCO2Alerts`

**`backend/tests/test_evaluate_co2_alerts.py`**

```python
"""Tests del caso de uso EvaluateCO2Alerts: histéresis + cooldown, sin hardware."""
from __future__ import annotations

import pytest

from application.use_cases import EvaluateCO2Alerts
from domain.entities import AlertRule
from domain.value_objects import AirQuality, CO2Level
from tests.fakes import FakeClock, InMemorySettings, RecordingEvents, RecordingNotifier


@pytest.fixture
def setup() -> tuple[EvaluateCO2Alerts, RecordingNotifier, FakeClock, InMemorySettings, RecordingEvents]:
    settings = InMemorySettings(AlertRule(warning_ppm=1000, critical_ppm=1400, reset_ppm=850, cooldown_minutes=30))
    notifier = RecordingNotifier()
    events = RecordingEvents()
    clock = FakeClock()
    return EvaluateCO2Alerts(settings, notifier, events, clock), notifier, clock, settings, events


async def test_oscillating_around_threshold_notifies_only_once(setup) -> None:
    """El caso del spec: 999 ↔ 1001 ppm NO debe bombardear el celular."""
    use_case, notifier, clock, settings, _ = setup

    for ppm in [990, 1001, 999, 1001, 998, 1002, 999, 1001]:
        await use_case.execute(CO2Level(ppm))
        clock.advance(minutes=1)

    assert len(notifier.messages) == 1
    assert "1001 ppm" in notifier.messages[0]
    assert settings.state.level is AirQuality.WARNING  # 999 está en la zona de histéresis


async def test_escalation_reminder_and_recovery(setup) -> None:
    use_case, notifier, clock, settings, events = setup

    await use_case.execute(CO2Level(1050))           # → advertencia (aviso 1)
    clock.advance(minutes=2)
    await use_case.execute(CO2Level(1450))           # → crítico: es más grave, avisa aunque no pasó el cooldown (2)
    clock.advance(minutes=10)
    await use_case.execute(CO2Level(1300))           # bajó de 1400 pero no de 1000: sigue crítico (histéresis)
    assert settings.state.level is AirQuality.CRITICAL  # sigue crítico: aún no bajó de 1000
    clock.advance(minutes=25)
    await use_case.execute(CO2Level(1420))           # pasaron 35 min desde el último aviso → recordatorio (3)
    clock.advance(minutes=5)
    await use_case.execute(CO2Level(900))            # baja a advertencia (900 < 1000) sin avisar
    assert settings.state.level is AirQuality.WARNING
    clock.advance(minutes=5)
    await use_case.execute(CO2Level(840))            # < 850: rearme + aviso de recuperación (4)

    assert len(notifier.messages) == 4
    assert notifier.messages[0].startswith("🟡")
    assert notifier.messages[1].startswith("🔴")
    assert notifier.messages[2].startswith("⏰")
    assert notifier.messages[3].startswith("🟢")
    assert settings.state.level is AirQuality.GOOD
    assert [event["level"] for event in events.events] == ["warning", "critical", "warning", "good"]

    clock.advance(minutes=1)
    await use_case.execute(CO2Level(1010))           # ciclo nuevo: se rearmó, vuelve a avisar
    assert len(notifier.messages) == 5


async def test_disabled_rule_never_notifies(setup) -> None:
    use_case, notifier, _, settings, _ = setup
    settings.rule = AlertRule(enabled=False)
    await use_case.execute(CO2Level(3000))
    assert notifier.messages == []
```

### Test 2 — `EvaluateClimateAutomation`

**`backend/tests/test_evaluate_climate_automation.py`**

```python
"""Tests de EvaluateClimateAutomation: banda muerta + anti-short-cycling, sin Arduino."""
from __future__ import annotations

from datetime import UTC, datetime

import pytest

from application.use_cases import EvaluateClimateAutomation, SendIRCommand
from domain.entities import Appliance, ClimateAction, ClimateMode, ClimateRule, RemoteCommand, SensorReading
from domain.exceptions import HardwareError
from domain.value_objects import IRSignal, TemperatureRange
from tests.fakes import (
    FakeClock,
    FakeGateway,
    InMemoryAppliances,
    InMemoryClimateRules,
    InMemoryCommands,
    RecordingEvents,
    RecordingNotifier,
)

ON_SIGNAL = IRSignal(0x10, 0xEF, 0x01)   # "Frío 24°"
OFF_SIGNAL = IRSignal(0x10, 0xEF, 0x02)  # "Apagar"


@pytest.fixture
def world():
    clock = FakeClock()
    created = datetime(2026, 1, 1, tzinfo=UTC)
    appliances = InMemoryAppliances(Appliance(id=1, name="Aire Living", room="Living"))
    commands = InMemoryCommands(
        RemoteCommand(id=10, appliance_id=1, name="Frío 24°", signal=ON_SIGNAL, created_at=created),
        RemoteCommand(id=11, appliance_id=1, name="Apagar", signal=OFF_SIGNAL, created_at=created),
    )
    rule = ClimateRule(
        id=1,
        name="Verano living",
        mode=ClimateMode.COOL,
        enabled=True,
        sensor_source="main",
        temperature=TemperatureRange(target_celsius=24.0, deadband_celsius=1.0),  # banda 23–25 °C
        on_command_id=10,
        off_command_id=11,
        min_cycle_minutes=10,
    )
    rules = InMemoryClimateRules(rule)
    gateway = FakeGateway()
    notifier = RecordingNotifier()
    send = SendIRCommand(gateway, appliances, commands, RecordingEvents(), clock)
    use_case = EvaluateClimateAutomation(rules, send, notifier, clock)
    return use_case, gateway, clock, rule, appliances


def reading(temperature: float, clock: FakeClock, source: str = "main") -> SensorReading:
    return SensorReading(source=source, timestamp=clock.now(), temperature_celsius=temperature)


async def test_deadband_and_anti_short_cycling(world) -> None:
    use_case, gateway, clock, rule, appliances = world

    await use_case.execute(reading(24.6, clock))         # dentro de la banda: nada
    assert gateway.sent == []

    decisions = await use_case.execute(reading(25.2, clock))  # ≥ 25 → encender
    assert [d.action for d in decisions] == [ClimateAction.TURN_ON]
    assert gateway.sent == [ON_SIGNAL]
    assert rule.is_on
    assert appliances.get(1).last_command_name == "Frío 24°"

    clock.advance(minutes=4)
    await use_case.execute(reading(22.5, clock))         # ya enfrió, pero solo pasaron 4 min: protegemos el compresor
    assert len(gateway.sent) == 1

    clock.advance(minutes=7)                              # 11 min desde el encendido
    decisions = await use_case.execute(reading(22.8, clock))
    assert [d.action for d in decisions] == [ClimateAction.TURN_OFF]
    assert gateway.sent == [ON_SIGNAL, OFF_SIGNAL]
    assert not rule.is_on

    clock.advance(minutes=1)
    await use_case.execute(reading(25.5, clock))         # vuelve el calor enseguida: esperar 10 min otra vez
    assert len(gateway.sent) == 2


async def test_hardware_failure_does_not_change_state(world) -> None:
    use_case, gateway, clock, rule, _ = world
    gateway.fail_with = HardwareError("disconnected", "USB desenchufado")

    decisions = await use_case.execute(reading(26.0, clock))

    assert decisions[0].executed is False
    assert rule.is_on is False             # no "creemos" que el aire está prendido
    assert rule.last_switch_at is None     # y se reintenta con la próxima lectura

    gateway.fail_with = None
    decisions = await use_case.execute(reading(26.0, clock))
    assert decisions[0].executed is True


async def test_rule_only_listens_to_its_sensor(world) -> None:
    use_case, gateway, clock, _, _ = world
    await use_case.execute(reading(30.0, clock, source="dormitorio"))
    assert gateway.sent == []


async def test_heat_mode_turns_on_when_cold(world) -> None:
    use_case, gateway, clock, rule, _ = world
    rule.mode = ClimateMode.HEAT
    rule.temperature = TemperatureRange(21.0, 1.0)  # banda 20–22 °C
    await use_case.execute(reading(19.8, clock))
    assert gateway.sent == [ON_SIGNAL]
```

### Bonus — el adaptador contra un "Arduino virtual" y la API completa

**`backend/tests/test_arduino_serial_adapter.py`**

```python
"""Test del ArduinoSerialAdapter contra un "Arduino virtual" (canal en memoria con la interfaz de pyserial).

Verifica el contrato NDJSON real (mismos bytes que emite el firmware) sin hardware.
"""
from __future__ import annotations

import asyncio
import json
import threading

import pytest

from domain.exceptions import HardwareError
from domain.value_objects import IRSignal
from infrastructure.hardware import arduino_serial_adapter as adapter_module
from infrastructure.hardware.arduino_serial_adapter import ArduinoSerialAdapter


class VirtualArduino:
    """Responde como el firmware: lee comandos y escribe respuestas en el mismo canal."""

    def __init__(self) -> None:
        self.host_side, self.device_side = _pipe_pair()
        self.received: list[dict] = []
        self.learn_reply: dict | None = None
        threading.Thread(target=self._run, daemon=True).start()
        self.send_reply: dict | None = None
        self._write({"type": "hello", "fw": "2.0.0", "board": "uno", "ir": "YS-IRTM"})

    def _write(self, message: dict) -> None:
        self.device_side.write((json.dumps(message, separators=(",", ":")) + "\n").encode())

    def telemetry(self) -> None:
        self._write({"type": "telemetry", "co2": 620, "temp": 23.4, "hum": 48.2})

    def _run(self) -> None:
        buffer = b""
        while True:
            chunk = self.device_side.read(256)
            if not chunk:
                continue
            buffer += chunk
            while b"\n" in buffer:
                line, buffer = buffer.split(b"\n", 1)
                command = json.loads(line)
                self.received.append(command)
                request_id = command["id"]
                if command["cmd"] == "ir_learn_start":
                    self._write({"type": "ack", "cmd": "ir_learn_start", "id": request_id})
                    reply = self.learn_reply or {
                        "type": "ir_captured", "protocol": "NEC", "id": request_id,
                        "code": [0, 255, 69], "hex": "00 FF 45",
                    }
                    self._write({**reply, "id": request_id})
                elif command["cmd"] == "ir_send":
                    reply = self.send_reply or {"type": "ack", "cmd": "ir_send"}
                    self._write({**reply, "id": request_id})
                else:
                    self._write({"type": "ack", "cmd": command["cmd"], "id": request_id})


class _PipeEnd:
    """Extremo de un canal bidireccional en memoria con la interfaz mínima de serial.Serial."""

    def __init__(self, incoming: "_ByteQueue", outgoing: "_ByteQueue") -> None:
        self._incoming = incoming
        self._outgoing = outgoing
        self.is_open = True

    def read(self, size: int) -> bytes:
        return self._incoming.get(size, timeout=0.05)

    def write(self, data: bytes) -> int:
        self._outgoing.put(data)
        return len(data)

    def flush(self) -> None:
        return None

    def close(self) -> None:
        self.is_open = False


class _ByteQueue:
    def __init__(self) -> None:
        self._data = bytearray()
        self._condition = threading.Condition()

    def put(self, data: bytes) -> None:
        with self._condition:
            self._data.extend(data)
            self._condition.notify_all()

    def get(self, size: int, timeout: float) -> bytes:
        with self._condition:
            if not self._data:
                self._condition.wait(timeout)
            chunk = bytes(self._data[:size])
            del self._data[:size]
            return chunk


def _pipe_pair() -> tuple[_PipeEnd, _PipeEnd]:
    to_device, to_host = _ByteQueue(), _ByteQueue()
    return _PipeEnd(to_host, to_device), _PipeEnd(to_device, to_host)


@pytest.fixture
async def connected(monkeypatch):
    device = VirtualArduino()
    monkeypatch.setattr(adapter_module.serial, "Serial", lambda *args, **kwargs: device.host_side)
    adapter = ArduinoSerialAdapter(port="VIRTUAL")
    telemetry: list[dict] = []

    async def on_telemetry(message: dict) -> None:
        telemetry.append(message)

    async def on_status(_: dict) -> None:
        return None

    adapter.set_handlers(on_telemetry, on_status)
    await adapter.start()
    for _ in range(50):
        if adapter.is_connected and adapter.device_info.get("board"):
            break
        await asyncio.sleep(0.05)
    yield adapter, device, telemetry
    await adapter.stop()


async def test_hello_telemetry_learn_and_send(connected) -> None:
    adapter, device, telemetry = connected
    assert adapter.device_info["ir"] == "YS-IRTM"

    device.telemetry()
    await asyncio.sleep(0.2)
    assert telemetry == [{"type": "telemetry", "co2": 620, "temp": 23.4, "hum": 48.2}]

    signal = await adapter.learn_ir()
    assert signal.code == (0, 255, 69) and signal.hex == "00 FF 45"

    await adapter.send_ir(signal)
    sent = device.received[-1]
    assert sent == {"cmd": "ir_send", "id": sent["id"], "code": [0, 255, 69]}


async def test_learning_timeout_is_translated(connected) -> None:
    adapter, device, _ = connected
    device.learn_reply = {"type": "err", "cmd": "ir_learn_start", "code": "ir_timeout", "detail": "sin codigo"}
    with pytest.raises(HardwareError) as error:
        await adapter.learn_ir()
    assert error.value.code == "ir_timeout"


async def test_module_not_confirming_is_reported(connected) -> None:
    adapter, device, _ = connected
    device.send_reply = {"type": "err", "cmd": "ir_send", "code": "ir_module_timeout", "detail": "sin 0xF1"}
    with pytest.raises(HardwareError) as error:
        await adapter.send_ir(IRSignal(0x00, 0xFF, 0x45))
    assert error.value.code == "ir_module_timeout"
```

**`backend/tests/test_api_integration.py`**

```python
"""Test de integración de la API completa (SQLite real en carpeta temporal + FakeGateway)."""
from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from infrastructure.config.settings import Settings
from presentation.main import create_app
from tests.fakes import FakeGateway

ALLOWED = "ana@example.com,juan@example.com"


@pytest.fixture
def client(tmp_path: Path):
    settings = Settings(
        _env_file=None,
        serial_port="simulator",
        database_path=tmp_path / "test.db",
        allowed_emails=ALLOWED,
        session_secret="x" * 40,
        cookie_secure=False,
        dev_login_enabled=True,
        google_client_id="test-client-id",
        frontend_dist=tmp_path / "no-dist",
    )
    gateway = FakeGateway()
    with TestClient(create_app(settings, gateway)) as test_client:
        test_client.gateway = gateway  # type: ignore[attr-defined]
        yield test_client


def login(client: TestClient, email: str = "ana@example.com") -> None:
    response = client.post("/api/auth/dev", json={"credential": email})
    assert response.status_code == 200, response.text


def test_requires_session(client: TestClient) -> None:
    assert client.get("/api/appliances").status_code == 401
    assert client.post("/api/auth/dev", json={"credential": "intruso@example.com"}).status_code == 403


def test_full_ir_wizard_and_remote_flow(client: TestClient) -> None:
    login(client)
    appliance = client.post("/api/appliances", json={"name": "Aire Living", "room": "Living"}).json()

    captured = client.post("/api/ir/learn").json()
    assert captured["protocol"] == "NEC" and captured["code"] == [0, 255, 69] and captured["hex"] == "00 FF 45"

    assert client.post("/api/ir/test", json={"capture_id": captured["capture_id"]}).status_code == 204
    saved = client.post(
        f"/api/appliances/{appliance['id']}/commands",
        json={"name": "Modo Noche", "capture_id": captured["capture_id"]},
    )
    assert saved.status_code == 201, saved.text

    assert saved.json()["hex"] == "00 FF 45"
    sent = client.post(f"/api/commands/{saved.json()['id']}/send").json()
    assert sent["last_command_name"] == "Modo Noche"
    assert sent["commands"][0]["code"] == [0, 255, 69]
    assert len(client.gateway.sent) == 2  # prueba + envío real

    # La captura ya se consumió: no se puede guardar dos veces.
    again = client.post(
        f"/api/appliances/{appliance['id']}/commands",
        json={"name": "Otro", "capture_id": captured["capture_id"]},
    )
    assert again.status_code == 404


def test_telemetry_contract_and_history(client: TestClient) -> None:
    login(client)
    container = client.app.state.container
    client.portal.call(container.process_telemetry.execute, {"type": "telemetry", "co2": 620, "temp": 23.4, "hum": 48.2})
    client.portal.call(
        container.process_telemetry.execute,
        {"type": "telemetry", "node": "dormitorio", "temp": 21.0, "hum": 55.0, "rssi": -80},
    )
    latest = {item["source"]: item for item in client.get("/api/readings/latest").json()}
    assert latest["main"]["co2"] == 620 and latest["main"]["air_quality"] == "good"
    assert latest["dormitorio"]["rssi"] == -80
    history = client.get("/api/readings/history?range=24h").json()
    assert history and history[0]["co2"] == 620


def test_alert_settings_validation(client: TestClient) -> None:
    login(client)
    bad = {"enabled": True, "warning_ppm": 1500, "critical_ppm": 1400, "reset_ppm": 850,
           "cooldown_minutes": 30, "notify_recovery": True}
    assert client.put("/api/settings/alerts", json=bad).status_code == 422
    good = {**bad, "warning_ppm": 1100}
    assert client.put("/api/settings/alerts", json=good).json()["warning_ppm"] == 1100
```

**`backend/pyproject.toml`**

```toml
[project]
name = "central-confort-backend"
version = "1.0.0"
requires-python = ">=3.11"

[tool.pytest.ini_options]
asyncio_mode = "auto"
asyncio_default_fixture_loop_scope = "function"
testpaths = ["tests"]
pythonpath = ["."]

[tool.ruff]
line-length = 120
target-version = "py311"
```

```text
$ python -m pytest -q
..............                                                           [100%]
14 passed in 3.18s
```

🏆 **Hito desbloqueado — Fase 4:** con el Arduino conectado y `SERIAL_PORT=auto`, respirale al sensor hasta pasar los 1 000 ppm: **los dos celulares reciben el aviso de Telegram**. Abrí la ventana y llega el "🟢 Aire recuperado". Y `pytest` pasa en verde con el Arduino desenchufado.

🚀 **Desafío opcional:**
- **Más notificadores:** escribí un `EmailNotifierAdapter` (SMTP de Gmail con contraseña de aplicación) y combiná ambos con un `CompositeNotifier` que implemente `INotifier` y reparta el mensaje.
- **Horarios:** sumá APScheduler y un caso de uso `RunSchedule` ("Calor 22° a las 7:00 de lunes a viernes").
- **No molestar:** agregá a `AlertRule` una franja horaria silenciosa (las alertas críticas sí pasan).

✅ **Checklist de pruebas — Fase 4**

- [ ] `pytest -q` pasa completo **sin** el Arduino conectado.
- [ ] `uvicorn` arranca y en el log aparece `Arduino listo en COMx` (o el simulador).
- [ ] `/docs` muestra todos los endpoints; los protegidos devuelven 401 sin sesión.
- [ ] Desenchufar y volver a enchufar el USB: el log muestra la reconexión sin reiniciar el backend.
- [ ] Telegram: el mensaje de prueba llega a ambos celulares.
- [ ] Una oscilación alrededor de 1 000 ppm genera **una sola** alerta.
- [ ] Una regla de clima nunca cambia de estado dos veces dentro de `min_cycle_minutes`.


---

# Fase 5 — Frontend web (React + TypeScript + PWA)

> **Objetivo:** una app que ambos usen todos los días desde el celular, que se instale como ícono en la pantalla de inicio, y que respete la misma arquitectura limpia del backend.

## 5.1 Por qué React + TypeScript + Vite

| Criterio | React + TS + Vite | Angular (standalone) |
| :--- | :--- | :--- |
| Curva de aprendizaje para alguien que programa por hobby | **Baja**: componentes = funciones | Media-alta: DI, decoradores, RxJS |
| Tamaño del "hola mundo" en producción | ~65 KB gzip | ~100+ KB gzip |
| Herramienta de desarrollo | Vite: arranca en < 1 s, recarga instantánea | Angular CLI, más lento |
| Ecosistema y ejemplos | El más grande | Grande |
| TypeScript | Opcional, pero lo usamos | Obligatorio |

**Elegimos React + TypeScript + Vite** porque prioriza la claridad: una pantalla es una función que recibe datos y devuelve JSX. **TypeScript** nos da algo clave para este proyecto: si el backend cambia `co2` por `co2_ppm`, el compilador marca **cada** lugar de la UI que se rompe, antes de que lo descubra tu pareja en el celular.

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173 (reenvía /api y /ws al backend en :8000)
npm run build    # genera dist/, que el backend sirve en producción
```

**`frontend/package.json`**

```json
{
  "name": "central-confort-frontend",
  "private": true,
  "version": "1.0.0",
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc -b && vite build",
    "preview": "vite preview",
    "typecheck": "tsc -b"
  },
  "dependencies": {
    "react": "^18.3.1",
    "react-dom": "^18.3.1",
    "react-router-dom": "^6.26.0"
  },
  "devDependencies": {
    "@types/react": "^18.3.3",
    "@types/react-dom": "^18.3.0",
    "@vitejs/plugin-react": "^4.3.1",
    "typescript": "~5.5.4",
    "vite": "^5.4.0"
  }
}
```

**`frontend/vite.config.ts`**

```typescript
import { defineConfig } from "vite";
import react from "@vitejs/plugin-react";

// En desarrollo, Vite (puerto 5173) reenvía /api y /ws al backend (puerto 8000):
// así el navegador ve un único origen y la cookie de sesión funciona igual que en producción.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: {
      "/api": "http://127.0.0.1:8000",
      "/ws": { target: "ws://127.0.0.1:8000", ws: true },
    },
  },
});
```

## 5.2 Arquitectura del frontend

```mermaid
flowchart LR
    subgraph P["presentation/ (React)"]
        PG["Pages<br/>Dashboard · Control · Wizard · Ajustes · Login"]
        CP["Components<br/>Semáforo · Gráfico · Toast"]
    end
    subgraph A["application/ (hooks)"]
        H["useAuth · useLiveData<br/>useIrLearning · useAsync"]
        SV["services.tsx<br/>(Composition Root)"]
    end
    subgraph D["domain/"]
        M["models.ts<br/>(contrato 1:1)"]
        PT["ports.ts<br/>(interfaces)"]
    end
    subgraph I["infrastructure/"]
        HTTP["apiRepositories.ts<br/>httpClient.ts"]
        WSC["webSocketChannel.ts"]
        GI["googleIdentity.ts"]
    end
    PG --> H --> PT
    PG --> CP
    H --> M
    SV --> HTTP & WSC
    HTTP -. "implementa" .-> PT
    WSC -. "implementa" .-> PT
```

Las páginas **nunca** llaman a `fetch` ni abren un `WebSocket`: piden un `ApplianceRepository` o un `LiveChannel` mediante `useServices()`. Si mañana querés testear la UI con datos falsos, pasás otros servicios a `<ServicesProvider services={...}>`.

### `domain/` — modelos y puertos

`models.ts` es el **espejo en TypeScript** del contrato. Compará los campos con la tabla de la Fase 2: `co2`, `temp`, `hum`, `node` (que acá llega como `source`), `rssi`, `freq`, `data`.

**`frontend/src/domain/models.ts`**

```typescript
// =============================================================================
//  domain/models.ts — Modelos del negocio en el cliente.
//  Los nombres de campo (co2, temp, hum, node, rssi, protocol, code, hex) son IDÉNTICOS
//  a los del contrato serie del firmware y a los DTOs del backend.
// =============================================================================

export type AirQuality = "good" | "warning" | "critical";

/** Última lectura de un ambiente ("main" = SCD40; otro = nodo LoRa). */
export interface Reading {
  source: string;
  timestamp: string; // ISO 8601 UTC
  co2: number | null;
  temp: number;
  hum: number | null;
  rssi: number | null;
  air_quality: AirQuality | null;
}

export interface HistoryPoint {
  timestamp: string;
  co2: number | null;
  temp: number | null;
  hum: number | null;
}

export type HistoryRange = "24h" | "7d";

export interface DeviceStatus {
  connected: boolean;
  fw?: string | null;
  board?: string | null;
  ir?: string | null; // módulo infrarrojo, p. ej. "YS-IRTM"
  port?: string | null;
}

export interface RemoteCommand {
  id: number;
  appliance_id: number;
  name: string;
  protocol: string; // "NEC"
  code: number[]; // [addr_hi, addr_lo, cmd]
  hex: string; // "00 FF 45"
  created_at: string;
}

export interface Appliance {
  id: number;
  name: string;
  room: string;
  last_command_name: string | null;
  last_command_at: string | null;
  commands: RemoteCommand[];
}

/** Código NEC capturado por el YS-IRTM, pendiente de probar y guardar. */
export interface CapturedSignal {
  capture_id: string;
  protocol: string; // "NEC"
  code: number[]; // [addr_hi, addr_lo, cmd]
  hex: string; // "00 FF 45"
}

export interface AlertRule {
  enabled: boolean;
  warning_ppm: number;
  critical_ppm: number;
  reset_ppm: number;
  cooldown_minutes: number;
  notify_recovery: boolean;
}

export interface TelegramSettings {
  chat_ids: string[];
  bot_configured: boolean;
}

export type ClimateMode = "cool" | "heat";

export interface ClimateRuleInput {
  name: string;
  mode: ClimateMode;
  enabled: boolean;
  sensor_source: string;
  target_celsius: number;
  deadband_celsius: number;
  on_command_id: number;
  off_command_id: number;
  min_cycle_minutes: number;
}

export interface ClimateRule extends ClimateRuleInput {
  id: number;
  is_on: boolean;
  last_switch_at: string | null;
}

export interface User {
  email: string;
  name: string;
  picture: string | null;
}

export interface AuthConfig {
  google_client_id: string;
  dev_login_enabled: boolean;
}

/** Eventos que llegan por WebSocket (/ws). */
export type LiveEvent =
  | ({ type: "telemetry" } & Reading)
  | ({ type: "device_status" } & DeviceStatus)
  | { type: "alert"; level: AirQuality; previous: AirQuality; co2: number }
  | {
      type: "ir_learning";
      status: "listening" | "captured" | "failed";
      capture_id?: string;
      hex?: string;
      code?: string;
      detail?: string;
    }
  | {
      type: "command_sent";
      appliance_id: number;
      command_id: number;
      command_name: string;
      origin: "user" | "automation";
      at: string;
    }
  | { type: "pong" };

/** Error de la API con el código del contrato (ir_timeout, disconnected). */
export class ApiError extends Error {
  constructor(
    public readonly status: number,
    public readonly code: string,
    message: string,
  ) {
    super(message);
  }
}
```

**`frontend/src/domain/airQuality.ts`**

```typescript
// Reglas de presentación del negocio: cómo se "siente" cada nivel de CO2.
import type { AirQuality } from "./models";

export interface AirQualityInfo {
  level: AirQuality;
  title: string;
  advice: string;
  emoji: string;
}

const INFO: Record<AirQuality, AirQualityInfo> = {
  good: { level: "good", title: "Aire óptimo", advice: "Todo en orden: respirás aire fresco.", emoji: "🟢" },
  warning: {
    level: "warning",
    title: "Conviene ventilar 5 minutos",
    advice: "Abrí una ventana un ratito: vas a pensar y descansar mejor.",
    emoji: "🟡",
  },
  critical: {
    level: "critical",
    title: "¡Ventilá ya!",
    advice: "El aire está muy cargado: abrí ventanas de lados opuestos para hacer corriente.",
    emoji: "🔴",
  },
};

export function describeAirQuality(level: AirQuality | null): AirQualityInfo {
  return INFO[level ?? "good"];
}

/** Clasificación local (por si el backend aún no mandó air_quality). */
export function classifyCo2(ppm: number, warningPpm = 1000, criticalPpm = 1400): AirQuality {
  if (ppm >= criticalPpm) return "critical";
  if (ppm >= warningPpm) return "warning";
  return "good";
}

export function sourceLabel(source: string): string {
  if (source === "main") return "Living (central)";
  return source.charAt(0).toUpperCase() + source.slice(1);
}
```

**`frontend/src/domain/ports.ts`**

```typescript
// =============================================================================
//  domain/ports.ts — Interfaces (puertos) que la UI necesita.
//  La capa de presentación depende de ESTAS interfaces, no de fetch ni de WebSocket.
// =============================================================================
import type {
  AlertRule,
  Appliance,
  AuthConfig,
  CapturedSignal,
  ClimateRule,
  ClimateRuleInput,
  DeviceStatus,
  HistoryPoint,
  HistoryRange,
  LiveEvent,
  Reading,
  RemoteCommand,
  TelegramSettings,
  User,
} from "./models";

export interface AuthRepository {
  config(): Promise<AuthConfig>;
  me(): Promise<User>;
  loginWithGoogle(credential: string): Promise<User>;
  loginDev(email: string): Promise<User>;
  logout(): Promise<void>;
}

export interface TelemetryRepository {
  status(): Promise<DeviceStatus>;
  latest(): Promise<Reading[]>;
  history(source: string, range: HistoryRange): Promise<HistoryPoint[]>;
}

export interface ApplianceRepository {
  list(): Promise<Appliance[]>;
  create(name: string, room: string): Promise<Appliance>;
  remove(applianceId: number): Promise<void>;
  sendCommand(commandId: number): Promise<Appliance>;
  removeCommand(commandId: number): Promise<void>;
  learn(): Promise<CapturedSignal>;
  cancelLearning(): Promise<void>;
  testCapture(captureId: string): Promise<void>;
  saveCommand(applianceId: number, name: string, captureId: string, replaceExisting: boolean): Promise<RemoteCommand>;
}

export interface SettingsRepository {
  alertRule(): Promise<AlertRule>;
  saveAlertRule(rule: AlertRule): Promise<AlertRule>;
  telegram(): Promise<TelegramSettings>;
  saveTelegram(chatIds: string[]): Promise<TelegramSettings>;
  testTelegram(): Promise<void>;
  climateRules(): Promise<ClimateRule[]>;
  createClimateRule(rule: ClimateRuleInput): Promise<ClimateRule>;
  updateClimateRule(ruleId: number, rule: ClimateRuleInput): Promise<ClimateRule>;
  removeClimateRule(ruleId: number): Promise<void>;
}

export type LiveListener = (event: LiveEvent) => void;

export interface LiveChannel {
  /** Devuelve una función para desuscribirse. */
  subscribe(listener: LiveListener): () => void;
  onConnectionChange(listener: (connected: boolean) => void): () => void;
  connect(): void;
  disconnect(): void;
}
```

### `infrastructure/` — HTTP, WebSocket y Google

**`frontend/src/infrastructure/httpClient.ts`**

```typescript
// Cliente HTTP mínimo sobre fetch: JSON, cookies de sesión y errores tipados.
import { ApiError } from "../domain/models";

type Method = "GET" | "POST" | "PUT" | "DELETE";

let onUnauthorized: () => void = () => undefined;

/** La app registra qué hacer si la sesión vence (volver al login). */
export function setUnauthorizedHandler(handler: () => void): void {
  onUnauthorized = handler;
}

export async function request<T>(method: Method, path: string, body?: unknown): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      method,
      credentials: "same-origin", // envía la cookie HttpOnly de sesión
      headers: body === undefined ? undefined : { "Content-Type": "application/json" },
      body: body === undefined ? undefined : JSON.stringify(body),
    });
  } catch {
    throw new ApiError(0, "network", "No hay conexión con la central. ¿Estás en casa o con Tailscale activo?");
  }

  if (response.status === 204) return undefined as T;

  const payload: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/api/auth/")) onUnauthorized();
    const record = (payload ?? {}) as { code?: string; detail?: unknown };
    const detail = typeof record.detail === "string" ? record.detail : "Datos inválidos";
    throw new ApiError(response.status, record.code ?? String(response.status), detail);
  }
  return payload as T;
}
```

**`frontend/src/infrastructure/apiRepositories.ts`**

```typescript
// Adaptadores HTTP de los puertos del dominio (implementaciones concretas).
import type {
  AlertRule,
  Appliance,
  AuthConfig,
  CapturedSignal,
  ClimateRule,
  ClimateRuleInput,
  DeviceStatus,
  HistoryPoint,
  HistoryRange,
  Reading,
  RemoteCommand,
  TelegramSettings,
  User,
} from "../domain/models";
import type { ApplianceRepository, AuthRepository, SettingsRepository, TelemetryRepository } from "../domain/ports";
import { request } from "./httpClient";

export const httpAuthRepository: AuthRepository = {
  config: () => request<AuthConfig>("GET", "/api/auth/config"),
  me: () => request<User>("GET", "/api/auth/me"),
  loginWithGoogle: (credential) => request<User>("POST", "/api/auth/google", { credential }),
  loginDev: (email) => request<User>("POST", "/api/auth/dev", { credential: email }),
  logout: () => request<void>("POST", "/api/auth/logout"),
};

export const httpTelemetryRepository: TelemetryRepository = {
  status: () => request<DeviceStatus>("GET", "/api/status"),
  latest: () => request<Reading[]>("GET", "/api/readings/latest"),
  history: (source: string, range: HistoryRange) =>
    request<HistoryPoint[]>(
      "GET",
      `/api/readings/history?source=${encodeURIComponent(source)}&range=${range}`,
    ),
};

export const httpApplianceRepository: ApplianceRepository = {
  list: () => request<Appliance[]>("GET", "/api/appliances"),
  create: (name, room) => request<Appliance>("POST", "/api/appliances", { name, room }),
  remove: (applianceId) => request<void>("DELETE", `/api/appliances/${applianceId}`),
  sendCommand: (commandId) => request<Appliance>("POST", `/api/commands/${commandId}/send`),
  removeCommand: (commandId) => request<void>("DELETE", `/api/commands/${commandId}`),
  learn: () => request<CapturedSignal>("POST", "/api/ir/learn"),
  cancelLearning: () => request<void>("POST", "/api/ir/cancel"),
  testCapture: (captureId) => request<void>("POST", "/api/ir/test", { capture_id: captureId }),
  saveCommand: (applianceId, name, captureId, replaceExisting) =>
    request<RemoteCommand>("POST", `/api/appliances/${applianceId}/commands`, {
      name,
      capture_id: captureId,
      replace_existing: replaceExisting,
    }),
};

export const httpSettingsRepository: SettingsRepository = {
  alertRule: () => request<AlertRule>("GET", "/api/settings/alerts"),
  saveAlertRule: (rule) => request<AlertRule>("PUT", "/api/settings/alerts", rule),
  telegram: () => request<TelegramSettings>("GET", "/api/settings/telegram"),
  saveTelegram: (chatIds) =>
    request<TelegramSettings>("PUT", "/api/settings/telegram", { chat_ids: chatIds, bot_configured: false }),
  testTelegram: () => request<void>("POST", "/api/settings/telegram/test"),
  climateRules: () => request<ClimateRule[]>("GET", "/api/settings/climate-rules"),
  createClimateRule: (rule: ClimateRuleInput) => request<ClimateRule>("POST", "/api/settings/climate-rules", rule),
  updateClimateRule: (ruleId, rule) => request<ClimateRule>("PUT", `/api/settings/climate-rules/${ruleId}`, rule),
  removeClimateRule: (ruleId) => request<void>("DELETE", `/api/settings/climate-rules/${ruleId}`),
};
```

🔧 **Nota de ingeniería — reconexión con *backoff* exponencial.** Cuando el celular pasa de Wi-Fi a datos, o la PC se reinicia, el WebSocket se corta. Reintentar cada 100 ms satura el servidor cuando vuelve; reintentar cada 1 minuto deja la app "muerta" demasiado tiempo. El *backoff* empieza en 1 s y duplica hasta 30 s, y vuelve a 1 s al reconectar. El `ping` cada 25 s evita que proxies como Cloudflare cierren conexiones "inactivas".

**`frontend/src/infrastructure/webSocketChannel.ts`**

```typescript
// Adaptador WebSocket de LiveChannel: reconexión con backoff + keep-alive.
import type { LiveEvent } from "../domain/models";
import type { LiveChannel, LiveListener } from "../domain/ports";

const KEEP_ALIVE_MS = 25_000;
const MAX_BACKOFF_MS = 30_000;

export class WebSocketChannel implements LiveChannel {
  private socket: WebSocket | null = null;
  private listeners = new Set<LiveListener>();
  private connectionListeners = new Set<(connected: boolean) => void>();
  private backoffMs = 1000;
  private keepAlive: number | undefined;
  private reconnectTimer: number | undefined;
  private shouldRun = false;

  constructor(private readonly path = "/ws") {}

  subscribe(listener: LiveListener): () => void {
    this.listeners.add(listener);
    return () => this.listeners.delete(listener);
  }

  onConnectionChange(listener: (connected: boolean) => void): () => void {
    this.connectionListeners.add(listener);
    return () => this.connectionListeners.delete(listener);
  }

  connect(): void {
    this.shouldRun = true;
    if (this.socket && this.socket.readyState <= WebSocket.OPEN) return;
    const protocol = window.location.protocol === "https:" ? "wss" : "ws";
    const socket = new WebSocket(`${protocol}://${window.location.host}${this.path}`);
    this.socket = socket;

    socket.onopen = () => {
      this.backoffMs = 1000;
      this.emitConnection(true);
      this.keepAlive = window.setInterval(() => socket.send("ping"), KEEP_ALIVE_MS);
    };
    socket.onmessage = (message) => {
      try {
        const event = JSON.parse(message.data as string) as LiveEvent;
        this.listeners.forEach((listener) => listener(event));
      } catch {
        // Mensaje no JSON: se ignora.
      }
    };
    socket.onclose = () => {
      window.clearInterval(this.keepAlive);
      this.emitConnection(false);
      this.socket = null;
      if (this.shouldRun) {
        this.reconnectTimer = window.setTimeout(() => this.connect(), this.backoffMs);
        this.backoffMs = Math.min(this.backoffMs * 2, MAX_BACKOFF_MS);
      }
    };
  }

  disconnect(): void {
    this.shouldRun = false;
    window.clearTimeout(this.reconnectTimer);
    window.clearInterval(this.keepAlive);
    this.socket?.close();
    this.socket = null;
  }

  private emitConnection(connected: boolean): void {
    this.connectionListeners.forEach((listener) => listener(connected));
  }
}
```

**`frontend/src/infrastructure/googleIdentity.ts`**

```typescript
// Carga el script oficial de Google Identity Services y dibuja el botón "Continuar con Google".
// Google devuelve un id_token (JWT) que mandamos al backend para validarlo.

interface CredentialResponse {
  credential: string;
}

interface GoogleAccountsId {
  initialize(options: {
    client_id: string;
    callback: (response: CredentialResponse) => void;
    ux_mode?: "popup" | "redirect";
    auto_select?: boolean;
  }): void;
  renderButton(
    parent: HTMLElement,
    options: { theme?: string; size?: string; text?: string; shape?: string; width?: number; locale?: string },
  ): void;
  disableAutoSelect(): void;
}

declare global {
  interface Window {
    google?: { accounts: { id: GoogleAccountsId } };
  }
}

const SCRIPT_URL = "https://accounts.google.com/gsi/client";
let loading: Promise<void> | null = null;

function loadScript(): Promise<void> {
  if (window.google?.accounts?.id) return Promise.resolve();
  loading ??= new Promise<void>((resolve, reject) => {
    const script = document.createElement("script");
    script.src = SCRIPT_URL;
    script.async = true;
    script.onload = () => resolve();
    script.onerror = () => {
      loading = null;
      reject(new Error("No se pudo cargar Google. ¿Hay Internet?"));
    };
    document.head.appendChild(script);
  });
  return loading;
}

export async function renderGoogleButton(
  container: HTMLElement,
  clientId: string,
  onCredential: (credential: string) => void,
): Promise<void> {
  await loadScript();
  const googleId = window.google!.accounts.id;
  googleId.initialize({ client_id: clientId, callback: (response) => onCredential(response.credential) });
  container.innerHTML = "";
  googleId.renderButton(container, {
    theme: "outline",
    size: "large",
    text: "continue_with",
    shape: "pill",
    width: 280,
    locale: "es",
  });
}

export function disableGoogleAutoSelect(): void {
  window.google?.accounts?.id?.disableAutoSelect();
}
```

### `application/` — estado y casos de uso del cliente

**`frontend/src/application/services.tsx`**

```tsx
// =============================================================================
//  application/services.tsx — Composition Root del frontend.
//  Inyecta las implementaciones concretas (HTTP/WebSocket) detrás de los puertos.
//  En tests podrías pasar repositorios falsos sin tocar ninguna pantalla.
// =============================================================================
import { createContext, useContext, type ReactNode } from "react";
import type {
  ApplianceRepository,
  AuthRepository,
  LiveChannel,
  SettingsRepository,
  TelemetryRepository,
} from "../domain/ports";
import {
  httpApplianceRepository,
  httpAuthRepository,
  httpSettingsRepository,
  httpTelemetryRepository,
} from "../infrastructure/apiRepositories";
import { WebSocketChannel } from "../infrastructure/webSocketChannel";

export interface Services {
  auth: AuthRepository;
  telemetry: TelemetryRepository;
  appliances: ApplianceRepository;
  settings: SettingsRepository;
  live: LiveChannel;
}

export const defaultServices: Services = {
  auth: httpAuthRepository,
  telemetry: httpTelemetryRepository,
  appliances: httpApplianceRepository,
  settings: httpSettingsRepository,
  live: new WebSocketChannel(),
};

const ServicesContext = createContext<Services>(defaultServices);

export function ServicesProvider({ services, children }: { services?: Services; children: ReactNode }) {
  return <ServicesContext.Provider value={services ?? defaultServices}>{children}</ServicesContext.Provider>;
}

export function useServices(): Services {
  return useContext(ServicesContext);
}
```

**`frontend/src/application/useAuth.tsx`**

```tsx
// Caso de uso de sesión: quién soy, iniciar y cerrar sesión.
import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { ApiError, type AuthConfig, type User } from "../domain/models";
import { setUnauthorizedHandler } from "../infrastructure/httpClient";
import { disableGoogleAutoSelect } from "../infrastructure/googleIdentity";
import { useServices } from "./services";

interface AuthState {
  user: User | null;
  config: AuthConfig | null;
  checking: boolean;
  error: string | null;
  loginWithGoogle(credential: string): Promise<void>;
  loginDev(email: string): Promise<void>;
  logout(): Promise<void>;
  clearError(): void;
}

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const { auth, live } = useServices();
  const [user, setUser] = useState<User | null>(null);
  const [config, setConfig] = useState<AuthConfig | null>(null);
  const [checking, setChecking] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setUnauthorizedHandler(() => {
      live.disconnect();
      setUser(null);
    });
    Promise.all([auth.config().catch(() => null), auth.me().catch(() => null)])
      .then(([loadedConfig, currentUser]) => {
        setConfig(loadedConfig);
        setUser(currentUser);
      })
      .finally(() => setChecking(false));
  }, [auth, live]);

  const handleLogin = useCallback(async (login: () => Promise<User>) => {
    setError(null);
    try {
      setUser(await login());
    } catch (caught) {
      if (caught instanceof ApiError && caught.status === 403) {
        setError(`Acceso denegado: ${caught.message}.`);
      } else {
        setError(caught instanceof Error ? caught.message : "No se pudo iniciar sesión");
      }
    }
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      user,
      config,
      checking,
      error,
      loginWithGoogle: (credential) => handleLogin(() => auth.loginWithGoogle(credential)),
      loginDev: (email) => handleLogin(() => auth.loginDev(email)),
      logout: async () => {
        live.disconnect();
        disableGoogleAutoSelect();
        await auth.logout().catch(() => undefined);
        setUser(null);
      },
      clearError: () => setError(null),
    }),
    [user, config, checking, error, auth, live, handleLogin],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth debe usarse dentro de <AuthProvider>");
  return context;
}
```

**`frontend/src/application/useLiveData.tsx`**

```tsx
// Estado en vivo compartido: últimas lecturas por ambiente + estado del Arduino + conexión WS.
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import type { DeviceStatus, LiveEvent, Reading } from "../domain/models";
import { useServices } from "./services";

interface LiveDataState {
  readings: Record<string, Reading>;
  device: DeviceStatus | null;
  online: boolean; // WebSocket conectado
  lastCommand: Extract<LiveEvent, { type: "command_sent" }> | null;
}

const LiveDataContext = createContext<LiveDataState | null>(null);

export function LiveDataProvider({ children }: { children: ReactNode }) {
  const { telemetry, live } = useServices();
  const [readings, setReadings] = useState<Record<string, Reading>>({});
  const [device, setDevice] = useState<DeviceStatus | null>(null);
  const [online, setOnline] = useState(false);
  const [lastCommand, setLastCommand] = useState<LiveDataState["lastCommand"]>(null);

  useEffect(() => {
    // 1) Foto inicial por HTTP, así el dashboard no arranca vacío;
    telemetry
      .latest()
      .then((list) => setReadings(Object.fromEntries(list.map((reading) => [reading.source, reading]))))
      .catch(() => undefined);
    telemetry.status().then(setDevice).catch(() => undefined);

    // 2) después, actualizaciones en vivo por WebSocket.
    const unsubscribe = live.subscribe((event) => {
      if (event.type === "telemetry") {
        const { type: _ignored, ...reading } = event;
        setReadings((previous) => ({ ...previous, [reading.source]: reading }));
      } else if (event.type === "device_status") {
        const { type: _ignored, ...status } = event;
        setDevice(status);
      } else if (event.type === "command_sent") {
        setLastCommand(event);
      }
    });
    const unsubscribeConnection = live.onConnectionChange(setOnline);
    live.connect();
    return () => {
      unsubscribe();
      unsubscribeConnection();
      live.disconnect();
    };
  }, [telemetry, live]);

  const value = useMemo(() => ({ readings, device, online, lastCommand }), [readings, device, online, lastCommand]);
  return <LiveDataContext.Provider value={value}>{children}</LiveDataContext.Provider>;
}

export function useLiveData(): LiveDataState {
  const context = useContext(LiveDataContext);
  if (!context) throw new Error("useLiveData debe usarse dentro de <LiveDataProvider>");
  return context;
}
```

**`frontend/src/application/useAsync.ts`**

```typescript
// Pequeño helper para cargar datos con estados de carga/error y recarga manual.
import { useCallback, useEffect, useState } from "react";

export interface AsyncState<T> {
  data: T | null;
  loading: boolean;
  error: string | null;
  reload(): Promise<void>;
  setData(value: T): void;
}

export function useAsync<T>(loader: () => Promise<T>, dependencies: unknown[] = []): AsyncState<T> {
  const [data, setData] = useState<T | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  // eslint-disable-next-line react-hooks/exhaustive-deps
  const stableLoader = useCallback(loader, dependencies);

  const reload = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      setData(await stableLoader());
    } catch (caught) {
      setError(caught instanceof Error ? caught.message : "Error inesperado");
    } finally {
      setLoading(false);
    }
  }, [stableLoader]);

  useEffect(() => {
    void reload();
  }, [reload]);

  return { data, loading, error, reload, setData };
}
```

## 5.3 Diseño visual: navegación y estilo

| Decisión de UX | Por qué |
| :--- | :--- |
| **Mobile-first**, barra de navegación inferior con 4 secciones | El pulgar alcanza la parte de abajo de la pantalla; 4 ítems entran cómodos |
| En escritorio, la misma navegación pasa a una **barra lateral** | Aprovechar el ancho sin otra app |
| Botones de **mínimo 44–64 px** de alto | Recomendación de accesibilidad para dedos (no mouse) |
| Colores del semáforo con **texto**, no solo color | Personas con daltonismo y lectura rápida ("Conviene ventilar") |
| "Píldora" de estado del Arduino siempre visible | Si algo no responde, se ve **antes** de tocar un botón |
| Sin librerías de UI ni de gráficos | ~65 KB gzip total: abre al instante con 4G flojo |

**`frontend/src/presentation/components/Layout.tsx`**

```tsx
// Estructura común: encabezado + navegación (barra inferior en celular, lateral en escritorio).
import { NavLink, Outlet } from "react-router-dom";
import { useAuth } from "../../application/useAuth";
import { useLiveData } from "../../application/useLiveData";

const NAV_ITEMS = [
  { to: "/", label: "Inicio", icon: "🏠" },
  { to: "/control", label: "Control", icon: "🎛️" },
  { to: "/seteo", label: "Seteo IR", icon: "📡" },
  { to: "/ajustes", label: "Ajustes", icon: "⚙️" },
];

export function Layout() {
  const { user, logout } = useAuth();
  const { device, online } = useLiveData();
  const arduinoOk = online && device?.connected;

  return (
    <div className="shell">
      <header className="topbar">
        <div className="brand">
          <span className="brand__logo" aria-hidden="true">🌿</span>
          <span className="brand__name">Central de Confort</span>
        </div>
        <span className={`pill ${arduinoOk ? "pill--ok" : "pill--bad"}`} title={device?.port ?? ""}>
          <i className="dot" /> {!online ? "Sin conexión" : arduinoOk ? "Arduino conectado" : "Arduino desconectado"}
        </span>
        <button className="avatar" onClick={() => void logout()} title={`${user?.email} · Cerrar sesión`}>
          {user?.picture ? <img src={user.picture} alt="" referrerPolicy="no-referrer" /> : user?.name.charAt(0)}
        </button>
      </header>
      <nav className="nav" aria-label="Secciones">
        {NAV_ITEMS.map((item) => (
          <NavLink key={item.to} to={item.to} end={item.to === "/"} className="nav__item">
            <span className="nav__icon" aria-hidden="true">{item.icon}</span>
            <span>{item.label}</span>
          </NavLink>
        ))}
      </nav>
      <main className="content">
        <Outlet />
      </main>
    </div>
  );
}
```

**`frontend/src/presentation/components/Toast.tsx`**

```tsx
// Aviso flotante breve ("✓ Enviado"). Se oculta solo.
import { useEffect } from "react";

export interface ToastMessage {
  id: number;
  text: string;
  kind: "ok" | "error";
}

export function Toast({ message, onDone }: { message: ToastMessage | null; onDone: () => void }) {
  useEffect(() => {
    if (!message) return;
    const timer = window.setTimeout(onDone, message.kind === "ok" ? 2200 : 5000);
    return () => window.clearTimeout(timer);
  }, [message, onDone]);

  if (!message) return null;
  return (
    <div className={`toast toast--${message.kind}`} role="status" aria-live="polite">
      {message.text}
    </div>
  );
}
```

## 5.4 Pantalla 1 — Login

![Mockup login](img/mockup_login.svg)

*Figura 5.1 — Izquierda: estado normal. Derecha: acceso denegado para un email que no está en `ALLOWED_EMAILS`.*

**Decisiones de UX:**
- **Un solo botón**: no hay usuario ni contraseña que recordar; Google ya tiene la sesión en el celular.
- El rechazo dice **qué** pasó ("ana@gmail.com no está en la lista") y **qué hacer** ("pedile al administrador"), con un botón para probar con otra cuenta.
- El modo de desarrollo (sin Google) solo aparece si el servidor tiene `DEV_LOGIN_ENABLED=true`.

**`frontend/src/presentation/pages/LoginPage.tsx`**

```tsx
import { useEffect, useRef, useState } from "react";
import { useAuth } from "../../application/useAuth";
import { renderGoogleButton } from "../../infrastructure/googleIdentity";

export function LoginPage() {
  const { config, error, loginWithGoogle, loginDev, clearError } = useAuth();
  const buttonRef = useRef<HTMLDivElement>(null);
  const [googleError, setGoogleError] = useState<string | null>(null);
  const [devEmail, setDevEmail] = useState("");

  useEffect(() => {
    if (!config?.google_client_id || !buttonRef.current) return;
    renderGoogleButton(buttonRef.current, config.google_client_id, (credential) => void loginWithGoogle(credential)).catch(
      (caught: Error) => setGoogleError(caught.message),
    );
  }, [config, loginWithGoogle, error]);

  return (
    <div className="login">
      <div className="login__card">
        <div className="login__logo" aria-hidden="true">🌿</div>
        <h1>Central de Confort</h1>
        <p className="muted">Salud ambiental del hogar</p>

        {error ? (
          <div className="alert alert--error" role="alert">
            <strong>{error}</strong>
            <p>Pedile al administrador que agregue tu email a la lista autorizada.</p>
            <button className="btn btn--ghost" onClick={clearError}>
              Probar con otra cuenta
            </button>
          </div>
        ) : (
          <>
            <div ref={buttonRef} className="login__google" />
            {!config?.google_client_id && <p className="muted">Falta configurar GOOGLE_CLIENT_ID en el servidor.</p>}
            {googleError && <p className="alert alert--error">{googleError}</p>}
          </>
        )}

        {config?.dev_login_enabled && (
          <form
            className="login__dev"
            onSubmit={(event) => {
              event.preventDefault();
              void loginDev(devEmail);
            }}
          >
            <p className="muted">Modo desarrollo (sin Google)</p>
            <input
              type="email"
              placeholder="email de la lista blanca"
              value={devEmail}
              onChange={(event) => setDevEmail(event.target.value)}
              required
            />
            <button className="btn btn--ghost" type="submit">
              Entrar
            </button>
          </form>
        )}
        <p className="login__foot">Solo cuentas autorizadas por el administrador.</p>
      </div>
    </div>
  );
}
```

## 5.5 Pantalla 2 — Dashboard principal

![Mockup dashboard móvil](img/mockup_dashboard_mobile.svg)

*Figura 5.2 — Dashboard en el celular: semáforo verde, métricas, nodos LoRa e historial de 24 h con los umbrales punteados.*

![Mockup dashboard escritorio](img/mockup_dashboard_desktop.svg)

*Figura 5.3 — Dashboard en escritorio con el semáforo en amarillo.*

**Decisiones de UX:**
- **Lo más importante, más grande:** el semáforo ocupa el primer tercio de la pantalla. En 1 segundo sabés si hay que abrir la ventana.
- **Mensajes humanos**: "Conviene ventilar 5 minutos" en lugar de "WARNING: 1080 ppm".
- El gráfico dibuja los **umbrales configurados** como líneas punteadas: ves cuánto tiempo del día estuvieron por encima.
- 24 h en buckets de 10 min y 7 días en buckets de 1 h: el celular dibuja ~150 puntos, no 17 000.

**`frontend/src/presentation/components/AirQualityLight.tsx`**

```tsx
// Semáforo de calidad del aire: el componente más mirado de la app.
import { describeAirQuality } from "../../domain/airQuality";
import type { Reading } from "../../domain/models";

export function AirQualityLight({ reading }: { reading: Reading | undefined }) {
  if (!reading || reading.co2 === null) {
    return (
      <section className="card light light--empty" aria-live="polite">
        <h2 className="card__title">Calidad del aire</h2>
        <div className="light__circle">
          <span className="light__ppm">—</span>
        </div>
        <p className="light__title">Esperando al sensor…</p>
        <p className="muted">El SCD40 entrega un dato cada ~5 segundos.</p>
      </section>
    );
  }
  const info = describeAirQuality(reading.air_quality);
  return (
    <section className={`card light light--${info.level}`} aria-live="polite">
      <h2 className="card__title">Calidad del aire</h2>
      <div className="light__circle" role="img" aria-label={`${reading.co2} ppm, ${info.title}`}>
        <span className="light__ppm">{reading.co2}</span>
        <span className="light__unit">ppm CO₂</span>
      </div>
      <p className="light__title">{info.title}</p>
      <p className="muted">{info.advice}</p>
      <ul className="light__legend" aria-hidden="true">
        <li className={info.level === "good" ? "is-active" : ""}>
          <i className="dot dot--good" /> &lt; 1000
        </li>
        <li className={info.level === "warning" ? "is-active" : ""}>
          <i className="dot dot--warning" /> 1000–1400
        </li>
        <li className={info.level === "critical" ? "is-active" : ""}>
          <i className="dot dot--critical" /> &gt; 1400
        </li>
      </ul>
    </section>
  );
}
```

**`frontend/src/presentation/components/MetricCard.tsx`**

```tsx
export function MetricCard({
  label,
  value,
  unit,
  icon,
}: {
  label: string;
  value: number | null | undefined;
  unit: string;
  icon: string;
}) {
  return (
    <section className="card metric">
      <span className="metric__icon" aria-hidden="true">
        {icon}
      </span>
      <span className="metric__label">{label}</span>
      <span className="metric__value">
        {value === null || value === undefined ? "—" : value.toFixed(1)}
        <small> {unit}</small>
      </span>
    </section>
  );
}
```

🔧 **Nota de ingeniería — un gráfico sin librerías.** Chart.js o Recharts suman 60–150 KB. Nuestro gráfico es una función que convierte puntos en un `path` SVG con dos reglas de tres (tiempo → x, valor → y). Son 100 líneas legibles, escalan solas con `viewBox` y se ven nítidas en cualquier pantalla.

**`frontend/src/presentation/components/HistoryChart.tsx`**

```tsx
// Gráfico histórico en SVG puro (sin librerías): liviano y suficiente para 150–170 puntos.
import { useMemo } from "react";
import type { HistoryPoint } from "../../domain/models";

type Metric = "co2" | "temp" | "hum";

const WIDTH = 640;
const HEIGHT = 220;
const PADDING = { top: 12, right: 12, bottom: 26, left: 44 };

const METRIC_STYLE: Record<Metric, { color: string; unit: string; decimals: number }> = {
  co2: { color: "#2563eb", unit: "ppm", decimals: 0 },
  temp: { color: "#ea580c", unit: "°C", decimals: 1 },
  hum: { color: "#0891b2", unit: "%", decimals: 0 },
};

export function HistoryChart({
  points,
  metric,
  thresholds = [],
  longRange,
}: {
  points: HistoryPoint[];
  metric: Metric;
  thresholds?: { value: number; color: string }[];
  longRange: boolean;
}) {
  const style = METRIC_STYLE[metric];

  const chart = useMemo(() => {
    const values = points
      .map((point) => ({ time: new Date(point.timestamp).getTime(), value: point[metric] }))
      .filter((point): point is { time: number; value: number } => point.value !== null);
    if (values.length < 2) return null;

    const times = values.map((point) => point.time);
    const allValues = [...values.map((point) => point.value), ...thresholds.map((threshold) => threshold.value)];
    const minTime = Math.min(...times);
    const maxTime = Math.max(...times);
    let minValue = Math.min(...allValues);
    let maxValue = Math.max(...allValues);
    const margin = (maxValue - minValue) * 0.1 || 1;
    minValue -= margin;
    maxValue += margin;

    const innerWidth = WIDTH - PADDING.left - PADDING.right;
    const innerHeight = HEIGHT - PADDING.top - PADDING.bottom;
    const x = (time: number) => PADDING.left + ((time - minTime) / (maxTime - minTime || 1)) * innerWidth;
    const y = (value: number) => PADDING.top + (1 - (value - minValue) / (maxValue - minValue)) * innerHeight;

    const path = values.map((point, index) => `${index ? "L" : "M"}${x(point.time).toFixed(1)},${y(point.value).toFixed(1)}`).join(" ");
    const area = `${path} L${x(maxTime).toFixed(1)},${PADDING.top + innerHeight} L${x(minTime).toFixed(1)},${PADDING.top + innerHeight} Z`;

    const yTicks = Array.from({ length: 4 }, (_, index) => minValue + ((maxValue - minValue) * index) / 3);
    const xTicks = Array.from({ length: 5 }, (_, index) => minTime + ((maxTime - minTime) * index) / 4);
    return { path, area, x, y, yTicks, xTicks, last: values[values.length - 1] };
  }, [points, metric, thresholds]);

  if (!chart) {
    return <p className="muted chart__empty">Todavía no hay suficientes datos para graficar.</p>;
  }

  const formatTime = (time: number) =>
    new Date(time).toLocaleString("es-AR", longRange ? { weekday: "short", day: "numeric" } : { hour: "2-digit", minute: "2-digit" });

  return (
    <svg className="chart" viewBox={`0 0 ${WIDTH} ${HEIGHT}`} role="img" aria-label={`Historial de ${metric}`}>
      <defs>
        <linearGradient id={`fill-${metric}`} x1="0" x2="0" y1="0" y2="1">
          <stop offset="0%" stopColor={style.color} stopOpacity="0.25" />
          <stop offset="100%" stopColor={style.color} stopOpacity="0" />
        </linearGradient>
      </defs>
      {chart.yTicks.map((tick) => (
        <g key={tick}>
          <line x1={PADDING.left} x2={WIDTH - PADDING.right} y1={chart.y(tick)} y2={chart.y(tick)} className="chart__grid" />
          <text x={PADDING.left - 6} y={chart.y(tick) + 4} className="chart__label" textAnchor="end">
            {tick.toFixed(style.decimals)}
          </text>
        </g>
      ))}
      {chart.xTicks.map((tick) => (
        <text key={tick} x={chart.x(tick)} y={HEIGHT - 6} className="chart__label" textAnchor="middle">
          {formatTime(tick)}
        </text>
      ))}
      {thresholds.map((threshold) => (
        <line
          key={threshold.value}
          x1={PADDING.left}
          x2={WIDTH - PADDING.right}
          y1={chart.y(threshold.value)}
          y2={chart.y(threshold.value)}
          stroke={threshold.color}
          strokeDasharray="6 5"
          strokeWidth="1.5"
        />
      ))}
      <path d={chart.area} fill={`url(#fill-${metric})`} />
      <path d={chart.path} fill="none" stroke={style.color} strokeWidth="2.5" strokeLinejoin="round" />
      <circle cx={chart.x(chart.last.time)} cy={chart.y(chart.last.value)} r="4.5" fill={style.color} />
    </svg>
  );
}
```

**`frontend/src/presentation/pages/DashboardPage.tsx`**

```tsx
import { useEffect, useState } from "react";
import { useServices } from "../../application/services";
import { useAsync } from "../../application/useAsync";
import { useLiveData } from "../../application/useLiveData";
import { sourceLabel } from "../../domain/airQuality";
import type { HistoryRange } from "../../domain/models";
import { AirQualityLight } from "../components/AirQualityLight";
import { HistoryChart } from "../components/HistoryChart";
import { MetricCard } from "../components/MetricCard";

type ChartMetric = "co2" | "temp" | "hum";

const METRIC_TABS: { key: ChartMetric; label: string }[] = [
  { key: "co2", label: "CO₂" },
  { key: "temp", label: "Temperatura" },
  { key: "hum", label: "Humedad" },
];

export function DashboardPage() {
  const { telemetry, settings } = useServices();
  const { readings } = useLiveData();
  const [range, setRange] = useState<HistoryRange>("24h");
  const [metric, setMetric] = useState<ChartMetric>("co2");
  const [source, setSource] = useState("main");

  const history = useAsync(() => telemetry.history(source, range), [telemetry, source, range]);
  const alertRule = useAsync(() => settings.alertRule(), [settings]);

  // Refresca el gráfico cada 5 minutos sin recargar la página.
  useEffect(() => {
    const timer = window.setInterval(() => void history.reload(), 5 * 60_000);
    return () => window.clearInterval(timer);
  }, [history.reload]); // eslint-disable-line react-hooks/exhaustive-deps

  const main = readings["main"];
  const nodes = Object.values(readings).filter((reading) => reading.source !== "main");
  const thresholds =
    metric === "co2" && alertRule.data
      ? [
          { value: alertRule.data.warning_ppm, color: "#d97706" },
          { value: alertRule.data.critical_ppm, color: "#dc2626" },
        ]
      : [];

  return (
    <div className="dashboard">
      <AirQualityLight reading={main} />

      <div className="metrics">
        <MetricCard label="Temperatura" value={main?.temp} unit="°C" icon="🌡️" />
        <MetricCard label="Humedad" value={main?.hum} unit="%" icon="💧" />
      </div>

      {nodes.length > 0 && (
        <section className="card">
          <h2 className="card__title">Otros ambientes (LoRa)</h2>
          <ul className="nodes">
            {nodes.map((node) => (
              <li key={node.source}>
                <span className="nodes__name">{sourceLabel(node.source)}</span>
                <span>
                  {node.temp.toFixed(1)} °C{node.hum !== null ? ` · ${node.hum.toFixed(0)} %` : ""}
                </span>
                <span className="muted nodes__rssi">{node.rssi !== null ? `${node.rssi} dBm` : ""}</span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section className="card history">
        <div className="history__head">
          <h2 className="card__title">Historial</h2>
          <div className="chips" role="tablist">
            {(["24h", "7d"] as HistoryRange[]).map((option) => (
              <button
                key={option}
                role="tab"
                aria-selected={range === option}
                className={`chip ${range === option ? "chip--active" : ""}`}
                onClick={() => setRange(option)}
              >
                {option === "24h" ? "24 h" : "7 días"}
              </button>
            ))}
          </div>
        </div>
        <div className="chips">
          {METRIC_TABS.map((tab) => (
            <button
              key={tab.key}
              className={`chip chip--small ${metric === tab.key ? "chip--active" : ""}`}
              onClick={() => {
                setMetric(tab.key);
                if (tab.key === "co2") setSource("main");
              }}
            >
              {tab.label}
            </button>
          ))}
          {metric !== "co2" &&
            nodes.map((node) => (
              <button
                key={node.source}
                className={`chip chip--small ${source === node.source ? "chip--active" : ""}`}
                onClick={() => setSource(source === node.source ? "main" : node.source)}
              >
                {sourceLabel(node.source)}
              </button>
            ))}
        </div>
        {history.error ? (
          <p className="alert alert--error">{history.error}</p>
        ) : (
          <HistoryChart points={history.data ?? []} metric={metric} thresholds={thresholds} longRange={range === "7d"} />
        )}
      </section>
    </div>
  );
}
```

## 5.6 Pantalla 3 — Control remoto universal

![Mockup control remoto](img/mockup_remote.svg)

*Figura 5.4 — Botonera agrupada por ambiente, con el último estado conocido y la confirmación "✓ Enviado".*

**Decisiones de UX:**
- **Agrupado por ambiente, después por equipo**: así se piensa en una casa ("el aire del living").
- **"Último: Encender · hace 5 min"**: el IR es unidireccional (la TV no responde "ok"; el `F1` del YS-IRTM solo confirma que **el módulo emitió**, no que el equipo lo recibió), así que mostramos **lo último que se mandó** y quién/cuándo. Si tu pareja lo cambió desde su celular, lo ves en vivo por WebSocket.
- Feedback triple al tocar: el botón cambia a "Enviando…", vibración corta (Android) y *toast* "✓ Enviado".
- Mientras se envía un botón, los demás se deshabilitan: evita mandar 5 órdenes con dedos nerviosos.

**`frontend/src/presentation/pages/RemoteControlPage.tsx`**

```tsx
import { useCallback, useEffect, useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { useServices } from "../../application/services";
import { useAsync } from "../../application/useAsync";
import { humanizeError } from "../../application/useIrLearning";
import { useLiveData } from "../../application/useLiveData";
import type { Appliance } from "../../domain/models";
import { Toast, type ToastMessage } from "../components/Toast";

function timeAgo(iso: string | null): string {
  if (!iso) return "sin uso todavía";
  const minutes = Math.round((Date.now() - new Date(iso).getTime()) / 60_000);
  if (minutes < 1) return "recién";
  if (minutes < 60) return `hace ${minutes} min`;
  const hours = Math.round(minutes / 60);
  return hours < 24 ? `hace ${hours} h` : `hace ${Math.round(hours / 24)} d`;
}

export function RemoteControlPage() {
  const { appliances } = useServices();
  const { lastCommand } = useLiveData();
  const list = useAsync(() => appliances.list(), [appliances]);
  const [sendingId, setSendingId] = useState<number | null>(null);
  const [toast, setToast] = useState<ToastMessage | null>(null);

  // Si el otro celular (o una automatización) usa un botón, refrescamos el "Último: …".
  useEffect(() => {
    if (lastCommand) void list.reload();
  }, [lastCommand]); // eslint-disable-line react-hooks/exhaustive-deps

  const byRoom = useMemo(() => {
    const groups = new Map<string, Appliance[]>();
    for (const appliance of list.data ?? []) {
      groups.set(appliance.room, [...(groups.get(appliance.room) ?? []), appliance]);
    }
    return [...groups.entries()];
  }, [list.data]);

  const press = useCallback(
    async (commandId: number, label: string) => {
      setSendingId(commandId);
      if ("vibrate" in navigator) navigator.vibrate(30); // feedback háptico en Android
      try {
        const updated = await appliances.sendCommand(commandId);
        list.setData((list.data ?? []).map((item) => (item.id === updated.id ? updated : item)));
        setToast({ id: Date.now(), text: `✓ Enviado: ${label}`, kind: "ok" });
      } catch (caught) {
        setToast({ id: Date.now(), text: humanizeError(caught), kind: "error" });
      } finally {
        setSendingId(null);
      }
    },
    [appliances, list],
  );

  if (list.loading && !list.data) return <p className="muted">Cargando equipos…</p>;
  if (list.error) return <p className="alert alert--error">{list.error}</p>;

  return (
    <div className="remote">
      <h1 className="page-title">Control remoto</h1>
      {byRoom.length === 0 && (
        <section className="card empty">
          <p>Todavía no cargaste ningún equipo.</p>
          <Link className="btn btn--primary" to="/seteo">
            Configurar mi primer control
          </Link>
        </section>
      )}
      {byRoom.map(([room, roomAppliances]) => (
        <section key={room} className="room">
          <h2 className="room__title">{room}</h2>
          {roomAppliances.map((appliance) => (
            <article key={appliance.id} className="card appliance">
              <header className="appliance__head">
                <h3>{appliance.name}</h3>
                <p className="muted">
                  Último: {appliance.last_command_name ?? "—"} · {timeAgo(appliance.last_command_at)}
                </p>
              </header>
              <div className="pad">
                {appliance.commands.map((command) => (
                  <button
                    key={command.id}
                    className="pad__button"
                    disabled={sendingId !== null}
                    aria-busy={sendingId === command.id}
                    onClick={() => void press(command.id, `${appliance.name} · ${command.name}`)}
                  >
                    {sendingId === command.id ? "Enviando…" : command.name}
                  </button>
                ))}
                <Link className="pad__button pad__button--add" to={`/seteo?appliance=${appliance.id}`}>
                  ＋ Botón
                </Link>
              </div>
            </article>
          ))}
        </section>
      ))}
      <Toast message={toast} onDone={() => setToast(null)} />
    </div>
  );
}
```

## 5.7 Pantalla 4 — Asistente de seteo de control remoto (wizard)

![Mockup wizard](img/mockup_wizard.svg)

*Figura 5.5 — Los tres pasos: equipo, nombre del botón y captura con prueba.*

**Decisiones de UX:**
- **Un paso, una pregunta**: nadie tiene que entender qué es "un código NEC" (aunque se muestra, por ejemplo `00 FF 45`, para quien quiera anotarlo).
- El paso 3 aclara **"Solo controles con protocolo NEC"** y, si no llega nada en 15 s, el mensaje sugiere que ese control probablemente no sea compatible.
- Paso 2 ofrece **sugerencias** (*chips*) con los nombres más comunes: dos toques en lugar de tipear.
- Paso 3 tiene **"Probar señal ahora" antes de "Guardar"**: si el aire no respondió, volvés a escuchar sin ensuciar la base.
- Los errores del hardware se traducen a acciones: `ir_timeout` → "Acercá el control (5–30 cm)… si igual no responde, probablemente no usa NEC", `ir_module_timeout` → "Revisá TXD/RXD (cruzados), 5V y GND".

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> listening: "Escuchar"
    listening --> captured: ir_captured
    listening --> failed: ir_timeout / disconnected
    listening --> idle: "Cancelar"
    failed --> listening: "Volver a escuchar"
    captured --> testing: "Probar señal ahora"
    testing --> captured: ack (o error visible)
    captured --> listening: "Volver a escuchar"
    captured --> saving: "Guardar botón"
    saving --> saved: 201 Created
    saving --> captured: error (nombre repetido, etc.)
    saved --> [*]: vuelve al Control remoto
```

**`frontend/src/application/useIrLearning.ts`**

```typescript
// =============================================================================
//  Caso de uso del Wizard paso 3: escuchar → capturar → probar → guardar.
//  Máquina de estados explícita: la pantalla solo "dibuja" el estado actual.
// =============================================================================
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, type CapturedSignal, type RemoteCommand } from "../domain/models";
import { useServices } from "./services";

export type LearningPhase =
  | "idle" // esperando que el usuario toque "Escuchar"
  | "listening" // el Arduino está escuchando
  | "captured" // tenemos señal, se puede probar y guardar
  | "testing" // emitiendo la señal de prueba
  | "saving"
  | "saved"
  | "failed";

const HUMAN_ERRORS: Record<string, string> = {
  ir_timeout:
    "No llegó ningún código. Acercá el control (5–30 cm) al módulo YS-IRTM. Si igual no responde, " +
    "probablemente tu control no usa el protocolo NEC y este módulo no puede aprenderlo.",
  ir_module_timeout: "El módulo YS-IRTM no confirmó el envío. Revisá TXD/RXD (cruzados), 5V y GND.",
  bad_code: "El código guardado no es válido (deben ser 3 bytes NEC).",
  busy: "Ya hay otra captura en curso (¿alguien más está usando el asistente?).",
  disconnected: "El Arduino no está conectado. Revisá el cable USB.",
  not_found: "No se encontró el Arduino. Revisá el cable USB.",
  timeout: "El Arduino no respondió. Probá de nuevo.",
};

export function humanizeError(caught: unknown): string {
  if (caught instanceof ApiError) return HUMAN_ERRORS[caught.code] ?? caught.message;
  return caught instanceof Error ? caught.message : "Error inesperado";
}

export function useIrLearning() {
  const { appliances, live } = useServices();
  const [phase, setPhase] = useState<LearningPhase>("idle");
  const [signal, setSignal] = useState<CapturedSignal | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tested, setTested] = useState(false);
  const [liveMessage, setLiveMessage] = useState<string | null>(null);
  const mounted = useRef(true);

  useEffect(() => {
    mounted.current = true;
    // Feedback en vivo por WebSocket (también lo ve el otro celular si está mirando).
    const unsubscribe = live.subscribe((event) => {
      if (event.type !== "ir_learning") return;
      if (event.status === "listening") setLiveMessage("El sensor está escuchando…");
      if (event.status === "captured") setLiveMessage(`¡Código recibido! NEC ${event.hex}`);
      if (event.status === "failed") setLiveMessage(null);
    });
    return () => {
      mounted.current = false;
      unsubscribe();
    };
  }, [live]);

  const listen = useCallback(async () => {
    setError(null);
    setSignal(null);
    setTested(false);
    setPhase("listening");
    try {
      const captured = await appliances.learn();
      if (!mounted.current) return;
      setSignal(captured);
      setPhase("captured");
    } catch (caught) {
      if (!mounted.current) return;
      setError(humanizeError(caught));
      setPhase("failed");
    }
  }, [appliances]);

  const cancel = useCallback(async () => {
    await appliances.cancelLearning().catch(() => undefined);
    setPhase("idle");
  }, [appliances]);

  const test = useCallback(async () => {
    if (!signal) return;
    setError(null);
    setPhase("testing");
    try {
      await appliances.testCapture(signal.capture_id);
      setTested(true);
    } catch (caught) {
      setError(humanizeError(caught));
    } finally {
      if (mounted.current) setPhase("captured");
    }
  }, [appliances, signal]);

  const save = useCallback(
    async (applianceId: number, name: string, replaceExisting: boolean): Promise<RemoteCommand | null> => {
      if (!signal) return null;
      setError(null);
      setPhase("saving");
      try {
        const command = await appliances.saveCommand(applianceId, name, signal.capture_id, replaceExisting);
        setPhase("saved");
        return command;
      } catch (caught) {
        setError(humanizeError(caught));
        setPhase("captured");
        return null;
      }
    },
    [appliances, signal],
  );

  return { phase, signal, error, tested, liveMessage, listen, cancel, test, save };
}
```

**`frontend/src/presentation/pages/IRSetupWizardPage.tsx`**

```tsx
// =============================================================================
//  Asistente de "Seteo de Control Remoto" — 3 pasos:
//    1. ¿Qué equipo?  2. ¿Cómo se llama el botón?  3. Escuchar → Probar → Guardar
// =============================================================================
import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useServices } from "../../application/services";
import { useAsync } from "../../application/useAsync";
import { humanizeError, useIrLearning } from "../../application/useIrLearning";
import type { Appliance } from "../../domain/models";

const BUTTON_SUGGESTIONS = ["Encender", "Apagar", "Frío 24°", "Calor 22°", "Modo Noche", "Ventilar"];
const ROOM_SUGGESTIONS = ["Living", "Dormitorio", "Estudio", "Cocina"];

function StepIndicator({ step }: { step: number }) {
  return (
    <ol className="steps" aria-label={`Paso ${step} de 3`}>
      {["Equipo", "Botón", "Señal"].map((label, index) => (
        <li key={label} className={index + 1 === step ? "is-current" : index + 1 < step ? "is-done" : ""}>
          <span className="steps__number">{index + 1 < step ? "✓" : index + 1}</span>
          <span className="steps__label">{label}</span>
        </li>
      ))}
    </ol>
  );
}

export function IRSetupWizardPage() {
  const { appliances } = useServices();
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const list = useAsync(() => appliances.list(), [appliances]);
  const learning = useIrLearning();

  const [step, setStep] = useState(1);
  const [selected, setSelected] = useState<Appliance | null>(null);
  const [newName, setNewName] = useState("");
  const [newRoom, setNewRoom] = useState("");
  const [buttonName, setButtonName] = useState("");
  const [stepError, setStepError] = useState<string | null>(null);

  // Si venimos desde "＋ Botón" del control remoto, el equipo ya viene elegido.
  useEffect(() => {
    const preselected = Number(searchParams.get("appliance"));
    const match = list.data?.find((appliance) => appliance.id === preselected);
    if (match && step === 1) {
      setSelected(match);
      setStep(2);
    }
  }, [list.data, searchParams]); // eslint-disable-line react-hooks/exhaustive-deps

  const nameTaken = selected?.commands.some((command) => command.name.toLowerCase() === buttonName.trim().toLowerCase());

  async function confirmAppliance() {
    setStepError(null);
    if (selected) {
      setStep(2);
      return;
    }
    try {
      const created = await appliances.create(newName.trim(), newRoom.trim());
      setSelected(created);
      setStep(2);
    } catch (caught) {
      setStepError(humanizeError(caught));
    }
  }

  async function saveButton() {
    if (!selected) return;
    const saved = await learning.save(selected.id, buttonName.trim(), Boolean(nameTaken));
    if (saved) window.setTimeout(() => navigate("/control"), 1200);
  }

  return (
    <div className="wizard">
      <h1 className="page-title">Seteo de control remoto</h1>
      <StepIndicator step={step} />

      {/* ------------------------------------------------ Paso 1: equipo */}
      {step === 1 && (
        <section className="card wizard__step">
          <h2>¿Qué equipo vas a controlar?</h2>
          {(list.data ?? []).length > 0 && (
            <>
              <p className="muted">Elegí uno existente…</p>
              <div className="choice-list">
                {(list.data ?? []).map((appliance) => (
                  <button
                    key={appliance.id}
                    className={`choice ${selected?.id === appliance.id ? "choice--active" : ""}`}
                    onClick={() => setSelected(selected?.id === appliance.id ? null : appliance)}
                  >
                    <strong>{appliance.name}</strong>
                    <span className="muted">
                      {appliance.room} · {appliance.commands.length} botones
                    </span>
                  </button>
                ))}
              </div>
              <p className="muted">…o creá uno nuevo:</p>
            </>
          )}
          <label className="field">
            <span>Nombre</span>
            <input
              value={newName}
              placeholder="Aire Living"
              maxLength={40}
              disabled={selected !== null}
              onChange={(event) => setNewName(event.target.value)}
            />
          </label>
          <label className="field">
            <span>Ambiente</span>
            <input
              value={newRoom}
              placeholder="Living"
              maxLength={40}
              list="room-suggestions"
              disabled={selected !== null}
              onChange={(event) => setNewRoom(event.target.value)}
            />
            <datalist id="room-suggestions">
              {ROOM_SUGGESTIONS.map((room) => (
                <option key={room} value={room} />
              ))}
            </datalist>
          </label>
          {stepError && <p className="alert alert--error">{stepError}</p>}
          <button
            className="btn btn--primary btn--block"
            disabled={!selected && (!newName.trim() || !newRoom.trim())}
            onClick={() => void confirmAppliance()}
          >
            Siguiente
          </button>
        </section>
      )}

      {/* ------------------------------------------------ Paso 2: nombre del botón */}
      {step === 2 && selected && (
        <section className="card wizard__step">
          <h2>¿Cómo se llama el botón?</h2>
          <p className="muted">
            Para <strong>{selected.name}</strong> ({selected.room})
          </p>
          <label className="field">
            <span>Nombre del botón</span>
            <input
              autoFocus
              value={buttonName}
              placeholder="Modo Noche"
              maxLength={30}
              onChange={(event) => setButtonName(event.target.value)}
            />
          </label>
          <div className="chips">
            {BUTTON_SUGGESTIONS.map((suggestion) => (
              <button key={suggestion} className="chip" onClick={() => setButtonName(suggestion)}>
                {suggestion}
              </button>
            ))}
          </div>
          {nameTaken && <p className="alert alert--warning">Ya existe un botón con ese nombre: se va a reemplazar.</p>}
          <div className="wizard__actions">
            <button className="btn btn--ghost" onClick={() => setStep(1)}>
              Atrás
            </button>
            <button className="btn btn--primary" disabled={!buttonName.trim()} onClick={() => setStep(3)}>
              Siguiente
            </button>
          </div>
        </section>
      )}

      {/* ------------------------------------------------ Paso 3: capturar, probar, guardar */}
      {step === 3 && selected && (
        <section className="card wizard__step wizard__capture">
          <h2>
            {selected.name} · {buttonName.trim()}
          </h2>

          {learning.phase === "idle" && (
            <>
              <div className="radar" aria-hidden="true">📡</div>
              <p>Tené a mano el control remoto original. Cuando toques “Escuchar”, tenés 15 segundos.</p>
              <p className="muted">Solo controles con protocolo NEC (la mayoría de TVs, ventiladores, tiras LED y audio).</p>
              <button className="btn btn--primary btn--block btn--big" onClick={() => void learning.listen()}>
                Escuchar
              </button>
            </>
          )}

          {learning.phase === "listening" && (
            <>
              <div className="radar radar--active" aria-hidden="true">📡</div>
              <p className="wizard__instruction">Apuntá el control al sensor y presioná el botón</p>
              <p className="muted">{learning.liveMessage ?? "Conectando con el sensor…"}</p>
              <button className="btn btn--ghost" onClick={() => void learning.cancel()}>
                Cancelar
              </button>
            </>
          )}

          {learning.phase === "failed" && (
            <>
              <div className="alert alert--error">{learning.error}</div>
              <button className="btn btn--primary btn--block" onClick={() => void learning.listen()}>
                Volver a escuchar
              </button>
            </>
          )}

          {learning.signal && ["captured", "testing", "saving", "saved"].includes(learning.phase) && (
            <>
              <div className="alert alert--success">
                <strong>¡Señal capturada!</strong> {learning.signal.protocol} · {learning.signal.hex}
              </div>
              {learning.error && <div className="alert alert--error">{learning.error}</div>}
              {learning.phase === "saved" ? (
                <div className="alert alert--success">✓ Botón guardado. Te llevo al control remoto…</div>
              ) : (
                <>
                  <p className="muted">
                    {learning.tested
                      ? "¿El equipo respondió (pitido, display)? Si sí, guardalo."
                      : "Probala antes de guardar: el equipo debería responder."}
                  </p>
                  <button
                    className="btn btn--outline btn--block"
                    disabled={learning.phase !== "captured"}
                    onClick={() => void learning.test()}
                  >
                    {learning.phase === "testing" ? "Emitiendo…" : "Probar señal ahora"}
                  </button>
                  <button
                    className="btn btn--primary btn--block"
                    disabled={learning.phase !== "captured"}
                    onClick={() => void saveButton()}
                  >
                    {learning.phase === "saving" ? "Guardando…" : "Guardar botón"}
                  </button>
                  <button className="btn btn--link" onClick={() => void learning.listen()}>
                    Volver a escuchar
                  </button>
                </>
              )}
            </>
          )}
          {learning.phase !== "listening" && learning.phase !== "saved" && (
            <button className="btn btn--ghost" onClick={() => setStep(2)}>
              Atrás
            </button>
          )}
        </section>
      )}
    </div>
  );
}
```

## 5.8 Pantalla 5 — Configuración y alertas

![Mockup ajustes](img/mockup_settings.svg)

*Figura 5.6 — Umbrales de CO₂, Telegram y reglas Verano/Invierno.*

**Decisiones de UX:**
- **Sliders** para los umbrales (se ajustan con el pulgar) con el valor siempre visible; validación en vivo de *rearme < advertencia < crítico* (el backend también valida).
- Las reglas de clima muestran una **frase que explica lo que va a pasar**: "Enciende a 25,0 °C o más y apaga a 23,0 °C o menos. Nunca cambia de estado antes de 10 min."
- Un interruptor por regla para activarla o pausarla sin borrarla (por ejemplo, de vacaciones).

**`frontend/src/presentation/pages/SettingsPage.tsx`**

```tsx
import { useEffect, useMemo, useState } from "react";
import { useServices } from "../../application/services";
import { useAsync } from "../../application/useAsync";
import { humanizeError } from "../../application/useIrLearning";
import { useLiveData } from "../../application/useLiveData";
import { sourceLabel } from "../../domain/airQuality";
import type { AlertRule, ClimateMode, ClimateRule, ClimateRuleInput } from "../../domain/models";
import { Toast, type ToastMessage } from "../components/Toast";

function Slider(props: {
  label: string;
  value: number;
  min: number;
  max: number;
  step: number;
  unit: string;
  onChange(value: number): void;
}) {
  return (
    <label className="field slider">
      <span>
        {props.label} <strong>{props.value} {props.unit}</strong>
      </span>
      <input
        type="range"
        min={props.min}
        max={props.max}
        step={props.step}
        value={props.value}
        onChange={(event) => props.onChange(Number(event.target.value))}
      />
    </label>
  );
}

// ------------------------------------------------------------------ Alertas CO2
function AlertsCard({ notify }: { notify(message: ToastMessage): void }) {
  const { settings } = useServices();
  const loaded = useAsync(() => settings.alertRule(), [settings]);
  const [rule, setRule] = useState<AlertRule | null>(null);
  useEffect(() => setRule(loaded.data), [loaded.data]);

  if (!rule) return <section className="card">Cargando alertas…</section>;
  const valid = rule.reset_ppm < rule.warning_ppm && rule.warning_ppm < rule.critical_ppm;
  const update = (patch: Partial<AlertRule>) => setRule({ ...rule, ...patch });

  return (
    <section className="card settings-card">
      <h2 className="card__title">Alertas de CO₂</h2>
      <label className="toggle">
        <input type="checkbox" checked={rule.enabled} onChange={(event) => update({ enabled: event.target.checked })} />
        <span>Alertas activadas</span>
      </label>
      <Slider label="Advertencia" value={rule.warning_ppm} min={600} max={2000} step={50} unit="ppm" onChange={(value) => update({ warning_ppm: value })} />
      <Slider label="Crítico" value={rule.critical_ppm} min={800} max={3000} step={50} unit="ppm" onChange={(value) => update({ critical_ppm: value })} />
      <Slider label="Rearme por debajo de" value={rule.reset_ppm} min={450} max={1500} step={25} unit="ppm" onChange={(value) => update({ reset_ppm: value })} />
      <label className="field">
        <span>Recordatorio cada (minutos)</span>
        <input
          type="number"
          min={1}
          max={1440}
          value={rule.cooldown_minutes}
          onChange={(event) => update({ cooldown_minutes: Number(event.target.value) })}
        />
      </label>
      <label className="toggle">
        <input
          type="checkbox"
          checked={rule.notify_recovery}
          onChange={(event) => update({ notify_recovery: event.target.checked })}
        />
        <span>Avisar cuando el aire se recupera</span>
      </label>
      {!valid && <p className="alert alert--warning">Debe cumplirse: rearme &lt; advertencia &lt; crítico.</p>}
      <button
        className="btn btn--primary btn--block"
        disabled={!valid}
        onClick={() =>
          settings
            .saveAlertRule(rule)
            .then((saved) => {
              setRule(saved);
              notify({ id: Date.now(), text: "✓ Alertas guardadas", kind: "ok" });
            })
            .catch((caught) => notify({ id: Date.now(), text: humanizeError(caught), kind: "error" }))
        }
      >
        Guardar alertas
      </button>
    </section>
  );
}

// ------------------------------------------------------------------ Telegram
function TelegramCard({ notify }: { notify(message: ToastMessage): void }) {
  const { settings } = useServices();
  const loaded = useAsync(() => settings.telegram(), [settings]);
  const [chatIds, setChatIds] = useState("");
  useEffect(() => setChatIds(loaded.data?.chat_ids.join(", ") ?? ""), [loaded.data]);

  const parsed = chatIds.split(",").map((chat) => chat.trim()).filter(Boolean);
  const run = (action: Promise<unknown>, success: string) =>
    action
      .then(() => notify({ id: Date.now(), text: success, kind: "ok" }))
      .catch((caught) => notify({ id: Date.now(), text: humanizeError(caught), kind: "error" }));

  return (
    <section className="card settings-card">
      <h2 className="card__title">Telegram</h2>
      {loaded.data && !loaded.data.bot_configured && (
        <p className="alert alert--warning">Falta TELEGRAM_BOT_TOKEN en el servidor (ver Fase 4 del manual).</p>
      )}
      <label className="field">
        <span>IDs de chat (separados por coma)</span>
        <input value={chatIds} placeholder="123456789, 987654321" onChange={(event) => setChatIds(event.target.value)} />
      </label>
      <div className="wizard__actions">
        <button className="btn btn--outline" onClick={() => void run(settings.saveTelegram(parsed), "✓ Chats guardados")}>
          Guardar
        </button>
        <button className="btn btn--ghost" onClick={() => void run(settings.testTelegram(), "✓ Mensaje de prueba enviado")}>
          Enviar mensaje de prueba
        </button>
      </div>
    </section>
  );
}

// ------------------------------------------------------------------ Reglas de clima
const EMPTY_RULE: ClimateRuleInput = {
  name: "Verano",
  mode: "cool",
  enabled: true,
  sensor_source: "main",
  target_celsius: 24,
  deadband_celsius: 1,
  on_command_id: 0,
  off_command_id: 0,
  min_cycle_minutes: 10,
};

function ClimateRuleEditor({
  initial,
  commandOptions,
  sources,
  onSave,
  onCancel,
}: {
  initial: ClimateRuleInput;
  commandOptions: { id: number; label: string }[];
  sources: string[];
  onSave(rule: ClimateRuleInput): void;
  onCancel(): void;
}) {
  const [rule, setRule] = useState(initial);
  const update = (patch: Partial<ClimateRuleInput>) => setRule({ ...rule, ...patch });
  const ready = rule.on_command_id > 0 && rule.off_command_id > 0 && rule.name.trim();

  return (
    <div className="rule-editor">
      <label className="field">
        <span>Nombre</span>
        <input value={rule.name} onChange={(event) => update({ name: event.target.value })} />
      </label>
      <div className="chips">
        {(["cool", "heat"] as ClimateMode[]).map((mode) => (
          <button key={mode} className={`chip ${rule.mode === mode ? "chip--active" : ""}`} onClick={() => update({ mode })}>
            {mode === "cool" ? "❄️ Verano (frío)" : "🔥 Invierno (calor)"}
          </button>
        ))}
      </div>
      <label className="field">
        <span>Sensor de referencia</span>
        <select value={rule.sensor_source} onChange={(event) => update({ sensor_source: event.target.value })}>
          {sources.map((source) => (
            <option key={source} value={source}>
              {sourceLabel(source)}
            </option>
          ))}
        </select>
      </label>
      <Slider label="Objetivo" value={rule.target_celsius} min={16} max={30} step={0.5} unit="°C" onChange={(value) => update({ target_celsius: value })} />
      <Slider label="Banda muerta ±" value={rule.deadband_celsius} min={0.5} max={3} step={0.5} unit="°C" onChange={(value) => update({ deadband_celsius: value })} />
      <Slider label="Mínimo entre ciclos" value={rule.min_cycle_minutes} min={3} max={60} step={1} unit="min" onChange={(value) => update({ min_cycle_minutes: value })} />
      {(["on_command_id", "off_command_id"] as const).map((key) => (
        <label key={key} className="field">
          <span>{key === "on_command_id" ? "Botón para encender" : "Botón para apagar"}</span>
          <select value={rule[key]} onChange={(event) => update({ [key]: Number(event.target.value) })}>
            <option value={0}>Elegí un botón…</option>
            {commandOptions.map((option) => (
              <option key={option.id} value={option.id}>
                {option.label}
              </option>
            ))}
          </select>
        </label>
      ))}
      <p className="muted">
        {rule.mode === "cool"
          ? `Enciende a ${(rule.target_celsius + rule.deadband_celsius).toFixed(1)} °C o más y apaga a ${(rule.target_celsius - rule.deadband_celsius).toFixed(1)} °C o menos.`
          : `Enciende a ${(rule.target_celsius - rule.deadband_celsius).toFixed(1)} °C o menos y apaga a ${(rule.target_celsius + rule.deadband_celsius).toFixed(1)} °C o más.`}{" "}
        Nunca cambia de estado antes de {rule.min_cycle_minutes} min.
      </p>
      <div className="wizard__actions">
        <button className="btn btn--ghost" onClick={onCancel}>
          Cancelar
        </button>
        <button className="btn btn--primary" disabled={!ready} onClick={() => onSave(rule)}>
          Guardar regla
        </button>
      </div>
    </div>
  );
}

function ClimateCard({ notify }: { notify(message: ToastMessage): void }) {
  const { settings, appliances } = useServices();
  const { readings } = useLiveData();
  const rules = useAsync(() => settings.climateRules(), [settings]);
  const applianceList = useAsync(() => appliances.list(), [appliances]);
  const [editing, setEditing] = useState<ClimateRule | "new" | null>(null);

  const commandOptions = useMemo(
    () =>
      (applianceList.data ?? []).flatMap((appliance) =>
        appliance.commands.map((command) => ({ id: command.id, label: `${appliance.name} · ${command.name}` })),
      ),
    [applianceList.data],
  );
  const sources = useMemo(() => [...new Set(["main", ...Object.keys(readings)])], [readings]);
  const commandLabel = (id: number) => commandOptions.find((option) => option.id === id)?.label ?? `#${id}`;

  async function save(input: ClimateRuleInput) {
    try {
      if (editing === "new") await settings.createClimateRule(input);
      else if (editing) await settings.updateClimateRule(editing.id, input);
      setEditing(null);
      await rules.reload();
      notify({ id: Date.now(), text: "✓ Regla guardada", kind: "ok" });
    } catch (caught) {
      notify({ id: Date.now(), text: humanizeError(caught), kind: "error" });
    }
  }

  async function toggle(rule: ClimateRule) {
    const { id: _id, is_on: _isOn, last_switch_at: _last, ...input } = rule;
    await settings.updateClimateRule(rule.id, { ...input, enabled: !rule.enabled });
    await rules.reload();
  }

  return (
    <section className="card settings-card">
      <h2 className="card__title">Automatización de clima</h2>
      {commandOptions.length === 0 && (
        <p className="muted">Primero grabá los botones “encender” y “apagar” del aire en Seteo IR.</p>
      )}
      <ul className="rules">
        {(rules.data ?? []).map((rule) => (
          <li key={rule.id} className="rules__item">
            <div>
              <strong>
                {rule.mode === "cool" ? "❄️" : "🔥"} {rule.name}
              </strong>
              <p className="muted">
                Objetivo {rule.target_celsius} °C · banda ±{rule.deadband_celsius} °C · mínimo {rule.min_cycle_minutes} min
                <br />
                {commandLabel(rule.on_command_id)} / {commandLabel(rule.off_command_id)} · estado: {rule.is_on ? "encendido" : "apagado"}
              </p>
            </div>
            <div className="rules__actions">
              <label className="switch" title={rule.enabled ? "Desactivar" : "Activar"}>
                <input type="checkbox" checked={rule.enabled} onChange={() => void toggle(rule)} />
                <span />
              </label>
              <button className="btn btn--link" onClick={() => setEditing(rule)}>
                Editar
              </button>
              <button
                className="btn btn--link btn--danger"
                onClick={() => void settings.removeClimateRule(rule.id).then(rules.reload)}
              >
                Borrar
              </button>
            </div>
          </li>
        ))}
      </ul>
      {editing ? (
        <ClimateRuleEditor
          key={editing === "new" ? "new" : editing.id}
          initial={editing === "new" ? EMPTY_RULE : editing}
          commandOptions={commandOptions}
          sources={sources}
          onSave={(input) => void save(input)}
          onCancel={() => setEditing(null)}
        />
      ) : (
        <button className="btn btn--outline btn--block" disabled={commandOptions.length === 0} onClick={() => setEditing("new")}>
          ＋ Nueva regla
        </button>
      )}
    </section>
  );
}

export function SettingsPage() {
  const [toast, setToast] = useState<ToastMessage | null>(null);
  return (
    <div className="settings">
      <h1 className="page-title">Ajustes</h1>
      <AlertsCard notify={setToast} />
      <TelegramCard notify={setToast} />
      <ClimateCard notify={setToast} />
      <Toast message={toast} onDone={() => setToast(null)} />
    </div>
  );
}
```

## 5.9 Ensamblado: `App.tsx`, `main.tsx` y estilos

**`frontend/src/presentation/App.tsx`**

```tsx
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider, useAuth } from "../application/useAuth";
import { LiveDataProvider } from "../application/useLiveData";
import { ServicesProvider } from "../application/services";
import { Layout } from "./components/Layout";
import { DashboardPage } from "./pages/DashboardPage";
import { IRSetupWizardPage } from "./pages/IRSetupWizardPage";
import { LoginPage } from "./pages/LoginPage";
import { RemoteControlPage } from "./pages/RemoteControlPage";
import { SettingsPage } from "./pages/SettingsPage";

function Gate() {
  const { user, checking } = useAuth();
  if (checking) return <div className="splash">🌿</div>;
  if (!user) return <LoginPage />;
  return (
    <LiveDataProvider>
      <Routes>
        <Route element={<Layout />}>
          <Route index element={<DashboardPage />} />
          <Route path="control" element={<RemoteControlPage />} />
          <Route path="seteo" element={<IRSetupWizardPage />} />
          <Route path="ajustes" element={<SettingsPage />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Route>
      </Routes>
    </LiveDataProvider>
  );
}

export function App() {
  return (
    <ServicesProvider>
      <AuthProvider>
        <BrowserRouter>
          <Gate />
        </BrowserRouter>
      </AuthProvider>
    </ServicesProvider>
  );
}
```

**`frontend/src/main.tsx`**

```tsx
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import { App } from "./presentation/App";
import "./presentation/styles/global.css";

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);

// PWA: registramos el service worker solo en producción (en desarrollo molesta con la caché).
if ("serviceWorker" in navigator && import.meta.env.PROD) {
  window.addEventListener("load", () => {
    navigator.serviceWorker.register("/sw.js").catch(() => undefined);
  });
}
```

**`frontend/src/presentation/styles/global.css`**

```css
/* =============================================================================
   Central de Confort — estilos globales (mobile-first, sin frameworks CSS)
   Paleta: azul primario, semáforo verde/ámbar/rojo con fondos suaves.
   ============================================================================= */
:root {
  --bg: #f4f6fb;
  --card: #ffffff;
  --border: #e2e8f0;
  --text: #1e293b;
  --muted: #64748b;
  --primary: #2563eb;
  --primary-dark: #1e40af;
  --good: #16a34a;
  --good-bg: #dcfce7;
  --warning: #d97706;
  --warning-bg: #fef3c7;
  --critical: #dc2626;
  --critical-bg: #fee2e2;
  --radius: 16px;
  --shadow: 0 1px 2px rgb(15 23 42 / 0.04), 0 4px 16px rgb(15 23 42 / 0.06);
  --nav-height: 64px;
  font-family: "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  color: var(--text);
  background: var(--bg);
  -webkit-tap-highlight-color: transparent;
}

* { box-sizing: border-box; }
body { margin: 0; min-height: 100dvh; }
h1, h2, h3 { margin: 0; }
button, input, select { font: inherit; }
.muted { color: var(--muted); font-size: 0.92rem; }
.splash { display: grid; place-items: center; min-height: 100dvh; font-size: 3rem; }

/* ----------------------------------------------------------------- estructura */
.shell { min-height: 100dvh; padding-bottom: calc(var(--nav-height) + env(safe-area-inset-bottom)); }
.topbar {
  position: sticky; top: 0; z-index: 10;
  display: flex; align-items: center; gap: 12px;
  padding: calc(10px + env(safe-area-inset-top)) 16px 10px;
  background: rgb(244 246 251 / 0.9); backdrop-filter: blur(8px);
}
.brand { display: flex; align-items: center; gap: 8px; font-weight: 700; flex: 1; }
.brand__logo { font-size: 1.4rem; }
.avatar {
  width: 36px; height: 36px; border-radius: 50%; border: none; overflow: hidden;
  background: var(--primary); color: #fff; font-weight: 700; cursor: pointer; padding: 0;
}
.avatar img { width: 100%; height: 100%; object-fit: cover; }
.content { padding: 8px 16px 24px; max-width: 1200px; margin: 0 auto; display: grid; gap: 16px; }
.page-title { font-size: 1.4rem; margin: 4px 0; }

.nav {
  position: fixed; bottom: 0; left: 0; right: 0; z-index: 10;
  display: grid; grid-template-columns: repeat(4, 1fr);
  height: calc(var(--nav-height) + env(safe-area-inset-bottom));
  padding-bottom: env(safe-area-inset-bottom);
  background: var(--card); border-top: 1px solid var(--border);
}
.nav__item {
  display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px;
  color: var(--muted); text-decoration: none; font-size: 0.75rem; font-weight: 600;
}
.nav__item.active { color: var(--primary); }
.nav__icon { font-size: 1.35rem; }

/* ----------------------------------------------------------------- piezas */
.card {
  background: var(--card); border: 1px solid var(--border); border-radius: var(--radius);
  box-shadow: var(--shadow); padding: 16px;
}
.card__title { font-size: 1rem; color: var(--muted); font-weight: 600; margin-bottom: 8px; }
.pill {
  display: inline-flex; align-items: center; gap: 6px; padding: 4px 10px; border-radius: 999px;
  font-size: 0.78rem; font-weight: 600;
}
.pill--ok { background: var(--good-bg); color: var(--good); }
.pill--bad { background: var(--critical-bg); color: var(--critical); }
.dot { display: inline-block; width: 10px; height: 10px; border-radius: 50%; background: currentColor; }
.dot--good { background: var(--good); }
.dot--warning { background: var(--warning); }
.dot--critical { background: var(--critical); }

.btn {
  display: inline-flex; align-items: center; justify-content: center; gap: 6px;
  border: 1px solid transparent; border-radius: 12px; padding: 10px 16px; min-height: 44px;
  font-weight: 600; cursor: pointer; text-decoration: none; background: none; color: var(--text);
}
.btn:disabled { opacity: 0.5; cursor: not-allowed; }
.btn--primary { background: var(--primary); color: #fff; }
.btn--primary:hover:not(:disabled) { background: var(--primary-dark); }
.btn--outline { border-color: var(--primary); color: var(--primary); background: #fff; }
.btn--ghost { background: #eef2f7; }
.btn--link { color: var(--primary); padding: 6px 8px; min-height: auto; }
.btn--danger { color: var(--critical); }
.btn--block { width: 100%; }
.btn--big { min-height: 56px; font-size: 1.1rem; }

.chips { display: flex; flex-wrap: wrap; gap: 8px; }
.chip {
  border: 1px solid var(--border); background: #fff; border-radius: 999px; padding: 6px 14px;
  cursor: pointer; font-weight: 600; color: var(--muted);
}
.chip--small { padding: 4px 10px; font-size: 0.85rem; }
.chip--active { background: var(--primary); border-color: var(--primary); color: #fff; }

.alert { border-radius: 12px; padding: 12px 14px; margin: 0; }
.alert p { margin: 6px 0 10px; }
.alert--error { background: var(--critical-bg); color: #991b1b; }
.alert--warning { background: var(--warning-bg); color: #92400e; }
.alert--success { background: var(--good-bg); color: #166534; }

.field { display: grid; gap: 6px; font-weight: 600; font-size: 0.92rem; }
.field input, .field select {
  border: 1px solid var(--border); border-radius: 12px; padding: 12px; background: #fff; min-height: 46px;
}
.field input:focus, .field select:focus { outline: 2px solid var(--primary); outline-offset: 1px; }
.slider input { padding: 0; min-height: 32px; accent-color: var(--primary); }
.slider span { display: flex; justify-content: space-between; }
.toggle { display: flex; align-items: center; gap: 10px; font-weight: 600; }
.toggle input { width: 20px; height: 20px; accent-color: var(--primary); }

.switch { position: relative; width: 46px; height: 26px; display: inline-block; }
.switch input { opacity: 0; width: 0; height: 0; }
.switch span { position: absolute; inset: 0; background: #cbd5e1; border-radius: 999px; transition: 0.2s; cursor: pointer; }
.switch span::before {
  content: ""; position: absolute; width: 20px; height: 20px; left: 3px; top: 3px;
  background: #fff; border-radius: 50%; transition: 0.2s;
}
.switch input:checked + span { background: var(--good); }
.switch input:checked + span::before { transform: translateX(20px); }

.toast {
  position: fixed; left: 50%; transform: translateX(-50%);
  bottom: calc(var(--nav-height) + 16px + env(safe-area-inset-bottom)); z-index: 20;
  padding: 12px 18px; border-radius: 12px; font-weight: 600; box-shadow: var(--shadow);
  animation: rise 0.2s ease-out; max-width: calc(100% - 32px);
}
.toast--ok { background: var(--text); color: #fff; }
.toast--error { background: var(--critical); color: #fff; }
@keyframes rise { from { opacity: 0; transform: translate(-50%, 8px); } }

/* ----------------------------------------------------------------- login */
.login { display: grid; place-items: center; min-height: 100dvh; padding: 24px; }
.login__card { width: min(380px, 100%); text-align: center; display: grid; gap: 14px; }
.login__logo {
  width: 88px; height: 88px; margin: 0 auto; border-radius: 24px; display: grid; place-items: center;
  font-size: 2.8rem; background: linear-gradient(135deg, #3b82f6, var(--primary-dark));
}
.login__google { display: flex; justify-content: center; min-height: 44px; }
.login__dev { display: grid; gap: 8px; padding-top: 12px; border-top: 1px dashed var(--border); }
.login__dev input { border: 1px solid var(--border); border-radius: 12px; padding: 10px; }
.login__foot { font-size: 0.8rem; color: var(--muted); }

/* ----------------------------------------------------------------- dashboard */
.dashboard { display: grid; gap: 16px; }
.light { text-align: center; display: grid; justify-items: center; gap: 8px; }
.light__circle {
  width: 180px; height: 180px; border-radius: 50%; display: grid; place-content: center;
  border: 12px solid currentColor; background: #fff; transition: color 0.4s;
}
.light--good { color: var(--good); background: linear-gradient(180deg, var(--good-bg), #fff 70%); }
.light--warning { color: var(--warning); background: linear-gradient(180deg, var(--warning-bg), #fff 70%); }
.light--critical { color: var(--critical); background: linear-gradient(180deg, var(--critical-bg), #fff 70%); }
.light--critical .light__circle { animation: pulse 1.6s infinite; }
.light--empty { color: #cbd5e1; }
.light__ppm { font-size: 2.6rem; font-weight: 800; color: var(--text); line-height: 1; }
.light__unit { font-size: 0.85rem; color: var(--muted); }
.light__title { font-size: 1.3rem; font-weight: 700; margin: 0; color: var(--text); }
.light .muted { margin: 0; }
.light__legend { display: flex; gap: 14px; list-style: none; padding: 0; margin: 4px 0 0; font-size: 0.8rem; color: var(--muted); }
.light__legend li { display: flex; align-items: center; gap: 4px; opacity: 0.6; }
.light__legend li.is-active { opacity: 1; font-weight: 700; color: var(--text); }
@keyframes pulse { 50% { box-shadow: 0 0 0 14px rgb(220 38 38 / 0.12); } }

.metrics { display: grid; grid-template-columns: 1fr 1fr; gap: 12px; }
.metric { display: grid; gap: 2px; }
.metric__icon { font-size: 1.3rem; }
.metric__label { color: var(--muted); font-size: 0.85rem; font-weight: 600; }
.metric__value { font-size: 1.8rem; font-weight: 800; }
.metric__value small { font-size: 0.9rem; color: var(--muted); font-weight: 600; }

.nodes { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
.nodes li { display: grid; grid-template-columns: 1fr auto auto; gap: 12px; align-items: center; }
.nodes__name { font-weight: 600; }
.nodes__rssi { font-size: 0.8rem; }

.history { display: grid; gap: 10px; }
.history__head { display: flex; justify-content: space-between; align-items: center; }
.history__head .card__title { margin: 0; }
.chart { width: 100%; height: auto; }
.chart__grid { stroke: #eef2f7; }
.chart__label { fill: var(--muted); font-size: 11px; }
.chart__empty { text-align: center; padding: 40px 0; }

/* ----------------------------------------------------------------- control remoto */
.remote { display: grid; gap: 16px; }
.room { display: grid; gap: 10px; }
.room__title { font-size: 0.85rem; text-transform: uppercase; letter-spacing: 0.08em; color: var(--muted); }
.appliance { display: grid; gap: 12px; }
.appliance__head h3 { font-size: 1.15rem; }
.appliance__head p { margin: 2px 0 0; }
.pad { display: grid; grid-template-columns: repeat(2, 1fr); gap: 10px; }
.pad__button {
  min-height: 64px; border-radius: 14px; border: 1px solid var(--border); background: #f8fafc;
  font-weight: 700; font-size: 1rem; cursor: pointer; color: var(--text);
  display: flex; align-items: center; justify-content: center; text-decoration: none;
  transition: transform 0.08s, background 0.15s;
}
.pad__button:active:not(:disabled) { transform: scale(0.97); background: #e0e7ff; }
.pad__button[aria-busy="true"] { background: var(--primary); color: #fff; }
.pad__button--add { border-style: dashed; color: var(--muted); background: transparent; }
.empty { text-align: center; display: grid; gap: 12px; justify-items: center; }

/* ----------------------------------------------------------------- wizard */
.wizard { display: grid; gap: 16px; max-width: 560px; width: 100%; margin: 0 auto; }
.wizard__step { display: grid; gap: 14px; }
.wizard__actions { display: flex; gap: 10px; justify-content: space-between; flex-wrap: wrap; }
.wizard__capture { text-align: center; }
.wizard__instruction { font-size: 1.2rem; font-weight: 700; margin: 0; }
.steps { display: flex; list-style: none; padding: 0; margin: 0; gap: 8px; }
.steps li { flex: 1; display: flex; align-items: center; gap: 8px; color: var(--muted); font-weight: 600; font-size: 0.85rem; }
.steps li:not(:last-child)::after { content: ""; flex: 1; height: 2px; background: var(--border); }
.steps__number {
  width: 28px; height: 28px; border-radius: 50%; display: grid; place-items: center;
  background: #e2e8f0; color: var(--muted); flex-shrink: 0;
}
.steps li.is-current .steps__number { background: var(--primary); color: #fff; }
.steps li.is-current { color: var(--text); }
.steps li.is-done .steps__number { background: var(--good); color: #fff; }
.choice-list { display: grid; gap: 8px; }
.choice {
  display: grid; text-align: left; gap: 2px; padding: 12px 14px; border-radius: 12px;
  border: 1px solid var(--border); background: #fff; cursor: pointer;
}
.choice--active { border-color: var(--primary); background: #eff6ff; box-shadow: 0 0 0 1px var(--primary); }
.radar {
  width: 120px; height: 120px; margin: 8px auto; border-radius: 50%; display: grid; place-items: center;
  font-size: 3rem; background: #eff6ff;
}
.radar--active { animation: radar 1.4s infinite; }
@keyframes radar {
  0% { box-shadow: 0 0 0 0 rgb(37 99 235 / 0.35), 0 0 0 0 rgb(37 99 235 / 0.2); }
  100% { box-shadow: 0 0 0 24px rgb(37 99 235 / 0), 0 0 0 48px rgb(37 99 235 / 0); }
}

/* ----------------------------------------------------------------- ajustes */
.settings { display: grid; gap: 16px; max-width: 720px; width: 100%; margin: 0 auto; }
.settings-card { display: grid; gap: 14px; }
.rules { list-style: none; padding: 0; margin: 0; display: grid; gap: 10px; }
.rules__item {
  display: flex; justify-content: space-between; gap: 12px; align-items: flex-start;
  padding: 12px; border: 1px solid var(--border); border-radius: 12px;
}
.rules__item p { margin: 4px 0 0; }
.rules__actions { display: flex; flex-direction: column; align-items: flex-end; gap: 4px; }
.rule-editor { display: grid; gap: 12px; padding: 12px; border-radius: 12px; background: #f8fafc; }

/* ----------------------------------------------------------------- escritorio */
@media (min-width: 900px) {
  .shell { padding-bottom: 0; padding-left: 220px; }
  .nav {
    top: 0; bottom: 0; right: auto; width: 220px; height: auto;
    display: flex; flex-direction: column; gap: 4px; padding: 80px 12px 12px;
    border-top: none; border-right: 1px solid var(--border);
  }
  .nav__item { flex-direction: row; justify-content: flex-start; gap: 12px; padding: 12px 14px; border-radius: 12px; font-size: 0.95rem; }
  .nav__item.active { background: #eff6ff; }
  .topbar { padding: 14px 24px; }
  .content { padding: 8px 24px 32px; }
  .dashboard { grid-template-columns: 360px 1fr; align-items: start; }
  .dashboard .light { grid-row: span 2; }
  .dashboard .history { grid-column: 1 / -1; }
  .pad { grid-template-columns: repeat(4, 1fr); }
  .remote { grid-template-columns: 1fr 1fr; align-items: start; }
  .remote .page-title, .remote .empty { grid-column: 1 / -1; }
  .toast { bottom: 24px; }
}
```

## 5.10 Configuración PWA

Una **PWA** (*Progressive Web App*) es una web que el celular puede **instalar**: ícono propio, pantalla completa sin barra del navegador, y apertura instantánea. Necesita tres cosas:

1. Un **manifest** (nombre, íconos, colores, modo `standalone`).
2. Un **service worker** registrado.
3. Servirse por **HTTPS** (o `localhost`). En la Fase 6 lo resolvemos con Tailscale o Cloudflare.

**`frontend/public/manifest.webmanifest`**

```json
{
  "name": "Central de Confort y Salud Ambiental",
  "short_name": "Confort",
  "description": "Calidad del aire, clima y control remoto del hogar",
  "lang": "es-AR",
  "start_url": "/",
  "scope": "/",
  "display": "standalone",
  "orientation": "portrait",
  "background_color": "#f4f6fb",
  "theme_color": "#2563eb",
  "icons": [
    { "src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png", "purpose": "any" },
    { "src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "any" },
    { "src": "/icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" },
    { "src": "/icons/icon.svg", "sizes": "any", "type": "image/svg+xml", "purpose": "any" }
  ]
}
```

**`frontend/index.html`**

```html
<!doctype html>
<html lang="es">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover" />
    <title>Central de Confort</title>
    <meta name="description" content="Calidad del aire, clima y control remoto del hogar" />
    <meta name="theme-color" content="#2563eb" />
    <!-- PWA -->
    <link rel="manifest" href="/manifest.webmanifest" />
    <link rel="icon" href="/icons/icon.svg" type="image/svg+xml" />
    <!-- iOS: Safari no usa todos los campos del manifest, necesita estas etiquetas -->
    <link rel="apple-touch-icon" href="/icons/apple-touch-icon.png" />
    <meta name="apple-mobile-web-app-capable" content="yes" />
    <meta name="mobile-web-app-capable" content="yes" />
    <meta name="apple-mobile-web-app-status-bar-style" content="default" />
    <meta name="apple-mobile-web-app-title" content="Confort" />
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/main.tsx"></script>
  </body>
</html>
```

🔧 **Nota de ingeniería — qué cachea (y qué no) el service worker.** Solo la "cáscara" (HTML, JS, CSS, íconos), así la app abre aunque la red tarde. Los **datos** (`/api`, `/ws`) **nunca** se cachean: una lectura de CO₂ de hace dos horas mostrada como actual sería peor que no mostrar nada.

**`frontend/public/sw.js`**

```javascript
// Service worker mínimo: hace instalable la PWA y permite abrirla sin red
// (muestra la "cáscara" de la app). Los DATOS nunca se cachean: siempre son en vivo.
const CACHE = "central-confort-v1";
const SHELL = ["/", "/manifest.webmanifest", "/icons/icon-192.png", "/icons/icon.svg"];

self.addEventListener("install", (event) => {
  event.waitUntil(caches.open(CACHE).then((cache) => cache.addAll(SHELL)));
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) => Promise.all(keys.filter((key) => key !== CACHE).map((key) => caches.delete(key)))),
  );
  self.clients.claim();
});

self.addEventListener("fetch", (event) => {
  const url = new URL(event.request.url);
  if (event.request.method !== "GET" || url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/ws")) return; // datos: siempre a la red

  // Navegación: red primero; si no hay red, la cáscara cacheada.
  if (event.request.mode === "navigate") {
    event.respondWith(fetch(event.request).catch(() => caches.match("/")));
    return;
  }
  // Recursos estáticos (JS/CSS con hash, íconos): caché primero.
  event.respondWith(
    caches.match(event.request).then(
      (cached) =>
        cached ||
        fetch(event.request).then((response) => {
          if (response.ok && url.pathname.startsWith("/assets/")) {
            const copy = response.clone();
            caches.open(CACHE).then((cache) => cache.put(event.request, copy));
          }
          return response;
        }),
    ),
  );
});
```

Los íconos PNG se generan con un script (requiere `pip install pillow`):

**`frontend/scripts/generate_icons.py`**

```python
#!/usr/bin/env python3
"""Genera los íconos PNG de la PWA (192, 512, maskable 512 y apple-touch 180).

Requiere Pillow:  pip install pillow
Uso (desde frontend/):  python scripts/generate_icons.py
"""
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "public" / "icons"
BLUE_TOP = (59, 130, 246)
BLUE_BOTTOM = (30, 64, 175)
GREEN = (22, 163, 74)
SKY = (56, 189, 248)
WHITE = (255, 255, 255)


def draw_icon(size: int, maskable: bool) -> Image.Image:
    scale = 4  # dibujamos grande y reducimos: bordes suaves (antialias)
    canvas = size * scale
    image = Image.new("RGBA", (canvas, canvas), (0, 0, 0, 0))

    gradient = Image.new("RGBA", (canvas, canvas))
    pixels = gradient.load()
    for y in range(canvas):
        ratio = y / canvas
        color = tuple(int(BLUE_TOP[i] + (BLUE_BOTTOM[i] - BLUE_TOP[i]) * ratio) for i in range(3)) + (255,)
        for x in range(canvas):
            pixels[x, y] = color
    mask = Image.new("L", (canvas, canvas), 0)
    radius = 0 if maskable else int(canvas * 0.22)  # maskable: el sistema recorta la forma
    ImageDraw.Draw(mask).rounded_rectangle((0, 0, canvas - 1, canvas - 1), radius=radius, fill=255)
    image.paste(gradient, (0, 0), mask)

    # Zona segura: el contenido de un ícono maskable debe caber en el 80 % central.
    content = 0.62 if maskable else 0.78
    offset = canvas * (1 - content) / 2

    def point(x: float, y: float) -> tuple[float, float]:
        """Convierte coordenadas del diseño (icon.svg, caja 56..456 × 80..440) al lienzo."""
        return (
            offset + (x - 56) / 400 * canvas * content,
            offset + (y - 80) / 360 * canvas * content,
        )

    draw = ImageDraw.Draw(image)
    house = [point(256, 104), point(408, 224), point(408, 416), point(104, 416), point(104, 224)]
    draw.polygon(house, fill=WHITE)
    leaf = [point(256, 372), point(200, 340), point(186, 290), point(198, 246), point(240, 250),
            point(290, 268), point(302, 314), point(296, 350)]
    draw.polygon(leaf, fill=GREEN)
    cx, cy = point(334, 250)
    r = 24 / 400 * canvas * content
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=SKY)

    return image.resize((size, size), Image.LANCZOS)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    draw_icon(192, maskable=False).save(OUT / "icon-192.png")
    draw_icon(512, maskable=False).save(OUT / "icon-512.png")
    draw_icon(512, maskable=True).save(OUT / "icon-maskable-512.png")
    # iOS no respeta transparencias: fondo sólido sin esquinas (iOS las redondea solo).
    draw_icon(180, maskable=True).convert("RGB").save(OUT / "apple-touch-icon.png")
    print(f"Íconos generados en {OUT}")


if __name__ == "__main__":
    main()
```

### Guía para fijar la app en la pantalla de inicio (para cualquier persona)

**Android (Chrome):**

![Instalar en Android](img/pwa_install_android.svg)

1. Abrí la dirección de la central en **Chrome** (la que te dio Tailscale o Cloudflare) e iniciá sesión.
2. Tocá el menú **⋮** (arriba a la derecha) y elegí **"Agregar a la pantalla principal"** o **"Instalar app"**.
3. Confirmá. El ícono 🌿 **Confort** aparece junto a tus otras apps. Al abrirlo, se ve a pantalla completa.

**iPhone (Safari):**

![Instalar en iOS](img/pwa_install_ios.svg)

1. Abrí la dirección en **Safari** (en iOS, solo Safari puede instalar PWAs) e iniciá sesión.
2. Tocá **Compartir** (el cuadrado con una flecha hacia arriba) y deslizá hasta **"Agregar a inicio"**.
3. Confirmá con **"Agregar"**. Listo: el ícono queda en la pantalla de inicio.

🏆 **Hito desbloqueado — Fase 5:** los dos celulares tienen el ícono 🌿 en la pantalla de inicio; desde la app grabaste un botón nuevo con el wizard, lo probaste y lo usaste desde la botonera. Cuando uno toca "Encender" en la TV, el otro celular ve "Último: Encender · recién".

🚀 **Desafío opcional:**
- **Modo oscuro** con `@media (prefers-color-scheme: dark)` redefiniendo las variables CSS de `:root`.
- **Notificaciones push web** (Web Push con claves VAPID) como alternativa a Telegram, implementando un nuevo `INotifier` en el backend.
- **Tests de UI** con Vitest + Testing Library, inyectando repositorios falsos en `<ServicesProvider>`.

✅ **Checklist de pruebas — Fase 5**

- [ ] `npm run build` compila sin errores de TypeScript.
- [ ] El dashboard se actualiza solo cada ~5 s sin recargar la página.
- [ ] Al desenchufar el Arduino, la píldora pasa a rojo "Arduino desconectado" en segundos.
- [ ] El wizard muestra un mensaje claro si no presionás el control a tiempo.
- [ ] El botón "Probar señal ahora" hace responder al equipo antes de guardar.
- [ ] Los umbrales inválidos (advertencia > crítico) no se pueden guardar.
- [ ] La app se instala en Android y en iOS y abre a pantalla completa.


---

# Fase 6 — Despliegue, seguridad y mantenimiento

> **Objetivo:** que el sistema funcione 24/7, que **solo ustedes dos** puedan entrar, que se pueda usar **desde la calle sin abrir puertos del router**, y que el sensor siga midiendo bien dentro de dos años.

## 6.1 Seguridad de la aplicación: Google OAuth 2.0 + lista blanca

### El flujo completo

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant FE as Frontend (PWA)
    participant G as Google Identity
    participant BE as Backend FastAPI
    participant AL as Allowlist (ALLOWED_EMAILS)
    U->>FE: Abre la app (sin sesión)
    FE->>BE: GET /api/auth/config
    BE-->>FE: google_client_id
    FE->>G: Dibuja "Continuar con Google"
    U->>G: Elige su cuenta
    G-->>FE: id_token (JWT firmado por Google, dura 1 h)
    FE->>BE: POST /api/auth/google {credential: id_token}
    BE->>G: Verifica firma con las claves públicas de Google
    BE->>BE: ¿aud == GOOGLE_CLIENT_ID? ¿iss == Google? ¿no venció? ¿email_verified?
    BE->>AL: ¿email ∈ ALLOWED_EMAILS?
    alt email autorizado
        BE-->>FE: 200 + Set-Cookie cc_session (HttpOnly, Secure, SameSite=Strict, 30 días)
        FE->>BE: GET /api/... y WS /ws (la cookie viaja sola)
    else email no autorizado
        BE-->>FE: 403 "x@gmail.com no está en la lista de cuentas autorizadas"
        FE-->>U: Pantalla "Acceso denegado"
    end
```

🔧 **Notas de ingeniería — las cuatro decisiones de seguridad:**

1. **Validar el token en el backend, siempre.** El frontend corre en el celular del usuario: cualquiera puede modificarlo. Por eso el backend verifica la **firma criptográfica** de Google y que la **audiencia** (`aud`) sea *nuestro* Client ID (un token emitido para otra app no sirve acá).
2. **La lista blanca vive en el servidor** (`ALLOWED_EMAILS`) y se revisa **en cada pedido**: si sacás un email, pierde el acceso al instante aunque tenga una sesión de 30 días.
3. **Cookie `HttpOnly` + `Secure` + `SameSite=Strict`:** JavaScript no puede leerla (mitiga XSS), solo viaja por HTTPS y no se envía desde otros sitios (mitiga CSRF).
4. **Sesión propia firmada (JWT HS256 con `SESSION_SECRET`):** el `id_token` de Google dura 1 hora; con nuestra sesión no hay que volver a loguearse cada hora, y no dependemos de Google para cada pedido.

### Guía paso a paso: credenciales en Google Cloud Console

1. Entrá a **console.cloud.google.com** con tu cuenta y creá un proyecto: *"Central de Confort"*.
2. Menú **APIs y servicios → Pantalla de consentimiento de OAuth** (o *Google Auth Platform → Branding*):
   - Tipo de usuario: **Externo**.
   - Nombre de la app, email de soporte y email del desarrollador: el tuyo.
   - Permisos (*scopes*): alcanza con los básicos `openid`, `email` y `profile`.
   - En **Público / Usuarios de prueba** agregá **los dos emails** de la casa. Mientras la app esté "en prueba", solo esas cuentas pueden iniciar sesión: una segunda capa además de `ALLOWED_EMAILS`.
3. **Credenciales → Crear credenciales → ID de cliente de OAuth**:
   - Tipo de aplicación: **Aplicación web**.
   - **Orígenes autorizados de JavaScript** (sin barra final):
     - `http://localhost:5173` (desarrollo)
     - `https://central.tu-tailnet.ts.net` (Tailscale) **o** `https://confort.tudominio.com` (Cloudflare)
   - No hacen falta URIs de redirección (usamos el modo *popup*).
4. Copiá el **ID de cliente** (termina en `.apps.googleusercontent.com`). **No necesitás el "secreto del cliente"** para este flujo.
5. En `backend/.env`:

```bash
GOOGLE_CLIENT_ID=1234567890-abcdefg.apps.googleusercontent.com
ALLOWED_EMAILS=ana@gmail.com,juan@gmail.com
SESSION_SECRET=<salida de: python -c "import secrets; print(secrets.token_urlsafe(48))">
COOKIE_SECURE=true
DEV_LOGIN_ENABLED=false
CORS_ORIGINS=
```

⚠️ Si aparece `Error 400: origin_mismatch`, el origen desde el que abriste la app no está en la lista del paso 3 (revisá `https`, el puerto y que no haya una `/` al final).

## 6.2 Acceso remoto seguro sin abrir puertos

Abrir un puerto en el router (*port forwarding*) expone tu PC a todos los escaneos automáticos de Internet. Las dos alternativas recomendadas establecen una **conexión saliente** desde tu casa, por lo que el router no necesita ningún puerto abierto.

```mermaid
flowchart LR
    subgraph CALLE["📱 Celular en la calle (4G)"]
        APP["PWA"]
    end
    subgraph TS["Opción A — Tailscale"]
        direction TB
        T1["Red privada cifrada (WireGuard)<br/>solo dispositivos de tu cuenta"]
    end
    subgraph CF["Opción B — Cloudflare Tunnel"]
        direction TB
        C1["Borde de Cloudflare (HTTPS público)<br/>+ Cloudflare Access (opcional)"]
    end
    subgraph CASA["🏠 Casa (router SIN puertos abiertos)"]
        PC["PC: uvicorn en 127.0.0.1:8000"]
    end
    APP -- "app Tailscale activa" --> T1
    T1 -- "túnel saliente" --- PC
    APP -- "https://confort.tudominio.com" --> C1
    C1 -- "cloudflared (saliente)" --- PC
```

| Criterio | **Tailscale** (recomendado para una pareja) | **Cloudflare Tunnel** |
| :--- | :--- | :--- |
| ¿Quién puede llegar a la app? | Solo dispositivos de **tu** tailnet | Cualquiera en Internet (filtrado por el login, y opcionalmente por Access) |
| Requiere app en el celular | Sí (Tailscale, gratis) | No |
| Requiere dominio propio | No (`*.ts.net`) | Sí (gestionado en Cloudflare) |
| HTTPS automático | Sí, con `tailscale serve` | Sí |
| Superficie de ataque | Mínima: la app ni siquiera es visible | Mayor: la URL es pública |
| Costo | Gratis (uso personal) | Gratis (plan Free) + el dominio |

### Opción A — Tailscale (paso a paso)

1. Instalá Tailscale en la PC servidora (`tailscale.com/download`) e iniciá sesión.
2. Instalá la app **Tailscale** en ambos celulares con la misma cuenta (o compartí el nodo con la cuenta de tu pareja).
3. En la consola de administración de Tailscale: **DNS → habilitar MagicDNS** y **HTTPS Certificates**.
4. En la PC servidora, publicá el backend con HTTPS dentro de la tailnet:

```bash
tailscale serve --bg 8000
# Queda disponible en: https://<nombre-de-la-pc>.<tu-tailnet>.ts.net
```

5. Agregá esa URL a los **orígenes autorizados** de Google (6.1, paso 3).

### Opción B — Cloudflare Tunnel (paso a paso)

1. Tené un dominio gestionado por Cloudflare (plan gratuito).
2. En **Zero Trust → Networks → Tunnels → Create a tunnel** (tipo *cloudflared*), copiá el comando de instalación que te da el panel y ejecutalo en la PC: instala `cloudflared` como servicio con su token.
3. En el túnel, **Public hostname**: `confort.tudominio.com` → servicio `http://localhost:8000`.
4. (Recomendado) **Zero Trust → Access → Applications**: protegé `confort.tudominio.com` con una política "emails = los dos de la casa". Así, Cloudflare bloquea a cualquier otro **antes** de llegar a tu PC (defensa en profundidad).
5. Agregá `https://confort.tudominio.com` a los orígenes autorizados de Google.

🔧 **Nota de ingeniería — por qué `--host 127.0.0.1`.** El backend escucha **solo en localhost**. Ni siquiera alguien conectado a tu Wi-Fi puede llegar directo al puerto 8000: el único camino es a través de Tailscale o Cloudflare, que ya traen cifrado y autenticación de dispositivo.

## 6.3 Operación 24/7

### Compilar el frontend una sola vez

```bash
cd frontend && npm ci && npm run build      # genera frontend/dist
```

El backend detecta `frontend/dist` y sirve la PWA en la misma dirección que la API: **un solo origen**, sin CORS y con la cookie funcionando igual en todos lados.

### Linux / Raspberry Pi con `systemd`

```bash
sudo useradd --system --create-home --groups dialout central     # dialout = acceso al puerto serie
sudo mkdir -p /opt/central-confort /var/backups/central-confort
sudo cp -r backend frontend /opt/central-confort/
sudo python3 -m venv /opt/central-confort/.venv
sudo /opt/central-confort/.venv/bin/pip install -r /opt/central-confort/backend/requirements.txt
sudo cp backend/.env /opt/central-confort/backend/.env && sudo chmod 600 /opt/central-confort/backend/.env
sudo mkdir -p /opt/central-confort/backend/data
sudo chown -R central:central /opt/central-confort /var/backups/central-confort
sudo cp deploy/central-confort.service deploy/central-backup.service deploy/central-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now central-confort.service central-backup.timer
journalctl -u central-confort -f          # ver el log en vivo
```

**`deploy/central-confort.service`**

```ini
[Unit]
Description=Central de Confort y Salud Ambiental (backend FastAPI)
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=central
Group=dialout
WorkingDirectory=/opt/central-confort/backend
EnvironmentFile=/opt/central-confort/backend/.env
ExecStart=/opt/central-confort/.venv/bin/uvicorn presentation.main:app --host 127.0.0.1 --port 8000 --proxy-headers
Restart=always
RestartSec=5
# Endurecimiento básico
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/opt/central-confort/backend/data /var/backups/central-confort
PrivateTmp=true

[Install]
WantedBy=multi-user.target
```

**`deploy/central-backup.service`**

```ini
[Unit]
Description=Respaldo de la base SQLite de la Central de Confort

[Service]
Type=oneshot
User=central
WorkingDirectory=/opt/central-confort/backend
ExecStart=/opt/central-confort/.venv/bin/python scripts/backup_db.py --db data/central.db --dest /var/backups/central-confort --keep 14
```

**`deploy/central-backup.timer`**

```ini
[Unit]
Description=Respaldo diario de la Central de Confort (03:30)

[Timer]
OnCalendar=*-*-* 03:30:00
Persistent=true

[Install]
WantedBy=timers.target
```

🔧 **Nota de ingeniería — nombre fijo para el Arduino en Linux.** `/dev/ttyACM0` puede pasar a `ttyACM1` si enchufás otro dispositivo. Con `SERIAL_PORT=auto` el backend lo busca por **VID USB**, pero si preferís un nombre fijo, creá `/etc/udev/rules.d/99-arduino.rules` con `SUBSYSTEM=="tty", ATTRS{idVendor}=="2341", SYMLINK+="arduino-central"` y usá `SERIAL_PORT=/dev/arduino-central`.

### Windows como servicio (NSSM)

1. Descargá **NSSM** (`nssm.cc`) y descomprimilo en `C:\Tools\nssm`.
2. En PowerShell **como administrador**, desde la carpeta del proyecto:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\windows\install-service.ps1 -BackupDir "D:\Respaldos\central-confort"
```

**`deploy/windows/install-service.ps1`**

```powershell
# =============================================================================
#  Instala el backend como servicio de Windows usando NSSM (https://nssm.cc)
#  y programa el respaldo diario de SQLite. Ejecutar en PowerShell como Administrador:
#     powershell -ExecutionPolicy Bypass -File deploy\windows\install-service.ps1
# =============================================================================
param(
    [string]$ProjectDir = (Resolve-Path "$PSScriptRoot\..\..").Path,
    [string]$BackupDir  = "D:\Respaldos\central-confort",
    [string]$Nssm       = "C:\Tools\nssm\win64\nssm.exe"
)

$ErrorActionPreference = "Stop"
$Backend = Join-Path $ProjectDir "backend"
$Python  = Join-Path $ProjectDir ".venv\Scripts\python.exe"
$Service = "CentralConfort"

if (-not (Test-Path $Nssm))   { throw "No encuentro NSSM en $Nssm. Descargalo y ajustá -Nssm." }
if (-not (Test-Path $Python)) { throw "No encuentro el entorno virtual en $Python." }

# --- Servicio del backend ----------------------------------------------------
& $Nssm install $Service $Python "-m" "uvicorn" "presentation.main:app" "--host" "127.0.0.1" "--port" "8000"
& $Nssm set $Service AppDirectory $Backend
& $Nssm set $Service DisplayName "Central de Confort (backend)"
& $Nssm set $Service Start SERVICE_AUTO_START
& $Nssm set $Service AppExit Default Restart
& $Nssm set $Service AppRestartDelay 5000
New-Item -ItemType Directory -Force -Path "$Backend\logs" | Out-Null
& $Nssm set $Service AppStdout "$Backend\logs\service.log"
& $Nssm set $Service AppStderr "$Backend\logs\service.log"
& $Nssm set $Service AppRotateFiles 1
& $Nssm set $Service AppRotateBytes 5000000
& $Nssm start $Service

# --- Respaldo diario a las 03:30 ---------------------------------------------
New-Item -ItemType Directory -Force -Path $BackupDir | Out-Null
$Action  = New-ScheduledTaskAction -Execute $Python `
           -Argument "scripts\backup_db.py --db data\central.db --dest `"$BackupDir`" --keep 14" `
           -WorkingDirectory $Backend
$Trigger = New-ScheduledTaskTrigger -Daily -At 3:30am
$Settings = New-ScheduledTaskSettingsSet -StartWhenAvailable
Register-ScheduledTask -TaskName "CentralConfortBackup" -Action $Action -Trigger $Trigger `
    -Settings $Settings -User "SYSTEM" -RunLevel Highest -Force | Out-Null

Write-Host "Listo: servicio '$Service' instalado y respaldo diario programado en $BackupDir" -ForegroundColor Green
```

3. En **Configuración de energía**: que la PC **no suspenda** nunca, y en el Administrador de dispositivos desactivá "Permitir que el equipo apague este dispositivo" para el *Concentrador raíz USB*.

### Respaldo automático de SQLite

🔧 **Nota de ingeniería — ¿por qué no copiar el archivo `.db` y listo?** Si el backend está escribiendo en ese momento, la copia puede quedar **a medio escribir** y corrupta, y además en modo WAL hay datos en el archivo `-wal` todavía no volcados. La **API de backup de SQLite** copia una instantánea consistente aunque la base esté en uso; después verificamos la copia con `PRAGMA integrity_check` y conservamos los últimos 14 respaldos.

**`backend/scripts/backup_db.py`**

```python
#!/usr/bin/env python3
"""Respaldo en caliente de la base SQLite (seguro aunque el backend esté escribiendo).

Usa la API de backup de SQLite (no un simple copy, que podría copiar un archivo
a medio escribir) y conserva los últimos N respaldos.

Uso:
    python scripts/backup_db.py --db data/central.db --dest D:/respaldos --keep 14
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
from datetime import datetime
from pathlib import Path


def backup(database: Path, destination: Path, keep: int) -> Path:
    destination.mkdir(parents=True, exist_ok=True)
    target = destination / f"central-{datetime.now():%Y%m%d-%H%M%S}.db"

    source = sqlite3.connect(f"file:{database}?mode=ro", uri=True)
    copy = sqlite3.connect(target)
    with copy:
        source.backup(copy)
    source.close()

    check = copy.execute("PRAGMA integrity_check").fetchone()[0]
    copy.close()
    if check != "ok":
        target.unlink(missing_ok=True)
        raise RuntimeError(f"El respaldo no pasó integrity_check: {check}")

    backups = sorted(destination.glob("central-*.db"))
    for old in backups[:-keep]:
        old.unlink()
    return target


def main() -> int:
    parser = argparse.ArgumentParser(description="Respaldo de la base de la Central de Confort")
    parser.add_argument("--db", type=Path, default=Path(__file__).resolve().parents[1] / "data" / "central.db")
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--keep", type=int, default=14)
    args = parser.parse_args()
    if not args.db.exists():
        print(f"No existe la base {args.db}", file=sys.stderr)
        return 1
    target = backup(args.db, args.dest, args.keep)
    print(f"Respaldo OK: {target} ({target.stat().st_size / 1024:.0f} KB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
```

> **Regla 3-2-1:** idealmente, que la carpeta de respaldos esté sincronizada con otro disco o con una nube (OneDrive, Google Drive, Syncthing). Un respaldo en el mismo disco que la base no te protege de que ese disco muera.

## 6.4 Mantenimiento del hardware

### Calibración automática del SCD40 (ASC)

Todos los sensores NDIR "derivan" con el tiempo (envejecimiento de la fuente infrarroja y del filtro óptico). Sensirion lo compensa con **ASC (*Automatic Self-Calibration*)**, activado de fábrica:

```mermaid
flowchart LR
    A["El sensor registra los<br/>valores MÍNIMOS de CO₂<br/>de cada período"] --> B["Supone que ese mínimo<br/>es aire exterior ≈ 400 ppm<br/>(ASC target)"]
    B --> C["Corrige su línea de base<br/>(período inicial 44 h,<br/>luego cada 156 h ≈ 6,5 días)"]
    C --> A
```

**La condición para que funcione:** el sensor tiene que ver **aire exterior fresco (~400 ppm)** al menos un rato **cada semana**. En un departamento:

| Situación | ¿ASC funciona? | Qué hacer |
| :--- | :-: | :--- |
| Ventilan todos los días aunque sea 10–15 min | ✅ | Nada |
| Departamento siempre cerrado en invierno | ⚠️ | Una vez por semana, ventilá el living 15 min con el sensor cerca de la ventana |
| El sensor nunca baja de 600 ppm en una semana | ❌ | Va a "creer" que 600 es 400 y medir de menos. Desactivá ASC y hacé una **calibración forzada (FRC)** al aire libre |

**Calibración forzada (FRC), cada 6–12 meses o si sospechás de las lecturas:** llevá el nodo al balcón o junto a una ventana abierta durante **5 minutos o más** midiendo, y llamá a `scd4x.performForcedRecalibration(420, correction)` tras `stopPeriodicMeasurement()` (una buena excusa para sumar un comando `scd_frc` al contrato: ver Desafío).

### Gabinete ventilado y estético para el living

| Requisito | Por qué | Cómo |
| :--- | :--- | :--- |
| **Ranuras** arriba y abajo (≥ 30 % de la superficie lateral) | El SCD40 necesita intercambiar aire con la sala; en una caja cerrada mide "su" aire | Impresión 3D con rejillas, o caja de madera con perforaciones de 4–5 mm |
| **Separar el SCD40 del Arduino** (tabique o ≥ 5 cm) | El regulador y el ATmega calientan: la temperatura saldría 1–2 °C alta | Sensor en el compartimento inferior, Arduino arriba (el calor sube) |
| **Ventana IR** frente al LED y al receptor del YS-IRTM | El infrarrojo no atraviesa madera ni plástico opaco | Un agujero de 6 mm, o un frente de acrílico **ahumado** (es transparente al IR de 940 nm) |
| **Línea de vista** a los equipos (TV, ventilador) | El IR rebota en paredes claras, pero la línea directa da más alcance | Gabinete en un estante con vista a los equipos |
| **Sin sol directo** ni cerca de la estufa | Temperatura falsa | — |
| **Cable USB con alivio de tensión** | Un tirón no debe arrancar el conector | Pasacables o un nudo interno |

🏆 **Hito desbloqueado — Fase 6:** desde la calle, con 4G, abrís la app (vía Tailscale o tu dominio), ves el CO₂ de casa y encendés el aire. Alguien con otra cuenta de Google ve "Acceso denegado". La PC se reinicia y, sin tocar nada, todo vuelve a funcionar.

🚀 **Desafío opcional:**
- **Comando `scd_frc`** en el firmware y botón "Calibrar con aire exterior" en Ajustes, con confirmación y la corrección resultante en ppm.
- **Monitoreo:** una tarea que avise por Telegram si no llega telemetría durante 2 minutos (Arduino colgado o cable flojo).
- **Migrar a Raspberry Pi 4/5:** el mismo `systemd`, el mismo código; el Arduino sigue por USB.

✅ **Checklist de pruebas — Fase 6**

- [ ] `DEV_LOGIN_ENABLED=false` y `COOKIE_SECURE=true` en producción.
- [ ] `SESSION_SECRET` aleatorio de 48+ caracteres y `.env` con permisos restringidos.
- [ ] Un email fuera de `ALLOWED_EMAILS` recibe "Acceso denegado".
- [ ] El router **no** tiene puertos redirigidos; la app funciona desde 4G.
- [ ] Tras reiniciar la PC, el servicio arranca solo y reconecta con el Arduino.
- [ ] Hay al menos un respaldo `central-YYYYMMDD-HHMMSS.db` que abre con `sqlite3`.
- [ ] El sensor ve aire fresco al menos una vez por semana (ASC).


---

# Anexo A — Auditoría final de calidad

Verificaciones realizadas sobre el código de este manual (no son "promesas": cada punto se ejecutó al armarlo):

| Verificación | Resultado | Cómo se verificó |
| :--- | :-: | :--- |
| **Cero código truncado** | ✅ | Todos los bloques se insertan desde los archivos reales; `build_manual.py` busca `TODO` y `...` en los bloques de código y falla si aparecen fuera de usos legítimos del lenguaje (spread de JS, `tuple[int, ...]` de Python) |
| Firmware compila en **Uno, Nano y Mega** (con y sin LoRa) | ✅ | `arduino-cli compile` con AltSoftSerial 1.4, Sensirion I2C SCD4x 1.1.0, LoRa 0.8.0, sin advertencias propias; el sketch de prueba del YS-IRTM (1.5) también compila |
| Parser serie del firmware | ✅ | Tests nativos en la PC: comandos, espacios, `\r\n`, bytes fuera de rango, `code` de más, líneas cortadas y resincronización |
| Backend | ✅ | `pytest`: 20 pruebas (casos de uso con *mocks*, `IRSignal` NEC, adaptador contra un Arduino virtual, API completa con SQLite real) |
| Frontend | ✅ | `tsc -b && vite build` sin errores (modo `strict`) |
| Extremo a extremo | ✅ | Backend + simulador del YS-IRTM: login, wizard IR con código NEC, prueba, guardado y envío de un botón |
| **Diagramas Mermaid** | ✅ | Los 21 diagramas renderizados con `mermaid-cli` sin errores de sintaxis (`build_manual.py --check-mermaid`) |

### Consistencia de contratos (C++ ↔ Python ↔ TypeScript)

| Campo | Firmware (Fase 2) | `serial_messages.py` (Fase 4) | API / `models.ts` (Fase 5) |
| :--- | :--- | :--- | :--- |
| CO₂ | `"co2"` | `TelemetryMessage.co2` | `Reading.co2` |
| Temperatura | `"temp"` | `TelemetryMessage.temp` | `Reading.temp` |
| Humedad | `"hum"` | `TelemetryMessage.hum` | `Reading.hum` |
| Nodo LoRa | `"node"` | `TelemetryMessage.node` | `Reading.source` (`node` o `"main"`) |
| Señal LoRa | `"rssi"` | `TelemetryMessage.rssi` | `Reading.rssi` |
| Protocolo IR | `"protocol"` (`"NEC"`) | `IrCapturedMessage.protocol` | `CapturedSignal.protocol` · `RemoteCommand.protocol` |
| Código IR | `"code"` (3 bytes) | `IrCapturedMessage.code` / `IrSendCommand.code` | `CapturedSignal.code` · `RemoteCommand.code` |
| Código legible | `"hex"` (`"00 FF 45"`) | `IrCapturedMessage.hex` → `IRSignal.hex` | `CapturedSignal.hex` · `RemoteCommand.hex` |
| Módulo IR | `"ir"` (en `hello`) | `HelloMessage.ir` | `DeviceStatus.ir` |
| Correlación | `"id"` | `*.id` | — (lo maneja el adaptador) |
| Errores | `"code"`, `"detail"` | `ErrMessage` → `HardwareError(code)` | `ApiError.code` → `HUMAN_ERRORS` |

### Verificación eléctrica

| Conexión | Tensión | GND común |
| :--- | :-: | :-: |
| Arduino ↔ PC (USB) | 5 V | ✅ (masa del USB) |
| SCD40 ↔ Arduino | 5 V (módulo 2,4–5,5 V), I²C con pull-ups del módulo | ✅ |
| YS-IRTM ↔ Arduino | 5 V; UART TTL de 5 V a 9600 baudios, TXD → D8 y RXD ← D9 (Mega: 19/18), sin conversor de nivel | ✅ |
| LoRa SX1276 (opcional) | **3,3 V** con regulador y conversor de nivel | ✅ |

### Cumplimiento de restricciones

- ✅ **100 % Arduino** (Uno, Nano, Mega). No se usa ninguna placa con Wi-Fi: la conectividad es USB serie, con Ethernet W5500 y puente LoRa documentados como alternativas.
- ✅ Los celulares **nunca** se conectan al Arduino: todo pasa por el backend.
- ✅ Histéresis de CO₂, banda muerta y tiempo mínimo entre ciclos del compresor.
- ✅ Acceso remoto sin abrir puertos (Tailscale / Cloudflare Tunnel).
- ✅ Login con proveedor externo (Google) y lista blanca.

### Riqueza visual y didáctica

| Fase | Mermaid | Mockups / imágenes | Nota de ingeniería | Hito | Desafío | Checklist |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: |
| 0 | 2 | — | ✅ | ✅ | ✅ | ✅ |
| 1 | 4 | Protoboard (SCD40 + YS-IRTM) | ✅ | ✅ | ✅ | ✅ |
| 2 | 2 | — | ✅ | ✅ | ✅ | ✅ |
| 3 | 3 | — | ✅ | ✅ | ✅ | ✅ |
| 4 | 5 | — | ✅ | ✅ | ✅ | ✅ |
| 5 | 2 | 6 mockups + 2 guías PWA | ✅ | ✅ | ✅ | ✅ |
| 6 | 3 | — | ✅ | ✅ | ✅ | ✅ |

---

# Anexo B — Matriz de trazabilidad

| Requisito del spec | Dónde se resuelve | Verificación concreta |
| :--- | :--- | :--- |
| 100 % Arduino (ESP32/ESP8266 prohibidos) | Fases 1, 2, 6 | BOM, firmware y diagramas; compilado para `arduino:avr:uno/nano/mega` |
| USB serie + alternativas W5500 y LoRa | Fases 1, 2, 3 | Contrato NDJSON; `ENABLE_LORA`; puerto `ISerialGateway` para Ethernet |
| SCD40 + transceptor IR (**YS-IRTM**, reemplaza a KY-022/KY-005 con etapa NPN por decisión del usuario) | Fase 1 | Tablas pin a pin, esquema Mermaid, protocolo serie del módulo, sketch de prueba |
| Consola Python antes de la web | Fase 2 | `consola/consola.py` con menú (lecturas, grabar, re-emitir) |
| Limitación de protocolo (solo NEC) documentada | Fases 0, 1, 2, 5 | Aviso en la visión, tabla de compatibilidad, error `ir_timeout` con mensaje claro en el wizard |
| Clean Architecture en backend y frontend | Fases 3, 4, 5 | Dominio sin dependencias externas; puertos + adaptadores; Composition Root |
| Seteo IR (aprender, probar, guardar) | Fases 4, 5 | `StartIRLearning` / `TestCapturedSignal` / `SaveLearnedCommand` + wizard de 3 pasos (códigos NEC) |
| Uso a distancia y último estado | Fases 4, 5 | `SendIRCommand` + `Appliance.register_command` + botonera |
| Alertas de CO₂ con histéresis, cooldown y Telegram | Fase 4 | `EvaluateCO2Alerts` + tests + `TelegramNotifierAdapter` |
| Automatización Verano/Invierno con *deadband* y anti-short-cycling | Fase 4 | `ClimateRule.decide()` + `EvaluateClimateAutomation` + tests |
| ≥ 2 tests `pytest` con mocks de puertos | Fase 4 (4.5) | `test_evaluate_co2_alerts.py`, `test_evaluate_climate_automation.py` |
| Dashboard con semáforo, LoRa e históricos 24 h / 7 d | Fase 5 | `DashboardPage` + mockups |
| PWA instalable con guía para no técnicos | Fase 5 (5.10) | `manifest.webmanifest`, `sw.js`, íconos, guías Android/iOS |
| Acceso remoto sin abrir puertos | Fase 6 | Tailscale / Cloudflare Tunnel |
| Servicio 24/7 y respaldo de SQLite | Fase 6 | `systemd`, NSSM, `backup_db.py` |
| ASC del SCD40 y gabinete | Fase 6 | Sección 6.4 |
| Login con Google | Fases 4, 5, 6 | `GoogleAuthVerifier` + `LoginPage` + guía de Google Cloud |
| Diagramas, mockups y tono didáctico | Todas | Mermaid + SVG + bloques 🔧 🏆 🚀 ✅ |

---

# Anexo C — Solución de problemas frecuentes

| Síntoma | Causa probable | Solución |
| :--- | :--- | :--- |
| No aparece `hello` en el Monitor Serie | Velocidad distinta de 115 200 | Ajustar el Monitor Serie |
| `sensor_error` al arrancar | SDA/SCL invertidos o sin GND común | Revisar la tabla 1.3; en el Mega, SDA=20 y SCL=21 |
| CO₂ siempre en 0 o fijo | Primer dato tras el arranque | Esperar 10 s; el firmware descarta el primer 0 |
| Temperatura 2 °C más alta que la real | Autocalentamiento | Separar el sensor del Arduino; ajustar el *offset* (Desafío de la Fase 2) |
| `ir_timeout` siempre con un control | El control **no usa NEC** (típico de aires acondicionados) | No es una falla: ese equipo no es compatible con el YS-IRTM |
| `ir_timeout` con todos los controles | TXD del módulo no llega a D8 (Mega: 19), o falta 5V/GND | Revisar cableado cruzado; probar el sketch de 1.5 |
| `ir_module_timeout` al emitir | RXD del módulo no recibe desde D9 (Mega: 18), o el clon no responde `F1` | Revisar cableado; si emite igual, `IR_REQUIRE_MODULE_ACK = false` |
| El módulo confirma pero el equipo no responde | Poco alcance o sin línea de vista | Acercar o reorientar el módulo; ventana IR en el gabinete |
| Cambié la dirección del módulo y dejó de responder | `IR_MODULE_ADDRESS` no coincide | Usar la dirección universal `FA` para volver a `A1` (Fase 1.2) |
| Algunos celulares no ven el destello | Filtro IR en la cámara principal | Usar la cámara **frontal** |
| La app dice "Arduino desconectado" | Cable de solo carga, otro programa usa el puerto | Cerrar el Monitor Serie del IDE; usar cable de datos |
| `Error 400: origin_mismatch` en Google | Origen no autorizado | Agregar la URL exacta en Google Cloud (6.1) |
| Telegram no llega | El usuario nunca envió `/start` al bot, o `chat_id` incorrecto | Revisar con `getUpdates` |
| No se puede instalar la PWA | La app no se sirve por HTTPS | Usar Tailscale `serve` o Cloudflare |
| El equipo se prende y se apaga seguido | Banda muerta chica o sensor en el chorro de aire | Banda ±1 °C o más; mover el sensor (1.2) |

---

*Fin del manual. Que lo disfruten, y que respiren aire fresco.* 🌿

from pathlib import Path

SRC = Path(r"C:\Users\s.dibenedetto\Desktop\jak\manual\src")


def patch(name, pairs):
    p = SRC / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, old[:90], s.count(old))
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")


patch("00_portada_y_vision.md", [
    ("por qué un transistor delante del LED IR, por qué histéresis",
     "por qué un transceptor infrarrojo serie en lugar de generar la portadora a mano, por qué histéresis"),
    ("En verano, la misma central **enciende el aire acondicionado del living** cuando la temperatura pasa de 25 °C y lo apaga al llegar a 23 °C, pero **nunca dos veces en menos de 10 minutos**, para cuidar el compresor. Y desde el colectivo de vuelta a casa, cualquiera de los dos puede tocar \"Frío 24°\" en el celular para llegar a un ambiente fresco.",
     "En verano, la misma central **enciende el ventilador del living** cuando la temperatura pasa de 25 °C y lo apaga al llegar a 23 °C, pero **nunca dos veces en menos de 10 minutos**. Y desde el colectivo de vuelta a casa, cualquiera de los dos puede tocar \"Encender\" en el celular para prender la TV o el ventilador.\n\n> ⚠️ **Sobre los aires acondicionados:** el transceptor infrarrojo elegido (**YS-IRTM**) solo habla el protocolo **NEC**, el de la mayoría de TVs, ventiladores, tiras LED y equipos de audio. Casi todos los aires split usan protocolos propios que este módulo **no puede aprender ni emitir**. La Fase 1 te enseña a comprobar en 2 minutos qué equipos de tu casa son compatibles."),
    ("| Clona cualquier control remoto infrarrojo | Receptor **KY-022** + modo aprendizaje |\n| Opera esos equipos a distancia | LED IR 940 nm con **etapa de potencia NPN** |",
     "| Aprende botones de controles remotos **NEC** | Transceptor serie **YS-IRTM** + modo aprendizaje |\n| Opera esos equipos a distancia | El mismo **YS-IRTM** emite el código guardado |"),
    ("| Automatiza el clima sin dañar el compresor |", "| Automatiza el clima sin ciclos cortos |"),
    ('            KY["KY-022<br/>receptor IR"] -- digital --> ARD\n            ARD -- "PWM 38 kHz" --> NPN["Etapa NPN<br/>+ LED IR 940 nm"]',
     '            ARD <-- "UART 9600" --> YS["YS-IRTM<br/>transceptor IR (NEC)"]'),
    ('        NPN -. "infrarrojo" .-> AA["❄️ Aire acondicionado<br/>📺 TV · ventilador"]',
     '        YS -. "infrarrojo NEC" .-> AA["📺 TV · 🌀 ventilador<br/>💡 tiras LED · 🔊 audio"]'),
    ("Pero es **excelente** en lo que una PC hace mal: tiempos de microsegundos para generar una portadora de 38 kHz y leer un sensor sin un sistema operativo que lo interrumpa.",
     "Pero es **excelente** en lo que una PC hace mal: hablar con módulos electrónicos simples (I²C, UART a 5 V, SPI) y atenderlos en tiempo real sin un sistema operativo que lo interrumpa."),
    ("| 1 | Montar y cablear el hardware sin dudas eléctricas | El LED IR se ve violeta en la cámara del celular | — | 1 fin de semana |",
     "| 1 | Montar y cablear el hardware sin dudas eléctricas | El Monitor Serie muestra el código NEC del control de la TV | — | 1 fin de semana |"),
    ("Si construís la web directamente y \"el aire no responde\", ¿de quién es la culpa? ¿Del LED, del transistor, del firmware, del parser serie, del backend, del WebSocket o del botón de React? Con la consola de la Fase 2 eliminás seis sospechosos de golpe: si la consola apaga el aire, **el hardware y el firmware están bien**",
     "Si construís la web directamente y \"la TV no responde\", ¿de quién es la culpa? ¿Del YS-IRTM, del cableado TX/RX, del firmware, del parser serie, del backend, del WebSocket o del botón de React? Con la consola de la Fase 2 eliminás seis sospechosos de golpe: si la consola apaga la TV, **el hardware y el firmware están bien**"),
])

patch("03_fase3_arquitectura.md", [
    ("│   │   └── ir_signal.py              # IRSignal (frecuencia + pulsos)",
     "│   │   └── ir_signal.py              # IRSignal (código NEC: 3 bytes)"),
])

patch("04_fase4_backend.md", [
    ("Un `CO2Level(-5)` o un `IRSignal` con 3 000 pulsos explotan al construirse",
     "Un `CO2Level(-5)` o un `IRSignal` con un byte de valor 300 explotan al construirse"),
    ("### Caso de uso `EvaluateClimateAutomation` — protección del compresor",
     "### Caso de uso `EvaluateClimateAutomation` — banda muerta y protección del equipo"),
    ("🔧 **Nota de ingeniería — *short-cycling*.** El compresor de un aire",
     "🔧 **Nota de ingeniería — *short-cycling*.** La regla sirve para cualquier equipo NEC (ventilador, caloventor con control IR), pero el caso extremo es un compresor: el de un aire"),
    ("| `device_status` | Al conectar y cuando el Arduino se conecta/desconecta | `connected`, `fw`, `board`, `max_pulses`, `port` |",
     "| `device_status` | Al conectar y cuando el Arduino se conecta/desconecta | `connected`, `fw`, `board`, `ir`, `port` |"),
])

patch("05_fase5_frontend.md", [
    ("- **\"Último: Frío 24° · hace 5 min\"**: el IR es unidireccional (el aire no responde \"ok\")",
     "- **\"Último: Encender · hace 5 min\"**: el IR es unidireccional (la TV no responde \"ok\"; el `F1` del YS-IRTM solo confirma que **el módulo emitió**, no que el equipo lo recibió)"),
    ("- **Un paso, una pregunta**: nadie tiene que entender qué es \"una trama RAW\".",
     "- **Un paso, una pregunta**: nadie tiene que entender qué es \"un código NEC\" (aunque se muestra, por ejemplo `00 FF 45`, para quien quiera anotarlo).\n- El paso 3 aclara **\"Solo controles con protocolo NEC\"** y, si no llega nada en 15 s, el mensaje sugiere que ese control probablemente no sea compatible."),
    ("- Los errores del hardware se traducen a acciones: `ir_timeout` → \"Acercá el control (5–30 cm)…\", `ir_overflow` → \"Usá un Arduino Mega\".",
     "- Los errores del hardware se traducen a acciones: `ir_timeout` → \"Acercá el control (5–30 cm)… si igual no responde, probablemente no usa NEC\", `ir_module_timeout` → \"Revisá TXD/RXD (cruzados), 5V y GND\"."),
    ("    listening --> failed: ir_timeout / ir_overflow / disconnected",
     "    listening --> failed: ir_timeout / disconnected"),
    ("Cuando uno toca \"Frío 24°\", el otro celular ve \"Último: Frío 24° · recién\".",
     "Cuando uno toca \"Encender\" en la TV, el otro celular ve \"Último: Encender · recién\"."),
])

patch("06_fase6_produccion.md", [
    ("| **Ventana IR** frente al LED y al KY-022 |", "| **Ventana IR** frente al LED y al receptor del YS-IRTM |"),
    ("| **Línea de vista** al aire acondicionado | El IR rebota en paredes claras, pero la línea directa da más alcance | Gabinete en un estante con vista al split |",
     "| **Línea de vista** a los equipos (TV, ventilador) | El IR rebota en paredes claras, pero la línea directa da más alcance | Gabinete en un estante con vista a los equipos |"),
])

patch("07_anexos.md", [
    ("`arduino-cli compile` con IRremote 4.7.1, Sensirion I2C SCD4x 1.1.0, LoRa 0.8.0, sin advertencias propias",
     "`arduino-cli compile` con AltSoftSerial 1.4, Sensirion I2C SCD4x 1.1.0, LoRa 0.8.0, sin advertencias propias; el sketch de prueba del YS-IRTM (1.5) también compila"),
    ("| Parser serie del firmware | ✅ | Tests nativos en la PC: comandos, espacios, `\\r\\n`, desbordes, líneas cortadas y resincronización |",
     "| Parser serie del firmware | ✅ | Tests nativos en la PC: comandos, espacios, `\\r\\n`, bytes fuera de rango, `code` de más, líneas cortadas y resincronización |"),
    ("| Backend | ✅ | `pytest`: 14 pruebas (casos de uso con *mocks*, adaptador contra un Arduino virtual, API completa con SQLite real) |",
     "| Backend | ✅ | `pytest`: 20 pruebas (casos de uso con *mocks*, `IRSignal` NEC, adaptador contra un Arduino virtual, API completa con SQLite real) |"),
    ("| Extremo a extremo | ✅ | Backend + simulador: login, WebSocket con telemetría en vivo, wizard IR, envío de un botón, historial, PWA servida |",
     "| Extremo a extremo | ✅ | Backend + simulador del YS-IRTM: login, wizard IR con código NEC, prueba, guardado y envío de un botón |"),
    ("| Frecuencia IR | `\"freq\"` | `IrCapturedMessage.freq` / `IrSendCommand.freq` | `CapturedSignal.freq` · `RemoteCommand.freq` |\n| Pulsos IR | `\"data\"` (µs) | `IrCapturedMessage.data` / `IrSendCommand.data` | `CapturedSignal.data` |\n| Protocolo detectado | `\"decoded\"` | `IrCapturedMessage.decoded` | `CapturedSignal.decoded` |",
     "| Protocolo IR | `\"protocol\"` (`\"NEC\"`) | `IrCapturedMessage.protocol` | `CapturedSignal.protocol` · `RemoteCommand.protocol` |\n| Código IR | `\"code\"` (3 bytes) | `IrCapturedMessage.code` / `IrSendCommand.code` | `CapturedSignal.code` · `RemoteCommand.code` |\n| Código legible | `\"hex\"` (`\"00 FF 45\"`) | `IrCapturedMessage.hex` → `IRSignal.hex` | `CapturedSignal.hex` · `RemoteCommand.hex` |\n| Módulo IR | `\"ir\"` (en `hello`) | `HelloMessage.ir` | `DeviceStatus.ir` |"),
    ("| KY-022 ↔ Arduino | 5 V, salida digital activa en bajo | ✅ |\n| Etapa IR (2N2222A, 1 kΩ, 33 Ω, LED, 100 µF) | 5 V; base 4,2 mA; LED ~105 mA pulsados | ✅ (emisor a GND) |",
     "| YS-IRTM ↔ Arduino | 5 V; UART TTL de 5 V a 9600 baudios, TXD → D8 y RXD ← D9 (Mega: 19/18), sin conversor de nivel | ✅ |"),
    ("| SCD40, KY-022, KY-005 con etapa NPN | Fase 1 | Tablas pin a pin, esquema Mermaid, cálculo de 33 Ω y 1 kΩ |",
     "| SCD40 + transceptor IR (**YS-IRTM**, reemplaza a KY-022/KY-005 con etapa NPN por decisión del usuario) | Fase 1 | Tablas pin a pin, esquema Mermaid, protocolo serie del módulo, sketch de prueba |"),
    ("| Advertencia de SRAM y Mega para tramas largas | Fase 2 (2.4) | `config.h` adapta buffers por placa; error `ir_overflow` |",
     "| Limitación de protocolo (solo NEC) documentada | Fases 0, 1, 2, 5 | Aviso en la visión, tabla de compatibilidad, error `ir_timeout` con mensaje claro en el wizard |"),
    ("| Seteo IR (aprender, probar, guardar) | Fases 4, 5 | `StartIRLearning` / `TestCapturedSignal` / `SaveLearnedCommand` + wizard de 3 pasos |",
     "| Seteo IR (aprender, probar, guardar) | Fases 4, 5 | `StartIRLearning` / `TestCapturedSignal` / `SaveLearnedCommand` + wizard de 3 pasos (códigos NEC) |"),
    ("| `ir_timeout` siempre | Pin S del KY-022 en otro pin, o control a más de 1 m | Verificar D4; acercar el control a 5–30 cm |\n| `ir_overflow` | Trama de aire demasiado larga para el Uno | Arduino Mega (mismo código) |\n| La captura sale bien pero el aire no responde | Trama truncada (Uno) o poco alcance | Mega; revisar la etapa NPN; acercar el emisor |\n| El LED no se ve en la cámara | LED invertido o transistor mal orientado | Ánodo a 33 Ω, cátodo al colector; revisar el pinout E-B-C |",
     "| `ir_timeout` siempre con un control | El control **no usa NEC** (típico de aires acondicionados) | No es una falla: ese equipo no es compatible con el YS-IRTM |\n| `ir_timeout` con todos los controles | TXD del módulo no llega a D8 (Mega: 19), o falta 5V/GND | Revisar cableado cruzado; probar el sketch de 1.5 |\n| `ir_module_timeout` al emitir | RXD del módulo no recibe desde D9 (Mega: 18), o el clon no responde `F1` | Revisar cableado; si emite igual, `IR_REQUIRE_MODULE_ACK = false` |\n| El módulo confirma pero el equipo no responde | Poco alcance o sin línea de vista | Acercar o reorientar el módulo; ventana IR en el gabinete |\n| Cambié la dirección del módulo y dejó de responder | `IR_MODULE_ADDRESS` no coincide | Usar la dirección universal `FA` para volver a `A1` (Fase 1.2) |"),
    ("| El aire se prende y se apaga seguido | Banda muerta chica o sensor en el chorro del aire | Banda ±1 °C o más; mover el sensor (1.2) |",
     "| El equipo se prende y se apaga seguido | Banda muerta chica o sensor en el chorro de aire | Banda ±1 °C o más; mover el sensor (1.2) |"),
    ("| Riqueza visual y didáctica |", "| Riqueza visual y didáctica |"),
])
print("others ok")

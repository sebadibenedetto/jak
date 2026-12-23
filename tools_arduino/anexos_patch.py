from pathlib import Path

SRC = Path(r"C:\Users\s.dibenedetto\Desktop\jak\manual\src")


def patch(name, pairs):
    p = SRC / name
    s = p.read_text(encoding="utf-8")
    for old, new in pairs:
        assert s.count(old) == 1, (name, old[:90], s.count(old))
        s = s.replace(old, new)
    p.write_text(s, encoding="utf-8")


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
])
print("others ok")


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

# Contexto completo del proyecto — Central de Confort y Salud Ambiental

> Documento de traspaso para agentes de IA y desarrolladores. Describe **qué es, cómo está construido, por qué, y en qué estado está** el repositorio. Complementa a [`AGENTS.md`](../AGENTS.md) (reglas rápidas). Si algo de acá contradice al código, **manda el código**. Si encontrás una contradicción, actualizá este documento.

**Última actualización:** 2026-12-23 · **Firmware:** v2.0.0 · **Backend/Frontend:** v1.0.0

---

## Índice

1. [Propósito y usuarios](#1-propósito-y-usuarios)
2. [Historial de decisiones y cambios](#2-historial-de-decisiones-y-cambios)
3. [Arquitectura global](#3-arquitectura-global)
4. [Hardware](#4-hardware)
5. [Contrato serie NDJSON (fuente de verdad)](#5-contrato-serie-ndjson-fuente-de-verdad)
6. [Firmware](#6-firmware)
7. [Backend](#7-backend)
8. [API REST y WebSocket](#8-api-rest-y-websocket)
9. [Frontend](#9-frontend)
10. [Seguridad](#10-seguridad)
11. [Configuración (.env)](#11-configuración-env)
12. [Herramientas de desarrollo](#12-herramientas-de-desarrollo)
13. [Despliegue](#13-despliegue)
14. [Manual didáctico](#14-manual-didáctico)
15. [Tests y verificación](#15-tests-y-verificación)
16. [Mapa completo de archivos](#16-mapa-completo-de-archivos)
17. [Recetas de cambios frecuentes](#17-recetas-de-cambios-frecuentes)
18. [Limitaciones conocidas y trabajo futuro](#18-limitaciones-conocidas-y-trabajo-futuro)
19. [Glosario](#19-glosario)

---

## 1. Propósito y usuarios

- **Usuarios:** una pareja que vive en un departamento. Ambos usan el sistema desde el celular, dentro y fuera de casa. Solo esas dos cuentas de Google pueden entrar.
- **Perfil del implementador:** *maker* intermedio (sabe soldar, Arduino, LoRa) que quiere entender el porqué de cada decisión.
- **Objetivos funcionales:**
  1. Medir **CO₂ real (NDIR)**, temperatura y humedad, y mostrarlos con un **semáforo** (verde < 1000 ppm, amarillo 1000–1400, rojo > 1400).
  2. **Alertar por Telegram** a ambos celulares, con **histéresis** (rearme < 850 ppm) y **cooldown** (recordatorio cada 30 min).
  3. **Aprender botones de controles remotos IR** (wizard de 3 pasos: equipo → nombre → capturar/probar/guardar) y **usarlos a distancia** como un control universal, mostrando el **último estado conocido**.
  4. **Automatización de clima** Verano (frío) / Invierno (calor) con **banda muerta** y **tiempo mínimo entre ciclos** (anti-short-cycling).
  5. **Historial** de 24 h / 7 días y lecturas de **otros ambientes vía LoRa** (opcional).
  6. **Acceso remoto** sin abrir puertos (Tailscale o Cloudflare Tunnel) y **PWA instalable**.
- **Origen:** el proyecto nació de un pedido de **manual didáctico** (`spec_del_manual_…md`) y su **plan** (`plan_de_implementaci_n_…md`). Se implementó como código real y probado, más un manual que inserta ese código.

## 2. Historial de decisiones y cambios

| # | Pedido del usuario | Resultado |
| :-- | :--- | :--- |
| 1 | Implementar el plan del manual | Repo completo: firmware, consola, backend, frontend, deploy, manual (`manual/`), 9 SVG y build con auditoría |
| 2 | **Reemplazar KY-022 + KY-005 (+ NPN) por el transceptor serie YS-IRTM** | Se le preguntó al usuario y eligió **"reemplazo total, solo NEC"** (sin híbrido). Se reescribió el firmware (v2.0.0, AltSoftSerial / Serial1), el contrato (`code` de 3 bytes en lugar de `data` en µs), `IRSignal`, la base de datos, la UI y el manual. Se eliminó IRremote |
| 3 | Instalador para devs (Windows x64; MSI o script) | **Script** idempotente `install.cmd` + `installer/install.ps1` con manifiesto `installer/dependencies.json` (winget). Documentado en `docs/INSTALADOR.md`. Se descartó el MSI (razones en ese documento, §8) |
| 4 | Carpeta `develop/` con un script que levante front y back | `develop/start.cmd` (dev/prod, logs unificados, auto-setup, smoke test) + `stop.cmd` |
| 5 | Cómo agregar un mail a la lista blanca | Respuesta: `ALLOWED_EMAILS` en `backend/.env` y reiniciar el backend (ver §10) |
| 6 | Documentación de contexto para agentes | Este documento + `AGENTS.md` |

**Decisiones de diseño clave (y por qué):**

| Decisión | Motivo |
| :--- | :--- |
| Arduino "tonto" + backend "inteligente" | El Uno tiene 2 KB de RAM. La lógica, el historial, la seguridad y las reglas viven en la PC |
| USB serie + NDJSON | Legible en el Monitor Serie, testeable a mano y trivial de parsear. Ethernet W5500 o MQTT quedan como alternativas detrás del puerto `ISerialGateway` |
| YS-IRTM (solo NEC) | Pedido explícito del usuario. Hardware más simple a cambio de no controlar la mayoría de los aires split |
| AltSoftSerial (Uno/Nano) | El UART por hardware lo usa el USB. SoftwareSerial bloquea las interrupciones ~1 ms por byte. AltSoftSerial usa Timer1 y fija los pines D8 (RX) y D9 (TX) |
| Parser JSON en streaming (sin ArduinoJson) | ~70 bytes de RAM y resincronización ante líneas cortadas |
| SQLite con `sqlite3` estándar (sin ORM) | Cero dependencias, un archivo fácil de respaldar, WAL activado |
| asyncio (sin APScheduler) | Solo hay dos tareas de fondo: lectura serie y purga del historial |
| Sesión propia (JWT HS256 en cookie HttpOnly) | El `id_token` de Google dura 1 h; la sesión propia dura 30 días y se revalida contra la lista blanca en cada pedido |
| React + TS + Vite (no Angular) | Curva de aprendizaje más baja, bundle de ~65 KB gzip; TypeScript detecta roturas del contrato |
| Gráficos SVG propios (sin Chart.js) | Ahorra 60–150 KB y son unas 100 líneas legibles |
| Instalador como script (no MSI) | Prepara un entorno de dev que cambia con cada `git pull`: idempotente y versionado junto al código |

## 3. Arquitectura global

```mermaid
flowchart LR
    subgraph NODO["Nodo (Arduino AVR)"]
        SCD["SCD40 · I²C 0x62"] --> ARD["Arduino Uno/Nano/Mega<br/>firmware v2.0.0"]
        ARD <-- "UART 9600" --> YS["YS-IRTM<br/>IR NEC"]
        LORA["SX1276 915 MHz (opcional)"] -- SPI --> ARD
    end
    ARD == "USB · NDJSON · 115200" ==> BE["Backend FastAPI<br/>(asyncio + hilo lector pyserial)"]
    BE <--> DB[("SQLite WAL<br/>backend/data/central.db")]
    BE -- "HTTPS saliente" --> TG["Telegram Bot API"]
    BE <== "REST /api + WebSocket /ws<br/>cookie de sesión" ==> FE["PWA React"]
    FE -- "Google Identity Services" --> GO["Google OAuth"]
    YS -. "IR NEC" .-> EQ["TV · ventilador · LED · audio"]
```

**Regla de dependencia (backend y frontend):** `presentation → infrastructure → application → domain`. `domain` no importa nada externo. Los adaptadores implementan los puertos de `domain/ports`. El grafo se arma en **`backend/presentation/container.py`** y **`frontend/src/application/services.tsx`**.

## 4. Hardware

| Componente | Conexión Uno/Nano | Conexión Mega | Notas |
| :--- | :--- | :--- | :--- |
| SCD40 | VCC 5V, GND, SDA→A4, SCL→A5 | SDA→20, SCL→21 | I²C `0x62`; módulo de 2,4–5,5 V; dato cada ~5 s |
| YS-IRTM | 5V, GND, **TXD→D8**, **RXD←D9** | TXD→19 (RX1), RXD←18 (TX1) | UART TTL 5 V a 9600 8N1; **conexión cruzada**; sin conversor de nivel |
| SX1276 (opcional) | 3,3 V con AMS1117; MOSI D11, MISO D12, SCK D13, NSS D10, **RESET D7**, DIO0 D2 | MOSI 51, MISO 50, SCK 52 | Conversor de nivel en MOSI/SCK/NSS/RESET; **nunca 5 V**. RESET pasó de D9 a D7 por AltSoftSerial |

**Protocolo propio del YS-IRTM (bytes crudos):**

| Dirección | Bytes | Significado |
| :--- | :--- | :--- |
| Arduino → módulo | `A1 F1 xx yy zz` | Emitir el código NEC `xx yy zz` (A1 = dirección de fábrica, FA = universal) |
| Módulo → Arduino | `F1` | Confirmación de emisión |
| Módulo → Arduino | `xx yy zz` | Código NEC recibido (sin separador; llega cada vez que alguien aprieta un botón cerca) |
| Arduino → módulo | `A1 F2 nn 00 00` / `A1 F3 bb 00 00` | Cambiar la dirección / la velocidad (no lo usa el firmware) |

Consumo total por USB: ≈ 65 mA promedio y ≈ 265 mA de pico. Formato de los paquetes LoRa de los nodos: `N=dormitorio;T=21.4;H=55.2` (nombre `[A-Za-z0-9_-]`, frecuencia 915 MHz, sync word `0x12`).

## 5. Contrato serie NDJSON (fuente de verdad)

USB a 115 200 baudios, 8N1. Un objeto JSON por línea terminada en `\n`. Los receptores ignoran campos desconocidos. El `id` lo elige la PC y el Arduino lo devuelve tal cual.

**Arduino → PC**

```json
{"type":"hello","fw":"2.0.0","board":"uno","ir":"YS-IRTM"}
{"type":"telemetry","co2":620,"temp":23.4,"hum":48.2}
{"type":"telemetry","node":"dormitorio","temp":21.4,"hum":55.2,"rssi":-87}
{"type":"ir_captured","protocol":"NEC","id":3,"code":[0,255,69],"hex":"00 FF 45"}
{"type":"ack","cmd":"ir_send","id":4}
{"type":"err","cmd":"ir_learn_start","id":3,"code":"ir_timeout","detail":"No se recibio ningun codigo NEC a tiempo"}
```

**PC → Arduino**

```json
{"cmd":"ping","id":1}
{"cmd":"ir_learn_start","id":3}        // responde ack y, después, ir_captured o err con el MISMO id
{"cmd":"ir_learn_cancel","id":5}
{"cmd":"ir_send","id":4,"code":[0,255,69]}
```

**Códigos de error del firmware:** `bad_json`, `unknown_cmd`, `bad_code` (`code` no tiene 3 valores entre 0 y 255), `ir_timeout` (15 s sin código, o el control no es NEC), `ir_module_timeout` (el YS-IRTM no respondió `F1` en 500 ms), `sensor_error`, `lora_error`. El backend agrega `disconnected`, `not_found`, `timeout` y `busy`.

**Correspondencia de campos entre capas (si tocás uno, tocá todos):**

| Concepto | Firmware (`.ino`) | Backend DTO serie (`serial_messages.py`) | Dominio | API / TS (`api_models.py` ↔ `models.ts`) |
| :--- | :--- | :--- | :--- | :--- |
| CO₂ / temp / hum | `co2`, `temp`, `hum` | `TelemetryMessage` | `SensorReading`, `CO2Level` | `Reading.co2/temp/hum` |
| Nodo LoRa | `node`, `rssi` | `TelemetryMessage.node/rssi` | `SensorReading.source/rssi_dbm` | `Reading.source` (`"main"` o el nombre del nodo), `rssi` |
| Código IR | `code` [3], `hex`, `protocol` | `IrCapturedMessage`, `IrSendCommand.code` | `IRSignal(address_high, address_low, command)` · `.code` · `.hex` | `CapturedSignal`/`RemoteCommand`: `protocol`, `code`, `hex` |
| Módulo IR | `hello.ir` | `HelloMessage.ir` | `device_info["ir"]` | `DeviceStatus.ir` |
| Errores | `code`, `detail` | `ErrMessage` → `HardwareError(code)` | `HardwareError` | HTTP (§8) → `ApiError.code` → mensajes en `useIrLearning.ts` |

## 6. Firmware

`firmware/central_confort/`, v2.0.0. Dependencias: **Sensirion I2C SCD4x ≥ 1.0** (probado 1.1.0), **AltSoftSerial 1.4** y, opcional, **LoRa 0.8.0** (`#define ENABLE_LORA` en `config.h`).

| Archivo | Responsabilidad |
| :--- | :--- |
| `config.h` | Versión, parámetros del YS-IRTM (`IR_MODULE_ADDRESS 0xA1`, `IR_CMD_TRANSMIT 0xF1`, `IR_REQUIRE_MODULE_ACK`), selección de UART por placa (`IR_USE_HARDWARE_SERIAL1`), tiempos, pines del LoRa |
| `CommandParser.h/.cpp` | Parser JSON en streaming: extrae `cmd`, `id` y `code` (máx. 8 bytes, valida 0..255), detecta líneas mal formadas y se resincroniza ante una `{` en medio de un objeto. Expone `lineInProgress()` |
| `central_confort.ino` | `irModule` (AltSoftSerial o `Serial1`), lectura del SCD40 cada 1 s con `millis()`, aprendizaje (3 bytes, 30 ms de silencio entre códigos, timeout de 15 s), emisión (`A1 F1 …` + espera de `F1`, ignora el eco durante 300 ms), despacho de comandos, puente LoRa |

Reglas de estilo: `F()` para los textos, sin `String`, sin `delay()` en el loop, y sin I²C mientras llega una línea por USB. Uso de memoria: Uno 12,0 KB flash / 824 B RAM; Mega 11,8 KB / 787 B. Tests del parser: se compilan en la PC (ver §15).

## 7. Backend

Python ≥ 3.11 (probado 3.14), FastAPI, Pydantic v2, pydantic-settings, pyserial, httpx, google-auth, PyJWT, uvicorn. Se ejecuta desde `backend/`: `uvicorn presentation.main:app`.

### 7.1 Capas

| Capa | Contenido principal |
| :--- | :--- |
| `domain/value_objects` | `CO2Level` (0–40000; `classify()` → `AirQuality` good/warning/critical), `TemperatureRange` (objetivo 10–32 °C ± banda 0,2–5), `IRSignal` (3 bytes NEC; `from_bytes`, `code`, `hex`) |
| `domain/entities` | `SensorReading`, `Appliance` (con `register_command`), `RemoteCommand`, `AlertRule` + `AlertState`, `ClimateRule` (con `decide()` y `apply()`: lógica pura de banda muerta y ciclo mínimo) |
| `domain/ports` | `ISerialGateway` (`learn_ir() -> IRSignal`, `send_ir`, `cancel_learning`, `device_info`), repositorios (`IReadingRepository`, `IApplianceRepository`, `ICommandRepository`, `IClimateRuleRepository`, `ISettingsRepository`), `INotifier`, `IAuthVerifier`, `IClock`, `IEventPublisher` |
| `domain/exceptions` | `DomainError`, `InvalidValueError` (→ 422), `NotFoundError` (→ 404), `AccessDeniedError` (→ 403), `HardwareError(code, detail)` |
| `application/dto` | `serial_messages.py` (contrato NDJSON), `api_models.py` (DTOs REST, 1:1 con `models.ts`) |
| `application/use_cases` | `ProcessTelemetry`, `EvaluateCO2Alerts`, `EvaluateClimateAutomation`, `SendIRCommand`, `StartIRLearning` / `TestCapturedSignal` / `SaveLearnedCommand` + `CaptureDraftStore` |
| `infrastructure` | `ArduinoSerialAdapter`, `SimulatedGateway`, `Database` + `Sqlite*Repository`, `TelegramNotifierAdapter`, `GoogleAuthVerifier` / `DevAuthVerifier`, `SessionManager`, `Settings`, `SystemClock` |
| `presentation` | `main.py` (`create_app`, *lifespan*, errores → HTTP, sirve `frontend/dist`), `container.py`, `api/dependencies.py` (`require_user`), `api/routers/*`, `websockets/*` |

### 7.2 Lógica de negocio relevante

- **Alertas de CO₂** (`evaluate_co2_alerts.py`), con valores por defecto 1000 / 1400 / rearme 850 / cooldown 30 min:
  - Subir de nivel es inmediato y avisa si el nivel es más grave que el último avisado.
  - De crítico se baja a advertencia solo con < 1000.
  - Se vuelve a "bueno" solo con < 850, y avisa "recuperado" si `notify_recovery`.
  - Mientras siga mal, manda un recordatorio "⏰" cada cooldown.
  - Una falla de Telegram no corta la telemetría.
- **Clima** (`ClimateRule.decide`):
  - COOL enciende con T ≥ objetivo + banda y apaga con T ≤ objetivo − banda; HEAT al revés.
  - Nunca cambia de estado antes de `min_cycle_minutes` (3–120, por defecto 10).
  - Si el envío IR falla, no se marca el cambio y se reintenta con la próxima lectura.
  - Solo evalúa lecturas de su `sensor_source` (`"main"` o un nodo LoRa).
- **Aprendizaje IR:**
  - La captura queda como **borrador en memoria** (`capture_id`, TTL de 10 min). Se puede **probar** sin guardar y se persiste al confirmar.
  - Solo puede haber un aprendizaje a la vez (`busy`).
  - Un nombre de botón repetido en el mismo equipo requiere `replace_existing`.
- **Adaptador serie:**
  - Un hilo lector pasa las líneas al event loop con `call_soon_threadsafe`.
  - Cada `id` tiene una cola de respuestas: `ir_learn_start` recibe primero `ack` y después `ir_captured`.
  - El `_command_lock` serializa el ciclo "comando → ack".
  - Busca el puerto por VID USB (`2341`, `2A03`, `1A86`, `0403`, `10C4`).
  - Reconexión con backoff de 1 a 30 s; espera el `hello` 3 s y si no llega hace un `ping`.
  - Timeouts: ack 4 s, aprendizaje 20 s.
- **Historial:** buckets de 600 s (24 h) o 3600 s (7 días). Purga cada 6 h de lo más viejo que `HISTORY_RETENTION_DAYS` (400).
- **Simulador** (`SERIAL_PORT=simulator`): CO₂ que sube de a 5–25 ppm cada 5 s y vuelve a 600 al pasar 1500; nodo LoRa "dormitorio" cada 30 s; aprende códigos `00 FF xx` y falla el 10 % de las veces con `ir_timeout`.

### 7.3 Base de datos (`infrastructure/persistence/database.py`)

| Tabla | Columnas clave |
| :--- | :--- |
| `readings` | `source`, `ts` (epoch UTC), `co2`, `temp`, `hum`, `rssi`; índice `(source, ts)` |
| `appliances` | `name`, `room`, `last_command_name`, `last_command_at` |
| `commands` | `appliance_id` (FK con CASCADE), `name` (único por equipo), `protocol` (`'NEC'`), `code` (JSON `[0,255,69]`), `created_at` |
| `climate_rules` | `mode` (`cool`/`heat`), `enabled`, `sensor_source`, `target_celsius`, `deadband_celsius`, `on_command_id`, `off_command_id`, `min_cycle_minutes`, `is_on`, `last_switch_at` |
| `settings` | `key` → `value` JSON: `alert_rule`, `alert_state`, `telegram_chat_ids` |

⚠️ **No hay migraciones.** El esquema se crea con `CREATE TABLE IF NOT EXISTS`. La tabla `commands` cambió con el YS-IRTM (`freq`/`pulses` → `protocol`/`code`): una base anterior a ese cambio debe borrarse.

## 8. API REST y WebSocket

Todo bajo `/api` requiere la cookie `cc_session`, salvo `/api/auth/config`, `/api/auth/google`, `/api/auth/dev` y `/api/health`.

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| GET | `/api/health` | `{"status":"ok"}` |
| GET | `/api/auth/config` | `google_client_id`, `dev_login_enabled` |
| POST | `/api/auth/google` | `{credential}` (id_token) → setea la cookie; 403 si no está en la lista blanca |
| POST | `/api/auth/dev` | `{credential: email}`; solo con `DEV_LOGIN_ENABLED=true` (404 si no) |
| POST/GET | `/api/auth/logout` · `/api/auth/me` | Sesión |
| GET | `/api/status` | `connected`, `fw`, `board`, `ir`, `port` |
| GET | `/api/readings/latest` | Última lectura por `source`, con `air_quality` |
| GET | `/api/readings/history?source=main&range=24h\|7d` | Puntos promediados |
| GET/POST/PUT/DELETE | `/api/appliances[/{id}]` | CRUD de equipos (incluye sus `commands`) |
| POST | `/api/commands/{id}/send` | Emite el botón; devuelve el equipo actualizado |
| DELETE | `/api/commands/{id}` | Borra un botón |
| POST | `/api/ir/learn` | Bloquea ≤ 20 s → `{capture_id, protocol, code, hex}` |
| POST | `/api/ir/test` · `/api/ir/cancel` | Probar el borrador / cancelar |
| POST | `/api/appliances/{id}/commands` | `{name, capture_id, replace_existing}` → guarda el botón |
| GET/PUT | `/api/settings/alerts` | `AlertRuleDTO` (valida rearme < advertencia < crítico) |
| GET/PUT/POST | `/api/settings/telegram` · `/telegram/test` | Chat IDs numéricos; la prueba devuelve 409 si falta el token |
| CRUD | `/api/settings/climate-rules[/{id}]` | Reglas de clima |
| WS | `/ws` | Requiere la cookie; el cliente manda `"ping"` y recibe `{"type":"pong"}` |

**Errores de hardware → HTTP:** `ir_timeout` 408, `busy` 409, `bad_code` 422, `ir_module_timeout` 502, `disconnected`/`not_found` 503, `timeout` 504. El cuerpo del error es `{"code","detail"}`.

**Eventos WebSocket:** `device_status`, `telemetry` (`ReadingDTO`), `alert` (`level`, `previous`, `co2`), `ir_learning` (`status` listening/captured/failed, `hex`, `code`, `detail`), `command_sent` (`appliance_id`, `command_id`, `command_name`, `origin` user/automation, `at`).

## 9. Frontend

React 18 + TypeScript (modo `strict`) + Vite 5 + react-router 6. Sin librerías de UI ni de gráficos. Rutas: `/` (Dashboard), `/control`, `/seteo` (acepta `?appliance=ID`), `/ajustes`; sin sesión se muestra `LoginPage`.

| Capa | Archivos |
| :--- | :--- |
| `domain/` | `models.ts` (espejo de los DTOs, `ApiError`, `LiveEvent`), `airQuality.ts` (textos del semáforo), `ports.ts` (interfaces de repositorios y `LiveChannel`) |
| `infrastructure/` | `httpClient.ts` (fetch con cookies, 401 → logout), `apiRepositories.ts`, `webSocketChannel.ts` (backoff de 1 a 30 s, ping cada 25 s), `googleIdentity.ts` |
| `application/` | `services.tsx` (Composition Root), `useAuth`, `useLiveData` (foto HTTP + WebSocket), `useIrLearning` (máquina de estados idle→listening→captured→testing→saving→saved/failed, más el mapeo de errores a mensajes) y `useAsync` |
| `presentation/` | `App.tsx`, `pages/*` (5 pantallas), `components/*` (`AirQualityLight`, `MetricCard`, `HistoryChart` SVG, `Layout` con barra inferior en móvil y lateral desde 900 px, `Toast`), `styles/global.css` (variables CSS, mobile-first) |

PWA: `public/manifest.webmanifest`, `public/sw.js` (cachea la "cáscara"; **nunca** `/api` ni `/ws`; se registra solo en producción), íconos generados con `scripts/generate_icons.py` (Pillow). En desarrollo, Vite hace de proxy de `/api` y `/ws` hacia `127.0.0.1:8000`.

## 10. Seguridad

- **Flujo de login:** Google Identity Services → `id_token` → `POST /api/auth/google` → el backend verifica firma, `aud == GOOGLE_CLIENT_ID`, `iss`, expiración, `email_verified` y la **lista blanca** → emite la cookie `cc_session` (JWT HS256 con `SESSION_SECRET` ≥ 32 caracteres; `HttpOnly`, `SameSite=Strict`, `Secure` según `COOKIE_SECURE`; 720 h).
- **Lista blanca:** `ALLOWED_EMAILS` en `backend/.env`, separados por comas. Se normaliza a minúsculas y se revisa **en cada pedido**: quitar un email revoca el acceso al instante. **Cambiar la lista requiere reiniciar el backend** (`Settings` se cachea con `lru_cache`). Con Google en modo "Prueba", el email también debe estar en *Usuarios de prueba* de la Google Cloud Console.
- **Login de desarrollo** (`/api/auth/dev`): solo con `DEV_LOGIN_ENABLED=true`. **Nunca en producción.**
- **Red:** uvicorn escucha en `127.0.0.1`. El acceso remoto es por **Tailscale** (`tailscale serve --bg 8000`) o **Cloudflare Tunnel** (+ Access). No se abren puertos en el router.
- **Secretos:** `backend/.env` está en el `.gitignore`. El token de Telegram y `SESSION_SECRET` nunca van al repositorio.

## 11. Configuración (.env)

Archivo `backend/.env` (plantilla: `backend/.env.example`). Lo lee `infrastructure/config/settings.py`. Las variables de entorno del proceso tienen prioridad sobre el archivo.

| Variable | Default (código) | Dev (instalador) | Uso |
| :--- | :--- | :--- | :--- |
| `SERIAL_PORT` | `auto` | `simulator` | `auto`, `COMx`, `/dev/ttyACM0` o `simulator` |
| `SERIAL_BAUD` | 115200 | — | Enlace USB |
| `DATABASE_PATH` | `backend/data/central.db` | `./data/central.db` | Relativo a `backend/` (cwd) |
| `HISTORY_RETENTION_DAYS` | 400 | — | Purga del historial |
| `GOOGLE_CLIENT_ID` | `""` | del ejemplo | ID de cliente OAuth "Aplicación web" |
| `ALLOWED_EMAILS` | `""` | `dev@localhost.test` | Lista blanca |
| `SESSION_SECRET` | `""` (falla si < 32) | aleatorio | Firma de la sesión |
| `SESSION_HOURS` | 720 | — | Duración de la sesión |
| `COOKIE_SECURE` | `true` | `false` | `false` solo para http://localhost |
| `DEV_LOGIN_ENABLED` | `false` | `true` | Login sin Google |
| `CORS_ORIGINS` | `http://localhost:5173` | igual | Vacío en producción (mismo origen) |
| `TELEGRAM_BOT_TOKEN` | `""` | — | Sin token, los avisos solo se registran en el log |
| `TELEGRAM_CHAT_IDS` | `""` | — | Valor inicial; después se editan desde Ajustes (tabla `settings`) |
| `FRONTEND_DIST` | `frontend/dist` | — | Si existe, el backend sirve la PWA |

## 12. Herramientas de desarrollo

- **`install.cmd` → `installer/install.ps1`** (PowerShell 5.1 compatible, idempotente; log en `installer/install.log`):
  - Pasos: herramientas vía **winget** (Python ≥ 3.11 `Python.Python.3.12`, Node ≥ 20 `OpenJS.NodeJS.LTS`, Arduino CLI ≥ 1.0 `ArduinoSA.CLI`, Git opcional `Git.Git`) → `.venv` + `pip install -r backend/requirements-dev.txt` → `npm ci` → core `arduino:avr` y librerías → compilación del firmware (Uno, Mega) → `backend/.env` (solo si no existe) → `pytest` y `npm run build`.
  - Opciones: `-CheckOnly`, `-Yes`, `-SkipFirmware`, `-SkipVerify`, `-IncludeOptional`, `-Run`, `-ForceEnv`, `-DevEmail`.
  - **Todo lo instalable se declara en `installer/dependencies.json`** (`tools`, `python`, `node`, `arduino`, `env.overrides`, `verify`, `run`). Guía: `docs/INSTALADOR.md`.
- **`develop/start.cmd` → `develop/start.ps1`**:
  - Si falta algo o cambió el hash de `requirements*.txt` o `package-lock.json` (guardado en `develop/.state/`), llama al instalador con `-SkipFirmware -SkipVerify -Yes`.
  - Verifica los puertos 8000/5173 (`-Force` los libera) y levanta uvicorn (`--reload` en dev) y Vite (`node node_modules/vite/bin/vite.js --strictPort`) ocultos.
  - Muestra los logs con los prefijos `[back ]` y `[front]`, que también quedan en `develop/logs/`. Q o Ctrl+C detiene ambos procesos (`taskkill /T`).
  - `-Mode prod` compila el frontend y lo sirve uvicorn en :8000. `-SerialPort` sobrescribe `SERIAL_PORT` vía variable de entorno.
  - `-SmokeTest`: login dev + `/api/status` + página, y sale con 0 o 1.
- `develop/stop.cmd`: mata lo que escuche en 8000/5173. `installer/run.cmd`: alternativa más vieja que abre dos ventanas.
- `consola/consola.py --port COM3`: menú de lecturas en vivo, grabación (`botones.json`), emisión y ping.

## 13. Despliegue

- **Linux / Raspberry Pi:** `deploy/central-confort.service` (usuario `central`, grupo `dialout`, `/opt/central-confort`, uvicorn en 127.0.0.1:8000, *hardening*), más `central-backup.service` y `.timer` (03:30, conserva 14 copias en `/var/backups/central-confort`).
- **Windows:** `deploy/windows/install-service.ps1` (NSSM, servicio `CentralConfort`, tarea programada `CentralConfortBackup`).
- **Respaldo:** `backend/scripts/backup_db.py --db … --dest … --keep N` (API de backup de SQLite + `integrity_check`).
- **Producción:** `npm run build` (el backend sirve `frontend/dist`), `COOKIE_SECURE=true`, `DEV_LOGIN_ENABLED=false`, `CORS_ORIGINS=` vacío, y el origen HTTPS agregado en Google Cloud.

## 14. Manual didáctico

- **Fuentes:** `manual/src/00…07_*.md`.
- **Generado:** `manual/MANUAL_CENTRAL_DE_CONFORT.md` (~9 500 líneas). **No se edita a mano.**
- **Build:** `manual/build_manual.py` reemplaza los marcadores `{{include:ruta|lenguaje}}` por el contenido real del archivo y **audita**: `TODO`, `...` de relleno en bloques de código, menciones a ESP32/ESP8266 fuera de contexto de prohibición e imágenes inexistentes. Con `--check-mermaid --mmdc "node|<cli.js>|-p|<pconf.json>"` valida los 21 diagramas con mermaid-cli (que requiere un Chromium/Edge vía puppeteer).
- **Estructura:** Sección 0 (visión) · Fase 1 hardware · Fase 2 firmware y consola · Fase 3 arquitectura · Fase 4 backend · Fase 5 frontend · Fase 6 producción · Anexos A (auditoría), B (trazabilidad) y C (troubleshooting). Cada fase incluye 🔧 Nota de ingeniería, 🏆 Hito, 🚀 Desafío y ✅ Checklist.
- **Imágenes** (`manual/img/`, SVG 1.1 escritos a mano, en español): `hardware_breadboard.svg` (SCD40 + YS-IRTM), 6 mockups de la UI y 2 guías de instalación PWA (Android/iOS).
- Gotcha de Mermaid: el `;` en un mensaje de `sequenceDiagram` corta la sentencia; se usa la entidad `#59;`.

## 15. Tests y verificación

| Qué | Cómo | Estado |
| :--- | :--- | :--- |
| Backend | `pytest -q` en `backend/` (asyncio_mode=auto) | 20 pasan: alertas, clima, `IRSignal`, adaptador contra un Arduino virtual en memoria, API completa con SQLite temporal |
| Frontend | `npm run build` (`tsc -b && vite build`) | OK |
| Firmware | `arduino-cli compile` para uno, nano y mega (y con LoRa) | OK, sin advertencias propias |
| Parser del firmware | Test nativo en la PC compilado con `python -m ziglang c++` y un `Arduino.h` mínimo (vive fuera del repo, en `Desktop/tools_arduino/hosttest`) | OK. **No está versionado**: si hace falta, recrearlo |
| Extremo a extremo | `develop\start.cmd -SmokeTest` (dev y prod) | OK |
| Manual | `build_manual.py --check-mermaid` | OK (21 diagramas) |

Dobles de prueba: `backend/tests/fakes.py` (`FakeClock`, `RecordingNotifier`, `RecordingEvents`, `InMemory*`, `FakeGateway` con `next_capture = IRSignal(0x00, 0xFF, 0x45)` y `fail_with`).

**No probado con hardware real:** nunca se conectó un Arduino, SCD40 o YS-IRTM físico. Tampoco se probaron Telegram ni Google OAuth con credenciales reales.

## 16. Mapa completo de archivos

```text
jak/
├── AGENTS.md                         # reglas rápidas para agentes (leer primero)
├── README.md                         # inicio rápido
├── install.cmd                       # → installer/install.ps1
├── .gitignore
├── spec_del_manual_…md / plan_de_implementaci_n_…md   # requisitos originales
├── docs/  INSTALADOR.md · CONTEXTO_PROYECTO.md
├── installer/  install.ps1 · dependencies.json · run.cmd · run.ps1
├── develop/    start.cmd · start.ps1 · stop.cmd · stop.ps1 · README.md   (+ logs/, .state/ ignorados)
├── firmware/central_confort/  config.h · CommandParser.h · CommandParser.cpp · central_confort.ino
├── consola/consola.py
├── backend/
│   ├── .env.example · pyproject.toml · requirements.txt · requirements-dev.txt
│   ├── domain/        exceptions.py · entities/(5) · value_objects/(3) · ports/(3)
│   ├── application/   dto/(serial_messages, api_models) · use_cases/(5 módulos)
│   ├── infrastructure/ config/(settings, clock) · hardware/(arduino_serial_adapter, simulated_gateway)
│   │                   persistence/(database, sqlite_repositories) · notifications/(telegram_notifier)
│   │                   auth/(google_auth_verifier, session_manager)
│   ├── presentation/  main.py · container.py · api/(dependencies, routers/: auth, telemetry, appliances, settings)
│   │                  websockets/(connection_hub, routes)
│   ├── scripts/backup_db.py
│   └── tests/  fakes.py · test_evaluate_co2_alerts.py · test_evaluate_climate_automation.py
│               test_ir_signal.py · test_arduino_serial_adapter.py · test_api_integration.py
├── frontend/
│   ├── index.html · package.json · package-lock.json · tsconfig.json · vite.config.ts
│   ├── public/  manifest.webmanifest · sw.js · icons/(svg, 192, 512, maskable, apple-touch)
│   ├── scripts/generate_icons.py
│   └── src/  main.tsx · domain/(3) · application/(5) · infrastructure/(4)
│             presentation/(App.tsx, pages/(5), components/(5), styles/global.css)
├── deploy/  central-confort.service · central-backup.service · central-backup.timer · windows/install-service.ps1
└── manual/  build_manual.py · MANUAL_CENTRAL_DE_CONFORT.md (generado) · src/(8 .md) · img/(9 .svg)
```

## 17. Recetas de cambios frecuentes

| Quiero… | Pasos |
| :--- | :--- |
| **Agregar un campo al contrato serie** | Firmware (emisión/parser) → `serial_messages.py` → dominio/caso de uso → `api_models.py` → `models.ts` → UI → tabla §5 de este documento → `manual/src/02_*.md` (tabla del contrato) → tests |
| **Nuevo endpoint** | Caso de uso en `application/use_cases` → router en `presentation/api/routers` (con `dependencies=[Depends(require_user)]`) → DTO → método en `ports.ts` + `apiRepositories.ts` → test de integración |
| **Cambiar de hardware de transporte** (W5500, MQTT) | Nuevo adaptador que implemente `ISerialGateway` en `infrastructure/hardware/` → una línea en `build_gateway()` de `container.py` |
| **Nuevo notificador** (email, Web Push) | Clase que implemente `INotifier` → inyectarla en `container.py` (o un `CompositeNotifier`) |
| **Cambiar el esquema de la base** | Editar `SCHEMA` y los repositorios. No hay migraciones: documentar que hay que borrar `backend/data/central.db` o escribir un `ALTER TABLE` idempotente |
| **Agregar una dependencia** | Ver `docs/INSTALADOR.md` §5 |
| **Agregar un usuario** | `ALLOWED_EMAILS` en `backend/.env` + reiniciar (+ Usuarios de prueba en Google si corresponde) |
| **Volver a soportar aires (IR RAW)** | Decisión de producto: preguntarle al usuario. Habría que reintroducir el receptor y emisor con IRremote, `IRSignal` RAW, otro contrato y el manual de la Fase 1/2 (ver el historial §2) |

## 18. Limitaciones conocidas y trabajo futuro

- **Solo NEC:** la mayoría de los aires split no son controlables. La automatización de clima sirve para equipos NEC (ventiladores, caloventores).
- El `F1` del YS-IRTM confirma que el **módulo emitió**, no que el equipo recibió la orden.
- Algunos clones de YS-IRTM no devuelven `F1`: hay que poner `IR_REQUIRE_MODULE_ACK = false`.
- No hay migraciones de base de datos ni tests de UI (Vitest/Testing Library son un desafío opcional).
- Cambiar `.env` requiere reiniciar el backend (`--reload` no lo detecta).
- El instalador es solo para Windows x64. Linux/macOS tienen pasos manuales en `docs/INSTALADOR.md` §7.
- En consolas sin UTF-8, los acentos de los scripts se ven mal (es cosmético).
- Ideas en el manual (🚀): calibración FRC del SCD40 por comando, monitoreo de "sin telemetría", horarios con APScheduler, modo "no molestar", modo oscuro, Web Push, varios YS-IRTM con distintas direcciones.

## 19. Glosario

| Término | Significado |
| :--- | :--- |
| **NDJSON** | JSON delimitado por saltos de línea: un objeto por línea |
| **NEC** | Protocolo IR de 32 bits: dirección (16) + comando (8) + comando invertido (8). El YS-IRTM maneja los 3 bytes útiles |
| **YS-IRTM** | Transceptor IR con microcontrolador propio y UART de 5 V a 9600 baudios |
| **AltSoftSerial** | UART por software sobre Timer1 (Uno: RX D8, TX D9) |
| **Histéresis** | Umbral de bajada distinto del de subida, para evitar el "ping-pong" |
| **Banda muerta** | Rango alrededor del objetivo donde no se actúa |
| **Short-cycling** | Encender y apagar un equipo en intervalos muy cortos |
| **ASC / FRC** | Autocalibración / recalibración forzada del SCD40 |
| **Composition Root** | Único lugar donde se instancian y conectan las implementaciones concretas |
| **Puerto / Adaptador** | Interfaz que define el dominio / implementación concreta en infraestructura |
| **PWA** | Web instalable (manifest + service worker + HTTPS) |

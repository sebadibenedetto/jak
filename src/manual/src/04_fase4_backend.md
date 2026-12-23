
---

# Fase 4 — Backend en Python, paso a paso

> **Objetivo:** construir el corazón del sistema **de adentro hacia afuera**: primero el dominio (sin dependencias), después los casos de uso, después los adaptadores, y recién al final FastAPI. Al terminar, las alertas llegan a Telegram y la API está lista para la web.

**Stack:** Python **3.11+**, **FastAPI**, **Pydantic v2**, **SQLite** (módulo estándar `sqlite3`), **WebSockets**, **asyncio** para tareas de fondo, **pyserial**, **httpx**, **google-auth**, **PyJWT**, **pytest**.

```bash
cd backend
python -m venv ../.venv && source ../.venv/bin/activate    # Windows: ..\.venv\Scripts\activate
pip install -r requirements-dev.txt
```

{{include:backend/requirements.txt|text}}

🔧 **Nota de ingeniería — ¿asyncio o APScheduler?** Nuestras tareas de fondo son dos: escuchar el puerto serie (continuo) y purgar historial viejo (cada 6 h). Ambas se resuelven con `asyncio.create_task` y un `while True: ... await asyncio.sleep(...)`: cero dependencias extra. Si en el futuro querés "encender el aire a las 18:30 de lunes a viernes", **APScheduler** (`AsyncIOScheduler`) se enchufa en el `lifespan` de `main.py` en 5 líneas.

---

## 4.1 Capa `domain/` — el núcleo sin dependencias

### Excepciones del dominio

{{include:backend/domain/exceptions.py|python}}

### Value Objects

Un *Value Object* es un valor con reglas: **no puede existir en estado inválido**. Un `CO2Level(-5)` o un `IRSignal` con un byte de valor 300 explotan al construirse, así que el resto del código nunca tiene que volver a validar.

{{include:backend/domain/value_objects/co2_level.py|python}}

{{include:backend/domain/value_objects/temperature_range.py|python}}

{{include:backend/domain/value_objects/ir_signal.py|python}}

### Entidades

{{include:backend/domain/entities/sensor_reading.py|python}}

{{include:backend/domain/entities/appliance.py|python}}

{{include:backend/domain/entities/remote_command.py|python}}

{{include:backend/domain/entities/alert_rule.py|python}}

La entidad más interesante: **`ClimateRule.decide()`** contiene toda la lógica de **banda muerta** y **anti-short-cycling** como una función pura. Recibe una temperatura y la hora, y devuelve qué hacer. No manda IR, no toca la base: por eso se testea trivialmente.

{{include:backend/domain/entities/climate_rule.py|python}}

### Puertos

{{include:backend/domain/ports/serial_gateway.py|python}}

{{include:backend/domain/ports/repositories.py|python}}

{{include:backend/domain/ports/services.py|python}}

🔧 **Nota de ingeniería — `IClock`, el puerto más subestimado.** Las alertas dependen del tiempo ("¿pasaron 30 minutos?"). Si el código llamara a `datetime.now()` directamente, para testear el cooldown tendrías que esperar 30 minutos reales. Con un puerto `IClock`, el test usa un `FakeClock` y hace `clock.advance(minutes=30)` en un microsegundo.

---

## 4.2 Capa `application/` — DTOs y casos de uso

### DTOs del contrato serie (1:1 con la Fase 2)

{{include:backend/application/dto/serial_messages.py|python}}

### DTOs de la API (1:1 con el frontend)

{{include:backend/application/dto/api_models.py|python}}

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

{{include:backend/application/use_cases/evaluate_co2_alerts.py|python}}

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

{{include:backend/application/use_cases/evaluate_climate_automation.py|python}}

### Casos de uso `SendIRCommand`, `ProcessTelemetry` y aprendizaje IR

{{include:backend/application/use_cases/send_ir_command.py|python}}

{{include:backend/application/use_cases/process_telemetry.py|python}}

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

{{include:backend/application/use_cases/ir_learning.py|python}}

---

## 4.3 Capa `infrastructure/` — los adaptadores

### Configuración

{{include:backend/infrastructure/config/settings.py|python}}

{{include:backend/infrastructure/config/clock.py|python}}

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

{{include:backend/infrastructure/hardware/arduino_serial_adapter.py|python}}

### `SimulatedGateway` — desarrollar sin hardware

Con `SERIAL_PORT=simulator` en el `.env`, el backend usa un Arduino imaginario que genera CO₂ creciente, un nodo LoRa "dormitorio" y códigos NEC sintéticos, como si hubiera un YS-IRTM conectado. Ideal para trabajar en la Fase 5 desde la notebook, en un bar.

{{include:backend/infrastructure/hardware/simulated_gateway.py|python}}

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

{{include:backend/infrastructure/persistence/database.py|python}}

{{include:backend/infrastructure/persistence/sqlite_repositories.py|python}}

🔧 **Nota de ingeniería — ¿cuánto crece la base?** Una lectura cada 5 s son 17 280 filas por día y ~6,3 millones por año (~300 MB). Por eso hay una **purga automática** (`HISTORY_RETENTION_DAYS=400`) y el historial se consulta agregado en *buckets* (10 min para 24 h, 1 h para 7 días): el celular recibe 150 puntos, no 17 000.

### Notificaciones: Telegram

**Guía rápida para crear el bot (5 minutos):**

1. En Telegram, abrí un chat con **@BotFather** y enviá `/newbot`.
2. Elegí un nombre ("Central de Confort") y un usuario terminado en `bot` (`confort_casa_bot`).
3. BotFather te responde con un **token** del tipo `123456:ABC-DEF...`. Va en `TELEGRAM_BOT_TOKEN` del `.env`. **Es una contraseña: no la compartas ni la subas a git.**
4. Cada persona abre el chat con el bot y le envía `/start` (un bot no puede escribirle a quien nunca le habló).
5. Para conocer cada `chat_id`, abrí en el navegador `https://api.telegram.org/bot<TOKEN>/getUpdates` y buscá `"chat":{"id":123456789`. También sirve crear un **grupo** con los dos y el bot: el id del grupo es negativo (`-100…`).
6. Cargá los ids en **Ajustes → Telegram** y tocá *Enviar mensaje de prueba*.

{{include:backend/infrastructure/notifications/telegram_notifier.py|python}}

### Autenticación: Google + sesión propia

{{include:backend/infrastructure/auth/google_auth_verifier.py|python}}

{{include:backend/infrastructure/auth/session_manager.py|python}}

---

## 4.4 Capa `presentation/` — FastAPI, WebSocket y Composition Root

### Composition Root

{{include:backend/presentation/container.py|python}}

### Middleware de autenticación

{{include:backend/presentation/api/dependencies.py|python}}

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

{{include:backend/presentation/api/routers/auth.py|python}}

{{include:backend/presentation/api/routers/telemetry.py|python}}

{{include:backend/presentation/api/routers/appliances.py|python}}

{{include:backend/presentation/api/routers/settings.py|python}}

### WebSocket

**Eventos que viajan por `/ws`:**

| `type` | Cuándo | Campos |
| :--- | :--- | :--- |
| `device_status` | Al conectar y cuando el Arduino se conecta/desconecta | `connected`, `fw`, `board`, `ir`, `port` |
| `telemetry` | Cada lectura | `source`, `timestamp`, `co2`, `temp`, `hum`, `rssi`, `air_quality` |
| `alert` | Cambio de nivel de CO₂ | `level`, `previous`, `co2` |
| `ir_learning` | Progreso del wizard | `status` (`listening`/`captured`/`failed`), `hex` (al capturar), `code`/`detail` (al fallar) |
| `command_sent` | Alguien (o una regla) usó un botón | `appliance_id`, `command_id`, `command_name`, `origin`, `at` |

{{include:backend/presentation/websockets/connection_hub.py|python}}

{{include:backend/presentation/websockets/routes.py|python}}

### `main.py`

{{include:backend/presentation/main.py|python}}

### Probarlo

```bash
cd backend
cp .env.example .env          # completá ALLOWED_EMAILS, SESSION_SECRET y, para empezar, SERIAL_PORT=simulator
uvicorn presentation.main:app --reload --port 8000
# Documentación interactiva de la API: http://127.0.0.1:8000/docs
```

{{include:backend/.env.example|bash}}

---

## 4.5 Pruebas unitarias con *mocks* de los puertos

Acá se cobra la inversión de la Fase 3: **ningún test necesita el Arduino, SQLite ni Internet**.

### Los dobles de prueba

{{include:backend/tests/fakes.py|python}}

### Test 1 — `EvaluateCO2Alerts`

{{include:backend/tests/test_evaluate_co2_alerts.py|python}}

### Test 2 — `EvaluateClimateAutomation`

{{include:backend/tests/test_evaluate_climate_automation.py|python}}

### Bonus — el adaptador contra un "Arduino virtual" y la API completa

{{include:backend/tests/test_arduino_serial_adapter.py|python}}

{{include:backend/tests/test_api_integration.py|python}}

{{include:backend/pyproject.toml|toml}}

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

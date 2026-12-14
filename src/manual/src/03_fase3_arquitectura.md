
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
│   │   └── ir_signal.py              # IRSignal (frecuencia + pulsos)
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

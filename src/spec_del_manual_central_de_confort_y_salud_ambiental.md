# SPEC PARA GENERACIÓN DE MANUAL: Central de Confort y Salud Ambiental (Arduino + Clean Architecture)

Este documento define las instrucciones, restricciones técnicas, arquitectura y estructura obligatoria para que un agente redacte el **manual completo de ingeniería y desarrollo** del proyecto.

---

## 1. Contexto, Audiencia y Tono

* **Rol del agente redactor:** Ingeniero de Sistemas Embebidos y Arquitecto de Software Senior con vocación docente.
* **Perfil del lector final:** Persona con sólida base técnica, experiencia previa con Arduino, programación y redes LoRa. Construirá el sistema en un departamento para uso cotidiano.
* **Tono y enfoque ("Profesional pero lúdico"):**
  * Rigor técnico real (buenas prácticas, arquitectura limpia, cálculos eléctricos correctos, protección de equipos).
  * Estilo cercano, motivador y disfrutable: evitar la aridez de un *datasheet* puro y también el tono infantil de un tutorial básico.
  * Incluir en cada etapa bloques breves de **"Hito desbloqueado"** (validación práctica), **"Nota de ingeniería"** (el *por qué* técnico de una decisión) y **"Desafío opcional"** (ideas para expandir el proyecto si el lector quiere ir más allá).

---

## 2. Restricciones Técnicas No Negociables

El manual generado **debe** respetar estrictamente estas definiciones:

1. **100% Ecosistema Arduino:** Utilizar únicamente placas **Arduino puras** (Uno, Nano o Mega). **Queda prohibido usar ESP32, ESP8266 o placas con Wi-Fi integrado.**
2. **Comunicación Arduino ↔ Servidor:** La arquitectura principal conecta el Arduino a la PC/servidor local mediante **USB (Puerto Serie)** (documentando como alternativa opcional el módulo **Ethernet W5500**). Si el aire acondicionado está en otra habitación, se debe documentar el patrón de **puente LoRa** (915 MHz) aprovechando los módulos que el lector ya posee.
3. **Hardware obligatorio:**
   * **SCD40:** Sensor de CO₂ NDIR real + temperatura y humedad (interfaz I2C, compatible con 2.4V–5.5V).
   * **KY-022 (HX1838):** Receptor infrarrojo de 38 kHz para captura/clonación de controles remotos.
   * **KY-005 (o LED IR 940 nm):** Emisor infrarrojo. El manual **debe** incluir una etapa amplificadora con transistor NPN (ej. BC547 o 2N2222) y resistencia limitadora para lograr alcance real en una habitación, explicando por qué conectarlo directo al pin del Arduino resulta insuficiente.
4. **Separación de responsabilidades:** Los celulares del usuario **nunca** se conectan directo al Arduino; siempre interactúan con la aplicación web central.
5. **Seguridad y cuidado del hogar:** Incluir reglas de **histéresis y tiempo mínimo entre ciclos** (*anti-short-cycling*) para no dañar el compresor del aire acondicionado, y pautas de acceso remoto seguro sin abrir puertos inseguros en el router.

---

## 3. Planificación Obligatoria del Manual (Estructura por Fases)

El manual debe seguir una progresión incremental pensada para desarrollarse a lo largo de varios meses, garantizando resultados visibles al final de cada fase.

### Sección 0: Visión General y Hoja de Ruta
* Descripción del sistema terminado y valor cotidiano para la pareja.
* Mapa de fases con objetivos claros y dependencias entre etapas.
* Diagrama de arquitectura de alto nivel (en sintaxis **Mermaid**): `[Sensores + Arduino (+ LoRa opcional)] --(USB Serial)--> [Backend Python] <--> [Base de Datos] <--> [Frontend Web / Celulares]`.

---

### Fase 1: Armado y Documentación del Hardware
El agente debe redactar una guía completa de electrónica que contenga:

1. **Lista de Materiales (BOM):** Componentes principales, componentes pasivos necesarios (resistencias, transistor NPN, cables Dupont, protoboard/placa perforada) y notas sobre qué revisar al comprarlos.
2. **Ficha técnica resumida de cada módulo:** Voltaje de operación, protocolo (I2C, digital, PWM/IR), consumo típico y precauciones de cableado (por ejemplo, distancia máxima recomendada para I2C y ubicación física del SCD40 lejos de corrientes directas del aire acondicionado).
3. **Diagramas de circuito y cableado:**
   * Generar **tablas estrictas pin-a-pin** (Pin del módulo → Componente intermedio → Pin del Arduino Uno/Nano/Mega) para evitar cualquier ambigüedad.
   * Generar diagramas esquemáticos claros en **Mermaid** (flujo de conexiones y etapa de potencia del emisor IR con transistor).
   * Explicar paso a paso el circuito de la etapa de potencia del emisor IR (pin digital → resistencia de base → base del transistor NPN; emisor a GND; colector → LED IR + resistencia limitadora → 5V).
4. **Integración opcional con nodos LoRa existentes:** Explicar brevemente cómo el Arduino principal puede recibir lecturas de temperatura de otros ambientes vía LoRa y reenviarlas al servidor por el mismo canal serie.

---

### Fase 2: Firmware Base y Aplicación de Consola (MVP)
Antes de construir la web, el lector debe validar todo el hardware de forma simple y rápida.

1. **Protocolo de comunicación Serial (Contrato de Mensajes):**
   * Definir un protocolo liviano, legible y extensible basado en líneas JSON (NDJSON) sobre puerto serie (ej. 115200 baudios).
   * Documentar ejemplos exactos de mensajes:
     * *Arduino → PC:* Telemetría periódica (`{"type":"telemetry","co2":620,"temp":23.4,"hum":48.2}`), captura IR (`{"type":"ir_captured","protocol":"RAW","data":[...]}`), confirmaciones (`ACK`/`ERR`).
     * *PC → Arduino:* Activar modo aprendizaje IR (`{"cmd":"ir_learn_start"}`), emitir señal (`{"cmd":"ir_send","data":[...]}`).
2. **Firmware en Arduino (C++):**
   * Librerías recomendadas (ej. `Sensirion I2C SCD4x` y `IRremote`) con advertencia sobre el uso de memoria RAM en Arduino Uno/Nano al capturar tramas largas de aires acondicionados (sugerir compresión/uso de `Arduino Mega` si las tramas RAW superan el límite de SRAM).
   * Código completo, modular y comentado.
3. **Aplicación de Consola en Python (CLI):**
   * Script simple en Python (`pyserial`) con menú interactivo en terminal para:
     1. Ver lecturas en vivo de CO₂, temperatura y humedad.
     2. Grabar un botón de un control remoto físico y guardarlo en un JSON local.
     3. Re-emitir ese comando y comprobar que el aire acondicionado responde.
   * **Hito de validación:** Checklist para confirmar que el hardware y las tramas IR funcionan antes de pasar a Fase 3.

---

### Fase 3: Arquitectura de Software (Clean Architecture)
El agente debe diseñar y explicar la arquitectura antes de escribir el código de la aplicación web.

1. **Principios aplicados:** Regla de dependencia (el dominio no conoce FastAPI, SQLite ni `pyserial`), inversión de dependencias (Puertos y Adaptadores) y por qué esto permite cambiar mañana el puerto serie por Ethernet/MQTT o cambiar SQLite por PostgreSQL sin tocar la lógica de negocio.
2. **Diagrama de capas (Mermaid)** mostrando el flujo de datos desde los adaptadores externos hacia los casos de uso y entidades.
3. **Árbol de directorios completo** para ambos repositorios/carpetas (`/backend` y `/frontend`).

---

### Fase 4: Paso a Paso del Backend en Python (Clean Architecture)
Stack recomendado: **Python 3.11+**, **FastAPI**, **Pydantic**, **SQLite** (con SQLAlchemy o repositorio puro para simplicidad de despliegue local), **WebSockets** (o SSE) para telemetría en vivo, y **APScheduler / asyncio** para tareas en segundo plano.

El manual debe guiar la creación capa por capa:

```text
backend/
├── domain/
│   ├── entities/          # SensorReading, Appliance, RemoteCommand, AlertRule, ClimateRule
│   ├── value_objects/     # CO2Level, TemperatureRange, IRSignal
│   └── ports/             # Interfaces abstractas (ISerialGateway, IRepository, INotifier)
├── application/
│   ├── use_cases/         # ProcessTelemetry, StartIRLearning, SendIRCommand,
│   │                      # EvaluateCO2Alerts, EvaluateClimateAutomation
│   └── dto/               # Objetos de transferencia entre capas
├── infrastructure/
│   ├── hardware/          # ArduinoSerialAdapter (manejo de reconexión y colas)
│   ├── persistence/       # SQLite repositories (telemetría histórica y configuración)
│   ├── notifications/     # TelegramNotifierAdapter (y/o Email/WebPush)
│   └── config/            # Variables de entorno y configuración
└── presentation/
    ├── api/               # Endpoints REST (FastAPI routers)
    ├── websockets/        # Stream en tiempo real al frontend
    └── main.py            # Composition Root (inyección de dependencias)
```

**Requerimientos funcionales obligatorios a implementar en el Backend:**
* **Seteo de Control Remoto (IR Learning):** Flujo asíncrono donde el usuario inicia "modo aprendizaje" desde la web, presiona el botón en su control físico, el backend recibe la trama del Arduino, permite probarla y guardarla asociada a un electrodoméstico (ej. *"Aire Living" → "Frío 24°C"*).
* **Uso a distancia de electrodomésticos:** Endpoint y caso de uso para disparar cualquier comando guardado y registrar el último estado conocido.
* **Sistema de Notificaciones de CO₂ configurables:**
  * Umbrales editables desde la web (ej. Advertencia: 1000 ppm, Crítico: 1400 ppm).
  * **Histéresis y Cooldown:** Evitar bombardeo de alertas si el valor oscila entre 999 y 1001 ppm (ej. no volver a avisar hasta que baje de 850 ppm o pasen 30 minutos).
  * Integración práctica con **Bot de Telegram** (gratuita, rápida e ideal para avisar a ambos celulares).
* **Automatización de Clima (Verano / Invierno):** Reglas configurables con temperatura objetivo, banda muerta (*deadband*) y tiempo mínimo de espera entre encendidos/apagados.
* **Pruebas unitarias:** Al menos 2 ejemplos de tests en `pytest` sobre los Casos de Uso usando *mocks* de los puertos (demostrando la ventaja real de Clean Architecture sin necesitar el Arduino conectado).

---

### Fase 5: Paso a Paso del Frontend Web (Clean Architecture)
El agente debe elegir **un único framework** —**React (con TypeScript + Vite)** o **Angular (standalone components)**— y justificar brevemente la elección en la introducción de la fase (priorizando claridad para alguien que programa por hobby). Debe mantener una arquitectura limpia y desacoplada:

```text
frontend/src/
├── domain/                # Modelos de negocio e interfaces de repositorios
├── application/           # Casos de uso / servicios de estado del cliente
├── infrastructure/        # Clientes HTTP (fetch/axios) y WebSocket adapters
└── presentation/
    ├── pages/             # Dashboard, RemoteControl, IRSetupWizard, Settings
    ├── components/        # Tarjetas de métricas, gráficos históricos, botones táctiles
    └── styles/            # Diseño responsive mobile-first (PWA)
```

**Pantallas y experiencia de usuario (UX) obligatorias:**
1. **Dashboard Principal (pensado para el uso diario de ambos):**
   * Semáforo visual claro de calidad del aire (Verde / Amarillo / Rojo según ppm de CO₂) con texto humano (*"Aire óptimo"*, *"Conviene ventilar 5 minutos"*).
   * Temperatura y humedad actuales (incluyendo nodos LoRa si existen) + gráficos históricos (24 hs / 7 días).
2. **Control Remoto Universal:** Botonera limpia y grande (amigable para el celular) agrupada por ambiente/electrodoméstico (Encender, Apagar, Frío 24°, Calor 22°, etc.).
3. **Asistente de "Seteo de Control Remoto" (Wizard):**
   * Paso 1: Crear electrodoméstico (nombre, ambiente).
   * Paso 2: Nombrar el botón (ej. "Modo Noche").
   * Paso 3: Pulsar "Escuchar" → la pantalla indica *"Apuntá el control al sensor y presioná el botón"* → feedback visual de captura exitosa → botón *"Probar señal ahora"* → Guardar.
4. **Panel de Configuración y Alertas:**
   * Sliders o campos numéricos para umbrales de CO₂, cooldown de notificaciones, configuración del chat de Telegram y reglas de automatización Verano/Invierno.
5. **Enfoque PWA (Progressive Web App):** Instrucciones para agregar el *manifest* básico para que un usario sin conocimiento pueda fijar la web como ícono en la pantalla de inicio del celular.

---

### Fase 6: Despliegue, Seguridad y Mantenimiento a Largo Plazo
* **Acceso remoto seguro desde la calle:** Explicar cómo acceder al servidor hogareño desde los celulares sin abrir puertos en el router (recomendando **Tailscale** o **Cloudflare Tunnel** como alternativas gratuitas y seguras).
* **Operación 24/7:** Cómo correr el backend como servicio del sistema (Windows Service / `systemd` en Linux o Raspberry Pi si en el futuro migra la PC) y respaldo automático del archivo SQLite.
* **Mantenimiento del hardware:** Calibración automática del SCD40 (explicar brevemente el mecanismo ASC de Sensirion y por qué el sensor necesita ver aire fresco ~400 ppm periódicamente) y consejos para armar un gabinete ventilado y estético para el living.
* **Seguridad de la aplicacion:** Usar login con proovedores externos como por ejemplo google que 

---

## 4. Directrices de Calidad y Criterios de Aceptación para el Agente

Al generar el manual a partir de este spec, el agente debe cumplir con:

* **Cero código truncado en partes críticas:** No usar comentarios tipo `// TODO: implementar lógica aquí` en el protocolo Serial, los casos de uso principales ni el wizard de captura IR.
* **Consistencia de contratos:** Los nombres de campos JSON emitidos por el Arduino en Fase 2 deben coincidir exactamente con los que parsea el `ArduinoSerialAdapter` en Fase 4 y los DTOs del Frontend en Fase 5.
* **Verificación eléctrica:** Cada conexión entre módulos debe indicar voltaje y masa común (`GND`).
* **Autocontenido y navegable:** Usar índices claros, tablas comparativas, bloques de código etiquetados por lenguaje (`cpp`, `python`, `typescript`, `json`, `mermaid`) y una checklist de pruebas al cierre de cada fase.
* **Diseño del Manual:** NO se debe escatimar en imagenes, diagramas, mockups de la UI y una explicacion didactica de por que se hace de esa forma para que la persona comprenda los conceptos utilizados.

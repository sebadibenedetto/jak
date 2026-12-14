# PLAN DE IMPLEMENTACIÓN: Generación del Manual "Central de Confort y Salud Ambiental"

Este plan define la hoja de ruta técnica, editorial y de verificación para generar el manual completo basado en el documento `spec_del_manual_central_de_confort_y_salud_ambiental.md`. Está diseñado para ejecutarse en bloques secuenciales que garanticen profundidad técnica, consistencia de contratos entre capas y cero código truncado.

---

## 1. Decisiones Técnicas Base (Paso 0)

Antes de iniciar la redacción del manual, se fijan las siguientes definiciones para mantener coherencia de extremo a extremo:

1. **Restricción estricta de hardware:** 100% ecosistema **Arduino puro** (Uno, Nano o Mega). Queda excluido cualquier uso de ESP32, ESP8266 o placas con Wi-Fi integrado.
2. **Comunicación con el servidor:** Canal principal vía **USB (Puerto Serie a 115200 baudios)** con protocolo NDJSON. Se documentan como extensiones opcionales el módulo **Ethernet W5500** y el patrón de **puente LoRa (915 MHz)** para ambientes distantes.
3. **Framework de Frontend:** **React + TypeScript + Vite**, estructurado bajo Clean Architecture y configurado como PWA (*Progressive Web App*).
4. **Seguridad y Autenticación:** Inicio de sesión con proveedor externo **Google OAuth 2.0 (OIDC)** validado en el backend mediante lista blanca de correos autorizados (`ALLOWED_EMAILS`), emitiendo una sesión segura (`HttpOnly` cookie o JWT).
5. **Estándar visual y didáctico:** Cada fase incorporará diagramas **Mermaid**, tablas estrictas de cableado o contratos, **mockups visuales de UI** (en Fase 5) y los bloques editoriales obligatorios:
   * **Nota de ingeniería** (explicación del *por qué* técnico).
   * **Hito desbloqueado** (validación práctica del logro).
   * **Desafío opcional** (ideas de expansión).
   * **Checklist de pruebas** al cierre de cada fase.

---

## 2. Arquitectura de Producción en 4 Bloques

Para evitar que el documento pierda rigor o abrevie código en secciones críticas, la generación del manual se divide en **4 bloques ejecutables**.

### Bloque 1: Fundamentos, Electrónica y MVP de Consola
*Cubre: Sección 0, Fase 1 y Fase 2 del Spec.*

#### 1.1 Sección 0 — Visión General y Hoja de Ruta
* Presentar el propósito cotidiano del sistema y la progresión de varios meses.
* Incluir el **Diagrama Mermaid de Arquitectura Global**: `[Sensores + Arduino (+ LoRa opcional)] --(USB Serial)--> [Backend Python] <--> [Base de Datos] <--> [Frontend Web / Celulares]`.
* Definir el mapa de fases y sus dependencias.

#### 1.2 Fase 1 — Armado y Documentación del Hardware
* **Lista de Materiales (BOM):** Detallar SCD40, KY-022 (HX1838), KY-005 (o LED IR 940 nm), transistor NPN (BC547 o 2N2222), resistencias de base y limitadora, cables Dupont y protoboard/placa perforada.
* **Fichas técnicas resumidas:** Voltaje, protocolo (I2C, digital, PWM/IR), consumo típico, distancia máxima de bus I2C y recomendaciones de ubicación física del SCD40 (lejos del flujo directo del aire acondicionado).
* **Diagramas y tablas de cableado:**
  * Tablas estrictas pin-a-pin para **Arduino Uno / Nano / Mega** indicando siempre voltaje y masa común (`GND`).
  * Diagrama esquemático en **Mermaid** de las conexiones generales y de la **etapa amplificadora con transistor NPN** para el emisor IR.
  * Explicación didáctica del cálculo de resistencias y por qué no conectar el LED IR directo al pin del Arduino.
* **Integración opcional con LoRa (915 MHz):** Explicar cómo el Arduino principal recibe telemetría de nodos LoRa existentes y la reenvía al servidor por el mismo canal serie.

#### 1.3 Fase 2 — Firmware Base y Aplicación de Consola (MVP)
* **Contrato de Mensajes Serial (NDJSON):** Definir el esquema exacto que será la fuente única de verdad para el resto del manual:
  * `telemetry`: `{"type":"telemetry","co2":620,"temp":23.4,"hum":48.2}`
  * `ir_captured`: `{"type":"ir_captured","protocol":"RAW","data":[...]}`
  * `ACK` / `ERR`
  * Comandos PC → Arduino: `{"cmd":"ir_learn_start"}`, `{"cmd":"ir_send","data":[...]}`
* **Diagrama de secuencia (Mermaid):** Flujo completo de telemetría, aprendizaje IR y envío de señal.
* **Firmware en Arduino (C++):** Código completo y comentado usando `Sensirion I2C SCD4x` e `IRremote`, con nota de ingeniería sobre límites de SRAM en Uno/Nano vs. uso de Arduino Mega para tramas RAW largas de aires acondicionados.
* **Aplicación de Consola en Python (CLI):** Script completo con `pyserial` y menú interactivo (leer sensores en vivo, grabar botón en JSON local, re-emitir señal para probar el aire acondicionado).
* **Cierre de Bloque 1:** Checklist de validación de hardware y tramas IR.

---

### Bloque 2: Clean Architecture y Backend en Python
*Cubre: Fase 3 y Fase 4 del Spec.*

#### 2.1 Fase 3 — Arquitectura de Software (Clean Architecture)
* Explicar de forma didáctica la **Regla de Dependencia** y **Puertos y Adaptadores** (por qué el dominio no conoce FastAPI, SQLite ni `pyserial`, y cómo esto permite migrar a Ethernet/MQTT o PostgreSQL sin tocar la lógica de negocio).
* **Diagrama de capas (Mermaid)** mostrando el flujo desde adaptadores externos hacia casos de uso y entidades.
* **Árbol de directorios completo** de `/backend` y `/frontend`.

#### 2.2 Fase 4 — Backend en Python (Paso a Paso)
Stack: **Python 3.11+**, **FastAPI**, **Pydantic**, **SQLite**, **WebSockets**, **asyncio / APScheduler**.

Construcción estricta de adentro hacia afuera:
1. **Capa `domain/`:**
   * `entities/`: `SensorReading`, `Appliance`, `RemoteCommand`, `AlertRule`, `ClimateRule`.
   * `value_objects/`: `CO2Level`, `TemperatureRange`, `IRSignal`.
   * `ports/`: Interfaces abstractas (`ISerialGateway`, `IRepository`, `INotifier`, `IAuthVerifier`).
2. **Capa `application/`:**
   * `use_cases/`: `ProcessTelemetry`, `StartIRLearning`, `SendIRCommand`, `EvaluateCO2Alerts`, `EvaluateClimateAutomation`.
   * `dto/`: Objetos de transferencia alineados 1:1 con el contrato NDJSON.
   * **Diagrama de estados (Mermaid)** de las alertas de CO₂ con **histéresis y cooldown** (ej. advertencia 1000 ppm, crítico 1400 ppm, reset en 850 ppm o cooldown de 30 min).
   * **Lógica de protección de compresor (*anti-short-cycling*):** Banda muerta (*deadband*) y tiempo mínimo entre ciclos de encendido/apagado.
3. **Capa `infrastructure/`:**
   * `hardware/`: `ArduinoSerialAdapter` con reconexión automática y manejo de colas.
   * `persistence/`: Repositorios SQLite para historial de telemetría, electrodomésticos y reglas.
   * `notifications/`: `TelegramNotifierAdapter` con guía rápida para crear el bot.
   * `auth/`: Adaptador de validación de `id_token` de Google OAuth + verificación contra `ALLOWED_EMAILS`.
   * `config/`: Gestión de variables de entorno (`.env`).
4. **Capa `presentation/`:**
   * `api/`: Routers REST en FastAPI protegidos por middleware de autenticación.
   * `websockets/`: Stream en tiempo real hacia el frontend.
   * `main.py`: *Composition Root* (inyección de dependencias).
5. **Pruebas Unitarias (`pytest`):** Al menos 2 tests completos sobre Casos de Uso (`EvaluateCO2Alerts` y `EvaluateClimateAutomation`) usando *mocks* de los puertos sin hardware conectado.

---

### Bloque 3: Frontend Web (Clean Architecture + PWA)
*Cubre: Fase 5 del Spec.*

#### 3.1 Estructura y Justificación
* Breve justificación didáctica de la elección de **React + TypeScript + Vite**.
* Implementación de carpetas: `domain/`, `application/`, `infrastructure/` (clientes HTTP y WebSocket) y `presentation/`.

#### 3.2 Diseño Visual (Mockups) e Implementación de Pantallas
Antes del código de cada vista, incluir un **mockup visual claro** (wireframe estructurado para móvil y escritorio) y la explicación de las decisiones de UX:
1. **Pantalla de Login:** Botón "Continuar con Google" limpio y manejo de acceso denegado para correos no autorizados.
2. **Dashboard Principal:** Semáforo visual de CO₂ (Verde / Amarillo / Rojo) con mensajes humanos, lecturas actuales de temperatura/humedad (incluyendo nodos LoRa) y gráficos históricos (24 hs / 7 días).
3. **Control Remoto Universal:** Botonera táctil grande agrupada por ambiente/electrodoméstico.
4. **Asistente de Seteo de Control Remoto (Wizard en 3 pasos):**
   * Paso 1: Crear electrodoméstico y ambiente.
   * Paso 2: Nombrar el botón.
   * Paso 3: Pulsar "Escuchar" → feedback en vivo vía WebSocket → botón "Probar señal ahora" → Guardar.
5. **Panel de Configuración y Alertas:** Controles para umbrales de CO₂, cooldown, Telegram y reglas de automatización Verano/Invierno.

#### 3.3 Configuración PWA
* Creación de `manifest.json`, íconos y guía paso a paso (con referencia visual) para que cualquier usuario sin conocimientos técnicos fije la app en la pantalla de inicio de Android o iOS.

---

### Bloque 4: Despliegue, Seguridad, Mantenimiento y Auditoría Final
*Cubre: Fase 6 y Directrices de Calidad del Spec.*

#### 4.1 Fase 6 — Producción y Seguridad
* **Seguridad de la aplicación (Google OAuth 2.0):**
  * Diagrama de secuencia (Mermaid) del flujo de autenticación (Frontend → Google → Backend → Allowlist → Sesión).
  * Guía paso a paso para crear el proyecto y las credenciales OAuth en **Google Cloud Console** y configurar `GOOGLE_CLIENT_ID` y `ALLOWED_EMAILS`.
* **Acceso remoto seguro sin abrir puertos:** Comparativa y guía práctica para **Tailscale** y **Cloudflare Tunnel**.
* **Operación 24/7:** Configuración del backend como servicio (`systemd` en Linux / Windows Service) y script automatizado de respaldo de SQLite.
* **Mantenimiento del hardware:** Explicación del mecanismo **ASC (Automatic Self-Calibration)** del SCD40 (necesidad de exposición periódica a aire fresco ~400 ppm) y pautas para diseñar un gabinete ventilado y estético.

#### 4.2 Auditoría Integral de Calidad (Checklist Final)
Antes de dar por terminado el manual, verificar:
* [ ] **Cero código truncado:** Ningún `// TODO` ni `...` en el protocolo Serial, firmware, casos de uso, adaptadores ni wizard IR.
* [ ] **Consistencia de contratos:** Los nombres de campos JSON coinciden exactamente entre C++ (Fase 2), Python (Fase 4) y TypeScript (Fase 5).
* [ ] **Verificación eléctrica:** Todas las conexiones indican voltaje y masa común (`GND`).
* [ ] **Cumplimiento de restricciones:** 0 menciones a ESP32/ESP8266 como solución; 100% Arduino.
* [ ] **Riqueza visual y didáctica:** Todos los diagramas Mermaid compilan sin errores de sintaxis, existen mockups para todas las pantallas y cada fase incluye *Nota de ingeniería*, *Hito desbloqueado*, *Desafío opcional* y *Checklist de pruebas*.

---

## 3. Matriz de Trazabilidad (Spec vs. Plan)

| Requisito del Spec | Bloque donde se resuelve | Verificación concreta |
| :--- | :--- | :--- |
| 100% Arduino (sin ESP32/ESP8266) | Bloques 1, 2 y 4 | Revisión en BOM, firmware y diagramas. |
| Etapa amplificadora IR con transistor NPN | Bloque 1 (Fase 1) | Esquema Mermaid + tabla pin-a-pin + cálculo. |
| Consola Python MVP previa a la web | Bloque 1 (Fase 2) | Script `pyserial` completo con menú interactivo. |
| Clean Architecture en Backend y Frontend | Bloques 2 y 3 | Dominio sin dependencias externas + tests con mocks. |
| Seteo IR, Control a distancia y Alertas CO₂ | Bloques 2 y 3 | Casos de uso + Wizard 3 pasos + Histéresis/Telegram. |
| Login con proveedor externo (Google) | Bloques 2, 3 y 4 | Flujo OAuth 2.0 + Allowlist + Guía Google Cloud. |
| Diagramas, mockups y tono didáctico/lúdico | Todos los bloques | Mermaid + wireframes UI + bloques editoriales por fase. |
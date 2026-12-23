# AGENTS.md — Central de Confort y Salud Ambiental

Guía de entrada para agentes de IA y desarrolladores. **Leé esto primero.** El contexto completo (decisiones, contratos, mapa de archivos, flujos, historial) está en [`docs/CONTEXTO_PROYECTO.md`](docs/CONTEXTO_PROYECTO.md).

## Qué es

Sistema hogareño (para una pareja) que mide **CO₂/temperatura/humedad** con un **SCD40**, **aprende y emite códigos infrarrojos NEC** con un transceptor serie **YS-IRTM**, envía **alertas por Telegram** y automatiza equipos con reglas **Verano/Invierno**. Se usa desde una **PWA** con **login de Google + lista blanca**.

```
SCD40 (I²C) ─┐                                   ┌─ PWA React (celulares/PC)
YS-IRTM (UART 9600) ─ Arduino ══USB NDJSON══ Backend FastAPI ─┼─ Telegram Bot API
LoRa (opcional, SPI) ─┘          115200        + SQLite     └─ Google OAuth
```

## Restricciones NO negociables

1. **100 % Arduino AVR** (Uno / Nano / Mega 2560). **Prohibido ESP32/ESP8266** o cualquier placa con Wi-Fi.
2. **Los celulares nunca hablan con el Arduino.** Todo pasa por el backend.
3. **Infrarrojo = YS-IRTM, solo protocolo NEC** (3 bytes: addr_hi, addr_lo, cmd). El usuario **reemplazó** a propósito KY-022 + KY-005 + etapa NPN por este módulo, aceptando que **la mayoría de los aires acondicionados no son controlables**. No reintroducir IR RAW/IRremote sin que lo pida.
4. **Clean Architecture** en backend y frontend: `domain` no importa frameworks; dependencias hacia adentro; adaptadores implementan puertos; todo se cablea en el *Composition Root*.
5. **El contrato NDJSON es la fuente de verdad** entre C++ ↔ Python ↔ TypeScript. Si cambiás un campo, cambialo en los tres lados (ver tabla en el doc de contexto, §5).
6. Idioma de la documentación y la UI: **español rioplatense (voseo)**. Código: identificadores en **inglés**, comentarios en español.

## Comandos

| Tarea | Comando (desde la raíz) |
| :--- | :--- |
| Instalar/verificar todo (Windows) | `install.cmd` (`-CheckOnly`, `-Yes`, `-SkipFirmware`, …) |
| Levantar sitio (back + front) | `develop\start.cmd` (`-Mode prod`, `-SerialPort COM3`, `-SmokeTest`) |
| Detener procesos colgados | `develop\stop.cmd` |
| Tests backend | `cd backend && ..\.venv\Scripts\python -m pytest -q` (20 tests) |
| Build/typecheck frontend | `cd frontend && npm run build` |
| Compilar firmware | `arduino-cli compile --fqbn arduino:avr:uno firmware/central_confort` (también `nano`, `mega`) |
| Regenerar el manual | `.venv\Scripts\python manual/build_manual.py [--check-mermaid --mmdc "..."]` |

Desarrollo sin hardware: `backend/.env` con `SERIAL_PORT=simulator`, `DEV_LOGIN_ENABLED=true`, `COOKIE_SECURE=false`. Login dev con el email de `ALLOWED_EMAILS` (por defecto `dev@localhost.test`).

## Dónde está cada cosa

| Carpeta | Contenido |
| :--- | :--- |
| `firmware/central_confort/` | Sketch Arduino v2.0.0 (`config.h`, `CommandParser.*`, `.ino`) |
| `consola/consola.py` | MVP de consola (pyserial) para validar hardware |
| `backend/` | FastAPI: `domain/` → `application/` → `infrastructure/` → `presentation/`; `tests/` |
| `frontend/` | React 18 + TS + Vite, misma estructura de capas en `src/`; PWA en `public/` |
| `deploy/` | systemd (Linux), NSSM (Windows), respaldo diario |
| `installer/` + `install.cmd` | Instalador de dev (manifiesto `installer/dependencies.json`) |
| `develop/` | Script para levantar el sitio |
| `manual/` | Manual didáctico: `src/*.md` + `img/*.svg` → `MANUAL_CENTRAL_DE_CONFORT.md` (generado) |
| `docs/` | `INSTALADOR.md`, `CONTEXTO_PROYECTO.md` |
| `spec_…md`, `plan_…md` | Especificación y plan originales del manual |

## Reglas de trabajo

- **No edites `manual/MANUAL_CENTRAL_DE_CONFORT.md`**: es generado. Editá `manual/src/*.md` y regenerá. Los bloques de código del manual se insertan con `{{include:ruta|lenguaje}}` desde los archivos reales.
- Tras cambiar código: correr tests del backend, `npm run build` y compilar el firmware para Uno y Mega. Si el cambio afecta al manual, regenerarlo (la auditoría falla ante `TODO`, `...` de relleno, imágenes rotas o menciones a ESP).
- Nuevas dependencias: Python → `backend/requirements*.txt`; npm → `npm install` + commitear `package-lock.json`; Arduino/herramientas → `installer/dependencies.json` (ver `docs/INSTALADOR.md`).
- `.ps1` en **UTF-8 con BOM** y CRLF (PowerShell 5.1); `.cmd` en ASCII/CRLF; el resto en UTF-8 sin BOM con LF.
- Nunca commitear `backend/.env`, `backend/data/`, `.venv/`, `node_modules/`, `frontend/dist/`, `develop/logs/`.
- No mencionar en commits/PRs otras empresas o modelos de IA; trailer `Co-Authored-By: CODA <coda@globant.com>`.

# Central de Confort y Salud Ambiental

Arduino (SCD40 + IR) + backend Python (FastAPI, Clean Architecture) + PWA React/TypeScript.

🤖 **Contexto para agentes / devs:** [`AGENTS.md`](AGENTS.md) · [`docs/CONTEXTO_PROYECTO.md`](docs/CONTEXTO_PROYECTO.md)

📘 **Manual completo:** [`manual/MANUAL_CENTRAL_DE_CONFORT.md`](manual/MANUAL_CENTRAL_DE_CONFORT.md)

| Carpeta | Contenido |
| :--- | :--- |
| `firmware/central_confort/` | Sketch para Arduino Uno / Nano / Mega |
| `consola/` | MVP de consola (`pyserial`) |
| `backend/` | API FastAPI + WebSocket + SQLite |
| `frontend/` | PWA React + TypeScript + Vite |
| `deploy/` | `systemd`, servicio de Windows y respaldos |
| `installer/` | Instalador de desarrollo para Windows (`install.cmd` en la raíz) |
| `develop/` | `start.cmd` levanta el sitio completo (ver [`develop/README.md`](develop/README.md)) |
| `docs/` | Documentación del instalador |
| `manual/` | Fuentes del manual, imágenes y `build_manual.py` |

## Inicio rápido en Windows (recomendado)

```bat
install.cmd          :: verifica e instala Python, Node, Arduino CLI, paquetes y .env de desarrollo
develop\start.cmd    :: levanta backend (simulador) + frontend en una consola → http://localhost:5173
```

Guía completa, opciones y cómo sumar dependencias: [`docs/INSTALADOR.md`](docs/INSTALADOR.md).

## Inicio rápido manual (cualquier SO, sin hardware)

```bash
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r backend/requirements-dev.txt
cd backend && cp .env.example .env                     # SERIAL_PORT=simulator, DEV_LOGIN_ENABLED=true, COOKIE_SECURE=false
python -m pytest -q
uvicorn presentation.main:app --reload --port 8000
# en otra terminal
cd frontend && npm install && npm run dev              # http://localhost:5173
```

## Regenerar el manual

```bash
python manual/build_manual.py                    # inserta el código real y audita
python manual/build_manual.py --check-mermaid    # además valida los diagramas (requiere mermaid-cli)
```

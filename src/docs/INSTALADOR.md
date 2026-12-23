# Instalador de desarrollo — Central de Confort

Guía para levantar el proyecto en una PC de desarrollo en pocos minutos, y para mantener el instalador cuando el proyecto suma dependencias.

---

## 1. Uso rápido

**Requisitos:** Windows 10 (1809+) u 11 de 64 bits, con **winget** (viene con Windows 11; en Windows 10, instalá "Instalador de aplicación" desde Microsoft Store) y conexión a Internet.

```bat
:: Desde la carpeta raíz del repositorio
install.cmd
```

También funciona con **doble clic** en `install.cmd`. Al terminar:

```bat
installer\run.cmd
```

Se abren dos ventanas (backend y frontend) y el navegador en `http://localhost:5173`. Para entrar, usá el **login de desarrollo** con el email `dev@localhost.test`. El backend arranca con el **simulador**, así que no hace falta tener el Arduino conectado.

| URL | Qué es |
| :--- | :--- |
| http://localhost:5173 | App (Vite, recarga en caliente) |
| http://127.0.0.1:8000/docs | API interactiva (Swagger) |
| http://127.0.0.1:8000/api/health | Prueba de vida del backend |

---

## 2. Qué hace el instalador

```mermaid
flowchart TD
    A["install.cmd"] --> B["installer/install.ps1<br/>lee installer/dependencies.json"]
    B --> C{"¿Cada herramienta está<br/>instalada y en versión mínima?"}
    C -- sí --> D["OK"]
    C -- no --> E["winget install (pregunta antes,<br/>salvo con -Yes)"]
    E --> D
    D --> F["Python: crea .venv + pip install -r requirements"]
    F --> G["Node: npm ci en frontend"]
    G --> H["Arduino: core AVR + librerías<br/>+ compila el firmware (Uno y Mega)"]
    H --> I["Genera backend/.env de desarrollo<br/>(solo si no existe)"]
    I --> J["Verifica: pytest + build del frontend"]
    J --> K["Resumen + install.log"]
```

| Paso | Detalle |
| :--- | :--- |
| Herramientas | **Python ≥ 3.11**, **Node.js ≥ 20** y **Arduino CLI ≥ 1.0** (obligatorias). **Git** es opcional. Si falta alguna, o es más vieja que la mínima, se instala con `winget` |
| Python | Crea `.venv` en la raíz e instala `backend/requirements-dev.txt` |
| Node | `npm ci` en `frontend/` (reproduce exactamente `package-lock.json`) |
| Arduino | Instala el core `arduino:avr` y las librerías **Sensirion I2C SCD4x** y **AltSoftSerial**. Compila el firmware para Uno y Mega |
| `.env` | Copia `backend/.env.example` → `backend/.env` con valores de desarrollo: `SERIAL_PORT=simulator`, `DEV_LOGIN_ENABLED=true`, `COOKIE_SECURE=false` y un `SESSION_SECRET` aleatorio. **Si el archivo ya existe, no lo toca** |
| Verificación | `pytest -q` y `npm run build` |

**Es idempotente:** podés correrlo todas las veces que quieras. Lo que ya está bien no se reinstala; por ejemplo, después de un `git pull`, volver a correrlo actualiza los paquetes de Python y de Node.

Todo lo que pasa queda registrado en `installer/install.log`.

---

## 3. Opciones

```bat
install.cmd [opciones]
```

| Opción | Para qué sirve |
| :--- | :--- |
| `-CheckOnly` | Solo diagnostica qué falta. **No instala nada** |
| `-Yes` | No pregunta: instala todo lo que falte (ideal para automatizar) |
| `-SkipFirmware` | No instala Arduino CLI, core ni librerías (si solo vas a tocar la web o el backend) |
| `-SkipVerify` | No corre los tests ni el build (más rápido) |
| `-IncludeOptional` | Instala también lo opcional: Git y la librería LoRa |
| `-Run` | Al terminar, levanta backend y frontend |
| `-ForceEnv` | Regenera `backend/.env` aunque exista (**pisa tus cambios**) |
| `-DevEmail correo` | Email habilitado para el login de desarrollo (por defecto `dev@localhost.test`) |

Ejemplos:

```bat
install.cmd -CheckOnly                   :: ¿qué me falta?
install.cmd -Yes -SkipFirmware -Run      :: solo web/backend, sin preguntas, y la levanta
install.cmd -ForceEnv -DevEmail yo@gmail.com
```

El código de salida es `0` si todo quedó bien y `1` si quedó algo pendiente. Sirve para usarlo en CI o en otros scripts.

---

## 4. Archivos del instalador

| Archivo | Rol |
| :--- | :--- |
| `install.cmd` | Punto de entrada (doble clic). Llama a PowerShell con `-ExecutionPolicy Bypass` solo para este script |
| `installer/install.ps1` | La lógica. **Casi nunca hace falta editarlo** |
| `installer/dependencies.json` | **El manifiesto**: qué herramientas, paquetes y librerías hacen falta. **Es lo que se edita** |
| `installer/run.cmd` / `run.ps1` | Levanta la app usando la sección `run` del manifiesto |
| `installer/install.log` | Registro de la última ejecución (ignorado por git) |

> **Codificación:** los `.ps1` están guardados en **UTF-8 con BOM**. Windows PowerShell 5.1 los necesita así para leer bien los acentos. Si los editás, mantené esa codificación (en VS Code: "Save with Encoding → UTF-8 with BOM").

---

## 5. Cómo agregar o cambiar dependencias

La regla: **primero agregá la dependencia en el lugar "natural" del proyecto, y solo si es algo que no se instala solo, agregala al manifiesto.**

| Tipo de dependencia | Dónde se declara | ¿Hay que tocar el instalador? |
| :--- | :--- | :--- |
| Paquete de **Python** del backend | `backend/requirements.txt` (o `requirements-dev.txt` si es solo para tests) | **No.** El instalador hace `pip install -r` |
| Paquete de **npm** del frontend | `cd frontend && npm install paquete` (actualiza `package.json` y `package-lock.json`) | **No.** El instalador hace `npm ci`. **Commiteá el `package-lock.json`** |
| Nuevo archivo de requirements | — | **Sí:** agregalo a `python.requirements` |
| Nuevo proyecto Node (otra carpeta con `package.json`) | — | **Sí:** agregalo a `node.projects` |
| **Librería de Arduino** | — | **Sí:** agregala a `arduino.libraries` (o `optionalLibraries`) |
| **Core de Arduino** (p. ej. otra familia de placas) | — | **Sí:** `arduino.cores` |
| **Herramienta del sistema** (un ejecutable: Docker, Go, etc.) | — | **Sí:** nuevo elemento en `tools` |
| **Variable de entorno** nueva del backend | `backend/.env.example` (con un valor de ejemplo) | Solo si en desarrollo necesita un valor distinto: agregala a `env.overrides` |
| Nuevo **chequeo** (lint, otros tests) | — | **Sí:** nuevo elemento en `verify` |

### 5.1 Agregar una herramienta del sistema

1. Buscá el ID de winget:

   ```bat
   winget search docker
   winget show --id Docker.DockerDesktop
   ```

2. Agregá un objeto en `tools` de `installer/dependencies.json`:

   ```json
   {
     "name": "Docker",
     "group": "core",
     "required": false,
     "minVersion": "24.0",
     "probes": [ { "exe": "docker", "args": ["--version"] } ],
     "fallbackPaths": [ "%ProgramFiles%\\Docker\\Docker\\resources\\bin\\docker.exe" ],
     "versionRegex": "(\\d+\\.\\d+(\\.\\d+)?)",
     "wingetId": "Docker.DockerDesktop",
     "manualUrl": "https://www.docker.com/products/docker-desktop/"
   }
   ```

| Campo | Significado |
| :--- | :--- |
| `name` | Nombre que se muestra en pantalla |
| `group` | `core`, o `firmware` (lo que se salta con `-SkipFirmware`). Podés inventar otros grupos, pero solo `firmware` tiene una opción para saltearlo |
| `required` | `true`: se instala siempre. `false`: solo con `-IncludeOptional` (si no está, aparece como aviso) |
| `minVersion` | Versión mínima aceptada (formato `mayor.menor[.parche]`) |
| `probes` | Comandos que se prueban **en orden** para detectarla. El primero que responda con una versión válida gana |
| `fallbackPaths` | Rutas donde suele quedar instalada aunque no esté en el `PATH`. Admite variables como `%ProgramFiles%` y `%LOCALAPPDATA%` |
| `versionRegex` | Expresión regular que extrae la versión de la salida del comando; el **grupo 1** debe ser el número |
| `wingetId` | ID exacto del paquete en winget |
| `manualUrl` | Página de descarga, que se muestra si winget no está disponible |

3. Probalo: `install.cmd -CheckOnly -IncludeOptional`.

> 💡 **Tip para `versionRegex`:** corré el comando de `probes` a mano y mirá qué imprime. `node --version` imprime `v24.1.0`, por eso su regex es `v?(\d+\.\d+(\.\d+)?)`. En JSON, cada `\` se escribe `\\`.

### 5.2 Agregar una librería de Arduino

1. Buscá el nombre **exacto**:

   ```bat
   arduino-cli lib search "Adafruit SSD1306"
   ```

2. Agregalo:

   ```json
   "arduino": {
     "libraries": ["Sensirion I2C SCD4x", "AltSoftSerial", "Adafruit SSD1306"]
   }
   ```

3. Si es para una función opcional del firmware (como LoRa, que se activa con `#define ENABLE_LORA`), ponelo en `optionalLibraries`.

### 5.3 Agregar un chequeo de verificación

```json
"verify": [
  { "name": "Tests del backend (pytest)", "workdir": "backend", "command": "{VENV_PYTHON}", "args": ["-m", "pytest", "-q"] },
  { "name": "Lint del backend (ruff)", "workdir": "backend", "command": "{VENV_PYTHON}", "args": ["-m", "ruff", "check", "."] }
]
```

Marcadores disponibles en `command` y `args`: `{VENV_PYTHON}` (python del entorno virtual), `{REPO}` (raíz del repositorio) y variables de entorno de Windows (`%USERPROFILE%`). Para comandos de npm usá `npm.cmd`, no `npm`.

> Si el chequeo necesita un paquete nuevo (como `ruff`), agregalo también a `backend/requirements-dev.txt`.

### 5.4 Cambiar la configuración de desarrollo (`.env`)

`env.overrides` define qué valores de `backend/.env.example` se reemplazan al generar `backend/.env`. Marcadores: `{DEV_EMAIL}` (opción `-DevEmail`) y `{RANDOM_SECRET}` (secreto aleatorio de 64 caracteres).

Si agregás una variable al backend:

1. Agregala a `backend/.env.example` con un valor de ejemplo seguro.
2. Si en desarrollo necesita otro valor, agregala a `env.overrides`.
3. Los devs que ya tienen un `.env` deben agregarla a mano o correr `install.cmd -ForceEnv`.

### 5.5 Checklist antes de commitear un cambio al instalador

- [ ] `installer/dependencies.json` es JSON válido (VS Code lo marca; o `python -m json.tool installer\dependencies.json`).
- [ ] `install.cmd -CheckOnly -IncludeOptional` reconoce la nueva dependencia.
- [ ] En una PC sin la dependencia (o una VM / Windows Sandbox), `install.cmd -Yes` la instala.
- [ ] Una segunda ejecución de `install.cmd -Yes` no reinstala nada y termina en "Todo listo".
- [ ] Actualizaste la tabla de la sección 2 de este documento si cambió lo que se instala.

---

## 6. Solución de problemas

| Síntoma | Causa | Solución |
| :--- | :--- | :--- |
| "winget no está disponible" | Windows 10 sin App Installer | Instalar "Instalador de aplicación" desde Microsoft Store, o instalar la herramienta a mano (se muestra el link) |
| "se instaló pero no aparece en el PATH" | La consola se abrió antes de instalar | Cerrá la terminal, abrí una nueva y volvé a correr `install.cmd` |
| `python` abre la Microsoft Store | Alias de ejecución de Windows | El instalador lo detecta y lo ignora. Si molesta: *Configuración → Aplicaciones → Alias de ejecución* y desactivá `python.exe` |
| Falla `npm ci` | `package-lock.json` desincronizado con `package.json` | `cd frontend && npm install` y commiteá el lock |
| winget pide permisos de administrador | Algunos paquetes se instalan para todo el equipo | Aceptá el aviso de UAC, o corré la terminal como administrador |
| Puerto 8000 o 5173 ocupado | Ya hay una instancia corriendo | Cerrá las ventanas "Central de Confort - backend/frontend" |
| Error de política de ejecución | GPO corporativa | `install.cmd` ya usa `-ExecutionPolicy Bypass`; si una GPO lo bloquea, pedí una excepción a IT |
| Antivirus bloquea `arduino-cli` | Falso positivo al descargar toolchains | Agregá una exclusión, o usá `-SkipFirmware` si no vas a tocar el firmware |

---

## 7. ¿Y en Linux o macOS?

El instalador está pensado para Windows x64. En Linux/macOS los pasos equivalentes son pocos:

```bash
# Herramientas: Python ≥ 3.11, Node ≥ 20 y (opcional) arduino-cli con el gestor de paquetes del sistema
python3 -m venv .venv && source .venv/bin/activate
pip install -r backend/requirements-dev.txt
(cd frontend && npm ci)
cp backend/.env.example backend/.env    # y ajustá SERIAL_PORT=simulator, DEV_LOGIN_ENABLED=true, COOKIE_SECURE=false
arduino-cli core install arduino:avr && arduino-cli lib install "Sensirion I2C SCD4x" "AltSoftSerial"
```

`installer/dependencies.json` sigue siendo la **lista oficial** de qué hace falta, aunque se instale a mano.

---

## 8. ¿Por qué un script y no un MSI?

Un MSI está pensado para instalar **un producto terminado** en la PC de un usuario final. Acá el objetivo es otro: preparar un **entorno de desarrollo** a partir del repositorio (toolchains, paquetes y configuración local), que además cambia con cada `git pull`. Un script tiene varias ventajas para eso:

- Es **idempotente** y se puede volver a correr para "ponerse al día".
- Se **versiona junto con el código**: el manifiesto cambia en el mismo commit que la dependencia.
- No necesita firmar ni compilar ningún paquete, y se revisa como cualquier otro archivo de texto.
- Delega las instalaciones en **winget**, que ya resuelve descargas, firmas y actualizaciones.

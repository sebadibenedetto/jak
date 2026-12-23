# develop/ — levantar el sitio en tu PC

Un solo comando levanta **backend (FastAPI) + frontend (React/Vite)**, con todo lo que necesitan.

```bat
develop\start.cmd
```

(o doble clic en `develop\start.cmd`)

## Qué hace

1. **Prepara lo que falte.** Si no están Node, el entorno `.venv`, los `node_modules` o `backend/.env`, o si cambiaron `requirements*.txt` o `package-lock.json` desde la última vez, ejecuta el instalador (`installer/install.ps1 -SkipFirmware -SkipVerify -Yes`). Si todo está al día, no hace nada y arranca en segundos.
2. **Verifica los puertos** 8000 (backend) y 5173 (frontend).
3. **Levanta los dos procesos** en segundo plano y muestra sus logs en **la misma consola**, con prefijo de color (`[back ]` y `[front]`).
4. **Espera a que ambos respondan** y abre el navegador.
5. **Q** o **Ctrl+C** detiene **los dos** (con todos sus procesos hijos). **O** vuelve a abrir el navegador.

| URL | Qué es |
| :--- | :--- |
| http://localhost:5173 | El sitio (recarga en caliente al editar el frontend) |
| http://127.0.0.1:8000/docs | API interactiva |

**Login:** botón "Entrar" del modo desarrollo con el email de `ALLOWED_EMAILS` en `backend/.env` (el instalador pone `dev@localhost.test`).
**Arduino:** por defecto usa el **simulador** (no hace falta hardware).

## Opciones

| Opción | Para qué |
| :--- | :--- |
| `-Mode prod` | Compila el frontend y lo sirve el backend en **:8000** (un solo servidor, como en producción) |
| `-SerialPort COM3` | Usar el Arduino real (o `auto` para detectarlo). No modifica `backend/.env` |
| `-Force` | Si los puertos están ocupados, detiene lo que los esté usando |
| `-NoBrowser` | No abre el navegador |
| `-SkipSetup` | No verifica dependencias (arranque más rápido) |
| `-SmokeTest` | Levanta todo, prueba login + API + página y se detiene. Sale con 0/1 (útil para CI) |

Ejemplos:

```bat
develop\start.cmd -SerialPort COM3
develop\start.cmd -Mode prod
develop\start.cmd -SmokeTest -NoBrowser
```

## Otros archivos

| Archivo | Rol |
| :--- | :--- |
| `start.cmd` / `start.ps1` | Arranque |
| `stop.cmd` / `stop.ps1` | Detiene lo que haya quedado escuchando en 8000/5173 (si una sesión se cerró mal) |
| `logs/` | Salida completa de `back` y `front` de la última ejecución (ignorado por git) |
| `.state/` | Huella de los archivos de dependencias, para saber cuándo reinstalar (ignorado por git) |

## Modos: dev vs prod

```mermaid
flowchart LR
    subgraph DEV["-Mode dev (por defecto)"]
        B1["Navegador"] --> V["Vite :5173<br/>(recarga en caliente)"]
        V -- "proxy /api y /ws" --> U1["uvicorn --reload :8000"]
    end
    subgraph PROD["-Mode prod"]
        B2["Navegador"] --> U2["uvicorn :8000<br/>API + frontend/dist"]
    end
```

En ambos modos el navegador ve **un único origen**, así que la cookie de sesión funciona igual que en producción.

## Problemas frecuentes

| Síntoma | Solución |
| :--- | :--- |
| "El puerto 8000 está ocupado" | `develop\stop.cmd` o `develop\start.cmd -Force` |
| "back se detuvo inesperadamente" | Revisá `develop\logs\back.err.log` (por ejemplo, un error de sintaxis en el backend o un `.env` inválido) |
| No puedo entrar al sitio | `DEV_LOGIN_ENABLED=true` y tu email en `ALLOWED_EMAILS` de `backend/.env`, o regeneralo con `install.cmd -ForceEnv` |
| Con `-SerialPort COM3` dice "Arduino desconectado" | Cerrá el Monitor Serie del IDE de Arduino (bloquea el puerto) |

Para agregar dependencias nuevas, ver [`docs/INSTALADOR.md`](../docs/INSTALADOR.md): este script reutiliza el mismo instalador, así que no hay que tocar nada acá.

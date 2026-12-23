
---

# Fase 6 — Despliegue, seguridad y mantenimiento

> **Objetivo:** que el sistema funcione 24/7, que **solo ustedes dos** puedan entrar, que se pueda usar **desde la calle sin abrir puertos del router**, y que el sensor siga midiendo bien dentro de dos años.

## 6.1 Seguridad de la aplicación: Google OAuth 2.0 + lista blanca

### El flujo completo

```mermaid
sequenceDiagram
    autonumber
    actor U as Usuario
    participant FE as Frontend (PWA)
    participant G as Google Identity
    participant BE as Backend FastAPI
    participant AL as Allowlist (ALLOWED_EMAILS)
    U->>FE: Abre la app (sin sesión)
    FE->>BE: GET /api/auth/config
    BE-->>FE: google_client_id
    FE->>G: Dibuja "Continuar con Google"
    U->>G: Elige su cuenta
    G-->>FE: id_token (JWT firmado por Google, dura 1 h)
    FE->>BE: POST /api/auth/google {credential: id_token}
    BE->>G: Verifica firma con las claves públicas de Google
    BE->>BE: ¿aud == GOOGLE_CLIENT_ID? ¿iss == Google? ¿no venció? ¿email_verified?
    BE->>AL: ¿email ∈ ALLOWED_EMAILS?
    alt email autorizado
        BE-->>FE: 200 + Set-Cookie cc_session (HttpOnly, Secure, SameSite=Strict, 30 días)
        FE->>BE: GET /api/... y WS /ws (la cookie viaja sola)
    else email no autorizado
        BE-->>FE: 403 "x@gmail.com no está en la lista de cuentas autorizadas"
        FE-->>U: Pantalla "Acceso denegado"
    end
```

🔧 **Notas de ingeniería — las cuatro decisiones de seguridad:**

1. **Validar el token en el backend, siempre.** El frontend corre en el celular del usuario: cualquiera puede modificarlo. Por eso el backend verifica la **firma criptográfica** de Google y que la **audiencia** (`aud`) sea *nuestro* Client ID (un token emitido para otra app no sirve acá).
2. **La lista blanca vive en el servidor** (`ALLOWED_EMAILS`) y se revisa **en cada pedido**: si sacás un email, pierde el acceso al instante aunque tenga una sesión de 30 días.
3. **Cookie `HttpOnly` + `Secure` + `SameSite=Strict`:** JavaScript no puede leerla (mitiga XSS), solo viaja por HTTPS y no se envía desde otros sitios (mitiga CSRF).
4. **Sesión propia firmada (JWT HS256 con `SESSION_SECRET`):** el `id_token` de Google dura 1 hora; con nuestra sesión no hay que volver a loguearse cada hora, y no dependemos de Google para cada pedido.

### Guía paso a paso: credenciales en Google Cloud Console

1. Entrá a **console.cloud.google.com** con tu cuenta y creá un proyecto: *"Central de Confort"*.
2. Menú **APIs y servicios → Pantalla de consentimiento de OAuth** (o *Google Auth Platform → Branding*):
   - Tipo de usuario: **Externo**.
   - Nombre de la app, email de soporte y email del desarrollador: el tuyo.
   - Permisos (*scopes*): alcanza con los básicos `openid`, `email` y `profile`.
   - En **Público / Usuarios de prueba** agregá **los dos emails** de la casa. Mientras la app esté "en prueba", solo esas cuentas pueden iniciar sesión: una segunda capa además de `ALLOWED_EMAILS`.
3. **Credenciales → Crear credenciales → ID de cliente de OAuth**:
   - Tipo de aplicación: **Aplicación web**.
   - **Orígenes autorizados de JavaScript** (sin barra final):
     - `http://localhost:5173` (desarrollo)
     - `https://central.tu-tailnet.ts.net` (Tailscale) **o** `https://confort.tudominio.com` (Cloudflare)
   - No hacen falta URIs de redirección (usamos el modo *popup*).
4. Copiá el **ID de cliente** (termina en `.apps.googleusercontent.com`). **No necesitás el "secreto del cliente"** para este flujo.
5. En `backend/.env`:

```bash
GOOGLE_CLIENT_ID=1234567890-abcdefg.apps.googleusercontent.com
ALLOWED_EMAILS=ana@gmail.com,juan@gmail.com
SESSION_SECRET=<salida de: python -c "import secrets; print(secrets.token_urlsafe(48))">
COOKIE_SECURE=true
DEV_LOGIN_ENABLED=false
CORS_ORIGINS=
```

⚠️ Si aparece `Error 400: origin_mismatch`, el origen desde el que abriste la app no está en la lista del paso 3 (revisá `https`, el puerto y que no haya una `/` al final).

## 6.2 Acceso remoto seguro sin abrir puertos

Abrir un puerto en el router (*port forwarding*) expone tu PC a todos los escaneos automáticos de Internet. Las dos alternativas recomendadas establecen una **conexión saliente** desde tu casa, por lo que el router no necesita ningún puerto abierto.

```mermaid
flowchart LR
    subgraph CALLE["📱 Celular en la calle (4G)"]
        APP["PWA"]
    end
    subgraph TS["Opción A — Tailscale"]
        direction TB
        T1["Red privada cifrada (WireGuard)<br/>solo dispositivos de tu cuenta"]
    end
    subgraph CF["Opción B — Cloudflare Tunnel"]
        direction TB
        C1["Borde de Cloudflare (HTTPS público)<br/>+ Cloudflare Access (opcional)"]
    end
    subgraph CASA["🏠 Casa (router SIN puertos abiertos)"]
        PC["PC: uvicorn en 127.0.0.1:8000"]
    end
    APP -- "app Tailscale activa" --> T1
    T1 -- "túnel saliente" --- PC
    APP -- "https://confort.tudominio.com" --> C1
    C1 -- "cloudflared (saliente)" --- PC
```

| Criterio | **Tailscale** (recomendado para una pareja) | **Cloudflare Tunnel** |
| :--- | :--- | :--- |
| ¿Quién puede llegar a la app? | Solo dispositivos de **tu** tailnet | Cualquiera en Internet (filtrado por el login, y opcionalmente por Access) |
| Requiere app en el celular | Sí (Tailscale, gratis) | No |
| Requiere dominio propio | No (`*.ts.net`) | Sí (gestionado en Cloudflare) |
| HTTPS automático | Sí, con `tailscale serve` | Sí |
| Superficie de ataque | Mínima: la app ni siquiera es visible | Mayor: la URL es pública |
| Costo | Gratis (uso personal) | Gratis (plan Free) + el dominio |

### Opción A — Tailscale (paso a paso)

1. Instalá Tailscale en la PC servidora (`tailscale.com/download`) e iniciá sesión.
2. Instalá la app **Tailscale** en ambos celulares con la misma cuenta (o compartí el nodo con la cuenta de tu pareja).
3. En la consola de administración de Tailscale: **DNS → habilitar MagicDNS** y **HTTPS Certificates**.
4. En la PC servidora, publicá el backend con HTTPS dentro de la tailnet:

```bash
tailscale serve --bg 8000
# Queda disponible en: https://<nombre-de-la-pc>.<tu-tailnet>.ts.net
```

5. Agregá esa URL a los **orígenes autorizados** de Google (6.1, paso 3).

### Opción B — Cloudflare Tunnel (paso a paso)

1. Tené un dominio gestionado por Cloudflare (plan gratuito).
2. En **Zero Trust → Networks → Tunnels → Create a tunnel** (tipo *cloudflared*), copiá el comando de instalación que te da el panel y ejecutalo en la PC: instala `cloudflared` como servicio con su token.
3. En el túnel, **Public hostname**: `confort.tudominio.com` → servicio `http://localhost:8000`.
4. (Recomendado) **Zero Trust → Access → Applications**: protegé `confort.tudominio.com` con una política "emails = los dos de la casa". Así, Cloudflare bloquea a cualquier otro **antes** de llegar a tu PC (defensa en profundidad).
5. Agregá `https://confort.tudominio.com` a los orígenes autorizados de Google.

🔧 **Nota de ingeniería — por qué `--host 127.0.0.1`.** El backend escucha **solo en localhost**. Ni siquiera alguien conectado a tu Wi-Fi puede llegar directo al puerto 8000: el único camino es a través de Tailscale o Cloudflare, que ya traen cifrado y autenticación de dispositivo.

## 6.3 Operación 24/7

### Compilar el frontend una sola vez

```bash
cd frontend && npm ci && npm run build      # genera frontend/dist
```

El backend detecta `frontend/dist` y sirve la PWA en la misma dirección que la API: **un solo origen**, sin CORS y con la cookie funcionando igual en todos lados.

### Linux / Raspberry Pi con `systemd`

```bash
sudo useradd --system --create-home --groups dialout central     # dialout = acceso al puerto serie
sudo mkdir -p /opt/central-confort /var/backups/central-confort
sudo cp -r backend frontend /opt/central-confort/
sudo python3 -m venv /opt/central-confort/.venv
sudo /opt/central-confort/.venv/bin/pip install -r /opt/central-confort/backend/requirements.txt
sudo cp backend/.env /opt/central-confort/backend/.env && sudo chmod 600 /opt/central-confort/backend/.env
sudo mkdir -p /opt/central-confort/backend/data
sudo chown -R central:central /opt/central-confort /var/backups/central-confort
sudo cp deploy/central-confort.service deploy/central-backup.service deploy/central-backup.timer /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now central-confort.service central-backup.timer
journalctl -u central-confort -f          # ver el log en vivo
```

{{include:deploy/central-confort.service|ini}}

{{include:deploy/central-backup.service|ini}}

{{include:deploy/central-backup.timer|ini}}

🔧 **Nota de ingeniería — nombre fijo para el Arduino en Linux.** `/dev/ttyACM0` puede pasar a `ttyACM1` si enchufás otro dispositivo. Con `SERIAL_PORT=auto` el backend lo busca por **VID USB**, pero si preferís un nombre fijo, creá `/etc/udev/rules.d/99-arduino.rules` con `SUBSYSTEM=="tty", ATTRS{idVendor}=="2341", SYMLINK+="arduino-central"` y usá `SERIAL_PORT=/dev/arduino-central`.

### Windows como servicio (NSSM)

1. Descargá **NSSM** (`nssm.cc`) y descomprimilo en `C:\Tools\nssm`.
2. En PowerShell **como administrador**, desde la carpeta del proyecto:

```powershell
powershell -ExecutionPolicy Bypass -File deploy\windows\install-service.ps1 -BackupDir "D:\Respaldos\central-confort"
```

{{include:deploy/windows/install-service.ps1|powershell}}

3. En **Configuración de energía**: que la PC **no suspenda** nunca, y en el Administrador de dispositivos desactivá "Permitir que el equipo apague este dispositivo" para el *Concentrador raíz USB*.

### Respaldo automático de SQLite

🔧 **Nota de ingeniería — ¿por qué no copiar el archivo `.db` y listo?** Si el backend está escribiendo en ese momento, la copia puede quedar **a medio escribir** y corrupta, y además en modo WAL hay datos en el archivo `-wal` todavía no volcados. La **API de backup de SQLite** copia una instantánea consistente aunque la base esté en uso; después verificamos la copia con `PRAGMA integrity_check` y conservamos los últimos 14 respaldos.

{{include:backend/scripts/backup_db.py|python}}

> **Regla 3-2-1:** idealmente, que la carpeta de respaldos esté sincronizada con otro disco o con una nube (OneDrive, Google Drive, Syncthing). Un respaldo en el mismo disco que la base no te protege de que ese disco muera.

## 6.4 Mantenimiento del hardware

### Calibración automática del SCD40 (ASC)

Todos los sensores NDIR "derivan" con el tiempo (envejecimiento de la fuente infrarroja y del filtro óptico). Sensirion lo compensa con **ASC (*Automatic Self-Calibration*)**, activado de fábrica:

```mermaid
flowchart LR
    A["El sensor registra los<br/>valores MÍNIMOS de CO₂<br/>de cada período"] --> B["Supone que ese mínimo<br/>es aire exterior ≈ 400 ppm<br/>(ASC target)"]
    B --> C["Corrige su línea de base<br/>(período inicial 44 h,<br/>luego cada 156 h ≈ 6,5 días)"]
    C --> A
```

**La condición para que funcione:** el sensor tiene que ver **aire exterior fresco (~400 ppm)** al menos un rato **cada semana**. En un departamento:

| Situación | ¿ASC funciona? | Qué hacer |
| :--- | :-: | :--- |
| Ventilan todos los días aunque sea 10–15 min | ✅ | Nada |
| Departamento siempre cerrado en invierno | ⚠️ | Una vez por semana, ventilá el living 15 min con el sensor cerca de la ventana |
| El sensor nunca baja de 600 ppm en una semana | ❌ | Va a "creer" que 600 es 400 y medir de menos. Desactivá ASC y hacé una **calibración forzada (FRC)** al aire libre |

**Calibración forzada (FRC), cada 6–12 meses o si sospechás de las lecturas:** llevá el nodo al balcón o junto a una ventana abierta durante **5 minutos o más** midiendo, y llamá a `scd4x.performForcedRecalibration(420, correction)` tras `stopPeriodicMeasurement()` (una buena excusa para sumar un comando `scd_frc` al contrato: ver Desafío).

### Gabinete ventilado y estético para el living

| Requisito | Por qué | Cómo |
| :--- | :--- | :--- |
| **Ranuras** arriba y abajo (≥ 30 % de la superficie lateral) | El SCD40 necesita intercambiar aire con la sala; en una caja cerrada mide "su" aire | Impresión 3D con rejillas, o caja de madera con perforaciones de 4–5 mm |
| **Separar el SCD40 del Arduino** (tabique o ≥ 5 cm) | El regulador y el ATmega calientan: la temperatura saldría 1–2 °C alta | Sensor en el compartimento inferior, Arduino arriba (el calor sube) |
| **Ventana IR** frente al LED y al receptor del YS-IRTM | El infrarrojo no atraviesa madera ni plástico opaco | Un agujero de 6 mm, o un frente de acrílico **ahumado** (es transparente al IR de 940 nm) |
| **Línea de vista** a los equipos (TV, ventilador) | El IR rebota en paredes claras, pero la línea directa da más alcance | Gabinete en un estante con vista a los equipos |
| **Sin sol directo** ni cerca de la estufa | Temperatura falsa | — |
| **Cable USB con alivio de tensión** | Un tirón no debe arrancar el conector | Pasacables o un nudo interno |

🏆 **Hito desbloqueado — Fase 6:** desde la calle, con 4G, abrís la app (vía Tailscale o tu dominio), ves el CO₂ de casa y encendés el aire. Alguien con otra cuenta de Google ve "Acceso denegado". La PC se reinicia y, sin tocar nada, todo vuelve a funcionar.

🚀 **Desafío opcional:**
- **Comando `scd_frc`** en el firmware y botón "Calibrar con aire exterior" en Ajustes, con confirmación y la corrección resultante en ppm.
- **Monitoreo:** una tarea que avise por Telegram si no llega telemetría durante 2 minutos (Arduino colgado o cable flojo).
- **Migrar a Raspberry Pi 4/5:** el mismo `systemd`, el mismo código; el Arduino sigue por USB.

✅ **Checklist de pruebas — Fase 6**

- [ ] `DEV_LOGIN_ENABLED=false` y `COOKIE_SECURE=true` en producción.
- [ ] `SESSION_SECRET` aleatorio de 48+ caracteres y `.env` con permisos restringidos.
- [ ] Un email fuera de `ALLOWED_EMAILS` recibe "Acceso denegado".
- [ ] El router **no** tiene puertos redirigidos; la app funciona desde 4G.
- [ ] Tras reiniciar la PC, el servicio arranca solo y reconecta con el Arduino.
- [ ] Hay al menos un respaldo `central-YYYYMMDD-HHMMSS.db` que abre con `sqlite3`.
- [ ] El sensor ve aire fresco al menos una vez por semana (ASC).


---

# Fase 5 — Frontend web (React + TypeScript + PWA)

> **Objetivo:** una app que ambos usen todos los días desde el celular, que se instale como ícono en la pantalla de inicio, y que respete la misma arquitectura limpia del backend.

## 5.1 Por qué React + TypeScript + Vite

| Criterio | React + TS + Vite | Angular (standalone) |
| :--- | :--- | :--- |
| Curva de aprendizaje para alguien que programa por hobby | **Baja**: componentes = funciones | Media-alta: DI, decoradores, RxJS |
| Tamaño del "hola mundo" en producción | ~65 KB gzip | ~100+ KB gzip |
| Herramienta de desarrollo | Vite: arranca en < 1 s, recarga instantánea | Angular CLI, más lento |
| Ecosistema y ejemplos | El más grande | Grande |
| TypeScript | Opcional, pero lo usamos | Obligatorio |

**Elegimos React + TypeScript + Vite** porque prioriza la claridad: una pantalla es una función que recibe datos y devuelve JSX. **TypeScript** nos da algo clave para este proyecto: si el backend cambia `co2` por `co2_ppm`, el compilador marca **cada** lugar de la UI que se rompe, antes de que lo descubra tu pareja en el celular.

```bash
cd frontend
npm install
npm run dev      # http://localhost:5173 (reenvía /api y /ws al backend en :8000)
npm run build    # genera dist/, que el backend sirve en producción
```

{{include:frontend/package.json|json}}

{{include:frontend/vite.config.ts|typescript}}

## 5.2 Arquitectura del frontend

```mermaid
flowchart LR
    subgraph P["presentation/ (React)"]
        PG["Pages<br/>Dashboard · Control · Wizard · Ajustes · Login"]
        CP["Components<br/>Semáforo · Gráfico · Toast"]
    end
    subgraph A["application/ (hooks)"]
        H["useAuth · useLiveData<br/>useIrLearning · useAsync"]
        SV["services.tsx<br/>(Composition Root)"]
    end
    subgraph D["domain/"]
        M["models.ts<br/>(contrato 1:1)"]
        PT["ports.ts<br/>(interfaces)"]
    end
    subgraph I["infrastructure/"]
        HTTP["apiRepositories.ts<br/>httpClient.ts"]
        WSC["webSocketChannel.ts"]
        GI["googleIdentity.ts"]
    end
    PG --> H --> PT
    PG --> CP
    H --> M
    SV --> HTTP & WSC
    HTTP -. "implementa" .-> PT
    WSC -. "implementa" .-> PT
```

Las páginas **nunca** llaman a `fetch` ni abren un `WebSocket`: piden un `ApplianceRepository` o un `LiveChannel` mediante `useServices()`. Si mañana querés testear la UI con datos falsos, pasás otros servicios a `<ServicesProvider services={...}>`.

### `domain/` — modelos y puertos

`models.ts` es el **espejo en TypeScript** del contrato. Compará los campos con la tabla de la Fase 2: `co2`, `temp`, `hum`, `node` (que acá llega como `source`), `rssi`, `freq`, `data`.

{{include:frontend/src/domain/models.ts|typescript}}

{{include:frontend/src/domain/airQuality.ts|typescript}}

{{include:frontend/src/domain/ports.ts|typescript}}

### `infrastructure/` — HTTP, WebSocket y Google

{{include:frontend/src/infrastructure/httpClient.ts|typescript}}

{{include:frontend/src/infrastructure/apiRepositories.ts|typescript}}

🔧 **Nota de ingeniería — reconexión con *backoff* exponencial.** Cuando el celular pasa de Wi-Fi a datos, o la PC se reinicia, el WebSocket se corta. Reintentar cada 100 ms satura el servidor cuando vuelve; reintentar cada 1 minuto deja la app "muerta" demasiado tiempo. El *backoff* empieza en 1 s y duplica hasta 30 s, y vuelve a 1 s al reconectar. El `ping` cada 25 s evita que proxies como Cloudflare cierren conexiones "inactivas".

{{include:frontend/src/infrastructure/webSocketChannel.ts|typescript}}

{{include:frontend/src/infrastructure/googleIdentity.ts|typescript}}

### `application/` — estado y casos de uso del cliente

{{include:frontend/src/application/services.tsx|tsx}}

{{include:frontend/src/application/useAuth.tsx|tsx}}

{{include:frontend/src/application/useLiveData.tsx|tsx}}

{{include:frontend/src/application/useAsync.ts|typescript}}

## 5.3 Diseño visual: navegación y estilo

| Decisión de UX | Por qué |
| :--- | :--- |
| **Mobile-first**, barra de navegación inferior con 4 secciones | El pulgar alcanza la parte de abajo de la pantalla; 4 ítems entran cómodos |
| En escritorio, la misma navegación pasa a una **barra lateral** | Aprovechar el ancho sin otra app |
| Botones de **mínimo 44–64 px** de alto | Recomendación de accesibilidad para dedos (no mouse) |
| Colores del semáforo con **texto**, no solo color | Personas con daltonismo y lectura rápida ("Conviene ventilar") |
| "Píldora" de estado del Arduino siempre visible | Si algo no responde, se ve **antes** de tocar un botón |
| Sin librerías de UI ni de gráficos | ~65 KB gzip total: abre al instante con 4G flojo |

{{include:frontend/src/presentation/components/Layout.tsx|tsx}}

{{include:frontend/src/presentation/components/Toast.tsx|tsx}}

## 5.4 Pantalla 1 — Login

![Mockup login](img/mockup_login.svg)

*Figura 5.1 — Izquierda: estado normal. Derecha: acceso denegado para un email que no está en `ALLOWED_EMAILS`.*

**Decisiones de UX:**
- **Un solo botón**: no hay usuario ni contraseña que recordar; Google ya tiene la sesión en el celular.
- El rechazo dice **qué** pasó ("ana@gmail.com no está en la lista") y **qué hacer** ("pedile al administrador"), con un botón para probar con otra cuenta.
- El modo de desarrollo (sin Google) solo aparece si el servidor tiene `DEV_LOGIN_ENABLED=true`.

{{include:frontend/src/presentation/pages/LoginPage.tsx|tsx}}

## 5.5 Pantalla 2 — Dashboard principal

![Mockup dashboard móvil](img/mockup_dashboard_mobile.svg)

*Figura 5.2 — Dashboard en el celular: semáforo verde, métricas, nodos LoRa e historial de 24 h con los umbrales punteados.*

![Mockup dashboard escritorio](img/mockup_dashboard_desktop.svg)

*Figura 5.3 — Dashboard en escritorio con el semáforo en amarillo.*

**Decisiones de UX:**
- **Lo más importante, más grande:** el semáforo ocupa el primer tercio de la pantalla. En 1 segundo sabés si hay que abrir la ventana.
- **Mensajes humanos**: "Conviene ventilar 5 minutos" en lugar de "WARNING: 1080 ppm".
- El gráfico dibuja los **umbrales configurados** como líneas punteadas: ves cuánto tiempo del día estuvieron por encima.
- 24 h en buckets de 10 min y 7 días en buckets de 1 h: el celular dibuja ~150 puntos, no 17 000.

{{include:frontend/src/presentation/components/AirQualityLight.tsx|tsx}}

{{include:frontend/src/presentation/components/MetricCard.tsx|tsx}}

🔧 **Nota de ingeniería — un gráfico sin librerías.** Chart.js o Recharts suman 60–150 KB. Nuestro gráfico es una función que convierte puntos en un `path` SVG con dos reglas de tres (tiempo → x, valor → y). Son 100 líneas legibles, escalan solas con `viewBox` y se ven nítidas en cualquier pantalla.

{{include:frontend/src/presentation/components/HistoryChart.tsx|tsx}}

{{include:frontend/src/presentation/pages/DashboardPage.tsx|tsx}}

## 5.6 Pantalla 3 — Control remoto universal

![Mockup control remoto](img/mockup_remote.svg)

*Figura 5.4 — Botonera agrupada por ambiente, con el último estado conocido y la confirmación "✓ Enviado".*

**Decisiones de UX:**
- **Agrupado por ambiente, después por equipo**: así se piensa en una casa ("el aire del living").
- **"Último: Encender · hace 5 min"**: el IR es unidireccional (la TV no responde "ok"; el `F1` del YS-IRTM solo confirma que **el módulo emitió**, no que el equipo lo recibió), así que mostramos **lo último que se mandó** y quién/cuándo. Si tu pareja lo cambió desde su celular, lo ves en vivo por WebSocket.
- Feedback triple al tocar: el botón cambia a "Enviando…", vibración corta (Android) y *toast* "✓ Enviado".
- Mientras se envía un botón, los demás se deshabilitan: evita mandar 5 órdenes con dedos nerviosos.

{{include:frontend/src/presentation/pages/RemoteControlPage.tsx|tsx}}

## 5.7 Pantalla 4 — Asistente de seteo de control remoto (wizard)

![Mockup wizard](img/mockup_wizard.svg)

*Figura 5.5 — Los tres pasos: equipo, nombre del botón y captura con prueba.*

**Decisiones de UX:**
- **Un paso, una pregunta**: nadie tiene que entender qué es "un código NEC" (aunque se muestra, por ejemplo `00 FF 45`, para quien quiera anotarlo).
- El paso 3 aclara **"Solo controles con protocolo NEC"** y, si no llega nada en 15 s, el mensaje sugiere que ese control probablemente no sea compatible.
- Paso 2 ofrece **sugerencias** (*chips*) con los nombres más comunes: dos toques en lugar de tipear.
- Paso 3 tiene **"Probar señal ahora" antes de "Guardar"**: si el aire no respondió, volvés a escuchar sin ensuciar la base.
- Los errores del hardware se traducen a acciones: `ir_timeout` → "Acercá el control (5–30 cm)… si igual no responde, probablemente no usa NEC", `ir_module_timeout` → "Revisá TXD/RXD (cruzados), 5V y GND".

```mermaid
stateDiagram-v2
    [*] --> idle
    idle --> listening: "Escuchar"
    listening --> captured: ir_captured
    listening --> failed: ir_timeout / disconnected
    listening --> idle: "Cancelar"
    failed --> listening: "Volver a escuchar"
    captured --> testing: "Probar señal ahora"
    testing --> captured: ack (o error visible)
    captured --> listening: "Volver a escuchar"
    captured --> saving: "Guardar botón"
    saving --> saved: 201 Created
    saving --> captured: error (nombre repetido, etc.)
    saved --> [*]: vuelve al Control remoto
```

{{include:frontend/src/application/useIrLearning.ts|typescript}}

{{include:frontend/src/presentation/pages/IRSetupWizardPage.tsx|tsx}}

## 5.8 Pantalla 5 — Configuración y alertas

![Mockup ajustes](img/mockup_settings.svg)

*Figura 5.6 — Umbrales de CO₂, Telegram y reglas Verano/Invierno.*

**Decisiones de UX:**
- **Sliders** para los umbrales (se ajustan con el pulgar) con el valor siempre visible; validación en vivo de *rearme < advertencia < crítico* (el backend también valida).
- Las reglas de clima muestran una **frase que explica lo que va a pasar**: "Enciende a 25,0 °C o más y apaga a 23,0 °C o menos. Nunca cambia de estado antes de 10 min."
- Un interruptor por regla para activarla o pausarla sin borrarla (por ejemplo, de vacaciones).

{{include:frontend/src/presentation/pages/SettingsPage.tsx|tsx}}

## 5.9 Ensamblado: `App.tsx`, `main.tsx` y estilos

{{include:frontend/src/presentation/App.tsx|tsx}}

{{include:frontend/src/main.tsx|tsx}}

{{include:frontend/src/presentation/styles/global.css|css}}

## 5.10 Configuración PWA

Una **PWA** (*Progressive Web App*) es una web que el celular puede **instalar**: ícono propio, pantalla completa sin barra del navegador, y apertura instantánea. Necesita tres cosas:

1. Un **manifest** (nombre, íconos, colores, modo `standalone`).
2. Un **service worker** registrado.
3. Servirse por **HTTPS** (o `localhost`). En la Fase 6 lo resolvemos con Tailscale o Cloudflare.

{{include:frontend/public/manifest.webmanifest|json}}

{{include:frontend/index.html|html}}

🔧 **Nota de ingeniería — qué cachea (y qué no) el service worker.** Solo la "cáscara" (HTML, JS, CSS, íconos), así la app abre aunque la red tarde. Los **datos** (`/api`, `/ws`) **nunca** se cachean: una lectura de CO₂ de hace dos horas mostrada como actual sería peor que no mostrar nada.

{{include:frontend/public/sw.js|javascript}}

Los íconos PNG se generan con un script (requiere `pip install pillow`):

{{include:frontend/scripts/generate_icons.py|python}}

### Guía para fijar la app en la pantalla de inicio (para cualquier persona)

**Android (Chrome):**

![Instalar en Android](img/pwa_install_android.svg)

1. Abrí la dirección de la central en **Chrome** (la que te dio Tailscale o Cloudflare) e iniciá sesión.
2. Tocá el menú **⋮** (arriba a la derecha) y elegí **"Agregar a la pantalla principal"** o **"Instalar app"**.
3. Confirmá. El ícono 🌿 **Confort** aparece junto a tus otras apps. Al abrirlo, se ve a pantalla completa.

**iPhone (Safari):**

![Instalar en iOS](img/pwa_install_ios.svg)

1. Abrí la dirección en **Safari** (en iOS, solo Safari puede instalar PWAs) e iniciá sesión.
2. Tocá **Compartir** (el cuadrado con una flecha hacia arriba) y deslizá hasta **"Agregar a inicio"**.
3. Confirmá con **"Agregar"**. Listo: el ícono queda en la pantalla de inicio.

🏆 **Hito desbloqueado — Fase 5:** los dos celulares tienen el ícono 🌿 en la pantalla de inicio; desde la app grabaste un botón nuevo con el wizard, lo probaste y lo usaste desde la botonera. Cuando uno toca "Encender" en la TV, el otro celular ve "Último: Encender · recién".

🚀 **Desafío opcional:**
- **Modo oscuro** con `@media (prefers-color-scheme: dark)` redefiniendo las variables CSS de `:root`.
- **Notificaciones push web** (Web Push con claves VAPID) como alternativa a Telegram, implementando un nuevo `INotifier` en el backend.
- **Tests de UI** con Vitest + Testing Library, inyectando repositorios falsos en `<ServicesProvider>`.

✅ **Checklist de pruebas — Fase 5**

- [ ] `npm run build` compila sin errores de TypeScript.
- [ ] El dashboard se actualiza solo cada ~5 s sin recargar la página.
- [ ] Al desenchufar el Arduino, la píldora pasa a rojo "Arduino desconectado" en segundos.
- [ ] El wizard muestra un mensaje claro si no presionás el control a tiempo.
- [ ] El botón "Probar señal ahora" hace responder al equipo antes de guardar.
- [ ] Los umbrales inválidos (advertencia > crítico) no se pueden guardar.
- [ ] La app se instala en Android y en iOS y abre a pantalla completa.

# 🌿 Central de Confort y Salud Ambiental

### Manual completo de ingeniería y desarrollo — Arduino + Python + React con Clean Architecture

> **Para quién es este manual.** Para alguien que ya soldó, ya programó un Arduino, ya jugó con LoRa y ahora quiere construir *algo que use todos los días* en su casa. No vamos a explicarte qué es un `void loop()`, pero sí vamos a explicarte **por qué** cada decisión es la que es: por qué un transceptor infrarrojo serie en lugar de generar la portadora a mano, por qué histéresis en las alertas, por qué el dominio no importa FastAPI. La idea es que al terminar no solo tengas el sistema andando, sino que puedas modificarlo sin miedo.

---

## Índice

- [Sección 0 — Visión general y hoja de ruta](#sección-0--visión-general-y-hoja-de-ruta)
- [Fase 1 — Armado y documentación del hardware](#fase-1--armado-y-documentación-del-hardware)
- [Fase 2 — Firmware base y aplicación de consola (MVP)](#fase-2--firmware-base-y-aplicación-de-consola-mvp)
- [Fase 3 — Arquitectura de software (Clean Architecture)](#fase-3--arquitectura-de-software-clean-architecture)
- [Fase 4 — Backend en Python, paso a paso](#fase-4--backend-en-python-paso-a-paso)
- [Fase 5 — Frontend web (React + TypeScript + PWA)](#fase-5--frontend-web-react--typescript--pwa)
- [Fase 6 — Despliegue, seguridad y mantenimiento](#fase-6--despliegue-seguridad-y-mantenimiento)
- [Anexo A — Auditoría final de calidad](#anexo-a--auditoría-final-de-calidad)
- [Anexo B — Matriz de trazabilidad](#anexo-b--matriz-de-trazabilidad)
- [Anexo C — Solución de problemas frecuentes](#anexo-c--solución-de-problemas-frecuentes)

### Cómo leer los bloques especiales

| Bloque | Qué significa |
| :--- | :--- |
| 🔧 **Nota de ingeniería** | El *por qué* técnico de una decisión. Si te salteás estas, el sistema igual funciona; si las leés, entendés cómo cambiarlo. |
| 🏆 **Hito desbloqueado** | Una prueba concreta y visible para confirmar que la etapa quedó bien antes de seguir. |
| 🚀 **Desafío opcional** | Ideas para ir más allá si te quedaste con ganas. |
| ✅ **Checklist de pruebas** | Al final de cada fase: si todo está tildado, avanzás. |

### El repositorio que acompaña al manual

Todo el código de este manual existe como archivos reales, compilados y probados, en la misma carpeta:

```text
jak/
├── firmware/central_confort/   ← Sketch Arduino (Fase 2)
├── consola/consola.py          ← MVP de consola (Fase 2)
├── backend/                    ← FastAPI con Clean Architecture (Fases 3–4)
├── frontend/                   ← React + TypeScript + Vite, PWA (Fase 5)
├── deploy/                     ← systemd, servicio de Windows, respaldos (Fase 6)
└── manual/                     ← Este manual, sus imágenes y su script de armado
```

Los bloques de código que vas a leer **se insertan automáticamente desde esos archivos** (ver `manual/build_manual.py`). Por eso lo que leés es exactamente lo que se compiló y se testeó: no hay versiones "simplificadas para el manual".

---

# Sección 0 — Visión general y hoja de ruta

## 0.1 Qué vas a tener al final

Imaginá un martes a la noche. Están los dos en el living, la estufa prendida, ventanas cerradas. Sin que nadie lo note, el CO₂ trepa a 1 100 ppm: empiezan los bostezos y la sensación de "cabeza pesada". En ese momento **los dos celulares vibran**:

> 🟡 CO₂ en 1100 ppm: conviene ventilar 5 minutos.

Abren la ventana, el semáforo de la app pasa a verde y llega:

> 🟢 Aire recuperado: CO₂ en 840 ppm.

En verano, la misma central **enciende el ventilador del living** cuando la temperatura pasa de 25 °C y lo apaga al llegar a 23 °C, pero **nunca dos veces en menos de 10 minutos**. Y desde el colectivo de vuelta a casa, cualquiera de los dos puede tocar "Encender" en el celular para prender la TV o el ventilador.

> ⚠️ **Sobre los aires acondicionados:** el transceptor infrarrojo elegido (**YS-IRTM**) solo habla el protocolo **NEC**, el de la mayoría de TVs, ventiladores, tiras LED y equipos de audio. Casi todos los aires split usan protocolos propios que este módulo **no puede aprender ni emitir**. La Fase 1 te enseña a comprobar en 2 minutos qué equipos de tu casa son compatibles.

Concretamente, el sistema terminado:

| Capacidad | Cómo la resuelve |
| :--- | :--- |
| Mide CO₂ real (NDIR), temperatura y humedad | Sensor **SCD40** sobre I²C en un **Arduino** |
| Aprende botones de controles remotos **NEC** | Transceptor serie **YS-IRTM** + modo aprendizaje |
| Opera esos equipos a distancia | El mismo **YS-IRTM** emite el código guardado |
| Avisa a ambos celulares | **Bot de Telegram**, con histéresis y cooldown |
| Automatiza el clima sin ciclos cortos | Reglas Verano/Invierno con **banda muerta** y **tiempo mínimo entre ciclos** |
| Mide otros ambientes | Puente **LoRa 915 MHz** opcional (tus nodos actuales) |
| Se usa desde cualquier celular, también fuera de casa | **PWA** + **Tailscale** o **Cloudflare Tunnel**, sin abrir puertos |
| Solo entran ustedes dos | **Google OAuth 2.0** + lista blanca de emails |

## 0.2 Arquitectura global

```mermaid
flowchart LR
    subgraph HOGAR["🏠 Departamento"]
        direction LR
        subgraph NODO["Nodo sensor/actuador (100 % Arduino)"]
            SCD["SCD40<br/>CO₂ · T · HR"] -- I²C --> ARD["Arduino Uno / Nano / Mega"]
            ARD <-- "UART 9600" --> YS["YS-IRTM<br/>transceptor IR (NEC)"]
            LORA["Módulo LoRa 915 MHz<br/>(opcional)"] -- SPI --> ARD
        end
        REMOTOS["Nodos LoRa existentes<br/>(dormitorio, estudio)"] -. "915 MHz" .-> LORA
        ARD == "USB Serial<br/>NDJSON 115200" ==> BE["Backend Python<br/>FastAPI + asyncio"]
        BE <--> DB[("SQLite<br/>historial y config")]
        YS -. "infrarrojo NEC" .-> AA["📺 TV · 🌀 ventilador<br/>💡 tiras LED · 🔊 audio"]
    end
    BE <== "HTTPS + WebSocket<br/>(Tailscale / Cloudflare Tunnel)" ==> FE["📱 Frontend web PWA<br/>celulares y PC"]
    BE -- "HTTPS saliente" --> TG["Telegram Bot API"]
    TG --> FE
    FE -- "Login" --> GO["Google OAuth 2.0"]
```

Leé el diagrama de izquierda a derecha y vas a ver la **regla de oro** del proyecto:

> **Los celulares nunca hablan con el Arduino.** Hablan con el backend, y el backend es el único que habla con el Arduino.

🔧 **Nota de ingeniería — ¿por qué un Arduino "tonto" y un backend "inteligente"?**
Un Arduino Uno tiene 2 KB de RAM: no le alcanza para guardar historial, ni para TLS, ni para atender a dos celulares a la vez. Pero es **excelente** en lo que una PC hace mal: hablar con módulos electrónicos simples (I²C, UART a 5 V, SPI) y atenderlos en tiempo real sin un sistema operativo que lo interrumpa. Dividimos el trabajo según las fortalezas de cada uno: el Arduino es un **periférico de tiempo real** con un contrato de mensajes simple; la PC tiene la memoria, la base de datos, la seguridad y las reglas de negocio. Además, si mañana cambiás el Arduino de lugar o de modelo, ninguna regla de negocio se toca.

## 0.3 Mapa de fases

El proyecto está pensado para varios meses de fines de semana, con algo que funciona al final de cada etapa. Nunca vas a pasar tres semanas escribiendo código sin ver un resultado.

```mermaid
flowchart TD
    F0["Sección 0<br/>Visión y plan"] --> F1["Fase 1 · Hardware<br/>Armado y cableado"]
    F1 --> F2["Fase 2 · Firmware + Consola<br/>MVP en la terminal"]
    F2 --> F3["Fase 3 · Arquitectura<br/>Clean Architecture"]
    F3 --> F4["Fase 4 · Backend Python<br/>API + alertas + reglas"]
    F4 --> F5["Fase 5 · Frontend web<br/>PWA en los celulares"]
    F5 --> F6["Fase 6 · Producción<br/>Seguridad, acceso remoto, 24/7"]
    F2 -. "el contrato NDJSON<br/>es la base de todo" .-> F4
    F4 -. "la API REST + WS<br/>es la base de la UI" .-> F5
```

| Fase | Objetivo | Resultado visible | Depende de | Tiempo estimado |
| :--- | :--- | :--- | :--- | :--- |
| 1 | Montar y cablear el hardware sin dudas eléctricas | El Monitor Serie muestra el código NEC del control de la TV | — | 1 fin de semana |
| 2 | Firmware + consola Python | Leés el CO₂ en la terminal y apagás el aire desde la PC | 1 | 1–2 fines de semana |
| 3 | Diseñar la arquitectura | Árbol de carpetas y diagrama de capas claros | 2 | 1 tarde |
| 4 | Backend completo | Las alertas llegan a Telegram; la API responde | 2, 3 | 3–4 fines de semana |
| 5 | Frontend PWA | La app en la pantalla de inicio de ambos celulares | 4 | 3–4 fines de semana |
| 6 | Producción | Funciona 24/7, desde la calle, con login de Google | 5 | 1–2 fines de semana |

🔧 **Nota de ingeniería — ¿por qué una consola antes de la web?**
Si construís la web directamente y "la TV no responde", ¿de quién es la culpa? ¿Del YS-IRTM, del cableado TX/RX, del firmware, del parser serie, del backend, del WebSocket o del botón de React? Con la consola de la Fase 2 eliminás seis sospechosos de golpe: si la consola apaga la TV, **el hardware y el firmware están bien**, y cualquier problema posterior es de software de alto nivel. Es el mismo principio que medir con el multímetro por tramos.

🏆 **Hito desbloqueado — Sección 0:** podés explicarle a tu pareja, en un minuto y con el diagrama de arriba, qué va a hacer el sistema y por qué los celulares nunca se conectan al Arduino.

🚀 **Desafío opcional:** anotá en una hoja qué tres equipos IR de la casa te gustaría controlar y qué "molestias de aire" notan hoy (dolor de cabeza a la mañana, ventanas empañadas). Al final del proyecto, vas a poder comparar con datos reales.

✅ **Checklist de pruebas — Sección 0**

- [ ] Entiendo el rol de cada bloque del diagrama de arquitectura.
- [ ] Sé qué fase viene después y qué la desbloquea.
- [ ] Tengo una PC (Windows o Linux) que puede quedar encendida, o planeo migrar a una Raspberry Pi más adelante.

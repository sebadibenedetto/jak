// =============================================================================
//  config.h — Configuración central del firmware "Central de Confort"
//  Todo lo que depende del cableado o de la placa vive acá: si cambiás un pin,
//  lo cambiás en un solo lugar.
// =============================================================================
#pragma once

#include <Arduino.h>

// ----------------------------------------------------------------------------
//  Versión del firmware (se informa en el mensaje "hello")
// ----------------------------------------------------------------------------
#define FIRMWARE_VERSION "2.0.0"
#define IR_MODULE_NAME "YS-IRTM"

// ----------------------------------------------------------------------------
//  Transceptor infrarrojo serie YS-IRTM (UART TTL 5 V, 9600 8N1, protocolo NEC)
//
//  Cableado cruzado: TXD del módulo → RX del Arduino, RXD del módulo → TX.
//
//   Placa       UART usada           RX (← TXD módulo)   TX (→ RXD módulo)
//   Uno/Nano    AltSoftSerial        D8 (fijo)            D9 (fijo)
//   Mega 2560   Serial1 (hardware)   19 (RX1)             18 (TX1)
//
//  AltSoftSerial usa el Timer1 y fija los pines 8/9 (además, el pin 10 pierde
//  su PWM, aunque sigue sirviendo como salida digital, p. ej. el NSS del LoRa).
// ----------------------------------------------------------------------------
constexpr unsigned long IR_MODULE_BAUD = 9600;   // valor de fábrica del YS-IRTM
constexpr uint8_t IR_MODULE_ADDRESS = 0xA1;      // dirección de fábrica (0xFA = universal)
constexpr uint8_t IR_CMD_TRANSMIT = 0xF1;        // "emitir código NEC"; el módulo responde 0xF1
constexpr uint8_t NEC_CODE_BYTES = 3;            // dirección alta, dirección baja, comando

// Algunos clones no devuelven el byte de confirmación 0xF1. Si el tuyo es uno
// de ellos, poné false: el firmware informará "ack" sin esperar confirmación.
constexpr bool IR_REQUIRE_MODULE_ACK = true;

#if defined(__AVR_ATmega2560__) || defined(__AVR_ATmega1280__)
#define BOARD_NAME "mega"
#define IR_USE_HARDWARE_SERIAL1 1
#else
#if defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328__)
#define BOARD_NAME "uno"  // también Nano (mismo microcontrolador)
#else
#define BOARD_NAME "avr"
#endif
#define IR_USE_HARDWARE_SERIAL1 0
#endif

// ----------------------------------------------------------------------------
//  Tiempos
// ----------------------------------------------------------------------------
constexpr unsigned long SERIAL_BAUD = 115200;          // enlace USB con la PC
constexpr unsigned long SENSOR_POLL_MS = 1000;         // cada cuánto preguntamos "¿hay dato?"
constexpr unsigned long SENSOR_RETRY_MS = 10000;       // reintento si el SCD40 no responde
constexpr unsigned long IR_LEARN_TIMEOUT_MS = 15000;   // ventana para presionar el control
constexpr unsigned long IR_ACK_TIMEOUT_MS = 500;       // espera del 0xF1 tras emitir
constexpr unsigned long IR_FRAME_GAP_MS = 30;          // silencio que separa dos códigos recibidos
constexpr unsigned long IR_IGNORE_AFTER_SEND_MS = 300; // descarta el "eco" propio y las repeticiones

// ----------------------------------------------------------------------------
//  Puente LoRa (opcional). Descomentá la línea para compilar el soporte.
//  Requiere la librería "LoRa" (Sandeep Mistry) y un módulo SX1276/RFM95
//  alimentado a 3,3 V con conversor de nivel lógico (ver Fase 1).
//  Nota: RESET pasa a D7 porque D9 lo usa AltSoftSerial (TX hacia el YS-IRTM).
// ----------------------------------------------------------------------------
// #define ENABLE_LORA

#if defined(ENABLE_LORA)
constexpr long LORA_FREQUENCY_HZ = 915E6;
constexpr uint8_t PIN_LORA_NSS = 10;
constexpr uint8_t PIN_LORA_RESET = 7;
constexpr uint8_t PIN_LORA_DIO0 = 2;
constexpr long LORA_SPI_FREQUENCY_HZ = 1E6;  // 1 MHz: margen para el conversor de nivel
constexpr uint8_t LORA_SYNC_WORD = 0x12;      // red privada (default de la librería): debe coincidir con tus nodos
#endif

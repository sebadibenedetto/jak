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
#define FIRMWARE_VERSION "1.0.0"

// ----------------------------------------------------------------------------
//  Pines (válidos para Uno, Nano y Mega)
//    - SDA/SCL del SCD40 NO se configuran: usan el bus I2C hardware
//      (Uno/Nano: A4/A5 — Mega: 20/21).
// ----------------------------------------------------------------------------
constexpr uint8_t PIN_IR_RECEIVER = 4;  // KY-022 pin S (señal demodulada)
constexpr uint8_t PIN_IR_SENDER = 3;    // Resistencia de base (1 kΩ) del NPN

// ----------------------------------------------------------------------------
//  Tiempos
// ----------------------------------------------------------------------------
constexpr unsigned long SERIAL_BAUD = 115200;
constexpr unsigned long SENSOR_POLL_MS = 1000;        // cada cuánto preguntamos "¿hay dato?"
constexpr unsigned long SENSOR_RETRY_MS = 10000;      // reintento si el SCD40 no responde
constexpr unsigned long IR_LEARN_TIMEOUT_MS = 15000;  // ventana para presionar el control
constexpr uint8_t IR_DEFAULT_FREQUENCY_KHZ = 38;      // portadora típica de aires y TVs
constexpr uint16_t IR_MIN_CAPTURE_PULSES = 10;        // descarta ruido y "repeat codes"

// ----------------------------------------------------------------------------
//  Memoria y temporización IR según la placa
//
//  RAW_BUFFER_LENGTH y USE_16_BIT_TIMING_BUFFER deben definirse ANTES de
//  incluir <IRremote.hpp> (este archivo se incluye primero en el .ino).
//
//   Placa      SRAM  Pulsos máx.  Unidad de cada pulso     Silencio que corta   RAM IR aprox.
//   Uno/Nano   2 KB      199      1 byte  (ticks de 50 µs)   12 ms                 ~400 B
//   Mega 2560  8 KB      749      2 bytes (µs exactos)       40 ms                ~3000 B
//
//  ¿Por qué 12 ms en el Uno? Con 1 byte por pulso, el máximo representable es
//  255 × 50 µs = 12,75 ms. Muchos aires mandan 2 tramas separadas por 20–40 ms
//  (Gree, Daikin): en el Uno solo se captura la primera. En el Mega guardamos
//  cada duración en 16 bits y podemos esperar 40 ms antes de dar la trama por
//  terminada.
// ----------------------------------------------------------------------------
#if defined(__AVR_ATmega2560__) || defined(__AVR_ATmega1280__)
#define BOARD_NAME "mega"
#define RAW_BUFFER_LENGTH 750
#define USE_16_BIT_TIMING_BUFFER
#define IR_RECORD_GAP_MICROS 40000
#define IR_SEND_UNIT_IS_MICROS 1
typedef uint16_t IrSendUnit;  // duración en microsegundos (máx. 65 535 µs)
#else
#if defined(__AVR_ATmega328P__) || defined(__AVR_ATmega328__)
#define BOARD_NAME "uno"  // también Nano (mismo microcontrolador)
#else
#define BOARD_NAME "avr"
#endif
#define RAW_BUFFER_LENGTH 200
#define IR_RECORD_GAP_MICROS 12000
#define IR_SEND_UNIT_IS_MICROS 0
typedef uint8_t IrSendUnit;  // duración en ticks de 50 µs (máx. 12 750 µs)
#endif

constexpr uint16_t MAX_IR_PULSES = RAW_BUFFER_LENGTH - 1;

// ----------------------------------------------------------------------------
//  Puente LoRa (opcional). Descomentá la línea para compilar el soporte.
//  Requiere la librería "LoRa" (Sandeep Mistry) y un módulo SX1276/RFM95
//  alimentado a 3,3 V con conversor de nivel lógico (ver Fase 1).
// ----------------------------------------------------------------------------
// #define ENABLE_LORA

#if defined(ENABLE_LORA)
constexpr long LORA_FREQUENCY_HZ = 915E6;
constexpr uint8_t PIN_LORA_NSS = 10;
constexpr uint8_t PIN_LORA_RESET = 9;
constexpr uint8_t PIN_LORA_DIO0 = 2;
constexpr long LORA_SPI_FREQUENCY_HZ = 1E6;  // 1 MHz: margen para el conversor de nivel
constexpr uint8_t LORA_SYNC_WORD = 0x12;      // red privada (default de la librería): debe coincidir con tus nodos
#endif

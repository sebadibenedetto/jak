// =============================================================================
//  CommandParser.h — Parser JSON "en streaming" para los comandos PC → Arduino
//
//  ¿Por qué no usar ArduinoJson? Un comando ir_send de un aire acondicionado
//  puede traer 200–700 números. Guardar la línea completa (2–4 KB) o un
//  documento JSON en memoria no entra en los 2 KB de SRAM de un Uno.
//  Este parser procesa carácter por carácter y escribe los pulsos directo en el
//  buffer de emisión: en Uno/Nano como "ticks" de 50 µs (1 byte por pulso) y en
//  Mega como microsegundos exactos (2 bytes por pulso). Ver IrSendUnit en config.h.
//
//  Formato soportado (subconjunto de JSON suficiente para nuestro contrato):
//    {"cmd":"ir_send","id":7,"freq":38,"data":[9000,4500,560,560, ...]}
// =============================================================================
#pragma once

#include <Arduino.h>

#include "config.h"

class CommandParser {
 public:
  CommandParser(IrSendUnit* pulses, uint16_t capacity);

  // Procesa un carácter. Devuelve true cuando se completó una línea con un
  // objeto JSON: en ese momento se pueden consultar los getters. Luego llamar
  // a reset() antes de seguir alimentando caracteres.
  bool feed(char character);
  void reset();

  const char* command() const { return command_; }
  bool hasId() const { return hasId_; }
  long id() const { return id_; }
  uint8_t frequencyKhz() const { return frequencyKhz_; }
  uint16_t pulseCount() const { return pulseCount_; }
  bool overflowed() const { return overflowed_; }
  bool malformed() const { return malformed_; }
  // true si estamos a mitad de una línea (ya llegó '{' pero no '\n').
  bool lineInProgress() const { return sawObject_; }

  static constexpr uint8_t MICROS_PER_TICK_VALUE = 50;

 private:
  static constexpr uint8_t KEY_SIZE = 12;
  static constexpr uint8_t TEXT_SIZE = 24;

  void appendTextChar(char character);
  void finishString();
  void finishNumber();
  void storePulse(uint32_t microseconds);

  IrSendUnit* pulses_;
  uint16_t capacity_;

  char key_[KEY_SIZE];
  char text_[TEXT_SIZE];
  char command_[TEXT_SIZE];
  uint8_t textLength_;

  int8_t objectDepth_;
  int8_t arrayDepth_;
  bool sawObject_;
  bool expectKey_;
  bool inString_;
  bool escapeNext_;
  bool inNumber_;
  bool inFraction_;
  bool negative_;
  bool inDataArray_;
  uint32_t number_;

  bool hasId_;
  long id_;
  uint8_t frequencyKhz_;
  uint16_t pulseCount_;
  bool overflowed_;
  bool malformed_;
};

// =============================================================================
//  CommandParser.h — Parser JSON "en streaming" para los comandos PC → Arduino
//
//  Procesa carácter por carácter, sin guardar la línea completa ni crear un
//  documento JSON en memoria (útil en los 2 KB de SRAM de un Uno). Extrae solo
//  lo que el contrato necesita: "cmd", "id" y el arreglo "code" (bytes NEC).
//
//  Formato soportado (subconjunto de JSON suficiente para nuestro contrato):
//    {"cmd":"ir_send","id":7,"code":[0,255,69]}
// =============================================================================
#pragma once

#include <Arduino.h>

class CommandParser {
 public:
  static constexpr uint8_t MAX_CODE_BYTES = 8;  // el contrato usa 3; margen para el futuro

  CommandParser();

  // Procesa un carácter. Devuelve true cuando se completó una línea con un
  // objeto JSON: en ese momento se pueden consultar los getters. Luego llamar
  // a reset() antes de seguir alimentando caracteres.
  bool feed(char character);
  void reset();

  const char* command() const { return command_; }
  bool hasId() const { return hasId_; }
  long id() const { return id_; }
  const uint8_t* code() const { return code_; }
  uint8_t codeLength() const { return codeLength_; }
  bool codeInvalid() const { return codeInvalid_; }  // algún valor fuera de 0..255 o sobran bytes
  bool malformed() const { return malformed_; }
  // true si estamos a mitad de una línea (ya llegó '{' pero no '\n').
  bool lineInProgress() const { return sawObject_; }

 private:
  static constexpr uint8_t KEY_SIZE = 12;
  static constexpr uint8_t TEXT_SIZE = 24;

  void appendTextChar(char character);
  void finishString();
  void finishNumber();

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
  bool inCodeArray_;
  uint32_t number_;

  bool hasId_;
  long id_;
  uint8_t code_[MAX_CODE_BYTES];
  uint8_t codeLength_;
  bool codeInvalid_;
  bool malformed_;
};

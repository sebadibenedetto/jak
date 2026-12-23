// =============================================================================
//  CommandParser.cpp — Implementación del parser en streaming
// =============================================================================
#include "CommandParser.h"

#include <string.h>

CommandParser::CommandParser() {
  reset();
}

void CommandParser::reset() {
  key_[0] = '\0';
  text_[0] = '\0';
  command_[0] = '\0';
  textLength_ = 0;
  objectDepth_ = 0;
  arrayDepth_ = 0;
  sawObject_ = false;
  expectKey_ = false;
  inString_ = false;
  escapeNext_ = false;
  inNumber_ = false;
  inFraction_ = false;
  negative_ = false;
  inCodeArray_ = false;
  number_ = 0;
  hasId_ = false;
  id_ = 0;
  codeLength_ = 0;
  codeInvalid_ = false;
  malformed_ = false;
}

bool CommandParser::feed(char character) {
  if (character == '\r') {
    return false;
  }

  // ---- Fin de línea: el comando está completo ------------------------------
  if (character == '\n') {
    if (inNumber_) {
      finishNumber();
    }
    if (!sawObject_) {
      reset();  // línea vacía o basura sin '{': la ignoramos en silencio
      return false;
    }
    if (inString_ || objectDepth_ != 0 || arrayDepth_ != 0) {
      malformed_ = true;
    }
    return true;
  }

  // ---- Dentro de un string -------------------------------------------------
  if (inString_) {
    if (escapeNext_) {
      escapeNext_ = false;
      appendTextChar(character);
    } else if (character == '\\') {
      escapeNext_ = true;
    } else if (character == '"') {
      inString_ = false;
      finishString();
    } else {
      appendTextChar(character);
    }
    return false;
  }

  // ---- Dentro de un número -------------------------------------------------
  if (inNumber_) {
    if (character >= '0' && character <= '9') {
      if (!inFraction_ && number_ < 1000000UL) {
        number_ = number_ * 10 + static_cast<uint32_t>(character - '0');
      }
      return false;
    }
    if (character == '.') {
      inFraction_ = true;  // ignoramos decimales: id y bytes son enteros
      return false;
    }
    finishNumber();  // cualquier otro carácter cierra el número y se procesa abajo
  }

  // ---- Estructura JSON -----------------------------------------------------
  switch (character) {
    case '{':
      // El contrato no usa objetos anidados: un '{' a mitad de un objeto significa
      // que la línea anterior se cortó (se perdieron bytes). Resincronizamos.
      if (objectDepth_ > 0) {
        reset();
      }
      objectDepth_++;
      sawObject_ = true;
      expectKey_ = true;
      break;
    case '}':
      objectDepth_--;
      expectKey_ = false;
      break;
    case '[':
      arrayDepth_++;
      if (objectDepth_ == 1 && arrayDepth_ == 1 && strcmp(key_, "code") == 0) {
        inCodeArray_ = true;
      }
      break;
    case ']':
      arrayDepth_--;
      if (arrayDepth_ <= 0) {
        arrayDepth_ = 0;
        inCodeArray_ = false;
      }
      break;
    case ',':
      if (arrayDepth_ == 0) {
        expectKey_ = true;
      }
      break;
    case ':':
      expectKey_ = false;
      break;
    case '"':
      inString_ = true;
      textLength_ = 0;
      text_[0] = '\0';
      break;
    case ' ':
    case '\t':
      break;
    default:
      if ((character >= '0' && character <= '9') || character == '-') {
        inNumber_ = true;
        inFraction_ = false;
        negative_ = (character == '-');
        number_ = negative_ ? 0 : static_cast<uint32_t>(character - '0');
      }
      // Literales true/false/null: no los usamos, se ignoran.
      break;
  }
  return false;
}

void CommandParser::appendTextChar(char character) {
  if (textLength_ < TEXT_SIZE - 1) {
    text_[textLength_++] = character;
    text_[textLength_] = '\0';
  }
}

void CommandParser::finishString() {
  if (expectKey_) {
    strncpy(key_, text_, KEY_SIZE - 1);
    key_[KEY_SIZE - 1] = '\0';
    expectKey_ = false;
    return;
  }
  if (objectDepth_ == 1 && arrayDepth_ == 0 && strcmp(key_, "cmd") == 0) {
    strncpy(command_, text_, TEXT_SIZE - 1);
    command_[TEXT_SIZE - 1] = '\0';
  }
}

void CommandParser::finishNumber() {
  inNumber_ = false;
  if (inCodeArray_) {
    // Cada elemento de "code" debe ser un byte (0..255) y no puede sobrar ninguno.
    if (negative_ || number_ > 255 || codeLength_ >= MAX_CODE_BYTES) {
      codeInvalid_ = true;
      return;
    }
    code_[codeLength_++] = static_cast<uint8_t>(number_);
    return;
  }
  if (objectDepth_ != 1 || arrayDepth_ != 0) {
    return;
  }
  if (strcmp(key_, "id") == 0) {
    id_ = negative_ ? -static_cast<long>(number_) : static_cast<long>(number_);
    hasId_ = true;
  }
}

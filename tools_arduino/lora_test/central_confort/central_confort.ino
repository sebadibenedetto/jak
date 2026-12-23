// =============================================================================
//  Central de Confort y Salud Ambiental — Firmware v2.0.0
//  Placas: Arduino Uno / Nano / Mega 2560 (100 % Arduino, sin Wi-Fi)
//  Infrarrojo: transceptor serie YS-IRTM (protocolo NEC, UART 9600 baudios)
//
//  Responsabilidades (y nada más):
//    1. Leer CO2 / temperatura / humedad del SCD40 y publicarlos.
//    2. Aprender códigos NEC: el YS-IRTM decodifica el control y nos manda 3 bytes.
//    3. Emitir códigos NEC: le pedimos al YS-IRTM "A1 F1 xx yy zz".
//    4. (Opcional) Reenviar telemetría de nodos LoRa.
//
//  Contrato serie con la PC: NDJSON a 115200 baudios (un objeto JSON por línea).
//    Arduino → PC : hello | telemetry | ir_captured | ack | err
//    PC → Arduino : ping | ir_learn_start | ir_learn_cancel | ir_send
//  La lógica "inteligente" (alertas, reglas, horarios) vive en el backend.
// =============================================================================
#include "config.h"

#include <Wire.h>
#include <SensirionI2cScd4x.h>

#if !IR_USE_HARDWARE_SERIAL1
#include <AltSoftSerial.h>  // UART por Timer1: RX = D8, TX = D9 (fijos)
#endif

#include "CommandParser.h"

#if defined(ENABLE_LORA)
#include <SPI.h>
#include <LoRa.h>
#endif

// -----------------------------------------------------------------------------
//  Estado global
// -----------------------------------------------------------------------------
SensirionI2cScd4x scd4x;
bool sensorReady = false;
unsigned long lastSensorPollMs = 0;
unsigned long lastSensorRetryMs = 0;

#if IR_USE_HARDWARE_SERIAL1
HardwareSerial& irModule = Serial1;  // Mega: UART por hardware (pines 18/19)
#else
AltSoftSerial irModule;              // Uno/Nano: segundo UART sin bloquear interrupciones
#endif

CommandParser parser;

// Recepción de bytes desde el YS-IRTM (cada código NEC llega como 3 bytes seguidos).
uint8_t irRxBuffer[NEC_CODE_BYTES];
uint8_t irRxCount = 0;
unsigned long irLastByteMs = 0;
unsigned long irIgnoreUntilMs = 0;

bool learning = false;
unsigned long learnDeadlineMs = 0;
bool learnHasId = false;
long learnRequestId = 0;

#if defined(ENABLE_LORA)
bool loraReady = false;
#endif

// -----------------------------------------------------------------------------
//  Emisión de mensajes (Arduino → PC)
//  Se escribe con Serial.print directo: sin String ni buffers intermedios.
// -----------------------------------------------------------------------------
void printIdField(bool hasId, long id) {
  if (hasId) {
    Serial.print(F(",\"id\":"));
    Serial.print(id);
  }
}


void sendHello() {
  Serial.println(F("{\"type\":\"hello\",\"fw\":\"" FIRMWARE_VERSION "\",\"board\":\"" BOARD_NAME
                   "\",\"ir\":\"" IR_MODULE_NAME "\"}"));
}

void sendAck(const char* command, bool hasId, long id) {
  Serial.print(F("{\"type\":\"ack\",\"cmd\":\""));
  Serial.print(command);
  Serial.print('"');
  printIdField(hasId, id);
  Serial.println('}');
}

// "command" puede ser nullptr para errores no asociados a un comando.
void sendError(const char* command, bool hasId, long id, const __FlashStringHelper* code,
               const __FlashStringHelper* detail) {
  Serial.print(F("{\"type\":\"err\""));
  if (command != nullptr && command[0] != '\0') {
    Serial.print(F(",\"cmd\":\""));
    Serial.print(command);
    Serial.print('"');
  }
  printIdField(hasId, id);
  Serial.print(F(",\"code\":\""));
  Serial.print(code);
  Serial.print(F("\",\"detail\":\""));
  Serial.print(detail);
  Serial.println(F("\"}"));
}

void sendTelemetry(uint16_t co2, float temperature, float humidity) {
  Serial.print(F("{\"type\":\"telemetry\",\"co2\":"));
  Serial.print(co2);
  Serial.print(F(",\"temp\":"));
  Serial.print(temperature, 1);
  Serial.print(F(",\"hum\":"));
  Serial.print(humidity, 1);
  Serial.println('}');
}

// -----------------------------------------------------------------------------
//  Sensor SCD40
// -----------------------------------------------------------------------------
void initSensor() {
  Wire.begin();
  scd4x.begin(Wire, SCD40_I2C_ADDR_62);
  delay(30);
  scd4x.wakeUp();                   // puede fallar si ya estaba despierto: es normal
  scd4x.stopPeriodicMeasurement();  // estado conocido tras un reset del Arduino
  scd4x.reinit();

  int16_t error = scd4x.startPeriodicMeasurement();  // un dato nuevo cada ~5 s
  sensorReady = (error == 0);
  if (!sensorReady) {
    sendError(nullptr, false, 0, F("sensor_error"), F("SCD40 no responde: revisar SDA/SCL/VCC/GND"));
  }
}

void pollSensor(unsigned long nowMs) {
  if (!sensorReady) {
    if (nowMs - lastSensorRetryMs >= SENSOR_RETRY_MS) {
      lastSensorRetryMs = nowMs;
      initSensor();
    }
    return;
  }
  if (nowMs - lastSensorPollMs < SENSOR_POLL_MS) {
    return;
  }
  lastSensorPollMs = nowMs;

  bool dataReady = false;
  if (scd4x.getDataReadyStatus(dataReady) != 0) {
    sensorReady = false;
    lastSensorRetryMs = nowMs;
    sendError(nullptr, false, 0, F("sensor_error"), F("Fallo I2C al consultar el SCD40"));
    return;
  }
  if (!dataReady) {
    return;
  }

  uint16_t co2 = 0;
  float temperature = 0.0f;
  float humidity = 0.0f;
  if (scd4x.readMeasurement(co2, temperature, humidity) != 0) {
    sendError(nullptr, false, 0, F("sensor_error"), F("Lectura invalida del SCD40"));
    return;
  }
  if (co2 == 0) {
    return;  // el primer dato tras el arranque puede venir en 0: se descarta
  }
  sendTelemetry(co2, temperature, humidity);
}

// -----------------------------------------------------------------------------
//  Infrarrojo (YS-IRTM): recepción y aprendizaje
//
//  El módulo decodifica NEC por su cuenta y, por cada botón recibido, escribe
//  3 bytes en su TXD: dirección alta, dirección baja y comando. No hay
//  separador: delimitamos cada código por cantidad (3) y por silencio (30 ms).
//  Mientras NO estamos aprendiendo, esos bytes se leen y se descartan.
// -----------------------------------------------------------------------------
void printHexByte(uint8_t value) {
  const char digits[] = "0123456789ABCDEF";
  Serial.print(digits[value >> 4]);
  Serial.print(digits[value & 0x0F]);
}

void emitCapturedCode(const uint8_t* code) {
  Serial.print(F("{\"type\":\"ir_captured\",\"protocol\":\"NEC\""));
  printIdField(learnHasId, learnRequestId);
  Serial.print(F(",\"code\":["));
  for (uint8_t index = 0; index < NEC_CODE_BYTES; index++) {
    if (index > 0) {
      Serial.print(',');
    }
    Serial.print(code[index]);
  }
  Serial.print(F("],\"hex\":\""));
  for (uint8_t index = 0; index < NEC_CODE_BYTES; index++) {
    if (index > 0) {
      Serial.print(' ');
    }
    printHexByte(code[index]);
  }
  Serial.println(F("\"}"));
}

void startLearning(bool hasId, long id) {
  learning = true;
  learnHasId = hasId;
  learnRequestId = id;
  learnDeadlineMs = millis() + IR_LEARN_TIMEOUT_MS;
  irRxCount = 0;  // descartamos restos de códigos anteriores
  sendAck("ir_learn_start", hasId, id);
}

void stopLearning() {
  learning = false;
}

void onIrCodeReceived(const uint8_t* code) {
  if (!learning || static_cast<long>(millis() - irIgnoreUntilMs) < 0) {
    return;  // nadie lo pidió, o es el eco de nuestra propia emisión
  }
  emitCapturedCode(code);
  stopLearning();
}

void pollIrModule(unsigned long nowMs) {
  // Si pasó demasiado tiempo desde el último byte, el código anterior quedó
  // incompleto (ruido o byte perdido): empezamos de nuevo.
  if (irRxCount > 0 && nowMs - irLastByteMs > IR_FRAME_GAP_MS) {
    irRxCount = 0;
  }
  while (irModule.available() > 0) {
    irRxBuffer[irRxCount++] = static_cast<uint8_t>(irModule.read());
    irLastByteMs = nowMs;
    if (irRxCount == NEC_CODE_BYTES) {
      onIrCodeReceived(irRxBuffer);
      irRxCount = 0;
    }
  }
}

void pollLearningTimeout(unsigned long nowMs) {
  if (learning && static_cast<long>(nowMs - learnDeadlineMs) >= 0) {
    stopLearning();
    sendError("ir_learn_start", learnHasId, learnRequestId, F("ir_timeout"),
              F("No se recibio ningun codigo NEC a tiempo"));
  }
}

// -----------------------------------------------------------------------------
//  Infrarrojo (YS-IRTM): emisión
//  Trama hacia el módulo: [dirección A1] [F1 = emitir] [byte 1] [byte 2] [byte 3]
//  El módulo agrega el byte de comando invertido de NEC y responde 0xF1.
// -----------------------------------------------------------------------------
bool transmitNec(const uint8_t* code) {
  irRxCount = 0;
  while (irModule.available() > 0) {
    irModule.read();  // limpiamos restos antes de esperar la confirmación
  }
  const uint8_t frame[5] = {IR_MODULE_ADDRESS, IR_CMD_TRANSMIT, code[0], code[1], code[2]};
  irModule.write(frame, sizeof(frame));
  if (!IR_REQUIRE_MODULE_ACK) {
    return true;
  }
  const unsigned long startMs = millis();
  while (millis() - startMs < IR_ACK_TIMEOUT_MS) {
    if (irModule.available() > 0 && irModule.read() == IR_CMD_TRANSMIT) {
      return true;
    }
  }
  return false;
}

void handleIrSend() {
  const char* command = parser.command();
  if (parser.codeInvalid() || parser.codeLength() != NEC_CODE_BYTES) {
    sendError(command, parser.hasId(), parser.id(), F("bad_code"),
              F("code debe ser [addr_hi, addr_lo, cmd] con valores 0..255"));
    return;
  }
  const bool sent = transmitNec(parser.code());
  // El receptor del propio módulo puede "escucharse": ignoramos lo que llegue enseguida.
  irIgnoreUntilMs = millis() + IR_IGNORE_AFTER_SEND_MS;
  if (sent) {
    sendAck(command, parser.hasId(), parser.id());
  } else {
    sendError(command, parser.hasId(), parser.id(), F("ir_module_timeout"),
              F("El YS-IRTM no confirmo: revisar TXD/RXD cruzados, 5V y GND"));
  }
}

// -----------------------------------------------------------------------------
//  Despacho de comandos (PC → Arduino)
// -----------------------------------------------------------------------------
void dispatchCommand() {
  const char* command = parser.command();

  if (parser.malformed() || command[0] == '\0') {
    sendError(command, parser.hasId(), parser.id(), F("bad_json"), F("Linea JSON invalida o sin cmd"));
    return;
  }
  if (strcmp(command, "ping") == 0) {
    sendAck(command, parser.hasId(), parser.id());
  } else if (strcmp(command, "ir_learn_start") == 0) {
    startLearning(parser.hasId(), parser.id());
  } else if (strcmp(command, "ir_learn_cancel") == 0) {
    stopLearning();
    sendAck(command, parser.hasId(), parser.id());
  } else if (strcmp(command, "ir_send") == 0) {
    handleIrSend();
  } else {
    sendError(command, parser.hasId(), parser.id(), F("unknown_cmd"), F("Comando desconocido"));
  }
}

void pollSerial() {
  while (Serial.available() > 0) {
    const char character = static_cast<char>(Serial.read());
    if (parser.feed(character)) {
      dispatchCommand();
      parser.reset();
    }
  }
}


// -----------------------------------------------------------------------------
//  Puente LoRa opcional
//  Paquete de texto esperado desde cada nodo:  N=dormitorio;T=21.4;H=55.2
//  Se reenvía como: {"type":"telemetry","node":"dormitorio","temp":21.4,"hum":55.2,"rssi":-87}
// -----------------------------------------------------------------------------
#if defined(ENABLE_LORA)
void initLora() {
  LoRa.setPins(PIN_LORA_NSS, PIN_LORA_RESET, PIN_LORA_DIO0);
  LoRa.setSPIFrequency(LORA_SPI_FREQUENCY_HZ);
  loraReady = LoRa.begin(LORA_FREQUENCY_HZ);
  if (loraReady) {
    LoRa.setSyncWord(LORA_SYNC_WORD);
  } else {
    sendError(nullptr, false, 0, F("lora_error"), F("Modulo LoRa no detectado"));
  }
}

bool isSafeNodeChar(char character) {
  return (character >= 'a' && character <= 'z') || (character >= 'A' && character <= 'Z') ||
         (character >= '0' && character <= '9') || character == '_' || character == '-';
}

void pollLora() {
  if (!loraReady || LoRa.parsePacket() == 0) {
    return;
  }
  char packet[48];
  uint8_t length = 0;
  while (LoRa.available() && length < sizeof(packet) - 1) {
    packet[length++] = static_cast<char>(LoRa.read());
  }
  packet[length] = '\0';
  while (LoRa.available()) {
    LoRa.read();  // descartar excedente
  }

  char node[16] = "";
  char temperature[8] = "";
  char humidity[8] = "";
  char* context = nullptr;
  for (char* field = strtok_r(packet, ";", &context); field != nullptr; field = strtok_r(nullptr, ";", &context)) {
    if (field[0] == '\0' || field[1] != '=') {
      continue;
    }
    const char* value = field + 2;
    if (field[0] == 'N') {
      strncpy(node, value, sizeof(node) - 1);
      node[sizeof(node) - 1] = '\0';
    } else if (field[0] == 'T') {
      strncpy(temperature, value, sizeof(temperature) - 1);
      temperature[sizeof(temperature) - 1] = '\0';
    } else if (field[0] == 'H') {
      strncpy(humidity, value, sizeof(humidity) - 1);
      humidity[sizeof(humidity) - 1] = '\0';
    }
  }
  if (node[0] == '\0' || temperature[0] == '\0') {
    return;
  }
  for (uint8_t index = 0; node[index] != '\0'; index++) {
    if (!isSafeNodeChar(node[index])) {
      return;  // nombre con caracteres raros: no lo reenviamos (protege el JSON)
    }
  }
  const float temperatureValue = atof(temperature);
  Serial.print(F("{\"type\":\"telemetry\",\"node\":\""));
  Serial.print(node);
  Serial.print(F("\",\"temp\":"));
  Serial.print(temperatureValue, 1);
  if (humidity[0] != '\0') {
    Serial.print(F(",\"hum\":"));
    Serial.print(atof(humidity), 1);
  }
  Serial.print(F(",\"rssi\":"));
  Serial.print(LoRa.packetRssi());
  Serial.println('}');
}
#endif

// -----------------------------------------------------------------------------
//  setup / loop
// -----------------------------------------------------------------------------
void setup() {
  Serial.begin(SERIAL_BAUD);
  irModule.begin(IR_MODULE_BAUD);
  initSensor();
#if defined(ENABLE_LORA)
  initLora();
#endif
  sendHello();
}

void loop() {
  const unsigned long nowMs = millis();
  pollSerial();
  pollIrModule(nowMs);
  pollLearningTimeout(nowMs);
  // Mientras llega un comando no hacemos I2C: el buffer de recepción serie
  // del AVR es de solo 64 bytes y no queremos perder caracteres.
  if (!parser.lineInProgress()) {
    pollSensor(nowMs);
#if defined(ENABLE_LORA)
    pollLora();
#endif
  }
}

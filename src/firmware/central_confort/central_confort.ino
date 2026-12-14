// =============================================================================
//  Central de Confort y Salud Ambiental — Firmware v1.0.0
//  Placas: Arduino Uno / Nano / Mega 2560 (100 % Arduino, sin Wi-Fi)
//
//  Responsabilidades (y nada más):
//    1. Leer CO2 / temperatura / humedad del SCD40 y publicarlos.
//    2. Capturar tramas IR crudas (modo aprendizaje) con el KY-022.
//    3. Emitir tramas IR crudas con el LED IR + transistor NPN.
//    4. (Opcional) Reenviar telemetría de nodos LoRa.
//
//  Contrato serie: NDJSON a 115200 baudios (un objeto JSON por línea).
//    Arduino → PC : hello | telemetry | ir_captured | ack | err
//    PC → Arduino : ping | ir_learn_start | ir_learn_cancel | ir_send
//  La lógica "inteligente" (alertas, reglas, horarios) vive en el backend.
// =============================================================================
#include "config.h"  // define RAW_BUFFER_LENGTH: debe ir ANTES de IRremote

#include <Wire.h>
#include <SensirionI2cScd4x.h>

// Silencio que da por terminada una trama (12 ms en Uno/Nano, 40 ms en Mega:
// ver config.h). El valor por defecto de IRremote (8 ms) cortaría muchos aires.
#define RECORD_GAP_MICROS IR_RECORD_GAP_MICROS
#define NO_LED_FEEDBACK_CODE  // ahorra flash/RAM: no usamos el LED de feedback
#include <IRremote.hpp>

// Salvaguarda: si alguien activa SEND_PWM_BY_TIMER, IRremote fija el pin de
// emisión por hardware y IrSender.begin(PIN_IR_SENDER) dejaría de significar
// "emití por el pin 3". Preferimos que no compile a que falle en silencio.
#if defined(IR_SEND_PIN)
#error "IR_SEND_PIN definido: este firmware usa PWM por software en PIN_IR_SENDER"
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

IrSendUnit sendBuffer[MAX_IR_PULSES];  // buffer de emisión (ticks en Uno/Nano, µs en Mega)
CommandParser parser(sendBuffer, MAX_IR_PULSES);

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
  Serial.print(F("{\"type\":\"hello\",\"fw\":\"" FIRMWARE_VERSION "\",\"board\":\"" BOARD_NAME
                 "\",\"max_pulses\":"));
  Serial.print(MAX_IR_PULSES);
  Serial.println(F("}"));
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
//  Infrarrojo: aprendizaje
// -----------------------------------------------------------------------------
void startLearning(bool hasId, long id) {
  learning = true;
  learnHasId = hasId;
  learnRequestId = id;
  learnDeadlineMs = millis() + IR_LEARN_TIMEOUT_MS;
  IrReceiver.start();
  sendAck("ir_learn_start", hasId, id);
}

void stopLearning() {
  learning = false;
  IrReceiver.stop();
}

// Publica la trama capturada en microsegundos, alternando marca y espacio.
void emitCapturedFrame() {
  const IRRawlenType rawLength = IrReceiver.decodedIRData.rawlen;  // incluye rawbuf[0]
  Serial.print(F("{\"type\":\"ir_captured\",\"protocol\":\"RAW\",\"decoded\":\""));
  Serial.print(getProtocolString(IrReceiver.decodedIRData.protocol));
  Serial.print('"');
  printIdField(learnHasId, learnRequestId);
  Serial.print(F(",\"freq\":"));
  Serial.print(IR_DEFAULT_FREQUENCY_KHZ);
  Serial.print(F(",\"data\":["));
  for (IRRawlenType index = 1; index < rawLength; index++) {
    uint32_t micros = static_cast<uint32_t>(IrReceiver.irparams.rawbuf[index]) * MICROS_PER_TICK;
    if (micros > 65000UL) {
      micros = 65000UL;  // tope del contrato (IRSignal en el backend)
    }
    // Compensación: el receptor "estira" las marcas y "encoge" los espacios.
    if (index & 1) {
      micros = (micros > MARK_EXCESS_MICROS) ? micros - MARK_EXCESS_MICROS : micros;
    } else {
      micros += MARK_EXCESS_MICROS;
    }
    if (index > 1) {
      Serial.print(',');
    }
    Serial.print(micros);
  }
  Serial.println(F("]}"));
}

void pollLearning(unsigned long nowMs) {
  if (!learning) {
    return;
  }
  if (static_cast<long>(nowMs - learnDeadlineMs) >= 0) {
    stopLearning();
    sendError("ir_learn_start", learnHasId, learnRequestId, F("ir_timeout"),
              F("No se recibio ninguna senal IR a tiempo"));
    return;
  }
  if (!IrReceiver.decode()) {
    return;
  }

  if (IrReceiver.decodedIRData.flags & IRDATA_FLAGS_WAS_OVERFLOW) {
    stopLearning();
    sendError("ir_learn_start", learnHasId, learnRequestId, F("ir_overflow"),
              F("Trama mas larga que el buffer: usar Arduino Mega"));
    return;
  }

  const uint16_t pulses = IrReceiver.decodedIRData.rawlen - 1;
  if (pulses < IR_MIN_CAPTURE_PULSES) {
    IrReceiver.resume();  // ruido o "repeat code" de NEC: seguimos escuchando
    return;
  }

  emitCapturedFrame();
  stopLearning();
}

// -----------------------------------------------------------------------------
//  Infrarrojo: emisión
// -----------------------------------------------------------------------------
void handleIrSend() {
  const char* command = parser.command();
  if (parser.overflowed()) {
    sendError(command, parser.hasId(), parser.id(), F("ir_too_long"),
              F("La trama supera max_pulses de esta placa"));
    return;
  }
  uint16_t count = parser.pulseCount();
  if (count < 3) {
    sendError(command, parser.hasId(), parser.id(), F("ir_empty"), F("data debe tener pulsos"));
    return;
  }
  if ((count & 1) == 0) {
    count--;  // una trama válida empieza y termina con marca: descartamos el último espacio
  }
  const uint8_t frequency = parser.frequencyKhz() != 0 ? parser.frequencyKhz() : IR_DEFAULT_FREQUENCY_KHZ;

  const bool wasLearning = learning;
  if (wasLearning) {
    IrReceiver.stop();  // no escuchar nuestro propio eco
  }
  IrSender.sendRaw(sendBuffer, count, frequency);  // el compilador elige la versión ticks o µs
  if (wasLearning) {
    IrReceiver.start();
  }
  sendAck(command, parser.hasId(), parser.id());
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
  IrSender.begin(PIN_IR_SENDER);
  IrReceiver.begin(PIN_IR_RECEIVER, DISABLE_LED_FEEDBACK);
  IrReceiver.stop();  // solo escuchamos en modo aprendizaje
  initSensor();
#if defined(ENABLE_LORA)
  initLora();
#endif
  sendHello();
}

void loop() {
  const unsigned long nowMs = millis();
  pollSerial();
  pollLearning(nowMs);
  // Mientras llega un comando largo no hacemos I2C: el buffer de recepción
  // serie del AVR es de solo 64 bytes y no queremos perder caracteres.
  if (!parser.lineInProgress()) {
    pollSensor(nowMs);
#if defined(ENABLE_LORA)
    pollLora();
#endif
  }
}

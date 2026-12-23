// Prueba del YS-IRTM en Uno/Nano: TXD del módulo → D8, RXD del módulo → D9.
#include <AltSoftSerial.h>

AltSoftSerial irModule;  // RX = D8, TX = D9
uint8_t lastCode[3] = {0, 0, 0};
uint8_t received = 0;

void setup() {
  Serial.begin(115200);
  irModule.begin(9600);
  Serial.println(F("Apunta un control al YS-IRTM y presiona botones. Escribi 'e' para re-emitir."));
}

void loop() {
  while (irModule.available() > 0) {
    lastCode[received++] = irModule.read();
    if (received == 3) {
      received = 0;
      Serial.print(F("Codigo NEC recibido: "));
      for (uint8_t index = 0; index < 3; index++) {
        if (lastCode[index] < 0x10) Serial.print('0');
        Serial.print(lastCode[index], HEX);
        Serial.print(' ');
      }
      Serial.println();
    }
  }
  if (Serial.available() > 0 && Serial.read() == 'e') {
    const uint8_t frame[5] = {0xA1, 0xF1, lastCode[0], lastCode[1], lastCode[2]};
    irModule.write(frame, sizeof(frame));
    Serial.println(F("Emitido. El modulo deberia responder F1."));
  }
}

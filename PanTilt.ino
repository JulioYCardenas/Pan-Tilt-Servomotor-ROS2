#include <Servo.h>

const int PIN_PAN = 5;
const int PIN_TILT = 6;

Servo servoPan;
Servo servoTilt;

String bufferSerie = "";

void procesarLinea() {
  // Quitar espacios y saltos de línea sobrantes
  bufferSerie.trim();

  // Buscar el espacio que separa los dos números ("90 90")
  int espacio = bufferSerie.indexOf(' ');

  // Si no hay espacio, el mensaje no es válido
  if (espacio == -1) {
    return;
  }

  // Separar el texto en dos partes y convertirlas a número
  int anguloPan = bufferSerie.substring(0, espacio).toInt();
  int anguloTilt = bufferSerie.substring(espacio + 1).toInt();

  // Limitar entre 0 y 180 grados
  anguloPan = constrain(anguloPan, 0, 180);
  anguloTilt = constrain(anguloTilt, 0, 180);

  // Mover los servos
  servoPan.write(anguloPan);
  servoTilt.write(anguloTilt);
}

void setup() {
  Serial.begin(115200);

  servoPan.attach(PIN_PAN);
  servoTilt.attach(PIN_TILT);

  // Posición HOME
  servoPan.write(90);
  servoTilt.write(130);
}

void loop() {
  while (Serial.available() > 0) {
    char c = Serial.read();

    if (c == '\n') {
      // Llegó el mensaje completo, procesarlo
      procesarLinea();
      bufferSerie = "";
    } else if (c != '\r') {
      // Ir armando el mensaje letra por letra
      bufferSerie += c;
    }
  }
}

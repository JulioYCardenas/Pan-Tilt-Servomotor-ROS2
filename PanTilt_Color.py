import cv2
import numpy as np
import serial
import time

arduino = serial.Serial('/dev/ttyUSB0', 115200, timeout=0.1)
time.sleep(2)   # el Arduino se reinicia al abrir el puerto serial

PX_POR_GRADO = 1         # equivalencia: 1° = 12 px. Ajusta según tu cámara.

# Variables del PID para cada eje (90 = HOME)
error_anterior_x, suma_error_x, pos_actual_x = 0, 0, 90    # pan
error_anterior_y, suma_error_y, pos_actual_y = 0, 0, 130   # tilt

Kp_x, Ki_x, Kd_x = 0.022, 0.0, 0.011
Kp_y, Ki_y, Kd_y = 0.011, 0.0, 0.0

# ---------- Rangos del color rojo en HSV ----------
# El rojo está en los dos extremos del tono (H), por eso son dos rangos
rojo_bajo_1 = np.array([0, 120, 70])
rojo_alto_1 = np.array([10, 255, 255])
rojo_bajo_2 = np.array([170, 120, 70])
rojo_alto_2 = np.array([180, 255, 255])

# Si el rojo ocupa menos píxeles que esto, lo tomamos como ruido
AREA_MINIMA = 500

# Posición de los servos que se envía al final
salida_x = int(pos_actual_x)
salida_y = int(pos_actual_y)


def Rojo(frame):
    # Pasar de BGR a HSV
    hsv = cv2.cvtColor(frame, cv2.COLOR_BGR2HSV)

    # Crear la máscara con los dos rangos y unirlas
    mascara_1 = cv2.inRange(hsv, rojo_bajo_1, rojo_alto_1)
    mascara_2 = cv2.inRange(hsv, rojo_bajo_2, rojo_alto_2)
    mascara = cv2.bitwise_or(mascara_1, mascara_2)

    # Limpiar ruido pequeño
    mascara = cv2.erode(mascara, None, iterations=2)
    mascara = cv2.dilate(mascara, None, iterations=2)

    # Calcular el centroide con los momentos de la máscara
    momentos = cv2.moments(mascara)
    area = momentos["m00"]

    # Si casi no hay rojo, devolvemos None
    if area < AREA_MINIMA:
        return None, mascara

    x = int(momentos["m10"] / area)
    y = int(momentos["m01"] / area)

    return (x, y), mascara


cap = cv2.VideoCapture(2)

# Al iniciar, mandar los servos a HOME
#arduino.write("90 130\n".encode())

try:
    while True:
        ok, frame = cap.read()
        if not ok:
            print("No se pudo leer la cámara")
            break

        centro_x = frame.shape[1] / 2
        centro_y = frame.shape[0] / 2
        objetivo, mascara = Rojo(frame)

        if objetivo is not None:
            cx, cy = objetivo

            # ---------- PID eje X (pan) ----------
            error_px_x = centro_x - cx
            error_x = error_px_x / PX_POR_GRADO      # error en grados

            derivada_x = error_x - error_anterior_x
            suma_error_x += error_x
            error_anterior_x = error_x

            PID_x = Kp_x * error_x + Ki_x * suma_error_x + Kd_x * derivada_x

            pos_actual_x = pos_actual_x + PID_x

            # Limitar entre 0 y 180 grados
            if pos_actual_x < 0:
                pos_actual_x = 0
            if pos_actual_x > 180:
                pos_actual_x = 180

            # ---------- PID eje Y (tilt) ----------
            error_px_y = cy - centro_y
            error_y = error_px_y / PX_POR_GRADO      # error en grados

            derivada_y = error_y - error_anterior_y
            suma_error_y += error_y
            error_anterior_y = error_y

            PID_y = Kp_y * error_y + Ki_y * suma_error_y + Kd_y * derivada_y

            pos_actual_y = pos_actual_y + PID_y

            # Limitar entre 0 y 180 grados
            if pos_actual_y < 0:
                pos_actual_y = 0
            if pos_actual_y > 180:
                pos_actual_y = 180

            # ---------- Enviar pan y tilt en un solo mensaje ----------
            salida_x = int(round(pos_actual_x))
            salida_y = int(round(pos_actual_y))
            arduino.write(f'{salida_x} {salida_y}\n'.encode())

            print(f"Error X: {error_x:6.2f}°  Error Y: {error_y:6.2f}°  servo: {salida_x} {salida_y}")

        else:
            # Sin rojo: mantener los servos donde están
            salida_x = int(round(pos_actual_x))
            salida_y = int(round(pos_actual_y))
            arduino.write(f'{salida_x} {salida_y}\n'.encode())

        # Pausa corta para no saturar el puerto serial
        time.sleep(0.02)

        # Solo mostramos la máscara binaria
        cv2.namedWindow('Mascara', cv2.WINDOW_NORMAL)
        cv2.resizeWindow('Mascara', 800, 600)
        cv2.imshow('Mascara', mascara)

        if cv2.waitKey(1) == ord('q'):
            break

finally:
    # Esto se ejecuta siempre, aunque haya un error
    arduino.write("90 130\n".encode())   # regresar a HOME
    time.sleep(0.2)
    cap.release()
    cv2.destroyAllWindows()
    arduino.close()

import cv2
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision
import serial
import time

arduino = serial.Serial('/dev/ttyUSB0', 115200, timeout=0.1)
time.sleep(2)   # el Arduino se reinicia al abrir el puerto serial

PX_POR_GRADO = 1         # equivalencia: 1° = 12 px. Ajusta según tu cámara.

# Variables del PID para cada eje (90 = HOME)
error_anterior_x, suma_error_x, pos_actual_x = 0, 0, 90   # pan
error_anterior_y, suma_error_y, pos_actual_y = 0, 0, 130   # tilt

Kp_x, Ki_x, Kd_x = 0.022, 0.0, 0.011
Kp_y, Ki_y, Kd_y = 0.011, 0.0, 0.0

# Cargar el modelo de puntos de la cara
opciones_base = python.BaseOptions(model_asset_path="face_landmarker.task")
opciones = vision.FaceLandmarkerOptions(
    base_options=opciones_base,
    num_faces=1,
    min_face_detection_confidence=0.5
)
detector = vision.FaceLandmarker.create_from_options(opciones)


def Cara(frame):
    frame_rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    imagen_mp = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
    resultados = detector.detect(imagen_mp)

    alto, ancho, _ = frame.shape

    # Si no hay caras, devolvemos None
    if len(resultados.face_landmarks) == 0:
        return None

    # Tomamos la primera cara y el punto 197
    cara = resultados.face_landmarks[0]
    punto = cara[197]

    # Convertir de 0-1 a pixeles
    x = int(punto.x * ancho)
    y = int(punto.y * alto)

    # Dibujar el punto y sus coordenadas
    cv2.circle(frame, (x, y), 5, (0, 0, 255), -1)
    cv2.putText(frame, f"x={x} y={y}", (10, 30),
                cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)

    return x, y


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
        objetivo = Cara(frame)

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
            # Sin cara: mantener los servos donde están
            salida_x = int(round(pos_actual_x))
            salida_y = int(round(pos_actual_y))
            arduino.write(f'{salida_x} {salida_y}\n'.encode())

        time.sleep(0.02)

        cv2.namedWindow('Imagen', cv2.WINDOW_NORMAL)
        cv2.resizeWindow('Imagen', 800, 600)
        cv2.imshow('Imagen', frame)

        if cv2.waitKey(1) == ord('q'):
            break

finally:
    arduino.write(salida_x, " ", salida_y,"\n".encode()) 
    time.sleep(0.2)
    cap.release()
    cv2.destroyAllWindows()
    arduino.close()

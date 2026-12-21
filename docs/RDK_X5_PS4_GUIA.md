# Open Duck Mini en RDK X5 + IMU DFRobot SEN0253 (BNO055) + mando PS4

Este repo es una adaptación del [Open_Duck_Mini_Runtime](https://github.com/apirrone/Open_Duck_Mini_Runtime) (rama `v2`)
para nuestro hardware:

| | Original | Nuestra versión |
|---|---|---|
| Computadora | Raspberry Pi Zero 2W | **D-Robotics RDK X5 (8 GB)** |
| IMU | Adafruit BNO055 (I2C) | **DFRobot Gravity 10DOF SEN0253** (BNO055 + BMP280), I2C: **el mismo chip BNO055** |
| Mando | Xbox One | **PS4 DualShock 4** (USB o Bluetooth) |
| GPIO (sensores de pie) | adafruit blinka | **Hobot.GPIO** |
| Servos | Feetech STS3215 por USB (`/dev/ttyACM0`) | igual |
| Política | `BEST_WALK_ONNX_2.onnx` | igual (ya incluida en `policies/`) |

> El orden de las pruebas, con lo que debe cumplir cada una, está en **[PLAN_DE_PRUEBAS.md](PLAN_DE_PRUEBAS.md)**.
> Se trabaja desde la terminal de la RDK (por ejemplo, la terminal remota de RDK Studio), no desde Windows.

**Objetivo de esta etapa:** teleoperación con el mando PS4 (caminar + mover la cabeza). Ojos, antenas,
proyector y parlante quedan desactivados.

---

## Qué cambió respecto al repo original

- `mini_bdx_runtime/mini_bdx_runtime/bno055_imu.py`: **nuevo**, driver del BNO055 por I2C (smbus2). El driver
  original usa la librería adafruit blinka, que no es compatible con el RDK X5. Entrega lo mismo que el original:
  giroscopio en rad/s y acelerómetro en m/s² en el marco del robot (x adelante, y izquierda, z arriba). Como el chip es
  el mismo, los datos coinciden con los que usó la política de caminata.
- `mini_bdx_runtime/mini_bdx_runtime/ps4_controller.py`: **nuevo**, mando PS4 con la misma interfaz que
  `xbox_controller.py`, más zona muerta para los sticks, funciona sin pantalla (SSH) y, si el mando se
  desconecta, los comandos de caminata pasan a cero y se reconecta solo.
- `mini_bdx_runtime/mini_bdx_runtime/hardware.py`: **nuevo**, elige IMU, mando y sensores de pie según
  `~/duck_config.json` (`"platform": "rdk_x5"`).
- `feet_contacts.py`: soporta Hobot.GPIO (RDK X5), blinka (Raspberry Pi) o `none`.
- `duck_config.py`: nuevas secciones `serial_port`, `imu`, `gamepad` y `feet_contacts`.
- `scripts/v2_rl_walk_mujoco.py` y `scripts/head_puppet.py`: usan `hardware.py`; los módulos que solo
  existen en la Raspberry (ojos, antenas, etc.) se importan solo si están activados.
- `scripts/rdk_check_gamepad.py`, `scripts/rdk_check_imu.py` y `scripts/rdk_calibrate_imu.py`: **nuevos**, pruebas
  y calibración.
- `example_config_rdk_x5.json`, `rdk_x5/setup_rdk_x5.sh`, `policies/BEST_WALK_ONNX_2.onnx`.

Si `duck_config.json` no tiene la clave `"platform"`, el código se comporta igual que el original en la Raspberry Pi.

---

## 0. Conexiones

### IMU SEN0253 → header de 40 pines del RDK X5

| IMU (conector Gravity) | RDK X5 (pin físico) |
|---|---|
| `+` (VCC) | pin 1 (3.3 V) |
| `-` (GND) | pin 6 (GND) |
| `C` (SCL) | pin 5 (I2C5 SCL) |
| `D` (SDA) | pin 3 (I2C5 SDA) |

- Direcciones I2C: **BNO055 = 0x28** (la que usa la config por defecto; puede ser 0x29 según el pin `I2C_ADDR`)
  y **BMP280 = 0x76** (barómetro, no se usa).
- Los pines PS1/PS2 deben quedar en 0/0 (modo I2C, el valor de fábrica).
- Fija el IMU **rígido** al cuerpo del robot (sin espuma ni juego). La orientación no importa: se calibra en el paso 4.

### Sensores de pie (opcional pero recomendado, la política los usa)

Interruptor entre el GPIO y GND: pie izquierdo → **pin 15**, pie derecho → **pin 13** (son los mismos pines físicos
que BCM22/BCM27 en la Raspberry Pi). Si las lecturas "flotan", pon una resistencia de 10 kΩ de cada pin a 3.3 V.
Si no tienes sensores, en `~/duck_config.json` pon `"feet_contacts": {"backend": "none"}` (para pruebas; camina peor).

### Servos

La placa de servos va por USB al RDK X5, igual que en el original. Debe aparecer como `/dev/ttyACM0`
(o `/dev/ttyUSB0`: en ese caso cámbialo en `"serial_port"` de `~/duck_config.json`).

---

## 1. Instalación en el RDK X5

En el robot (por SSH):

```bash
git clone https://github.com/ygangles/robotito_YL.git ~/robotito
cd ~/robotito
bash rdk_x5/setup_rdk_x5.sh
# cierra la sesión SSH y vuelve a entrar
```

El script instala dependencias, crea el entorno virtual `~/venvs/openduck` (se activa solo al entrar),
agrega tu usuario a los grupos `dialout`, `i2c` e `input`, y copia la config de ejemplo a `~/duck_config.json`.

Comprobación rápida:

```bash
ls /dev/i2c-*            # debe existir /dev/i2c-5
sudo i2cdetect -y -r 5   # deben aparecer 28 (BNO055) y 76 (BMP280)
ls /dev/ttyACM*          # placa de servos
```

Si el IMU aparece en otro bus, cambia `"imu" → "i2c_bus"` en `~/duck_config.json`.

---

## 2. Emparejar el mando PS4

**Primero por USB** (más fácil para probar): conéctalo con cable y pasa al paso 3.

**Bluetooth:**

```bash
bluetoothctl
  power on
  agent on
  default-agent
  scan on
# en el mando: mantén SHARE + PS hasta que la luz parpadee rápido (doble destello)
# aparece "Wireless Controller" con su MAC
  pair XX:XX:XX:XX:XX:XX
  trust XX:XX:XX:XX:XX:XX
  connect XX:XX:XX:XX:XX:XX
  scan off
  exit
```

Después de `trust`, basta con apretar **PS** para que se reconecte solo.

---

## 3. Probar el mando (no mueve motores)

```bash
cd ~/robotito
python scripts/rdk_check_gamepad.py           # índices crudos de botones y ejes
python scripts/rdk_check_gamepad.py --mapped  # lo que recibirá el robot
```

Valores esperados (driver `hid-playstation` del kernel): botones cruz=0, círculo=1, triángulo=2, cuadrado=3,
L1=4, R1=5; ejes stick izq X=0, Y=1, L2=2, stick der X=3, Y=4, R2=5; cruceta = hat 0.

Si algún índice es distinto, corrígelo en `~/duck_config.json`, por ejemplo:

```json
"gamepad": { "type": "ps4", "deadzone": 0.08,
             "button_map": { "square": 2, "triangle": 3 },
             "axis_map":   { "right_x": 2 } }
```

En `--mapped`: stick izquierdo hacia arriba → `vx` positivo; stick izquierdo a la izquierda → `vy` positivo;
stick derecho a la izquierda → `yaw` positivo.

---

## 4. Probar y calibrar el IMU (no mueve motores)

```bash
python scripts/rdk_check_imu.py --raw    # datos del chip, calibración interna y frecuencia de lectura
```

Debe mostrar |a| ≈ 9.8 m/s² en reposo, una frecuencia de lectura de más de 50 Hz y `errors=0`.
`calib sys/gyr/acc/mag` es la autocalibración interna del BNO055 (0 a 3): el giroscopio llega a 3 tras unos segundos
quieto, y el magnetómetro sube moviendo el robot en forma de 8. No hace falta que todo llegue a 3 para caminar.

**Calibración guiada** (detecta cómo está montado el IMU y el bias del giroscopio, y lo guarda en `~/duck_config.json`):

```bash
python scripts/rdk_calibrate_imu.py
```

1. Robot **vertical y quieto**.
2. Robot **inclinado hacia adelante** (nariz abajo) unos 45° y quieto.
3. Comprobación: girar el robot **a la izquierda** (antihorario visto desde arriba), debe decir `OK`.

Verificación final:

```bash
python scripts/rdk_check_imu.py
```

| Movimiento | Lectura esperada |
|---|---|
| Vertical y quieto | accelero ≈ [0, 0, +9.8] |
| Nariz hacia abajo | accelero x **negativo** |
| Inclinar hacia su derecha | accelero y **positivo** |
| Girar a la izquierda | gyro z **positivo** |

---

## 5. Sensores de pie

```bash
python mini_bdx_runtime/mini_bdx_runtime/feet_contacts.py hobot
```

Apoya o presiona cada pie: debe pasar a `True`. Si da error de permisos con GPIO, prueba con
`sudo -E env PATH=$PATH python ...`.

---

## 6. Motores y offsets

> Sostén el robot o cuélgalo: los motores se van a mover.

```bash
python scripts/check_motors.py        # todos los IDs responden (piernas 10-14 y 20-24, cabeza 30-33)
python scripts/find_soft_offsets.py   # ajustar los offsets de cada articulación
```

Copia los offsets obtenidos a `"joints_offsets"` en `~/duck_config.json`.

---

## 7. Primera teleoperación: solo la cabeza

```bash
cd ~/robotito/scripts
python head_puppet.py
```

El robot va a la postura inicial y mueve la cabeza: stick izquierdo para yaw y pitch, stick derecho X para roll.
Es la forma más segura de comprobar que mando, servos y offsets funcionan juntos.

---

## 8. Teleoperación caminando

> La primera vez, **cuelga el robot** (o sostenlo con los pies apenas tocando el suelo).

```bash
cd ~/robotito/scripts
python v2_rl_walk_mujoco.py --onnx_model_path ../policies/BEST_WALK_ONNX_2.onnx
```

La config arranca **en pausa** (`"start_paused": true`): el robot va a la postura inicial y espera.
Aprieta **✕ (cruz)** para empezar a caminar.

| Mando PS4 | Acción |
|---|---|
| Stick izquierdo | avanzar / retroceder / caminar de lado |
| Stick derecho (horizontal) | girar |
| ✕ Cruz | **pausa / reanudar** |
| △ Triángulo | modo cabeza (los sticks mueven la cabeza) on/off |
| L1 (mantener) | paso más rápido |
| Cruceta ↑ / ↓ | ajustar la frecuencia del paso (± 0.05) |
| ○ / □ / L2 / R2 | sonido / proyector / antenas (desactivados por ahora) |
| `Ctrl+C` en la terminal | salir del programa (los motores quedan con torque; `python turn_off.py` para soltarlos) |

Si el mando se desconecta, el robot recibe velocidad cero (camina en el lugar) hasta que se reconecte.

Parámetros útiles: `-p 30` (rigidez de los servos), `--cutoff_frequency 40` (filtra las acciones si vibra),
`--pitch_bias`, `-c 50` (frecuencia de control). Con `--save_obs obs.pkl` se graban las observaciones para analizarlas.

---

## 9. Problemas frecuentes

| Síntoma | Qué revisar |
|---|---|
| `No BNO055 at 0x28` | cables SDA/SCL, `i2cdetect -y -r 5` (si aparece 29, pon `"i2c_address": "0x29"`), `"i2c_bus"` |
| `Unknown imu type "dfrobot_sen0696"` o aviso `obsolete` | `~/duck_config.json` es de antes del cambio de IMU: en `"imu"` pon `"type": "bno055_smbus"` y `"i2c_address": "0x28"` (o vuelve a correr `rdk_calibrate_imu.py`, que ahora lo corrige solo) |
| `read error` frecuentes en `--raw` | cables cortos y firmes; el BNO055 es sensible a cables largos o flojos en I2C |
| `Permission denied: /dev/ttyACM0` o `/dev/i2c-5` | ¿cerraste sesión después del setup? `groups` debe incluir `dialout` e `i2c` |
| El mando no aparece | `ls /dev/input/js*`, `evtest`; ¿grupo `input`? |
| Se cae hacia adelante o atrás apenas arranca | ejes del IMU mal: repite el paso 4 |
| Vibra o tiembla | baja `-p` (25), usa `--cutoff_frequency 40`, revisa offsets |
| `Policy control budget exceeded` | el lazo no llega a 50 Hz: mira la frecuencia del IMU (`--raw`) |

**Sobre el IMU:** usamos el mismo chip BNO055 que el robot original, así que la política recibe datos del mismo tipo
con los que funciona. Lo único que cambia es cómo está montado el módulo, y eso lo corrige la calibración del paso 4.
Si el robot camina mal teniendo los ejes bien, ajusta `-p` y `--cutoff_frequency`.

---

## 10. Trabajo en equipo con GitHub

Ver **[CONTRIBUTING.md](../CONTRIBUTING.md)**: Issues para reportar, una rama y un Pull Request por cambio,
y probar en el robot antes de integrar a `main`.

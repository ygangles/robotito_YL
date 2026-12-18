# Open Duck Mini en RDK X5 + IMU DFRobot SEN0696 + mando PS4

Este repo es una adaptación del [Open_Duck_Mini_Runtime](https://github.com/apirrone/Open_Duck_Mini_Runtime) (rama `v2`)
para nuestro hardware:

| | Original | Nuestra versión |
|---|---|---|
| Computadora | Raspberry Pi Zero 2W | **D-Robotics RDK X5 (8 GB)** |
| IMU | Adafruit BNO055 (I2C) | **DFRobot Gravity 10DOF SEN0696** (BMI323 + BMM350 + BMP581), I2C |
| Mando | Xbox One | **PS4 DualShock 4** (USB o Bluetooth) |
| GPIO (sensores de pie) | adafruit blinka | **Hobot.GPIO** |
| Servos | Feetech STS3215 por USB (`/dev/ttyACM0`) | igual |
| Política | `BEST_WALK_ONNX_2.onnx` | igual (ya incluida en `policies/`) |

**Objetivo de esta etapa:** teleoperación con el mando PS4 (caminar + mover la cabeza). Ojos, antenas,
proyector y parlante quedan desactivados.

---

## Qué cambió respecto al repo original

- `mini_bdx_runtime/mini_bdx_runtime/dfrobot_imu.py`: **nuevo**, driver del SEN0696 por I2C (smbus2).
  Entrega lo mismo que el BNO055 original: giroscopio en rad/s y acelerómetro en m/s² en el marco del robot
  (x adelante, y izquierda, z arriba).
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

### IMU SEN0696 → header de 40 pines del RDK X5

| IMU (Gravity) | RDK X5 (pin físico) |
|---|---|
| `+` (VCC) | pin 1 (3.3 V) |
| `-` (GND) | pin 6 (GND) |
| `C/R` (SCL) | pin 5 (I2C5 SCL) |
| `D/T` (SDA) | pin 3 (I2C5 SDA) |

- El interruptor del módulo debe estar en **I2C** (el modo se guarda y se aplica al **reiniciar** el módulo).
- Los DIP A0/A1 en 0/0 dan la dirección **0x4A**, que es la que usa la config por defecto.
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
git clone https://github.com/<USUARIO>/<REPO>.git ~/robotito
cd ~/robotito
bash rdk_x5/setup_rdk_x5.sh
# cierra la sesión SSH y vuelve a entrar
```

El script instala dependencias, crea el entorno virtual `~/venvs/openduck` (se activa solo al entrar),
agrega tu usuario a los grupos `dialout`, `i2c` e `input`, y copia la config de ejemplo a `~/duck_config.json`.

Comprobación rápida:

```bash
ls /dev/i2c-*            # debe existir /dev/i2c-5
sudo i2cdetect -y -r 5   # debe aparecer 4a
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
python scripts/rdk_check_imu.py --raw    # datos del chip y frecuencia de lectura
```

Debe mostrar |a| ≈ 1.0 g en reposo y una frecuencia de lectura de más de 50 Hz. Si no llega a 50 Hz, baja
`"read_delay_s"` (por ejemplo a 0.003) y revisa que las lecturas sigan siendo estables.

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
| `No answer from SEN0696` | cables SDA/SCL, interruptor en I2C (reiniciar el módulo), `i2cdetect -y -r 5`, `"i2c_bus"` |
| `Permission denied: /dev/ttyACM0` o `/dev/i2c-5` | ¿cerraste sesión después del setup? `groups` debe incluir `dialout` e `i2c` |
| El mando no aparece | `ls /dev/input/js*`, `evtest`; ¿grupo `input`? |
| Se cae hacia adelante o atrás apenas arranca | ejes del IMU mal: repite el paso 4 |
| Vibra o tiembla | baja `-p` (25), usa `--cutoff_frequency 40`, revisa offsets |
| `Policy control budget exceeded` | el lazo no llega a 50 Hz: mira la frecuencia del IMU (`--raw`) |

**Importante:** la política fue entrenada con los datos del BNO055. El SEN0696 entrega las mismas magnitudes
(aceleración con gravedad en m/s² y velocidad angular en rad/s), pero con otro ruido y otra latencia. Si el robot
camina mal teniendo los ejes bien, los siguientes pasos son ajustar `-p` y `--cutoff_frequency`, y más adelante
reentrenar con [Open_Duck_Playground](https://github.com/apirrone/Open_Duck_Playground).

---

## 10. Trabajo en equipo con GitHub

- `origin` = nuestro repo en GitHub. `upstream` = el repo original de apirrone (para traer mejoras).
- Rama `main` = lo que funciona en el robot. Cada cambio se hace en una rama nueva y se integra con un Pull Request.

```bash
# en el robot (colaborador)
cd ~/robotito
git pull                          # traer lo último
git checkout -b prueba-imu        # rama para tus cambios
# ... editar, probar ...
git add -A && git commit -m "Ajusto read_delay del IMU"
git push -u origin prueba-imu     # y abre el Pull Request en GitHub
```

- `~/duck_config.json` **no** está en el repo: es propio de cada robot (offsets, ejes del IMU). Si quieres
  respaldarlo, cópialo a `configs/mi_robot.json` y súbelo.
- Para traer cambios del repo original: `git fetch upstream && git merge upstream/v2`.

# Plan de pruebas: del robot armado a caminar con el mando PS4

Son 7 etapas, de menos a más riesgo. **No se pasa a la siguiente hasta que la anterior cumple su criterio.**
Las etapas 1 a 3 **no mueven motores**.

Los detalles de cada paso (conexiones, emparejar el mando, problemas frecuentes) están en
[RDK_X5_PS4_GUIA.md](RDK_X5_PS4_GUIA.md).

> **Cómo reportar:** al terminar cada etapa (funcione o no), abre un Issue en GitHub con la plantilla
> **"Reporte de prueba"**. Incluye el comando, la salida completa de la terminal y si cumplió el criterio.
> Para guardar la salida en un archivo y adjuntarla:
> ```bash
> python scripts/rdk_check_imu.py --raw 2>&1 | tee salida.txt
> ```

## Trabajando desde RDK Studio (Windows)

- Todos los comandos se escriben en la **terminal de la RDK** (dentro de RDK Studio), no en Windows.
- El mando PS4 se conecta **a la RDK** (cable USB a la RDK o Bluetooth emparejado con la RDK), no al PC.
- La RDK necesita internet (Wi-Fi) para `git clone`, `git pull` y la instalación.
- Antes de cerrar RDK Studio, detén siempre el programa con `Ctrl+C`, sobre todo si hay motores encendidos.

---

## Etapa 0: Instalación

```bash
git clone https://github.com/ygangles/robotito_YL.git ~/robotito
cd ~/robotito && bash rdk_x5/setup_rdk_x5.sh
# cerrar la sesión de la terminal y volver a entrar
```

- [ ] El script termina sin errores.
- [ ] `ls /dev/i2c-*` muestra `/dev/i2c-5`.
- [ ] `ls /dev/ttyACM*` muestra la placa de servos.

## Etapa 1: Mando PS4 (sin motores)

```bash
cd ~/robotito
python scripts/rdk_check_gamepad.py            # índices crudos
python scripts/rdk_check_gamepad.py --mapped   # lo que recibirá el robot
```

Probar primero con cable USB y después por Bluetooth.

- [ ] Cada botón y eje coincide con lo esperado (cruz=0, círculo=1, triángulo=2, cuadrado=3, L1=4, R1=5; ejes 0-5).
- [ ] Con `--mapped`: stick izquierdo hacia arriba da `vx` positivo.
- [ ] Con los sticks sueltos todo marca 0.

## Etapa 2: IMU (sin motores)

```bash
sudo i2cdetect -y -r 5                  # deben aparecer 28 (BNO055) y 76
python scripts/rdk_check_imu.py --raw   # |a| ≈ 9.8 m/s², frecuencia y errores
python scripts/rdk_calibrate_imu.py     # calibración guiada (3 posiciones)
python scripts/rdk_check_imu.py
```

- [ ] La lectura va a **más de 50 Hz** y con `errors=0`.
- [ ] Vertical y quieto: accelero ≈ [0, 0, +9.8].
- [ ] Nariz hacia abajo: accelero x **negativo**.
- [ ] Inclinado hacia su derecha: accelero y **positivo**.
- [ ] Girando a la izquierda: gyro z **positivo**.

## Etapa 3: Sensores de pie (sin motores)

```bash
python mini_bdx_runtime/mini_bdx_runtime/feet_contacts.py hobot
```

- [ ] Cada pie marca `True` solo cuando está presionado y `False` en el aire, sin parpadeos.

## Etapa 4: Motores uno por uno (robot sostenido)

```bash
python scripts/check_motors.py
```

- [ ] Responden los 14 servos (IDs 10-14, 20-24, 30-33).
- [ ] Cada uno se mueve un poco y vuelve.

## Etapa 5: Offsets y postura inicial (robot colgado)

```bash
python scripts/find_soft_offsets.py   # copiar los valores a ~/duck_config.json
python scripts/turn_on.py             # postura de pie
python scripts/turn_off.py            # soltar motores
```

- [ ] En la postura inicial las dos piernas quedan iguales y el cuerpo recto.

## Etapa 6: Primera teleoperación, solo la cabeza

```bash
cd ~/robotito/scripts && python head_puppet.py
```

Stick izquierdo: girar (yaw) y asentir (pitch). Stick derecho horizontal: inclinar (roll).

- [ ] Los sticks mueven la cabeza suavemente, en la dirección correcta y sin vibrar.

## Etapa 7: Caminar, en tres pasos

```bash
cd ~/robotito/scripts
python v2_rl_walk_mujoco.py --onnx_model_path ../policies/BEST_WALK_ONNX_2.onnx
```

Arranca **en pausa**: apretar **✕** para empezar o pausar.

1. **Colgado, con los pies en el aire**
   - [ ] Con ✕, las piernas hacen un paso rítmico y simétrico.
   - [ ] ✕ pausa y reanuda.
   - [ ] Si se apaga o desconecta el mando, no pasa nada raro (velocidad cero).
2. **En el suelo, sostenido con una cuerda o con la mano**
   - [ ] Sin tocar los sticks, pisa en el lugar sin caerse.
3. **En el suelo, suelto**
   - [ ] Avanza, gira y camina de lado con movimientos suaves del stick.

**Si se cae o vibra:** primero repetir la etapa 2 (ejes del IMU). Después probar con `-p 25` o con `--cutoff_frequency 40`.

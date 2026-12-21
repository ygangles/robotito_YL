# robotito: Open Duck Mini con RDK X5

Robot bípedo basado en el [Open Duck Mini v2](https://github.com/apirrone/Open_Duck_Mini), con:

| Componente | Nuestro robot |
|---|---|
| Computadora | **D-Robotics RDK X5 (8 GB)** |
| IMU | **DFRobot Gravity 10DOF SEN0253** (BNO055 + BMP280), por I2C |
| Mando | **PS4 DualShock 4** (USB o Bluetooth) |
| Servos | Feetech STS3215 (14 servos), placa por USB |
| Control de caminata | Política RL `policies/BEST_WALK_ONNX_2.onnx` |

**Etapa actual:** teleoperación con el mando PS4 (caminar y mover la cabeza).

## Documentación

1. 📘 **[Guía de instalación y uso](docs/RDK_X5_PS4_GUIA.md)**: conexiones, instalación, mando, calibración y controles.
2. ✅ **[Plan de pruebas](docs/PLAN_DE_PRUEBAS.md)**: 7 etapas, de la instalación a caminar, con lo que debe cumplir cada una.
3. 🤝 **[Cómo trabajamos](CONTRIBUTING.md)**: Issues, ramas y Pull Requests.

## Inicio rápido (en la terminal de la RDK)

```bash
git clone https://github.com/ygangles/robotito_YL.git ~/robotito
cd ~/robotito
bash rdk_x5/setup_rdk_x5.sh
# cerrar la sesión y volver a entrar; luego seguir docs/PLAN_DE_PRUEBAS.md desde la Etapa 1
```

## Controles del mando PS4

| Mando | Acción |
|---|---|
| Stick izquierdo | avanzar, retroceder, caminar de lado |
| Stick derecho (horizontal) | girar |
| ✕ Cruz | pausa / reanudar (el robot arranca en pausa) |
| △ Triángulo | modo cabeza on/off |
| L1 (mantener) | paso más rápido |
| Cruceta ↑ / ↓ | ajustar la frecuencia del paso |

## Estructura del repo

```
mini_bdx_runtime/mini_bdx_runtime/   código del robot
    bno055_imu.py                    driver del IMU BNO055 (SEN0253)
    ps4_controller.py                driver del mando PS4
    hardware.py                      elige IMU, mando y sensores según ~/duck_config.json
scripts/
    rdk_check_gamepad.py             prueba del mando
    rdk_check_imu.py                 prueba del IMU
    rdk_calibrate_imu.py             calibración guiada del IMU
    check_motors.py                  prueba de servos
    find_soft_offsets.py             offsets de las articulaciones
    head_puppet.py                   mover la cabeza con el mando
    v2_rl_walk_mujoco.py             caminar con el mando
policies/                            política de caminata (ONNX)
rdk_x5/setup_rdk_x5.sh               instalación en la RDK X5
example_config_rdk_x5.json           config de ejemplo (se copia a ~/duck_config.json)
configs/                             respaldos de la config de cada robot
docs/                                guías
```

## Créditos

Basado en [Open_Duck_Mini_Runtime](https://github.com/apirrone/Open_Duck_Mini_Runtime) de Antoine Pirrone
(licencia Apache 2.0, ver [LICENSE](LICENSE)). La documentación original para Raspberry Pi se conserva solo como
referencia en [docs/original_rpi/](docs/original_rpi/).

# Cómo trabajamos

- **`main`** = lo que funciona en el robot. No se hacen commits directos a `main`.
- **`origin`** = nuestro repo en GitHub. **`upstream`** = el repo original de
  [apirrone](https://github.com/apirrone/Open_Duck_Mini_Runtime), para traer mejoras.

## Ciclo de un cambio

1. **Reportar** el problema en un **Issue** (plantilla "Reporte de prueba"): comando, salida completa y qué se esperaba.
2. **Corregir** en una rama nueva, por ejemplo `fix/ejes-imu`, y abrir un **Pull Request**
   que diga `Closes #<número del issue>`.
3. **Probar la rama en el robot** antes de integrarla:
   ```bash
   cd ~/robotito
   git fetch
   git checkout fix/ejes-imu
   # repetir la prueba y comentar el resultado en el Pull Request
   ```
4. Si funciona, **Merge** del PR a `main` en GitHub, y en el robot:
   ```bash
   git checkout main
   git pull
   ```

## Reglas

- En el robot, el repo se clona **una sola vez**. Después solo se usa `git pull`.
- No editar archivos del repo en el robot sin hacer commit, porque `git pull` fallará por conflictos.
  Para probar un ajuste rápido: crear una rama, hacer commit y push.
- Los ajustes propios de cada robot van en **`~/duck_config.json`**, que está fuera del repo: offsets,
  ejes del IMU, puerto serie, mapeo del mando. Para respaldarlo, copiarlo a `configs/<nombre>.json` y subirlo.
- Traer cambios del original: `git fetch upstream && git merge upstream/v2` (en una rama, con su PR).

# Configuraciones de cada robot

Respaldo de `~/duck_config.json` de cada robot (offsets, ejes del IMU, mapeo del mando).
El programa no lee esta carpeta: lee siempre `~/duck_config.json`.

```bash
cp ~/duck_config.json ~/robotito/configs/<nombre-del-robot>.json   # respaldar
cp ~/robotito/configs/<nombre-del-robot>.json ~/duck_config.json   # restaurar
```

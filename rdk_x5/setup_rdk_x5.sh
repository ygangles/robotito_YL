#!/usr/bin/env bash
# Instalación del runtime del Open Duck Mini en el RDK X5 (Ubuntu 22.04, Python 3.10).
# Uso (en el robot, dentro del repo clonado):   bash rdk_x5/setup_rdk_x5.sh
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
VENV="$HOME/venvs/openduck"

echo "==> Paquetes del sistema"
sudo apt update
sudo apt install -y git python3-pip python3-venv i2c-tools bluez joystick evtest

echo "==> Grupos del usuario (serial, i2c, mando)"
for g in dialout i2c input gpio; do
  if getent group "$g" >/dev/null; then sudo usermod -aG "$g" "$USER"; fi
done

echo "==> Entorno virtual en $VENV (con --system-site-packages para usar Hobot.GPIO del sistema)"
python3 -m venv --system-site-packages "$VENV"
# shellcheck disable=SC1091
source "$VENV/bin/activate"
pip install -U pip
pip install -e "$REPO_DIR"

if ! grep -q "venvs/openduck" "$HOME/.bashrc"; then
  echo "source $VENV/bin/activate" >> "$HOME/.bashrc"
fi

if [ ! -f "$HOME/duck_config.json" ]; then
  cp "$REPO_DIR/example_config_rdk_x5.json" "$HOME/duck_config.json"
  echo "==> Copiado example_config_rdk_x5.json a ~/duck_config.json"
else
  echo "==> ~/duck_config.json ya existe, no se sobrescribe"
fi

echo
echo "==> Comprobaciones rápidas"
python -c "import Hobot.GPIO" 2>/dev/null && echo "Hobot.GPIO: OK" || echo "Hobot.GPIO: NO encontrado (sensores de pie: usar backend 'none' o instalar hobot-gpio)"
ls /dev/i2c-* 2>/dev/null || true
ls /dev/ttyACM* /dev/ttyUSB* 2>/dev/null || echo "No se ve la placa de servos (¿USB conectado?)"
echo
echo "LISTO. Cierra la sesión y vuelve a entrar (para que se apliquen los grupos)."
echo "Luego sigue docs/RDK_X5_PS4_GUIA.md desde el paso 3."

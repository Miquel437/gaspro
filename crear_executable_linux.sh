#!/bin/bash
# Script per crear executable standalone de GasPro per Linux
# Utilitza PyInstaller per crear un .exe de Linux real (no requereix Python)

set -e

DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$DIR"

echo "============================================="
echo "   🔧 GasPro v6.0 - Executable per Linux"
echo "============================================="
echo ""

# Comprovar Python
if ! command -v python3 &> /dev/null; then
    echo "[ERROR] Python 3 no trobat."
    echo "Instal·la: sudo apt install python3 python3-pip python3-venv"
    exit 1
fi

echo "[OK] Python trobat: $(python3 --version)"

# Crear entorn virtual si no existeix
if [ ! -d ".venv_build" ]; then
    echo "[..] Creant entorn virtual..."
    python3 -m venv .venv_build
fi

echo "[..] Activant entorn virtual..."
source .venv_build/bin/activate

# Instal·lar dependencies
echo "[..] Instal·lant dependencies..."
pip install --quiet pyinstaller PyQt6 pandas openpyxl

# Netejar builds anteriors
echo "[..] Netejant builds anteriors..."
rm -rf dist/GasPro build GasPro.spec 2>/dev/null || true

# Crear executable (GUI mode, sense consola)
echo ""
echo "============================================="
echo "   🚀 Creant executable (pot trigar 2-3 min)..."
echo "============================================="
echo ""

pyinstaller --windowed --onefile --name "GasPro" \
    --add-data "gas_canonades.db:." \
    --add-data "config.py:." \
    --add-data "log_config.py:." \
    --hidden-import "PyQt6.QtCore" \
    --hidden-import "PyQt6.QtGui" \
    --hidden-import "PyQt6.QtWidgets" \
    --hidden-import "PyQt6.QtSvg" \
    --hidden-import "PyQt6.QtSvgWidgets" \
    --hidden-import "PyQt6.QtPrintSupport" \
    --hidden-import "database_service" \
    --hidden-import "controlador" \
    --hidden-import "model" \
    --hidden-import "gas_utils" \
    --hidden-import "gas_battery" \
    --hidden-import "appliance_schedule" \
    --hidden-import "gestor_catalegs" \
    --hidden-import "gestor_projectes" \
    --hidden-import "generador_isometric" \
    --hidden-import "motor_dades" \
    --hidden-import "autosave_manager" \
    --hidden-import "export_manager" \
    --hidden-import "help_system" \
    --hidden-import "template_manager" \
    --hidden-import "undo_manager" \
    --hidden-import "integrador_mejoras" \
    --hidden-import "mejoras_ui_gaspro" \
    --hidden-import "mejoras_ui_gaspro_v2" \
    main.py

# Crear versio amb consola per debug
echo "[..] Creant versio debug (amb consola)..."
pyinstaller --onefile --name "GasPro_Consola" \
    --add-data "gas_canonades.db:." \
    --add-data "config.py:." \
    --add-data "log_config.py:." \
    --hidden-import "PyQt6.QtCore" \
    --hidden-import "PyQt6.QtGui" \
    --hidden-import "PyQt6.QtWidgets" \
    --hidden-import "PyQt6.QtSvg" \
    --hidden-import "PyQt6.QtSvgWidgets" \
    --hidden-import "PyQt6.QtPrintSupport" \
    --hidden-import "database_service" \
    --hidden-import "controlador" \
    --hidden-import "model" \
    --hidden-import "gas_utils" \
    --hidden-import "gas_battery" \
    --hidden-import "appliance_schedule" \
    --hidden-import "gestor_catalegs" \
    --hidden-import "gestor_projectes" \
    --hidden-import "generador_isometric" \
    --hidden-import "motor_dades" \
    --hidden-import "autosave_manager" \
    --hidden-import "export_manager" \
    --hidden-import "help_system" \
    --hidden-import "template_manager" \
    --hidden-import "undo_manager" \
    --hidden-import "integrador_mejoras" \
    --hidden-import "mejoras_ui_gaspro" \
    --hidden-import "mejoras_ui_gaspro_v2" \
    main.py

# Copiar debug al directori principal
cp -f dist/GasPro_Consola dist/ 2>/dev/null || true

# Netejar
echo "[..] Netejant arxius temporals..."
rm -rf build GasPro.spec GasPro_Consola.spec 2>/dev/null || true

echo ""
echo "============================================="
echo "   ✅ Executable creat correctament!"
echo "============================================="
echo ""
echo "  📁 Ubicacio: dist/"
echo "  🚀 Executable: dist/GasPro"
echo "  🐞 Debug: dist/GasPro_Consola"
echo "  📦 Tamany: $(ls -lh dist/GasPro | awk '{print $5}')"
echo ""
echo "  Per executar:"
echo "    ./dist/GasPro"
echo ""
echo "  Per crear un acces directe a l'escriptori:"
echo "    ln -s \"$PWD/dist/GasPro\" ~/Desktop/GasPro"
echo ""

# Sortir de l'entorn virtual
deactivate 2>/dev/null || true

# 📦 Instal·lació i Distribució de GasPro

## 🎯 Versió Actual: GasPro v6.0 amb Millores Completes

### ✨ Noves Funcionalitats:
- ✅ Autoguardat automàtic cada 5 minuts
- ✅ Gestor de plantilles de projectes
- ✅ Exportació multi-format (PDF, Excel, JSON, CSV)
- ✅ Sistema d'ajuda contextual integrat
- ✅ Interfície moderna amb temes visuals
- ✅ Validacions en temps real

---

## 🐧 Per Linux Mint / Ubuntu / Debian

### Instal·lació Ràpida:
```bash
# 1. Instal·lar dependències del sistema
sudo apt update
sudo apt install python3 python3-pip python3-pyqt6

# 2. Descarregar i descomprimir GasPro
unzip gaspro_linux.zip
cd gaspro_linux

# 3. Executar (instal·larà dependències Python automàticament)
./gaspro.sh
```

### Instal·lació Manual:
```bash
# Clonar o copiar tots els arxius
cd /ruta/destí/

# Instal·lar dependències
pip3 install PyQt6 pandas openpyxl

# Executar
python3 main.py
```

### Crear Llançador d'Escriptori:
```bash
# Crear icona (opcional)
# Descarregar una icona PNG i posar-la al directori

# Crear fitxer .desktop
echo "[Desktop Entry]
Version=1.0
Type=Application
Name=GasPro
Comment=Disseny d'instal·lacions de gas
Exec=/ruta/completa/al/gaspro.sh
Icon=/ruta/completa/icon.png
Terminal=false
Categories=Engineering;Development;" > ~/.local/share/applications/gaspro.desktop

# Fer executable
chmod +x ~/.local/share/applications/gaspro.desktop
```

---

## 🪟 Per Windows 10/11

### Instal·lació Ràpida:
1. **Instal·lar Python 3.8+** desde [python.org](https://python.org)
   - ✅ Marcar "Add Python to PATH" durant la instal·lació

2. **Descomprimir** `gaspro_windows.zip`

3. **Doble-click** a `gaspro.bat`
   - ▶️ L'script instal·larà automàticament PyQt6 i pandas

### Instal·lació Manual:
```cmd
# 1. Instal·lar Python (amb PATH)
# 2. Obrir CMD al directori de GasPro
pip install PyQt6 pandas openpyxl
python main.py
```

### Crear Accés Directe:
1. **Botó dret** sobre `gaspro.bat`
2. **Crear accés directe**
3. **Arrossegar** l'accés directe a l'escriptori

---

## 📋 Requisits del Sistema

### Linux:
- **Python 3.8+**: `sudo apt install python3`
- **PyQt6**: `sudo apt install python3-pyqt6` o `pip install PyQt6`
- **Pandas**: `pip install pandas openpyxl`

### Windows:
- **Python 3.8+**: [Descàrrega oficial](https://python.org/downloads)
- **PyQt6**: Instal·lat automàticament
- **Pandas**: Instal·lat automàticament

---

## 🚀 Execució Directa (Desenvolupadors)

### Amb entorn virtual (recomanat):
```bash
# Crear entorn virtual
python3 -m venv .venv

# Activar entorn
source .venv/bin/activate  # Linux
# o
.venv\\Scripts\\activate  # Windows

# Instal·lar dependències
pip install PyQt6 pandas openpyxl

# Executar
python main.py
```

### Sense entorn virtual:
```bash
# Instal·lar dependències globalment
pip3 install PyQt6 pandas openpyxl

# Executar directament
python3 main.py
```

---

## 📦 Crear Paquets de Distribució

### Per Linux:
```bash
# Executar script de creació
./crear_executable_linux.sh

# El paquet es crearà a: dist/gaspro_linux.zip
```

### Per Windows:
```bash
# Executar script de creació (des de Linux)
./crear_executable_windows.bat

# O crear manualment des de Windows
# Comprimir tot el contingut de dist/windows/
```

---

## 🔧 Resolució de Problemes

### Error: "ModuleNotFoundError: No module named 'pandas'"
```bash
# Solució:
pip install pandas openpyxl
```

### Error: "No module named 'PyQt6'"
```bash
# Solució Linux:
sudo apt install python3-pyqt6

# Solució Windows:
pip install PyQt6
```

### Error: Permisos denegats (Linux)
```bash
# Solució:
chmod +x gaspro.sh
```

---

## 📁 Estructura del Projecte

```
Gas_canonades1/
├── main.py                 # Aplicació principal
├── controlador.py         # Lògica de negoci
├── database_service.py    # Base de dades
├── gestor_*.py           # Gestors diversos
├── mejoras_ui_*.py       # Millores d'interfície
├── autosave_manager.py   # Autoguardat
├── template_manager.py   # Plantilles
├── export_manager.py     # Exportació
├── help_system.py        # Ajuda
├── integrador_mejoras.py # Integrador
├── *.db                 # Bases de dades
├── crear_executable_*.sh # Scripts de distribució
└── INSTALACION_*.md     # Documentació
```

---

## 📞 Suport

### Documentació:
- `INSTRUCCIONES_MEJORAS_GASPRO.md` - Instruccions de millores
- `DOCUMENTACION_MEJORAS_COMPLETAS.md` - Manual complet
- `INSTRUCCIONES_INTEGRACION.md` - Guia d'integració

### En cas de problemes:
1. Verificar que Python 3.8+ estigui instal·lat
2. Assegurar-se que les dependències estan instal·lades
3. Executar des de terminal per veure errors detallats
4. Revisar `logs/gaspro.log` per informació de debug

**🎉 ¡GasPro està llest per distribuir i utilitzar tant a Linux com a Windows!**
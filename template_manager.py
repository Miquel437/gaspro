#!/usr/bin/env python3
"""
Gestor de Plantilles per GasPro
Sistema per gestionar plantilles de projectes recurrents
"""

import json
import shutil
from pathlib import Path
from typing import Dict, Any, List, Optional
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QHBoxLayout, QListWidget, QPushButton, QLabel, QMessageBox

class GestorPlantillas(QDialog):
    """Diàleg per gestionar plantilles de projectes"""
    
    def __init__(self, carpeta_base: Path, parent=None):
        super().__init__(parent)
        self.carpeta_plantillas = carpeta_base / "_plantillas"
        self.carpeta_plantillas.mkdir(exist_ok=True)
        self.setWindowTitle("🔄 Gestor de Plantilles")
        self.resize(500, 400)
        self._setup_ui()
        self._cargar_plantillas()
    
    def _setup_ui(self):
        """Configura la interfície del diàleg"""
        layout = QVBoxLayout(self)
        
        # Llista de plantilles
        layout.addWidget(QLabel("Plantilles disponibles:"))
        self.lista_plantillas = QListWidget()
        layout.addWidget(self.lista_plantillas)
        
        # Botons
        botones_layout = QHBoxLayout()
        
        self.btn_crear = QPushButton("➕ Crear Plantilla")
        self.btn_crear.clicked.connect(self._crear_plantilla)
        botones_layout.addWidget(self.btn_crear)
        
        self.btn_aplicar = QPushButton("🚀 Aplicar Plantilla")
        self.btn_aplicar.clicked.connect(self._aplicar_plantilla)
        botones_layout.addWidget(self.btn_aplicar)
        
        self.btn_eliminar = QPushButton("🗑️ Eliminar")
        self.btn_eliminar.clicked.connect(self._eliminar_plantilla)
        botones_layout.addWidget(self.btn_eliminar)
        
        self.btn_cerrar = QPushButton("❌ Tancar")
        self.btn_cerrar.clicked.connect(self.accept)
        botones_layout.addWidget(self.btn_cerrar)
        
        layout.addLayout(botones_layout)
    
    def _cargar_plantillas(self):
        """Carrega les plantilles disponibles"""
        self.lista_plantillas.clear()
        for archivo in self.carpeta_plantillas.glob("*.json"):
            self.lista_plantillas.addItem(archivo.stem)
    
    def _crear_plantilla(self):
        """Crea una nova plantilla a partir del projecte actual"""
        from main import AplicacioGas
        parent = self.parent()
        
        if not isinstance(parent, AplicacioGas):
            QMessageBox.warning(self, "Error", "No es pot accedir a les dades del projecte")
            return
        
        # Obtenir dades del projecte actual
        datos_proyecto = self._obtener_datos_proyecto_actual(parent)
        if not datos_proyecto:
            return
        
        # Demanar nom per la plantilla
        nombre, ok = QInputDialog.getText(
            self, "Nom de la Plantilla", 
            "Introdueix un nom per la plantilla:",
            text=f"Plantilla_{len(self.lista_plantillas) + 1}"
        )
        
        if not ok or not nombre.strip():
            return
        
        # Guardar plantilla
        ruta_plantilla = self.carpeta_plantillas / f"{nombre.strip()}.json"
        
        try:
            with open(ruta_plantilla, 'w', encoding='utf-8') as f:
                json.dump({
                    'nombre': nombre.strip(),
                    'datos': datos_proyecto,
                    'tipo': 'plantilla',
                    'fecha_creacion': str(Path.timestamp())
                }, f, indent=2, ensure_ascii=False)
            
            QMessageBox.information(self, "Èxit", f"Plantilla '{nombre}' creada correctament")
            self._cargar_plantillas()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error creant plantilla: {e}")
    
    def _aplicar_plantilla(self):
        """Aplica la plantilla seleccionada al projecte actual"""
        item = self.lista_plantillas.currentItem()
        if not item:
            QMessageBox.warning(self, "Selecció", "Selecciona una plantilla")
            return
        
        nombre_plantilla = item.text()
        ruta_plantilla = self.carpeta_plantillas / f"{nombre_plantilla}.json"
        
        try:
            with open(ruta_plantilla, 'r', encoding='utf-8') as f:
                datos = json.load(f)
                
            # Aplicar al projecte actual
            self._aplicar_datos_proyecto(self.parent(), datos.get('datos', {}))
            
            QMessageBox.information(self, "Èxit", f"Plantilla '{nombre_plantilla}' aplicada correctament")
            self.accept()
            
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Error aplicant plantilla: {e}")
    
    def _eliminar_plantilla(self):
        """Elimina la plantilla seleccionada"""
        item = self.lista_plantillas.currentItem()
        if not item:
            return
        
        nombre_plantilla = item.text()
        respuesta = QMessageBox.question(
            self, "Confirmar", 
            f"Eliminar permanentment la plantilla '{nombre_plantilla}'?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        
        if respuesta == QMessageBox.StandardButton.Yes:
            ruta_plantilla = self.carpeta_plantillas / f"{nombre_plantilla}.json"
            try:
                ruta_plantilla.unlink()
                self._cargar_plantillas()
                QMessageBox.information(self, "Èxit", "Plantilla eliminada")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Error eliminant plantilla: {e}")
    
    def _obtener_datos_proyecto_actual(self, app: 'AplicacioGas') -> Optional[Dict[str, Any]]:
        """Obté les dades del projecte actual"""
        try:
            # Aquests camps haurien d'estar definits a main.py
            return {
                'client': app.in_client.text(),
                'projecte': app.in_projecte.text(),
                'dissenyador': app.in_dissenyador.text(),
                'gas_id': app.cb_gas.currentData(),
                'pressio': app.in_pressio.text(),
                'dp_max': app.in_dp_max.text(),
                'marge_futur': app.in_marge.text(),
                'marge_leq': app.in_leq.text(),
                'tipus_instalacio': app.cb_tipus_inst.currentText(),
                # Afegir més camps segons necessitat
            }
        except AttributeError as e:
            QMessageBox.warning(self, "Error", f"No es poden obtenir les dades del projecte: {e}")
            return None
    
    def _aplicar_datos_proyecto(self, app: 'AplicacioGas', datos: Dict[str, Any]):
        """Aplica les dades al projecte actual"""
        try:
            app.in_client.setText(datos.get('client', ''))
            app.in_projecte.setText(datos.get('projecte', ''))
            app.in_dissenyador.setText(datos.get('dissenyador', ''))
            app.in_pressio.setText(str(datos.get('pressio', '')))
            app.in_dp_max.setText(str(datos.get('dp_max', '')))
            app.in_marge.setText(str(datos.get('marge_futur', '')))
            app.in_leq.setText(str(datos.get('marge_leq', '')))
            
            # Configurar tipus d'instal·lació
            tipus = datos.get('tipus_instalacio', 'IRI')
            index = app.cb_tipus_inst.findText(tipus)
            if index >= 0:
                app.cb_tipus_inst.setCurrentIndex(index)
            
            # Configurar gas
            gas_id = datos.get('gas_id')
            if gas_id:
                for i in range(app.cb_gas.count()):
                    if app.cb_gas.itemData(i) == gas_id:
                        app.cb_gas.setCurrentIndex(i)
                        break
            
        except Exception as e:
            raise Exception(f"Error aplicant dades: {e}")

class TemplateManager:
    """Gestor de plantilles amb funcions estàtiques"""
    
    @staticmethod
    def listar_plantillas(carpeta_base: Path) -> List[Dict[str, Any]]:
        """Llista totes les plantilles disponibles"""
        carpeta_plantillas = carpeta_base / "_plantillas"
        carpeta_plantillas.mkdir(exist_ok=True)
        
        plantillas = []
        for archivo in carpeta_plantillas.glob("*.json"):
            try:
                with open(archivo, 'r', encoding='utf-8') as f:
                    datos = json.load(f)
                    plantillas.append({
                        'nombre': archivo.stem,
                        'ruta': archivo,
                        'datos': datos.get('datos', {})
                    })
            except Exception:
                continue
        
        return plantillas
    
    @staticmethod
    def crear_plantilla(carpeta_base: Path, nombre: str, datos: Dict[str, Any]) -> bool:
        """Crea una nova plantilla"""
        carpeta_plantillas = carpeta_base / "_plantillas"
        carpeta_plantillas.mkdir(exist_ok=True)
        
        ruta_plantilla = carpeta_plantillas / f"{nombre}.json"
        
        try:
            with open(ruta_plantilla, 'w', encoding='utf-8') as f:
                json.dump({
                    'nombre': nombre,
                    'datos': datos,
                    'tipo': 'plantilla'
                }, f, indent=2, ensure_ascii=False)
            return True
        except Exception:
            return False
    
    @staticmethod
    def cargar_plantilla(carpeta_base: Path, nombre: str) -> Optional[Dict[str, Any]]:
        """Carrega una plantilla específica"""
        carpeta_plantillas = carpeta_base / "_plantillas"
        ruta_plantilla = carpeta_plantillas / f"{nombre}.json"
        
        if not ruta_plantilla.exists():
            return None
        
        try:
            with open(ruta_plantilla, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            return None

# Integració amb la classe principal
def integrar_plantillas(clase_principal):
    """Integra el sistema de plantilles a la classe principal"""
    
    def abrir_gestor_plantillas(self):
        """Obre el gestor de plantilles"""
        from config import BASE_DIR
        gestor = GestorPlantillas(BASE_DIR, self)
        gestor.exec()
    
    # Afegir mètode nou
    clase_principal.abrir_gestor_plantillas = abrir_gestor_plantillas
    
    return clase_principal

if __name__ == "__main__":
    print("Gestor de Plantilles per GasPro")
    print("Ús: from template_manager import integrar_plantillas")
    print("     AplicacioGas = integrar_plantillas(AplicacioGas)")
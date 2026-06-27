#!/usr/bin/env python3
"""
Sistema d'Autoguardat per GasPro
Gestió automàtica de còpies de seguretat i recuperació de projectes
"""

import os
import json
import shutil
import logging
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from PyQt6.QtCore import QTimer, QObject, pyqtSignal

logger = logging.getLogger(__name__)

class AutoSaveManager(QObject):
    """Gestor d'autoguardat per GasPro"""
    
    autosave_completado = pyqtSignal(str)
    error_autosave = pyqtSignal(str)
    
    def __init__(self, carpeta_base: Path, intervalo_minutos: int = 5):
        super().__init__()
        self.carpeta_autosave = carpeta_base / "_autosave"
        self.carpeta_autosave.mkdir(exist_ok=True)
        self.intervalo = intervalo_minutos
        self.timer = QTimer()
        self.timer.timeout.connect(self._ejecutar_autosave)
        self.ultimo_proyecto: Optional[Dict[str, Any]] = None
        self.activo = False
    
    def iniciar(self, datos_iniciales: Optional[Dict[str, Any]] = None):
        """Inicia el sistema d'autoguardat"""
        if datos_iniciales:
            self.ultimo_proyecto = datos_iniciales
        
        if not self.activo:
            self.timer.start(self.intervalo * 60 * 1000)  # Convertir a milisegons
            self.activo = True
            logger.info(f"Sistema d'autoguardat iniciat cada {self.intervalo} minuts")
    
    def detener(self):
        """Atura el sistema d'autoguardat"""
        if self.activo:
            self.timer.stop()
            self.activo = False
            logger.info("Sistema d'autoguardat aturat")
    
    def actualizar_datos(self, datos_proyecto: Dict[str, Any]):
        """Actualitza les dades del projecte actual"""
        self.ultimo_proyecto = datos_proyecto
    
    def _ejecutar_autosave(self):
        """Executa l'autoguardat"""
        if not self.ultimo_proyecto:
            return
        
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            nombre_archivo = f"autosave_{timestamp}.json"
            ruta_autosave = self.carpeta_autosave / nombre_archivo
            
            # Guardar dades
            with open(ruta_autosave, 'w', encoding='utf-8') as f:
                json.dump({
                    'timestamp': timestamp,
                    'datos': self.ultimo_proyecto,
                    'tipo': 'autosave'
                }, f, indent=2, ensure_ascii=False)
            
            # Netejar autosaves antics (mantenir només els 10 més recents)
            self._limpiar_autosaves_antiguos()
            
            logger.debug(f"Autoguardat completat: {nombre_archivo}")
            self.autosave_completado.emit(f"Projecte autoguardat a les {datetime.now().strftime('%H:%M:%S')}")
            
        except Exception as e:
            logger.error(f"Error en autoguardat: {e}")
            self.error_autosave.emit(f"Error en autoguardat: {e}")
    
    def _limpiar_autosaves_antiguos(self, max_archivos: int = 10):
        """Elimina autosaves antics, mantenint només els més recents"""
        archivos = list(self.carpeta_autosave.glob("autosave_*.json"))
        if len(archivos) > max_archivos:
            # Ordenar per data (més antic primer)
            archivos.sort(key=lambda x: x.stat().st_mtime)
            # Eliminar els més antics
            for archivo in archivos[:-max_archivos]:
                try:
                    archivo.unlink()
                    logger.debug(f"Autosave antic eliminat: {archivo.name}")
                except Exception as e:
                    logger.warning(f"No s'ha pogut eliminar autosave antic: {e}")
    
    def obtener_ultimo_autosave(self) -> Optional[Dict[str, Any]]:
        """Retorna les dades de l'últim autosave"""
        archivos = list(self.carpeta_autosave.glob("autosave_*.json"))
        if not archivos:
            return None
        
        # Trobar l'arxiu més recent
        archivo_reciente = max(archivos, key=lambda x: x.stat().st_mtime)
        
        try:
            with open(archivo_reciente, 'r', encoding='utf-8') as f:
                datos = json.load(f)
                return datos.get('datos', {})
        except Exception as e:
            logger.error(f"Error llegint autosave: {e}")
            return None
    
    def listar_autosaves(self) -> list:
        """Llista tots els autosaves disponibles"""
        autosaves = []
        for archivo in self.carpeta_autosave.glob("autosave_*.json"):
            try:
                with open(archivo, 'r', encoding='utf-8') as f:
                    datos = json.load(f)
                    autosaves.append({
                        'archivo': archivo.name,
                        'timestamp': datos.get('timestamp', ''),
                        'ruta': archivo,
                        'tamanyo': archivo.stat().st_size
                    })
            except Exception as e:
                logger.warning(f"Error processant autosave {archivo.name}: {e}")
        
        # Ordenar per timestamp (més recent primer)
        autosaves.sort(key=lambda x: x['timestamp'], reverse=True)
        return autosaves
    
    def restaurar_desde_autosave(self, nombre_archivo: str) -> Optional[Dict[str, Any]]:
        """Restaura un projecte des d'un autosave específic"""
        ruta_archivo = self.carpeta_autosave / nombre_archivo
        if not ruta_archivo.exists():
            return None
        
        try:
            with open(ruta_archivo, 'r', encoding='utf-8') as f:
                datos = json.load(f)
                return datos.get('datos', {})
        except Exception as e:
            logger.error(f"Error restaurant autosave: {e}")
            return None
    
    def limpiar_todo(self):
        """Elimina tots els autosaves"""
        try:
            for archivo in self.carpeta_autosave.glob("autosave_*.json"):
                archivo.unlink()
            logger.info("Tots els autosaves eliminats")
        except Exception as e:
            logger.error(f"Error netejant autosaves: {e}")

# Integració amb la classe principal
def integrar_autosave(clase_principal):
    """Integra el sistema d'autoguardat a la classe principal"""
    
    def __init_con_autosave(self, *args, **kwargs):
        # Cridar al constructor original
        original_init = getattr(self, '_original_init', None)
        if original_init:
            original_init(*args, **kwargs)
        
        # Inicialitzar autosave
        from config import BASE_DIR
        self.autosave_manager = AutoSaveManager(BASE_DIR)
        
    # Guardar constructor original
    if not hasattr(clase_principal, '_original_init'):
        clase_principal._original_init = clase_principal.__init__
    
    # Sobreescriure constructor
    clase_principal.__init__ = __init_con_autosave
    
    # Afegir mètodes nous
    clase_principal.iniciar_autosave = lambda self, datos: self.autosave_manager.iniciar(datos)
    clase_principal.detener_autosave = lambda self: self.autosave_manager.detener()
    clase_principal.actualizar_autosave = lambda self, datos: self.autosave_manager.actualizar_datos(datos)
    clase_principal.obtener_ultimo_autosave = lambda self: self.autosave_manager.obtener_ultimo_autosave()
    clase_principal.listar_autosaves = lambda self: self.autosave_manager.listar_autosaves()
    clase_principal.restaurar_autosave = lambda self, archivo: self.autosave_manager.restaurar_desde_autosave(archivo)
    
    return clase_principal

if __name__ == "__main__":
    print("Sistema d'autoguardat per GasPro")
    print("Ús: from autosave_manager import integrar_autosave")
    print("     AplicacioGas = integrar_autosave(AplicacioGas)")
#!/usr/bin/env python3
"""
Sistema d'Ajuda Contextual per GasPro
Ajuda integrada i tooltips avançats per a usuaris
"""

from pathlib import Path
from typing import Dict, Any, Optional
from PyQt6.QtWidgets import QDialog, QVBoxLayout, QTextBrowser, QPushButton, QLabel
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QFont

class HelpSystem:
    """Sistema d'ajuda contextual amb documentació integrada"""
    
    DOCUMENTACION = {
        'general': {
            'titulo': '📚 GasPro - Manual d\'Ús',
            'contenido': """
            <h1>🎯 GasPro - Manual Complet</h1>
            
            <h2>📋 Introducció</h2>
            <p>GasPro és una aplicació per al disseny i càlcul d'instal·lacions de gas.</p>
            
            <h2>🚀 Funcionalitats Principals</h2>
            <ul>
                <li><strong>Disseny de xarxes</strong>: Creació de instal·lacions individuals (IRI) i comunitàries (IRC)</li>
                <li><strong>Càlculs hidràulics</strong>: Càlcul automàtic de pèrdues de càrrega i diàmetres</li>
                <li><strong>Gestor de projectes</strong>: Guardat i càrrega de projectes</li>
                <li><strong>Exportació</strong>: PDF, Excel, JSON i CSV</li>
                <li><strong>Plantilles</strong>: Reutilització de configuracions</li>
            </ul>
            
            <h2>🎮 Començar</h2>
            <ol>
                <li>Obre un projecte existent o crea'n un de nou</li>
                <li>Configura les dades bàsiques del projecte</li>
                <li>Dissenya la xarxa utilitzant el constructor</li>
                <li>Recalcula per verificar els resultats</li>
                <li>Guarda i exporta el teu projecte</li>
            </ol>
            """
        },
        'presion': {
            'titulo': '💨 Configuració de Pressió',
            'contenido': """
            <h2>⚙️ Configuració de Pressió</h2>
            
            <h3>Pressió de Treball</h3>
            <p>La pressió de treball és la pressió a la qual funciona la instal·lació.</p>
            <ul>
                <li><strong>IRI</strong>: Normalment 20 mbar</li>
                <li><strong>IRC</strong>: Pot variar entre 20-50 mbar o més</li>
            </ul>
            
            <h3>ΔP Màxima</h3>
            <p>La pèrdua de càrrega màxima permesa a la instal·lació.</p>
            <ul>
                <li>Valor típic: 1.0 mbar</li>
                <li>Màxim recomanat: 1.5 mbar</li>
            </ul>
            
            <h3>Alta Pressió</h3>
            <p>Si la pressió d'entrada supera els 150 mbar, caldrà:</p>
            <ul>
                <li>Definir un armari de regulació</li>
                <li>Utilitzar materials per a alta pressió</li>
                <li>Verificar les normatives aplicables</li>
            </ul>
            """
        },
        'trams': {
            'titulo': '📏 Gestió de Trams',
            'contenido': """
            <h2>🛠️ Gestió de Trams</h2>
            
            <h3>Afegir Trams</h3>
            <p>Per afegir un tram:</p>
            <ol>
                <li>Selecciona l'origen al desplegable</li>
                <li>Introdueix les diferències de coordenades (ΔX, ΔY, ΔZ)</li>
                <li>Selecciona el tipus de destí</li>
                <li>Clica "Afegir Tram"</li>
            </ol>
            
            <h3>Tipus de Destí</h3>
            <ul>
                <li><strong>Colze/Canvi direcció</strong>: Canvi de direcció</li>
                <li><strong>Derivació (T)</strong>: Divisió del flux</li>
                <li><strong>Clau de tall</strong>: Punt de consum</li>
                <li><strong>Regulador</strong>: Control de pressió</li>
                <li><strong>Aparell</strong>: dispositiu final</li>
            </ul>
            
            <h3>Longituds</h3>
            <p>La longitud es calcula automàticament a partir de les coordenades.</p>
            <p>Es pot modificar manualment si cal ajustar-la.</p>
            """
        },
        'gas': {
            'titulo': '🔥 Configuració del Gas',
            'contenido': """
            <h2>🔥 Configuració del Gas</h2>
            
            <h3>Tipus de Gas</h3>
            <p>GasPro suporta diversos tipus de gas:</p>
            <ul>
                <li><strong>Gas Natural</strong>: PCS ~11 kWh/m³</li>
                <li><strong>Propà</strong>: PCS ~26 kWh/m³</li>
                <li><strong>Butà</strong>: PCS ~30 kWh/m³</li>
                <li><strong>Gasos personalitzats</strong>: Es poden definir paràmetres específics</li>
            </ul>
            
            <h3>Paràmetres del Gas</h3>
            <ul>
                <li><strong>PCS</strong>: Poder Calorífic Superior (kWh/m³ o MJ/m³)</li>
                <li><strong>Densitat</strong>: Densitat relativa respecte l'aire</li>
                <li><strong>Índex de Wobbe</strong>: Indicador de qualitat del gas</li>
            </ul>
            
            <h3>Classificació</h3>
            <p>El gas es classifica automàticament segons:</p>
            <ul>
                <li>Família (H, L, E)</li>
                <li>Grup (1, 2, 3)</li>
                <li>Índex de Wobbe</li>
            </ul>
            """
        }
    }
    
    TOOLTIPS = {
        'in_pressio': 'Pressió de treball de la instal·lació (mbar).\nValors típics: 20 mbar per IRI, 20-50 mbar per IRC.',
        'in_dp_max': 'Pèrdua de càrrega màxima permesa (mbar).\nValor recomanat: 1.0 mbar. Màxim: 1.5 mbar.',
        'in_marge': 'Marge de seguretat per a expansions futures (%).\nValor típic: 0-20%.',
        'in_leq': 'Marge addicional per a càlculs LEQ (%).\nValor típic: 20%.',
        'cb_tipus_inst': 'Tipus d\'instal·lació:\n• IRI: Instal·lació Individual\n• IRC: Instal·lació Comunitària',
        'cb_gas': 'Selecciona el tipus de gas a utilitzar.\nEls paràmetres es configuren automàticament.',
        'in_pcs': 'Poder Calorífic Superior del gas.\nEs pot introduir en MJ/m³ o kWh/m³.',
        'in_densitat': 'Densitat del gas.\nEs pot introduir com a densitat relativa o en kg/m³.'
    }
    
    @staticmethod
    def obtenir_ajuda(tema: str) -> Optional[Dict[str, str]]:
        """Retorna la documentació per a un tema específic"""
        return HelpSystem.DOCUMENTACION.get(tema)
    
    @staticmethod
    def obtenir_tooltip(control_id: str) -> Optional[str]:
        """Retorna el tooltip per a un control específic"""
        return HelpSystem.TOOLTIPS.get(control_id)
    
    @staticmethod
    def llistar_temes() -> list:
        """Retorna la llista de temes disponibles"""
        return list(HelpSystem.DOCUMENTACION.keys())

class DialogAyuda(QDialog):
    """Diàleg d'ajuda amb navegació per temes"""
    
    def __init__(self, tema_inicial: str = 'general', parent=None):
        super().__init__(parent)
        self.setWindowTitle("❓ Ajuda de GasPro")
        self.resize(600, 500)
        self.tema_actual = tema_inicial
        self._setup_ui()
        self._cargar_tema(tema_inicial)
    
    def _setup_ui(self):
        """Configura la interfície del diàleg"""
        from PyQt6.QtWidgets import QHBoxLayout, QComboBox
        
        layout = QVBoxLayout(self)
        
        # Selector de temes
        selector_layout = QHBoxLayout()
        selector_layout.addWidget(QLabel("Tema:"))
        
        self.cb_temas = QComboBox()
        self.cb_temas.addItems(HelpSystem.llistar_temes())
        self.cb_temas.currentTextChanged.connect(self._cambiar_tema)
        selector_layout.addWidget(self.cb_temas)
        selector_layout.addStretch()
        
        layout.addLayout(selector_layout)
        
        # Contingut d'ajuda
        self.texto_ayuda = QTextBrowser()
        self.texto_ayuda.setOpenExternalLinks(True)
        self.texto_ayuda.setFont(QFont('Segoe UI', 10))
        layout.addWidget(self.texto_ayuda)
        
        # Botó de tancament
        btn_cerrar = QPushButton("✅ Entès")
        btn_cerrar.clicked.connect(self.accept)
        layout.addWidget(btn_cerrar)
    
    def _cargar_tema(self, tema: str):
        """Carrega un tema d'ajuda"""
        documentacion = HelpSystem.obtenir_ajuda(tema)
        if documentacion:
            self.setWindowTitle(documentacion['titulo'])
            self.texto_ayuda.setHtml(documentacion['contenido'])
            
            # Seleccionar el tema al combobox
            index = self.cb_temas.findText(tema)
            if index >= 0:
                self.cb_temas.setCurrentIndex(index)
    
    def _cambiar_tema(self, tema: str):
        """Canvia el tema d'ajuda"""
        self._cargar_tema(tema)

# Integració amb la classe principal
def integrar_ayuda(clase_principal):
    """Integra el sistema d'ajuda a la classe principal"""
    
    def mostrar_ayuda(self, tema: str = 'general'):
        """Mostra el diàleg d'ajuda"""
        dialogo = DialogAyuda(tema, self)
        dialogo.exec()
    
    def configurar_tooltips_avanzados(self):
        """Configura tooltips avançats per tots els controls"""
        try:
            # Configurar tooltips per als controls principals
            controles = {
                'in_pressio': self.in_pressio,
                'in_dp_max': self.in_dp_max,
                'in_marge': self.in_marge,
                'in_leq': self.in_leq,
                'cb_tipus_inst': self.cb_tipus_inst,
                'cb_gas': self.cb_gas
            }
            
            for control_id, control in controles.items():
                tooltip = HelpSystem.obtenir_tooltip(control_id)
                if tooltip and control:
                    control.setToolTip(tooltip)
                    
        except AttributeError:
            # Alguns controls poden no existir en certes circumstàncies
            pass
    
    # Afegir mètodes nous
    clase_principal.mostrar_ayuda = mostrar_ayuda
    clase_principal.configurar_tooltips_avanzados = configurar_tooltips_avanzados
    
    return clase_principal

# Funció per a accessos ràpids
def ajuda_rapida(tema: str) -> str:
    """Retorna ajuda ràpida en format text"""
    doc = HelpSystem.obtenir_ajuda(tema)
    if doc:
        # Extreure text pla del HTML (simplificat)
        import re
        text = re.sub('<[^<]+?>', '', doc['contenido'])
        text = re.sub('\s+', ' ', text).strip()
        return f"{doc['titulo']}: {text[:200]}..."
    return "Ajuda no disponible"

if __name__ == "__main__":
    print("Sistema d'Ajuda Contextual per GasPro")
    print("Ús: from help_system import integrar_ayuda")
    print("     AplicacioGas = integrar_ayuda(AplicacioGas)")
    print()
    print("Temes disponibles:", HelpSystem.llistar_temes())
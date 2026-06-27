#!/usr/bin/env python3
"""
Millores d'Interfície d'Usuari per a GasPro
Implementacions per millorar l'experiència d'usuari
"""

from PyQt6.QtWidgets import (
    QMessageBox, QInputDialog, QColorDialog, QProgressDialog,
    QToolTip, QStyleFactory, QApplication
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QColor, QPalette, QFont

class UIMejoras:
    """Classe amb millores d'UI per GasPro"""
    
    @staticmethod
    def aplicar_tema_moderno():
        """Aplica un tema modern i consistent a l'aplicació"""
        app = QApplication.instance()
        if app:
            # Tema modern (Fusion és el més consistent)
            app.setStyle(QStyleFactory.create("Fusion"))
            
            # Palette personalitzada
            palette = QPalette()
            palette.setColor(QPalette.ColorRole.Window, QColor(240, 240, 240))
            palette.setColor(QPalette.ColorRole.WindowText, QColor(0, 0, 0))
            palette.setColor(QPalette.ColorRole.Base, QColor(255, 255, 255))
            palette.setColor(QPalette.ColorRole.AlternateBase, QColor(245, 245, 245))
            palette.setColor(QPalette.ColorRole.ToolTipBase, QColor(255, 255, 220))
            palette.setColor(QPalette.ColorRole.ToolTipText, QColor(0, 0, 0))
            palette.setColor(QPalette.ColorRole.Text, QColor(0, 0, 0))
            palette.setColor(QPalette.ColorRole.Button, QColor(240, 240, 240))
            palette.setColor(QPalette.ColorRole.ButtonText, QColor(0, 0, 0))
            palette.setColor(QPalette.ColorRole.BrightText, QColor(255, 0, 0))
            palette.setColor(QPalette.ColorRole.Highlight, QColor(76, 163, 224))
            palette.setColor(QPalette.ColorRole.HighlightedText, QColor(255, 255, 255))
            
            app.setPalette(palette)
            
            # Font més llegible
            font = QFont("Segoe UI", 9)
            app.setFont(font)
    
    @staticmethod
    def mostrar_notificacion(parent, mensaje, tipo="info", duracion=3000):
        """Mostra una notificació temporal no intrusiva"""
        msg = QMessageBox(parent)
        
        if tipo == "info":
            msg.setIcon(QMessageBox.Icon.Information)
            msg.setStyleSheet("""
                QMessageBox {
                    background-color: #e3f2fd;
                    border: 1px solid #90caf9;
                }
            """)
        elif tipo == "warning":
            msg.setIcon(QMessageBox.Icon.Warning)
            msg.setStyleSheet("""
                QMessageBox {
                    background-color: #fff3e0;
                    border: 1px solid #ffcc80;
                }
            """)
        elif tipo == "error":
            msg.setIcon(QMessageBox.Icon.Critical)
            msg.setStyleSheet("""
                QMessageBox {
                    background-color: #ffebee;
                    border: 1px solid #ef9a9a;
                }
            """)
        elif tipo == "success":
            msg.setIcon(QMessageBox.Icon.Information)
            msg.setStyleSheet("""
                QMessageBox {
                    background-color: #e8f5e8;
                    border: 1px solid #81c784;
                    color: #2e7d32;
                }
                QMessageBox QLabel {
                    color: #2e7d32;
                }
            """)
        
        msg.setText(mensaje)
        msg.setWindowTitle("GasPro")
        msg.setStandardButtons(QMessageBox.StandardButton.Ok)
        
        # Temporitzador per tancar automàticament
        if duracion > 0:
            timer = QTimer(parent)
            timer.timeout.connect(msg.accept)
            timer.start(duracion)
        
        msg.exec()
    
    @staticmethod
    def crear_progress_dialog(parent, titol, descripcio, maxim=100):
        """Crea un diàleg de progrés modern"""
        progress = QProgressDialog(descripcio, "Cancel·lar", 0, maxim, parent)
        progress.setWindowTitle(titol)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        progress.setAutoClose(True)
        progress.setAutoReset(True)
        progress.setMinimumDuration(500)  # Mostra després de 500ms
        
        # Estil modern
        progress.setStyleSheet("""
            QProgressDialog {
                background-color: #ffffff;
                border: 2px solid #2196f3;
                border-radius: 5px;
            }
            QProgressBar {
                border: 1px solid #cccccc;
                border-radius: 3px;
                text-align: center;
                background-color: #f0f0f0;
            }
            QProgressBar::chunk {
                background-color: #4caf50;
                width: 10px;
            }
        """)
        
        return progress
    
    @staticmethod
    def tooltip_ric(text, html=False):
        """Configura tooltips més informatius"""
        if html:
            QToolTip.setFont(QFont("Segoe UI", 8))
            return f'<p style="margin: 5px; color: #333;">{text}</p>'
        else:
            # Tooltip bàsic però amb millor format
            QToolTip.setFont(QFont("Segoe UI", 8))
            return text

class ValidacionesUI:
    """Validacions i feedback visual per inputs"""
    
    @staticmethod
    def validar_numero(input_widget, valor_min=None, valor_max=None):
        """Valida un valor numèric i dona feedback visual"""
        try:
            valor = float(input_widget.text().replace(',', '.'))
            
            if valor_min is not None and valor < valor_min:
                input_widget.setStyleSheet("background-color: #ffebee; border: 1px solid #f44336;")
                return False, f"Valor massa baix (mínim {valor_min})"
            
            if valor_max is not None and valor > valor_max:
                input_widget.setStyleSheet("background-color: #ffebee; border: 1px solid #f44336;")
                return False, f"Valor massa alt (màxim {valor_max})"
            
            input_widget.setStyleSheet("background-color: #e8f5e8; border: 1px solid #4caf50;")
            return True, ""
            
        except ValueError:
            input_widget.setStyleSheet("background-color: #fff3e0; border: 1px solid #ff9800;")
            return False, "Valor numèric invàlid"
    
    @staticmethod
    def resetear_estilo(input_widget):
        """Reseteja l'estil d'un input"""
        input_widget.setStyleSheet("")

class ShortcutsUI:
    """Shortcuts i accessos ràpids"""
    
    @staticmethod
    def configurar_shortcuts(window):
        """Configura shortcuts globals"""
        # Aquí s'afegirien els shortcuts
        pass

# Exemple d'ús integrat a la classe AplicacioGas existent
def integrar_mejoras_ui(clase_principal):
    """Integra les millores d'UI a la classe principal"""
    
    # Sobreescriure mètodes existents amb millores
    def _mostrar_info_mejorada(self, titol, missatge, tipo="info"):
        UIMejoras.mostrar_notificacion(self, missatge, tipo)
    
    def _mostrar_error_mejorado(self, missatge):
        UIMejoras.mostrar_notificacion(self, missatge, "error")
    
    # Reemplaçar mètodes originals
    clase_principal._mostrar_info = _mostrar_info_mejorada
    clase_principal._mostrar_error = _mostrar_error_mejorado
    
    # Afegir nous mètodes
    clase_principal.mostrar_exito = lambda self, msg: UIMejoras.mostrar_notificacion(self, msg, "success")
    clase_principal.validar_input_numero = ValidacionesUI.validar_numero
    clase_principal.resetear_estilo_input = ValidacionesUI.resetear_estilo
    
    return clase_principal

if __name__ == "__main__":
    print("Mòdul de millores d'UI per GasPro - Importa'l al teu main.py")
    print("Ús: from mejoras_ui_gaspro import integrar_mejoras_ui")
    print("     AplicacioGas = integrar_mejoras_ui(AplicacioGas)")
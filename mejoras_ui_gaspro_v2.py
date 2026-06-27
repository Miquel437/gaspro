#!/usr/bin/env python3
"""
Millores d'Interfície d'Usuari per a GasPro - Versió 2.0
Implementacions avançades per millorar l'experiència d'usuari
"""

from PyQt6.QtWidgets import (
    QMessageBox, QInputDialog, QColorDialog, QProgressDialog,
    QToolTip, QStyleFactory, QApplication, QLineEdit, QComboBox
)
from PyQt6.QtCore import Qt, QTimer, QRegularExpression
from PyQt6.QtGui import QColor, QPalette, QFont, QRegularExpressionValidator

class UIMejorasAvanzadas:
    """Classe amb millores avançades d'UI per GasPro"""
    
    TEMAS = {
        'Clar': {
            'window': QColor(240, 240, 240),
            'text': QColor(0, 0, 0),
            'highlight': QColor(76, 163, 224)
        },
        'Fosc': {
            'window': QColor(53, 53, 53),
            'text': QColor(255, 255, 255),
            'highlight': QColor(42, 130, 218)
        },
        'Verd': {
            'window': QColor(240, 255, 240),
            'text': QColor(0, 100, 0),
            'highlight': QColor(76, 187, 23)
        }
    }
    
    @staticmethod
    def aplicar_tema(tema_nom='Clar'):
        """Aplica un tema predefinit amb opcions avançades"""
        app = QApplication.instance()
        if not app:
            return
            
        tema = UIMejorasAvanzadas.TEMAS.get(tema_nom, UIMejorasAvanzadas.TEMAS['Clar'])
        
        # Configurar paleta
        palette = QPalette()
        palette.setColor(QPalette.ColorRole.Window, tema['window'])
        palette.setColor(QPalette.ColorRole.WindowText, tema['text'])
        palette.setColor(QPalette.ColorRole.Highlight, tema['highlight'])
        palette.setColor(QPalette.ColorRole.HighlightedText, Qt.GlobalColor.white)
        
        app.setPalette(palette)
        app.setStyle(QStyleFactory.create('Fusion'))
        
        # Configurar font
        font = QFont('Segoe UI', 10)
        app.setFont(font)
    
    @staticmethod
    def configurar_validacion_avanzada(widget, tipo='texto', **kwargs):
        """Configura validació avançada per a diferents tipus de dades"""
        if tipo == 'numero':
            min_val = kwargs.get('min', None)
            max_val = kwargs.get('max', None)
            decimales = kwargs.get('decimales', 2)
            
            regex_str = r'^\d*'
            if decimales > 0:
                regex_str += r'(\.\d{0,' + str(decimales) + r'})?$'
            else:
                regex_str += r'$'
                
            validator = QRegularExpressionValidator(QRegularExpression(regex_str), widget)
            widget.setValidator(validator)
            
            if min_val is not None or max_val is not None:
                widget.setToolTip(f"Valor entre {min_val or '-∞'} i {max_val or '∞'}")
                
        elif tipo == 'email':
            validator = QRegularExpressionValidator(
                QRegularExpression(r'^[^@\s]+@[^@\s]+\.[^@\s]+$'), widget)
            widget.setValidator(validator)
            widget.setToolTip("Introdueix un email vàlid")
            
        elif tipo == 'telefono':
            validator = QRegularExpressionValidator(
                QRegularExpression(r'^[\d\s\+\-]{6,20}$'), widget)
            widget.setValidator(validator)
            widget.setToolTip("Introdueix un telèfon vàlid")
    
    @staticmethod
    def mostrar_notificacion_avanzada(parent, titol, missatge, tipo='info', duracion=3000, detalles=None):
        """Mostra una notificació amb opcions avançades"""
        msg = QMessageBox(parent)
        msg.setWindowTitle(titol)
        msg.setText(missatge)
        
        if detalles:
            msg.setDetailedText(detalles)
        
        # Configurar estil segons tipus
        estils = {
            'info': {
                'icon': QMessageBox.Icon.Information,
                'color_fons': '#e3f2fd',
                'color_borde': '#90caf9'
            },
            'warning': {
                'icon': QMessageBox.Icon.Warning,
                'color_fons': '#fff3e0',
                'color_borde': '#ffcc80'
            },
            'error': {
                'icon': QMessageBox.Icon.Critical,
                'color_fons': '#ffebee',
                'color_borde': '#ef9a9a'
            },
            'success': {
                'icon': QMessageBox.Icon.Information,
                'color_fons': '#e8f5e8',
                'color_borde': '#81c784'
            }
        }
        
        config = estils.get(tipo, estils['info'])
        msg.setIcon(config['icon'])
        
        # Aplicar estil
        msg.setStyleSheet(f"""
            QMessageBox {{
                background-color: {config['color_fons']};
                border: 1px solid {config['color_borde']};
            }}
            QMessageBox QLabel {{
                color: {'#2e7d32' if tipo == 'success' else 'inherit'};
            }}
        """)
        
        # Configurar tancament automàtic
        if duracion > 0:
            timer = QTimer(parent)
            timer.timeout.connect(msg.accept)
            timer.start(duracion)
        
        return msg.exec()
    
    @staticmethod
    def crear_loader(parent, titol, descripcio, maxim=100, estilo='moderno'):
        """Crea un loader amb estils personalitzables"""
        progress = QProgressDialog(descripcio, "Cancel·lar", 0, maxim, parent)
        progress.setWindowTitle(titol)
        progress.setWindowModality(Qt.WindowModality.WindowModal)
        
        # Aplicar estil
        if estilo == 'moderno':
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
                }
                QProgressBar::chunk {
                    background-color: #4caf50;
                    width: 10px;
                }
            """)
        elif estilo == 'minimal':
            progress.setStyleSheet("""
                QProgressDialog {
                    background-color: transparent;
                    border: none;
                }
                QProgressBar {
                    border: none;
                    background-color: #f0f0f0;
                }
                QProgressBar::chunk {
                    background-color: #2196f3;
                }
            """)
        
        return progress

class ValidacionesAvanzadas:
    """Validacions avançades amb feedback visual millorat"""
    
    @staticmethod
    def validar_input(widget, valor_esperat, es_obligatori=True):
        """Valida un input amb diversos criteris"""
        text = widget.text().strip()
        
        if not text and es_obligatori:
            widget.setStyleSheet("background-color: #fff3e0; border: 1px solid #ff9800;")
            return False, "Aquest camp és obligatori"
            
        if isinstance(valor_esperat, (int, float)):
            try:
                valor = float(text.replace(',', '.'))
                if valor < valor_esperat[0]:
                    widget.setStyleSheet("background-color: #ffebee; border: 1px solid #f44336;")
                    return False, f"Valor mínim: {valor_esperat[0]}"
                if valor > valor_esperat[1]:
                    widget.setStyleSheet("background-color: #ffebee; border: 1px solid #f44336;")
                    return False, f"Valor màxim: {valor_esperat[1]}"
                
                widget.setStyleSheet("background-color: #e8f5e8; border: 1px solid #4caf50;")
                return True, ""
            except ValueError:
                widget.setStyleSheet("background-color: #ffebee; border: 1px solid #f44336;")
                return False, "Ha de ser un número"
        
        # Validació per a text
        widget.setStyleSheet("background-color: #e8f5e8; border: 1px solid #4caf50;")
        return True, ""
    
    @staticmethod
    def configurar_placeholder(widget, text, color='#999999'):
        """Configura un placeholder amb estil"""
        widget.setPlaceholderText(text)
        widget.setStyleSheet(f"QLineEdit {{ color: {color}; }}")

# Funció per integrar les millores avançades
def integrar_mejoras_avanzadas(clase_principal):
    """Integra les millores avançades d'UI a la classe principal"""
    
    # Afegir mètodes nous
    clase_principal.aplicar_tema = UIMejorasAvanzadas.aplicar_tema
    clase_principal.configurar_validacion = UIMejorasAvanzadas.configurar_validacion_avanzada
    clase_principal.mostrar_notificacion_avanzada = UIMejorasAvanzadas.mostrar_notificacion_avanzada
    clase_principal.crear_loader = UIMejorasAvanzadas.crear_loader
    
    # Sobreescriure mètodes existents
    clase_principal.validar_input = ValidacionesAvanzadas.validar_input
    clase_principal.configurar_placeholder = ValidacionesAvanzadas.configurar_placeholder
    
    return clase_principal

if __name__ == "__main__":
    print("Mòdul de millores avançades d'UI per GasPro")
    print("Ús: from mejoras_ui_gaspro_v2 import integrar_mejoras_avanzadas")
    print("     AplicacioGas = integrar_mejoras_avanzadas(AplicacioGas)")
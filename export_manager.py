#!/usr/bin/env python3
"""
Gestor d'Exportació per GasPro
Sistema per exportar projectes a múltiples formats
"""

import json
import csv
import pandas as pd
from pathlib import Path
from typing import Dict, Any, List, Optional
from PyQt6.QtWidgets import QFileDialog, QMessageBox, QDialog
from PyQt6.QtPrintSupport import QPrinter
from PyQt6.QtGui import QTextDocument

class ExportManager:
    """Gestor d'exportació de projectes a diversos formats"""
    
    @staticmethod
    def exportar_a_pdf(projecte_data: Dict[str, Any], parent=None) -> bool:
        """Exporta el projecte a format PDF"""
        try:
            ruta_archivo, _ = QFileDialog.getSaveFileName(
                parent, "Exportar a PDF", 
                f"{projecte_data.get('projecte', 'projecte')}.pdf", 
                "PDF Files (*.pdf)"
            )
            
            if not ruta_archivo:
                return False
            
            # Crear document HTML
            html_content = ExportManager._generar_html(projecte_data)
            
            # Configurar impressora
            printer = QPrinter(QPrinter.PrinterMode.HighResolution)
            printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
            printer.setOutputFileName(ruta_archivo)
            printer.setPageSize(QPrinter.PageSize.A4)
            
            # Renderitzar a PDF
            doc = QTextDocument()
            doc.setHtml(html_content)
            doc.print(printer)
            
            QMessageBox.information(parent, "Èxit", "Projecte exportat a PDF correctament")
            return True
            
        except Exception as e:
            QMessageBox.critical(parent, "Error", f"Error exportant a PDF: {e}")
            return False
    
    @staticmethod
    def exportar_a_excel(projecte_data: Dict[str, Any], parent=None) -> bool:
        """Exporta el projecte a format Excel"""
        try:
            ruta_archivo, _ = QFileDialog.getSaveFileName(
                parent, "Exportar a Excel", 
                f"{projecte_data.get('projecte', 'projecte')}.xlsx", 
                "Excel Files (*.xlsx)"
            )
            
            if not ruta_archivo:
                return False
            
            # Preparar dades per Excel
            datos_excel = {
                'Informació General': ExportManager._preparar_datos_generales(projecte_data),
                'Trams de Xarxa': ExportManager._preparar_datos_trams(projecte_data),
                'Materials i Accessoris': ExportManager._preparar_datos_materials(projecte_data)
            }
            
            # Crear Excel amb múltiples pestanyes
            with pd.ExcelWriter(ruta_archivo, engine='openpyxl') as writer:
                for nombre_hoja, datos in datos_excel.items():
                    if datos:
                        df = pd.DataFrame(datos)
                        df.to_excel(writer, sheet_name=nombre_hoja, index=False)
            
            QMessageBox.information(parent, "Èxit", "Projecte exportat a Excel correctament")
            return True
            
        except Exception as e:
            QMessageBox.critical(parent, "Error", f"Error exportant a Excel: {e}")
            return False
    
    @staticmethod
    def exportar_a_json(projecte_data: Dict[str, Any], parent=None) -> bool:
        """Exporta el projecte a format JSON"""
        try:
            ruta_archivo, _ = QFileDialog.getSaveFileName(
                parent, "Exportar a JSON", 
                f"{projecte_data.get('projecte', 'projecte')}.json", 
                "JSON Files (*.json)"
            )
            
            if not ruta_archivo:
                return False
            
            with open(ruta_archivo, 'w', encoding='utf-8') as f:
                json.dump(projecte_data, f, indent=2, ensure_ascii=False)
            
            QMessageBox.information(parent, "Èxit", "Projecte exportat a JSON correctament")
            return True
            
        except Exception as e:
            QMessageBox.critical(parent, "Error", f"Error exportant a JSON: {e}")
            return False
    
    @staticmethod
    def exportar_a_csv(projecte_data: Dict[str, Any], parent=None) -> bool:
        """Exporta les dades de la xarxa a CSV"""
        try:
            ruta_archivo, _ = QFileDialog.getSaveFileName(
                parent, "Exportar a CSV", 
                f"{projecte_data.get('projecte', 'projecte')}_trams.csv", 
                "CSV Files (*.csv)"
            )
            
            if not ruta_archivo:
                return False
            
            # Preparar dades de trams
            datos_trams = ExportManager._preparar_datos_trams(projecte_data)
            
            if not datos_trams:
                QMessageBox.warning(parent, "Advertència", "No hi ha dades de trams per exportar")
                return False
            
            # Escriure CSV
            with open(ruta_archivo, 'w', encoding='utf-8', newline='') as f:
                writer = csv.DictWriter(f, fieldnames=datos_trams[0].keys())
                writer.writeheader()
                writer.writerows(datos_trams)
            
            QMessageBox.information(parent, "Èxit", "Dades de trams exportades a CSV correctament")
            return True
            
        except Exception as e:
            QMessageBox.critical(parent, "Error", f"Error exportant a CSV: {e}")
            return False
    
    @staticmethod
    def _generar_html(projecte_data: Dict[str, Any]) -> str:
        """Genera contingut HTML per a PDF"""
        return f"""
        <!DOCTYPE html>
        <html>
        <head>
            <meta charset="UTF-8">
            <title>{projecte_data.get('projecte', 'Projecte GasPro')}</title>
            <style>
                body {{ font-family: Arial, sans-serif; margin: 40px; }}
                h1 {{ color: #2c3e50; border-bottom: 2px solid #3498db; }}
                h2 {{ color: #34495e; }}
                table {{ border-collapse: collapse; width: 100%; margin: 20px 0; }}
                th, td {{ border: 1px solid #bdc3c7; padding: 10px; text-align: left; }}
                th {{ background-color: #ecf0f1; }}
                .section {{ margin-bottom: 30px; }}
            </style>
        </head>
        <body>
            <h1>📋 {projecte_data.get('projecte', 'Projecte GasPro')}</h1>
            
            <div class="section">
                <h2>👤 Informació General</h2>
                <table>
                    <tr><th>Client:</th><td>{projecte_data.get('client', '')}</td></tr>
                    <tr><th>Dissenyador:</th><td>{projecte_data.get('dissenyador', '')}</td></tr>
                    <tr><th>Tipus:</th><td>{projecte_data.get('tipus_instalacio', '')}</td></tr>
                    <tr><th>Pressió:</th><td>{projecte_data.get('pressio', '')} mbar</td></tr>
                    <tr><th>ΔP màx:</th><td>{projecte_data.get('dp_max', '')} mbar</td></tr>
                </table>
            </div>
            
            <!-- Aquí s'afegirien més seccions segons les dades disponibles -->
            
            <div class="section">
                <h2>📊 Resum Tècnic</h2>
                <p>Document generat automàticament per GasPro</p>
                <p>Data: {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}</p>
            </div>
        </body>
        </html>
        """
    
    @staticmethod
    def _preparar_datos_generales(projecte_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Prepara dades generals per exportació"""
        return [{
            'Camp': 'Client',
            'Valor': projecte_data.get('client', '')
        }, {
            'Camp': 'Projecte',
            'Valor': projecte_data.get('projecte', '')
        }, {
            'Camp': 'Dissenyador',
            'Valor': projecte_data.get('dissenyador', '')
        }, {
            'Camp': 'Tipus Instal·lació',
            'Valor': projecte_data.get('tipus_instalacio', '')
        }, {
            'Camp': 'Pressió de Treball',
            'Valor': projecte_data.get('pressio', '')
        }, {
            'Camp': 'ΔP Màxima Permesa',
            'Valor': projecte_data.get('dp_max', '')
        }]
    
    @staticmethod
    def _preparar_datos_trams(projecte_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Prepara dades de trams per exportació"""
        # Aquest mètode hauria d'obtenir les dades reals de la xarxa
        # Per ara retornem dades d'exemple
        return [{
            'Tram': 'Origen → Destí',
            'Longitud (m)': '10.0',
            'Diàmetre (mm)': '20',
            'Caudal (m³/h)': '2.5',
            'Pèrdua de Càrrega (mbar)': '0.3'
        }]
    
    @staticmethod
    def _preparar_datos_materials(projecte_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Prepara dades de materials per exportació"""
        # Aquest mètode hauria d'obtenir les dades reals dels materials
        # Per ara retornem dades d'exemple
        return [{
            'Material': 'Tub de coure',
            'Diàmetre': '20 mm',
            'Longitud': '10 m',
            'Quantitat': '1'
        }]

class DialogExportacion(QDialog):
    """Diàleg per seleccionar format d'exportació"""
    
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("📤 Exportar Projecte")
        self.resize(400, 300)
        self._setup_ui()
    
    def _setup_ui(self):
        """Configura la interfície del diàleg"""
        from PyQt6.QtWidgets import QVBoxLayout, QPushButton, QLabel
        
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Selecciona el format d'exportació:"))
        
        # Botons per a cada format
        self.btn_pdf = QPushButton("📄 PDF (Documentació completa)")
        self.btn_pdf.clicked.connect(lambda: self._seleccionar_formato('pdf'))
        layout.addWidget(self.btn_pdf)
        
        self.btn_excel = QPushButton("📊 Excel (Dades estructurades)")
        self.btn_excel.clicked.connect(lambda: self._seleccionar_formato('excel'))
        layout.addWidget(self.btn_excel)
        
        self.btn_json = QPushButton("🔧 JSON (Dades tècniques)")
        self.btn_json.clicked.connect(lambda: self._seleccionar_formato('json'))
        layout.addWidget(self.btn_json)
        
        self.btn_csv = QPushButton("📋 CSV (Trams de xarxa)")
        self.btn_csv.clicked.connect(lambda: self._seleccionar_formato('csv'))
        layout.addWidget(self.btn_csv)
        
        self.btn_cancelar = QPushButton("❌ Cancel·lar")
        self.btn_cancelar.clicked.connect(self.reject)
        layout.addWidget(self.btn_cancelar)
    
    def _seleccionar_formato(self, formato: str):
        """Emmagatzema el format seleccionat i tanca el diàleg"""
        self.formato_seleccionado = formato
        self.accept()
    
    def obtener_formato(self) -> Optional[str]:
        """Retorna el format seleccionat"""
        return getattr(self, 'formato_seleccionado', None)

# Integració amb la classe principal
def integrar_exportacion(clase_principal):
    """Integra el sistema d'exportació a la classe principal"""
    
    def exportar_projecte(self, formato: Optional[str] = None):
        """Exporta el projecte al format especificat"""
        # Obtenir dades del projecte
        datos_proyecto = self._obtener_datos_exportacion()
        
        if not datos_proyecto:
            QMessageBox.warning(self, "Error", "No hi ha dades del projecte per exportar")
            return
        
        # Si no s'especifica format, mostrar diàleg de selecció
        if not formato:
            dialogo = DialogExportacion(self)
            if dialogo.exec():
                formato = dialogo.obtener_formato()
            else:
                return
        
        # Exportar segons format
        if formato == 'pdf':
            ExportManager.exportar_a_pdf(datos_proyecto, self)
        elif formato == 'excel':
            ExportManager.exportar_a_excel(datos_proyecto, self)
        elif formato == 'json':
            ExportManager.exportar_a_json(datos_proyecto, self)
        elif formato == 'csv':
            ExportManager.exportar_a_csv(datos_proyecto, self)
    
    def _obtener_datos_exportacion(self) -> Dict[str, Any]:
        """Obté les dades del projecte per exportar"""
        try:
            return {
                'client': self.in_client.text(),
                'projecte': self.in_projecte.text(),
                'dissenyador': self.in_dissenyador.text(),
                'tipus_instalacio': self.cb_tipus_inst.currentText(),
                'pressio': self.in_pressio.text(),
                'dp_max': self.in_dp_max.text(),
                'marge_futur': self.in_marge.text(),
                'marge_leq': self.in_leq.text(),
                # Afegir més camps segons necessitat
            }
        except AttributeError:
            return {}
    
    # Afegir mètode nou
    clase_principal.exportar_projecte = exportar_projecte
    
    return clase_principal

if __name__ == "__main__":
    print("Gestor d'Exportació per GasPro")
    print("Ús: from export_manager import integrar_exportacion")
    print("     AplicacioGas = integrar_exportacion(AplicacioGas)")
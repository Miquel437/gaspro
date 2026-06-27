# gestor_projectes.py
"""Gestor de projectes per a GasPro: copiar, renombrar, duplicar."""

import json
import shutil
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTableWidget, QTableWidgetItem,
    QPushButton, QLabel, QLineEdit, QComboBox, QMessageBox, QHeaderView,
    QAbstractItemView, QGroupBox, QFormLayout, QDialogButtonBox
)
from PyQt6.QtCore import Qt, pyqtSignal

from config import DEFAULT_PROJECTS_DIR


class GestorProjectes(QDialog):
    """Diàleg per gestionar projectes (copiar, renombrar, duplicar)."""
    
    projecte_modificat = pyqtSignal()  # Per refrescar la llista principal
    
    def __init__(self, controlador, parent=None):
        super().__init__(parent)
        self.controlador = controlador
        self.carpeta_base = DEFAULT_PROJECTS_DIR
        self.setWindowTitle("Gestor de projectes - GasPro")
        self.resize(900, 500)
        
        layout = QVBoxLayout(self)
        
        # Taula de projectes
        self.taula = QTableWidget(0, 6)
        self.taula.setHorizontalHeaderLabels([
            "Tipus", "Client", "Projecte", "Adreça", "Clau associada", "Data modificació"
        ])
        self.taula.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.taula.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.taula.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        self.taula.itemDoubleClicked.connect(self._editar_projecte)
        layout.addWidget(self.taula)
        
        # Botons d'acció
        grup_botons = QGroupBox("Accions")
        layout_botons = QHBoxLayout(grup_botons)
        
        btn_copiar = QPushButton("📋 Copiar projecte")
        btn_copiar.clicked.connect(self._copiar_projecte)
        layout_botons.addWidget(btn_copiar)
        
        btn_renombrar = QPushButton("✏️ Renombrar projecte")
        btn_renombrar.clicked.connect(self._renombrar_projecte)
        layout_botons.addWidget(btn_renombrar)
        
        btn_duplicar = QPushButton("🔁 Duplicar com a IRI")
        btn_duplicar.clicked.connect(self._duplicar_com_iri)
        layout_botons.addWidget(btn_duplicar)
        
        btn_eliminar = QPushButton("🗑️ Eliminar projecte")
        btn_eliminar.setStyleSheet("background-color: #e74c3c; color: white;")
        btn_eliminar.clicked.connect(self._eliminar_projecte)
        layout_botons.addWidget(btn_eliminar)
        
        btn_refrescar = QPushButton("🔄 Refrescar")
        btn_refrescar.clicked.connect(self.carregar_projectes)
        layout_botons.addWidget(btn_refrescar)
        
        layout.addWidget(grup_botons)
        
        # Botó tancar
        btn_tancar = QPushButton("Tancar")
        btn_tancar.clicked.connect(self.accept)
        layout.addWidget(btn_tancar)
        
        self.carregar_projectes()
    
    def carregar_projectes(self):
        """Llegeix tots els projectes i omple la taula."""
        self.taula.setRowCount(0)
        projectes = self.controlador.llistar_projectes()
        for nom_visible, ruta_json in projectes:
            try:
                with open(ruta_json, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                info = data.get("info", {})
                tipus = info.get("tipus_instalacio", "?")
                client = info.get("client", "")
                projecte = info.get("projecte", "")
                adreca = info.get("carrer", info.get("adreca", ""))
                cp = info.get("cp", "")
                poblacio = info.get("poblacio", "")
                if cp or poblacio:
                    adreca += f" {cp} {poblacio}".strip()
                clau_assoc = ""
                if tipus == "IRI":
                    nodes = data.get("nodes", {})
                    comptador = nodes.get("Comptador", {})
                    clau_assoc = comptador.get("clau_associada_id", "")
                # Data modificació (de la carpeta)
                data_mod = Path(ruta_json).parent.stat().st_mtime
                from datetime import datetime
                data_str = datetime.fromtimestamp(data_mod).strftime("%Y-%m-%d %H:%M")
                
                row = self.taula.rowCount()
                self.taula.insertRow(row)
                self.taula.setItem(row, 0, QTableWidgetItem(tipus))
                self.taula.setItem(row, 1, QTableWidgetItem(client))
                self.taula.setItem(row, 2, QTableWidgetItem(projecte))
                self.taula.setItem(row, 3, QTableWidgetItem(adreca))
                self.taula.setItem(row, 4, QTableWidgetItem(clau_assoc))
                self.taula.setItem(row, 5, QTableWidgetItem(data_str))
                # Guardar ruta com a data
                self.taula.item(row, 0).setData(Qt.ItemDataRole.UserRole, str(ruta_json))
            except Exception as e:
                print(f"Error carregant {ruta_json}: {e}")
    
    def _obtenir_projecte_seleccionat(self) -> Optional[Tuple[Path, Dict[str, Any]]]:
        fila = self.taula.currentRow()
        if fila < 0:
            QMessageBox.warning(self, "Selecció", "Selecciona un projecte primer.")
            return None
        ruta_json = Path(self.taula.item(fila, 0).data(Qt.ItemDataRole.UserRole))
        try:
            with open(ruta_json, 'r', encoding='utf-8') as f:
                data = json.load(f)
            return ruta_json, data
        except Exception as e:
            QMessageBox.critical(self, "Error", f"No s'ha pogut llegir el projecte: {e}")
            return None
    
    def _copiar_projecte(self):
        resultat = self._obtenir_projecte_seleccionat()
        if not resultat:
            return
        ruta_json, data = resultat
        info = data.get("info", {})
        tipus = info.get("tipus_instalacio", "IRI")
        client_actual = info.get("client", "")
        projecte_actual = info.get("projecte", "")
        
        # Diàleg per a nou nom i client
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Copiar {tipus}")
        layout = QFormLayout(dlg)
        nou_client = QLineEdit(client_actual)
        nou_projecte = QLineEdit(projecte_actual + " (còpia)")
        layout.addRow("Client:", nou_client)
        layout.addRow("Projecte:", nou_projecte)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addRow(buttons)
        
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        client_dest = nou_client.text().strip()
        projecte_dest = nou_projecte.text().strip()
        if not client_dest or not projecte_dest:
            QMessageBox.warning(self, "Error", "Client i projecte són obligatoris.")
            return
        
        # Crear carpeta de destinació
        carpeta_origen = ruta_json.parent
        carpeta_dest = self.carpeta_base / self.controlador._safe_folder_name(client_dest) / self.controlador._safe_folder_name(projecte_dest)
        if carpeta_dest.exists():
            QMessageBox.warning(self, "Error", "Ja existeix un projecte amb aquest client i nom.")
            return
        
        shutil.copytree(carpeta_origen, carpeta_dest)
        # Modificar el JSON intern
        json_dest = carpeta_dest / "dades_projecte.json"
        with open(json_dest, 'r', encoding='utf-8') as f:
            data_dest = json.load(f)
        data_dest["info"]["client"] = client_dest
        data_dest["info"]["projecte"] = projecte_dest
        with open(json_dest, 'w', encoding='utf-8') as f:
            json.dump(data_dest, f, indent=4, ensure_ascii=False)
        
        QMessageBox.information(self, "Copiat", f"Projecte copiat a:\n{carpeta_dest}")
        self.projecte_modificat.emit()
        self.carregar_projectes()
    
    def _renombrar_projecte(self):
        resultat = self._obtenir_projecte_seleccionat()
        if not resultat:
            return
        ruta_json, data = resultat
        info = data.get("info", {})
        client_actual = info.get("client", "")
        projecte_actual = info.get("projecte", "")
        tipus = info.get("tipus_instalacio", "IRI")
        
        dlg = QDialog(self)
        dlg.setWindowTitle(f"Renombrar {tipus}")
        layout = QFormLayout(dlg)
        nou_client = QLineEdit(client_actual)
        nou_projecte = QLineEdit(projecte_actual)
        layout.addRow("Client:", nou_client)
        layout.addRow("Projecte:", nou_projecte)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addRow(buttons)
        
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        client_nou = nou_client.text().strip()
        projecte_nou = nou_projecte.text().strip()
        if not client_nou or not projecte_nou:
            QMessageBox.warning(self, "Error", "Client i projecte són obligatoris.")
            return
        
        carpeta_actual = ruta_json.parent
        nova_carpeta = self.carpeta_base / self.controlador._safe_folder_name(client_nou) / self.controlador._safe_folder_name(projecte_nou)
        if nova_carpeta.exists():
            QMessageBox.warning(self, "Error", "Ja existeix un projecte amb aquest client i nom.")
            return
        
        # Moure carpeta
        shutil.move(str(carpeta_actual), str(nova_carpeta))
        # Actualitzar JSON
        json_nou = nova_carpeta / "dades_projecte.json"
        with open(json_nou, 'r', encoding='utf-8') as f:
            data_nou = json.load(f)
        data_nou["info"]["client"] = client_nou
        data_nou["info"]["projecte"] = projecte_nou
        with open(json_nou, 'w', encoding='utf-8') as f:
            json.dump(data_nou, f, indent=4, ensure_ascii=False)
        
        QMessageBox.information(self, "Renombrat", f"Projecte renombrat a:\n{nova_carpeta}")
        self.projecte_modificat.emit()
        self.carregar_projectes()
    
    def _duplicar_com_iri(self):
        resultat = self._obtenir_projecte_seleccionat()
        if not resultat:
            return
        ruta_json, data = resultat
        info = data.get("info", {})
        tipus_origen = info.get("tipus_instalacio", "")
        if tipus_origen == "IRI":
            QMessageBox.information(self, "Info", "Aquest projecte ja és una IRI. Pots copiar-lo normalment.")
            return
        if tipus_origen != "IRC":
            QMessageBox.warning(self, "Error", "Només es pot duplicar una IRC com a IRI.")
            return
        
        client_irc = info.get("client", "")
        projecte_irc = info.get("projecte", "")
        
        dlg = QDialog(self)
        dlg.setWindowTitle("Duplicar IRC com a IRI")
        layout = QFormLayout(dlg)
        nou_client = QLineEdit(client_irc)
        nou_projecte = QLineEdit(projecte_irc + " (IRI)")
        layout.addRow("Client IRI:", nou_client)
        layout.addRow("Nom IRI:", nou_projecte)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addRow(buttons)
        
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        client_iri = nou_client.text().strip()
        projecte_iri = nou_projecte.text().strip()
        if not client_iri or not projecte_iri:
            QMessageBox.warning(self, "Error", "Client i projecte són obligatoris.")
            return
        
        # Crear una nova IRI copiant l'estructura de la IRC però canviant el tipus
        carpeta_origen = ruta_json.parent
        carpeta_dest = self.carpeta_base / self.controlador._safe_folder_name(client_iri) / self.controlador._safe_folder_name(projecte_iri)
        if carpeta_dest.exists():
            QMessageBox.warning(self, "Error", "Ja existeix un projecte amb aquest client i nom.")
            return
        
        shutil.copytree(carpeta_origen, carpeta_dest)
        json_dest = carpeta_dest / "dades_projecte.json"
        with open(json_dest, 'r', encoding='utf-8') as f:
            data_dest = json.load(f)
        # Canviar tipus a IRI
        data_dest["info"]["tipus_instalacio"] = "IRI"
        data_dest["info"]["client"] = client_iri
        data_dest["info"]["projecte"] = projecte_iri
        # Esborrar clau associada si existia
        if "Comptador" in data_dest.get("nodes", {}):
            data_dest["nodes"]["Comptador"]["clau_associada_id"] = ""
        # Guardar
        with open(json_dest, 'w', encoding='utf-8') as f:
            json.dump(data_dest, f, indent=4, ensure_ascii=False)
        
        QMessageBox.information(self, "Duplicat", f"IRC convertida a IRI a:\n{carpeta_dest}")
        self.projecte_modificat.emit()
        self.carregar_projectes()
    
    def _eliminar_projecte(self):
        resultat = self._obtenir_projecte_seleccionat()
        if not resultat:
            return
        ruta_json, data = resultat
        info = data.get("info", {})
        tipus = info.get("tipus_instalacio", "?")
        client = info.get("client", "")
        projecte = info.get("projecte", "")
        reply = QMessageBox.question(self, "Confirmar eliminació",
                                    f"Eliminar permanentment {tipus} '{client}/{projecte}'?",
                                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        ok, msg = self.controlador.esborrar_projecte(ruta_json)
        if ok:
            QMessageBox.information(self, "Eliminat", msg)
            self.projecte_modificat.emit()
            self.carregar_projectes()
        else:
            QMessageBox.critical(self, "Error", msg)
    
    def _editar_projecte(self, item):
        # Doble clic per renombrar (opcional)
        self._renombrar_projecte()
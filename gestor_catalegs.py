# gestor_catalegs.py
"""Gestor de catàlegs d'aparells i accessoris per a GasPro."""

import sqlite3
from typing import Optional

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QTabWidget, QTableWidget,
    QTableWidgetItem, QPushButton, QLineEdit, QComboBox, QLabel,
    QMessageBox, QHeaderView, QAbstractItemView, QDoubleSpinBox,
    QFormLayout, QGroupBox, QWidget
)
from PyQt6.QtCore import pyqtSignal, Qt


class GestorCatalegs(QDialog):
    """Diàleg per editar els catàlegs d'aparells i accessoris."""
    
    dades_actualitzades = pyqtSignal()  # S'emet quan es fan canvis
    
    def __init__(self, conn: sqlite3.Connection, parent=None):
        super().__init__(parent)
        self.conn = conn
        self.setWindowTitle("Gestor de catàlegs - GasPro")
        self.resize(950, 650)
        
        layout = QVBoxLayout(self)
        
        # Pestanyes
        self.tabs = QTabWidget()
        layout.addWidget(self.tabs)
        
        # Pestanya d'aparells
        self.tab_aparells = QWidget()
        self.tabs.addTab(self.tab_aparells, "📟 Aparells")
        self._setup_tab_aparells()
        
        # Pestanya d'accessoris
        self.tab_accessoris = QWidget()
        self.tabs.addTab(self.tab_accessoris, "🔧 Accessoris")
        self._setup_tab_accessoris()
        
        # Botó tancar
        btn_tancar = QPushButton("Tancar")
        btn_tancar.clicked.connect(self.accept)
        layout.addWidget(btn_tancar)
        
        # Carregar dades inicials
        self._carregar_aparells()
        self._carregar_accessoris()
    
    # ---------- Pestanya d'aparells ----------
    def _setup_tab_aparells(self):
        layout = QVBoxLayout(self.tab_aparells)
        
        # Taula
        self.taula_aparells = QTableWidget(0, 7)
        self.taula_aparells.setHorizontalHeaderLabels([
            "ID", "Nom", "Fabricant", "Model", "Tipus", "Potència (kW)", "Observacions"
        ])
        self.taula_aparells.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.taula_aparells.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.taula_aparells.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.taula_aparells)
        
        # Formulari d'edició
        grup_edicio = QGroupBox("➕ Afegir / ✏️ Editar aparell")
        form = QFormLayout(grup_edicio)
        
        self.ap_nom = QLineEdit()
        self.ap_fabricant = QLineEdit()
        self.ap_model = QLineEdit()
        self.ap_tipus = QComboBox()
        self.ap_tipus.addItems(["caldera", "cuina", "escalfador", "forn", "altre"])
        self.ap_potencia = QDoubleSpinBox()
        self.ap_potencia.setRange(0, 500)
        self.ap_potencia.setSuffix(" kW")
        self.ap_observacions = QLineEdit()
        
        form.addRow("Nom:", self.ap_nom)
        form.addRow("Fabricant:", self.ap_fabricant)
        form.addRow("Model:", self.ap_model)
        form.addRow("Tipus:", self.ap_tipus)
        form.addRow("Potència:", self.ap_potencia)
        form.addRow("Observacions:", self.ap_observacions)
        
        botons = QHBoxLayout()
        btn_afegir = QPushButton("➕ Afegir")
        btn_afegir.clicked.connect(self._afegir_aparell)
        btn_modificar = QPushButton("✏️ Modificar seleccionat")
        btn_modificar.clicked.connect(self._modificar_aparell)
        btn_eliminar = QPushButton("🗑️ Eliminar seleccionat")
        btn_eliminar.setStyleSheet("background-color: #e74c3c; color: white;")
        btn_eliminar.clicked.connect(self._eliminar_aparell)
        botons.addWidget(btn_afegir)
        botons.addWidget(btn_modificar)
        botons.addWidget(btn_eliminar)
        form.addRow(botons)
        
        layout.addWidget(grup_edicio)
        
        # Connectar selecció de la taula per omplir el formulari
        self.taula_aparells.itemSelectionChanged.connect(self._omplir_form_aparell)
    
    def _carregar_aparells(self):
        cursor = self.conn.cursor()
        cursor.execute("""
            SELECT id, nom, fabricant, model_exacte, tipus, potencia_kw, observacions
            FROM aparells ORDER BY tipus, nom
        """)
        rows = cursor.fetchall()
        self.taula_aparells.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                item = QTableWidgetItem(str(val))
                if j == 0:  # ID, no editable
                    item.setData(Qt.ItemDataRole.UserRole, val)
                self.taula_aparells.setItem(i, j, item)
    
    def _omplir_form_aparell(self):
        seleccionats = self.taula_aparells.selectedItems()
        if not seleccionats:
            return
        fila = seleccionats[0].row()
        id_ = int(self.taula_aparells.item(fila, 0).text())
        nom = self.taula_aparells.item(fila, 1).text()
        fabricant = self.taula_aparells.item(fila, 2).text()
        model = self.taula_aparells.item(fila, 3).text()
        tipus = self.taula_aparells.item(fila, 4).text()
        pot_str = self.taula_aparells.item(fila, 5).text()
        obs = self.taula_aparells.item(fila, 6).text()
        
        self.ap_nom.setText(nom)
        self.ap_fabricant.setText(fabricant)
        self.ap_model.setText(model)
        index = self.ap_tipus.findText(tipus)
        if index >= 0:
            self.ap_tipus.setCurrentIndex(index)
        self.ap_potencia.setValue(float(pot_str))
        self.ap_observacions.setText(obs)
        # Guardem l'ID per si es vol modificar
        self._id_aparell_edit = id_
    
    def _afegir_aparell(self):
        nom = self.ap_nom.text().strip()
        if not nom:
            QMessageBox.warning(self, "Error", "El nom és obligatori.")
            return
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO aparells (nom, fabricant, model_exacte, tipus, potencia_kw, observacions)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (nom, self.ap_fabricant.text(), self.ap_model.text(),
              self.ap_tipus.currentText(), self.ap_potencia.value(),
              self.ap_observacions.text()))
        self.conn.commit()
        self._carregar_aparells()
        self.dades_actualitzades.emit()
        self._netejar_form_aparell()
    
    def _modificar_aparell(self):
        if not hasattr(self, '_id_aparell_edit'):
            QMessageBox.warning(self, "Error", "Selecciona un aparell primer.")
            return
        nom = self.ap_nom.text().strip()
        if not nom:
            QMessageBox.warning(self, "Error", "El nom és obligatori.")
            return
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE aparells
            SET nom=?, fabricant=?, model_exacte=?, tipus=?, potencia_kw=?, observacions=?
            WHERE id=?
        """, (nom, self.ap_fabricant.text(), self.ap_model.text(),
              self.ap_tipus.currentText(), self.ap_potencia.value(),
              self.ap_observacions.text(), self._id_aparell_edit))
        self.conn.commit()
        self._carregar_aparells()
        self.dades_actualitzades.emit()
        self._netejar_form_aparell()
    
    def _eliminar_aparell(self):
        if not hasattr(self, '_id_aparell_edit'):
            QMessageBox.warning(self, "Error", "Selecciona un aparell primer.")
            return
        reply = QMessageBox.question(self, "Confirmar",
                                     f"Eliminar l'aparell '{self.ap_nom.text()}'?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM aparells WHERE id=?", (self._id_aparell_edit,))
        self.conn.commit()
        self._carregar_aparells()
        self.dades_actualitzades.emit()
        self._netejar_form_aparell()
    
    def _netejar_form_aparell(self):
        self.ap_nom.clear()
        self.ap_fabricant.clear()
        self.ap_model.clear()
        self.ap_tipus.setCurrentIndex(0)
        self.ap_potencia.setValue(0)
        self.ap_observacions.clear()
        if hasattr(self, '_id_aparell_edit'):
            del self._id_aparell_edit
    
    # ---------- Pestanya d'accessoris ----------
    def _setup_tab_accessoris(self):
        layout = QVBoxLayout(self.tab_accessoris)
        
        # Taula
        self.taula_accessoris = QTableWidget(0, 4)
        self.taula_accessoris.setHorizontalHeaderLabels(["ID", "Nom", "Categoria", "Descripció"])
        self.taula_accessoris.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.taula_accessoris.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        self.taula_accessoris.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
        layout.addWidget(self.taula_accessoris)
        
        # Formulari d'edició
        grup_edicio = QGroupBox("➕ Afegir / ✏️ Editar accessori")
        form = QFormLayout(grup_edicio)
        
        self.acc_nom = QLineEdit()
        self.acc_categoria = QComboBox()
        self.acc_categoria.addItems(["origen", "regulacio", "valvula", "accessori"])
        self.acc_desc = QLineEdit()
        
        form.addRow("Nom:", self.acc_nom)
        form.addRow("Categoria:", self.acc_categoria)
        form.addRow("Descripció:", self.acc_desc)
        
        botons = QHBoxLayout()
        btn_afegir = QPushButton("➕ Afegir")
        btn_afegir.clicked.connect(self._afegir_accessori)
        btn_modificar = QPushButton("✏️ Modificar seleccionat")
        btn_modificar.clicked.connect(self._modificar_accessori)
        btn_eliminar = QPushButton("🗑️ Eliminar seleccionat")
        btn_eliminar.setStyleSheet("background-color: #e74c3c; color: white;")
        btn_eliminar.clicked.connect(self._eliminar_accessori)
        botons.addWidget(btn_afegir)
        botons.addWidget(btn_modificar)
        botons.addWidget(btn_eliminar)
        form.addRow(botons)
        
        layout.addWidget(grup_edicio)
        
        self.taula_accessoris.itemSelectionChanged.connect(self._omplir_form_accessori)
    
    def _carregar_accessoris(self):
        cursor = self.conn.cursor()
        cursor.execute("SELECT id, nom, categoria, descripcio FROM cataleg_elements ORDER BY categoria, nom")
        rows = cursor.fetchall()
        self.taula_accessoris.setRowCount(len(rows))
        for i, row in enumerate(rows):
            for j, val in enumerate(row):
                item = QTableWidgetItem(str(val))
                if j == 0:
                    item.setData(Qt.ItemDataRole.UserRole, val)
                self.taula_accessoris.setItem(i, j, item)
    
    def _omplir_form_accessori(self):
        seleccionats = self.taula_accessoris.selectedItems()
        if not seleccionats:
            return
        fila = seleccionats[0].row()
        id_ = int(self.taula_accessoris.item(fila, 0).text())
        nom = self.taula_accessoris.item(fila, 1).text()
        cat = self.taula_accessoris.item(fila, 2).text()
        desc = self.taula_accessoris.item(fila, 3).text()
        
        self.acc_nom.setText(nom)
        index = self.acc_categoria.findText(cat)
        if index >= 0:
            self.acc_categoria.setCurrentIndex(index)
        self.acc_desc.setText(desc)
        self._id_accessori_edit = id_
    
    def _afegir_accessori(self):
        nom = self.acc_nom.text().strip()
        if not nom:
            QMessageBox.warning(self, "Error", "El nom és obligatori.")
            return
        cursor = self.conn.cursor()
        cursor.execute("""
            INSERT INTO cataleg_elements (nom, categoria, descripcio)
            VALUES (?, ?, ?)
        """, (nom, self.acc_categoria.currentText(), self.acc_desc.text()))
        self.conn.commit()
        self._carregar_accessoris()
        self.dades_actualitzades.emit()
        self._netejar_form_accessori()
    
    def _modificar_accessori(self):
        if not hasattr(self, '_id_accessori_edit'):
            QMessageBox.warning(self, "Error", "Selecciona un accessori primer.")
            return
        nom = self.acc_nom.text().strip()
        if not nom:
            QMessageBox.warning(self, "Error", "El nom és obligatori.")
            return
        cursor = self.conn.cursor()
        cursor.execute("""
            UPDATE cataleg_elements
            SET nom=?, categoria=?, descripcio=?
            WHERE id=?
        """, (nom, self.acc_categoria.currentText(), self.acc_desc.text(), self._id_accessori_edit))
        self.conn.commit()
        self._carregar_accessoris()
        self.dades_actualitzades.emit()
        self._netejar_form_accessori()
    
    def _eliminar_accessori(self):
        if not hasattr(self, '_id_accessori_edit'):
            QMessageBox.warning(self, "Error", "Selecciona un accessori primer.")
            return
        reply = QMessageBox.question(self, "Confirmar",
                                     f"Eliminar l'accessori '{self.acc_nom.text()}'?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        cursor = self.conn.cursor()
        cursor.execute("DELETE FROM cataleg_elements WHERE id=?", (self._id_accessori_edit,))
        self.conn.commit()
        self._carregar_accessoris()
        self.dades_actualitzades.emit()
        self._netejar_form_accessori()
    
    def _netejar_form_accessori(self):
        self.acc_nom.clear()
        self.acc_categoria.setCurrentIndex(0)
        self.acc_desc.clear()
        if hasattr(self, '_id_accessori_edit'):
            del self._id_accessori_edit
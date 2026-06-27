# main.py
"""Vista principal de l'aplicació GasPro (versió final amb armari de regulació, velocitat, MJ/m³, associació IRC-IRI)."""

import sys
import traceback
import base64
import logging
import json
from pathlib import Path

from PyQt6.QtWidgets import *
from PyQt6.QtSvgWidgets import QSvgWidget
from PyQt6.QtCore import Qt, QTranslator, QLocale, QByteArray
from PyQt6.QtPrintSupport import QPrinter
from PyQt6.QtGui import QTextDocument, QShortcut, QKeySequence

from controlador import ControladorGas
from database_service import DatabaseService
from config import DEFAULT_PROJECTS_DIR
from log_config import setup_logging
from gas_utils import GasClassifier
from gas_battery import calcular_bateria_completa, format_resultat
from appliance_schedule import CalculadorConsum, AparellProgramat, HORES_TIPIQUES
from mejoras_ui_gaspro_v2 import UIMejorasAvanzadas
from integrador_mejoras import integrar_todas_mejoras


# Importa les millores d'UI
from mejoras_ui_gaspro import integrar_mejoras_ui, UIMejoras

setup_logging(debug=False)
logger = logging.getLogger(__name__)

def slot_segur(func):
    """Decorador que fa que un slot no mostri el dialog 'main.py' de PyQt6.
    Si hi ha excepcio, la loggeja i no la deixa escapar."""
    import functools
    @functools.wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            msg = traceback.format_exc()
            logger.error(f"Error en slot '{func.__name__}':\n{msg}")
            # No mostrem QMessageBox per no molestar
    return wrapper


class DialogPassamurs(QDialog):
    def __init__(self, trams: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Passa-murs")
        self.trams = trams
        layout = QFormLayout(self)
        self.cb_tram = QComboBox()
        self.cb_tram.addItems([f"{t.origen} → {t.desti}" for t in trams])
        self.cb_tram.currentIndexChanged.connect(self._mostrar_longitud)
        self.label_longitud = QLabel("")
        self._mostrar_longitud()
        self.in_distancia = QDoubleSpinBox()
        self.in_distancia.setRange(0, 1000)
        self.in_distancia.setSuffix(" m")
        self.in_llargada = QDoubleSpinBox()
        self.in_llargada.setRange(0.1, 5)
        self.in_llargada.setValue(0.3)
        self.in_llargada.setSuffix(" m")
        self.in_nom = QLineEdit("PM-1")
        layout.addRow("Tram:", self.cb_tram)
        layout.addRow("Longitud del tram:", self.label_longitud)
        layout.addRow("Distància des de l'origen (m):", self.in_distancia)
        layout.addRow("Llargada del passa-murs (m):", self.in_llargada)
        layout.addRow("Nom identificador:", self.in_nom)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
    
    def _mostrar_longitud(self):
        tram_str = self.cb_tram.currentText()
        for t in self.trams:
            if f"{t.origen} → {t.desti}" == tram_str:
                self.label_longitud.setText(f"{t.longitud:.2f} m")
                return
        self.label_longitud.setText("---")
    
    def get_data(self):
        tram_str = self.cb_tram.currentText()
        origen, desti = tram_str.split(" → ")
        return {
            "origen": origen.strip(),
            "desti": desti.strip(),
            "distancia": self.in_distancia.value(),
            "llargada": self.in_llargada.value(),
            "nom": self.in_nom.text()
        }


class DialogSeleccioClau(QDialog):
    def __init__(self, claus: list, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Selecciona una clau d'origen")
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel("Selecciona la clau de tall (habitatge) a la qual associar aquesta instal·lació individual:"))
        self.cb_clau = QComboBox()
        for c in claus:
            self.cb_clau.addItem(f"{c['client']} - {c['nom_clau']} (Potència: {c['potencia_kw']} kW)", c)
        layout.addWidget(self.cb_clau)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
    
    def get_clau_seleccionada(self):
        return self.cb_clau.currentData()


class DialogRegulador(QDialog):
    """Dialog per configurar pressio d'entrada i sortida de reguladors i armaris."""
    
    def __init__(self, parent=None, es_armari=False, pressio_xarxa=50.0):
        super().__init__(parent)
        if es_armari:
            self.setWindowTitle("Configuració de l'armari de regulació")
        else:
            self.setWindowTitle("Configuració del regulador")
        
        self.es_armari = es_armari
        layout = QFormLayout(self)
        
        # Pressio d'entrada (la de la xarxa)
        self.pressio_entrada = QDoubleSpinBox()
        self.pressio_entrada.setRange(0.1, 10000.0)
        self.pressio_entrada.setValue(pressio_xarxa)
        self.pressio_entrada.setSuffix(" mbar")
        self.pressio_entrada.setDecimals(1)
        self.pressio_entrada.setToolTip("Pressio de la xarxa on es connecta aquest regulador/armari")
        layout.addRow("Pressio d'entrada:", self.pressio_entrada)
        
        # Pressio de sortida
        self.pressio_sortida = QComboBox()
        if es_armari:
            self.pressio_sortida.addItems(["50 mbar", "20 mbar", "Altres..."])
            self.pressio_sortida.setCurrentText("50 mbar")
        else:
            self.pressio_sortida.addItems(["20 mbar", "50 mbar", "Altres..."])
            self.pressio_sortida.setCurrentText("20 mbar")
        self.pressio_sortida.currentTextChanged.connect(self._on_sortida_canviada)
        layout.addRow("Pressio de sortida:", self.pressio_sortida)
        
        # Camp manual per pressio de sortida personalitzada (amagat per defecte)
        self.pressio_sortida_manual = QDoubleSpinBox()
        self.pressio_sortida_manual.setRange(0.1, 10000.0)
        self.pressio_sortida_manual.setValue(50.0 if es_armari else 20.0)
        self.pressio_sortida_manual.setSuffix(" mbar")
        self.pressio_sortida_manual.setDecimals(1)
        self.pressio_sortida_manual.setVisible(False)
        self.pressio_sortida_manual.setToolTip("Introdueix la pressio de sortida personalitzada")
        layout.addRow("Sortida personalitzada:", self.pressio_sortida_manual)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
    
    def _on_sortida_canviada(self, text):
        """Mostra/amaga el camp de pressio personalitzada."""
        self.pressio_sortida_manual.setVisible(text == "Altres...")
    
    def get_pressio_entrada(self) -> float:
        """Retorna la pressio d'entrada en mbar."""
        return self.pressio_entrada.value()
    
    def get_pressio_sortida(self) -> float:
        """Retorna la pressio de sortida en mbar."""
        text = self.pressio_sortida.currentText()
        if text == "Altres...":
            return self.pressio_sortida_manual.value()
        return float(text.split()[0])
class DialogDistanciaHabitatge(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Distància del local de comptadors a l'habitatge")
        layout = QFormLayout(self)
        self.distancia = QDoubleSpinBox()
        self.distancia.setRange(0, 500)
        self.distancia.setValue(10)
        self.distancia.setSuffix(" m")
        layout.addRow("Distància (m):", self.distancia)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
    
    def get_distancia(self):
        return self.distancia.value()


class DialogArmariComptador(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Armari de regulació")
        layout = QVBoxLayout(self)
        self.chk_comptador = QCheckBox("Inclou comptador integrat")
        layout.addWidget(self.chk_comptador)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)
    
    def get_te_comptador(self):
        return self.chk_comptador.isChecked()


class DialogEditarPressio(QDialog):
    """Dialog per editar les pressions d'entrada i sortida d'un node (regulador/armari)."""
    
    def __init__(self, node_info: dict, parent=None):
        super().__init__(parent)
        self.setWindowTitle(f"Editar pressions - {node_info['nom']} ({node_info['tipus']})")
        self.node_info = node_info
        layout = QFormLayout(self)
        
        # Pressio d'entrada
        self.pressio_entrada = QDoubleSpinBox()
        self.pressio_entrada.setRange(0.1, 10000.0)
        self.pressio_entrada.setValue(float(node_info.get('pressio_entrada', 0)))
        self.pressio_entrada.setSuffix(" mbar")
        self.pressio_entrada.setDecimals(1)
        layout.addRow("Pressio d'entrada:", self.pressio_entrada)
        
        # Pressio de sortida
        self.pressio_sortida = QDoubleSpinBox()
        self.pressio_sortida.setRange(0.1, 500.0)
        self.pressio_sortida.setValue(float(node_info.get('pressio_sortida_mbar', 0)))
        self.pressio_sortida.setSuffix(" mbar")
        self.pressio_sortida.setDecimals(1)
        layout.addRow("Pressio de sortida:", self.pressio_sortida)
        
        # Checkbox per propagar a tota la branca (opcional)
        self.chk_propagar = QCheckBox("Propagar aquesta pressio a tots els nodes depenents")
        self.chk_propagar.setVisible(False)  # Ho amaguem per simplificar
        layout.addRow(self.chk_propagar)
        
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addRow(buttons)
    
    def get_pressio_entrada(self) -> float:
        return self.pressio_entrada.value()
    
    def get_pressio_sortida(self) -> float:
        return self.pressio_sortida.value()
    
    def get_propagar(self) -> bool:
        return self.chk_propagar.isChecked()


class AplicacioGas(QMainWindow):
    def __init__(self):
        try:
            super().__init__()
            self.setWindowTitle("GasPro v6.0 - Armari regulació | Velocitat | MJ/m³ | Associació IRC-IRI")
            self.resize(950, 700)
            self.setMinimumSize(750, 550)
            
            self.translator = QTranslator()
            locale = QLocale.system().name()
            if self.translator.load(f"locale/{locale}.qm"):
                QApplication.instance().installTranslator(self.translator)
            
            db_service = DatabaseService()
            self.controlador = ControladorGas(db_service)
            self._connectar_senyals()
            self._configurar_shortcuts()
            self._inicialitzar_ui()
            self._carregar_dades_inicials()
        except Exception as e:
            logger.critical(f"Error en __init__: {e}")
            QMessageBox.critical(None, "Error d'inici", f"Error inicialitzant l'aplicació:\n{e}")
            raise  # Re-llançar per evitar mostrar finestra semi-inicialitzada
    
    def _connectar_senyals(self):
        self.controlador.xarxa_actualitzada.connect(self._refrescar_vista_xarxa)
        self.controlador.dades_db_actualitzades.connect(self._refrescar_dades_db)
        self.controlador.undo_redo_updated.connect(self._actualitzar_estat_undo_redo)
        self.controlador.projecte_carregat.connect(self._aplicar_dades_projecte)
        self.controlador.info_per_usuari.connect(self._mostrar_info)
        self.controlador.error.connect(self._mostrar_error)
    
    def _configurar_shortcuts(self):
        from PyQt6.QtGui import QShortcut, QKeySequence
        self.undo_shortcut = QShortcut(QKeySequence("Ctrl+Z"), self)
        self.undo_shortcut.activated.connect(self._desfer)
        self.redo_shortcut = QShortcut(QKeySequence("Ctrl+Y"), self)
        self.redo_shortcut.activated.connect(self._refer)
    
    def _inicialitzar_ui(self):
        # === UI MINIMALISTA PER DEBUG ===
        self.in_pressio = QLineEdit("37")
        self.in_pressio_entrada = QLineEdit("37")
        self.in_dp_max = QLineEdit("5.0")
        self.in_pcs = QLineEdit("50.0")
        self.in_densitat = QLineEdit("1.25")
        self.in_marge = QLineEdit("0")
        self.in_leq = QLineEdit("20")
        self.in_velocitat_max = QLineEdit("20")
        self.in_cabal_minim = QLineEdit("0.5")
        self.cb_gas = QComboBox()
        self.cb_gas.addItem("Propà", 1)
        self.cb_gas.addItem("Butà", 2)
        self.cb_gas.addItem("Gas Natural (tipus E)", 3)
        self.cb_tipus_inst = QComboBox()
        self.cb_tipus_inst.addItems(["IRI", "IRC"])
        self.cb_unitats_pcs = QComboBox()
        self.cb_unitats_pcs.addItems(["MJ/m3", "kWh/m3"])
        self.cb_unitats_pcs.currentIndexChanged.connect(self._on_unitat_pcs_changed)
        self.cb_unitats_densitat = QComboBox()
        self.cb_unitats_densitat.addItems(["densitat relativa", "kg/m3"])
        self.cb_unitats_densitat.currentIndexChanged.connect(self._on_unitat_densitat_changed)
        self.cb_tipus_gas = QComboBox()
        self.cb_tipus_gas.currentIndexChanged.connect(self._canvi_tipus_gas)
        self.in_pcs.editingFinished.connect(self._actualitzar_info_gas)
        self.in_densitat.editingFinished.connect(self._actualitzar_info_gas)
        self.label_wobbe = QLabel("--")
        self.label_classificacio = QLabel("--")
        self.in_client = QLineEdit()
        self.in_projecte = QLineEdit()
        self.in_dissenyador = QLineEdit()
        self.in_carrer = QLineEdit()
        self.in_cp = QLineEdit()
        self.in_poblacio = QLineEdit()
        self.in_provincia = QLineEdit()
        self.cb_ubicacio_comptadors = QComboBox()
        self.chk_clau_comptador = QCheckBox()
        self.chk_regulador_entrada = QCheckBox()
        self.chk_regulador_sortida = QCheckBox()
        self.widget_pressio_entrada = QWidget()
        self.widget_elements_iri = QWidget()
        self.cb_ubicacio_comptadors.addItems(["individual", "centralitzat"])
        self.chk_clau_comptador.setText("Clau de comptador")
        self.chk_regulador_entrada.setText("Regulador entrada")
        self.chk_regulador_sortida.setText("Regulador sortida")
        
        # Widget central amb layout horitzontal
        widget_central = QWidget()
        self.setCentralWidget(widget_central)
        layout_principal = QHBoxLayout(widget_central)
        layout_principal.setContentsMargins(4, 4, 4, 4)
        layout_principal.setSpacing(4)
        
        # ---- Panel esquerre: botons d'accio ----
        panel_esquerre = QFrame()
        panel_esquerre.setFrameShape(QFrame.Shape.StyledPanel)
        panel_esquerre.setMaximumWidth(280)
        panel_esquerre.setMinimumWidth(200)
        layout_panel = QVBoxLayout(panel_esquerre)
        layout_panel.setContentsMargins(4, 4, 4, 4)
        layout_panel.setSpacing(3)
        
        # Selector de projecte
        layout_panel.addWidget(QLabel("<b>Projecte:</b>"))
        fila_proj = QHBoxLayout()
        self.cb_projectes = QComboBox()
        self.cb_projectes.setMinimumWidth(100)
        self.cb_projectes.currentIndexChanged.connect(self._carregar_projecte_des_de_combo)
        fila_proj.addWidget(self.cb_projectes)
        btn_esborrar = QPushButton("🗑️")
        btn_esborrar.setToolTip("Esborrar projecte")
        btn_esborrar.setStyleSheet("background-color: #e74c3c; color: white; font-weight: bold;")
        btn_esborrar.clicked.connect(self._esborrar_projecte)
        fila_proj.addWidget(btn_esborrar)
        layout_panel.addLayout(fila_proj)
        layout_panel.addSpacing(6)
        
        # Titol seccio
        layout_panel.addWidget(QLabel("<b>Accions:</b>"))
        
        # Botons
        def _afegir_boto(text, color, handler):
            btn = QPushButton(text)
            btn.setStyleSheet(f"background-color: {color}; color: white; font-weight: bold; padding: 6px;")
            btn.clicked.connect(handler)
            layout_panel.addWidget(btn)
        
        _afegir_boto("📄 Nou Projecte (Buidar Tot)", "#6c757d", self._netejar_xarxa)
        _afegir_boto("🏢 Nou Pis (Associar a clau IRC)", "#8e44ad", self._nou_pis_associat)
        _afegir_boto("💾 Guardar Projecte", "#27ae60", self._guardar_projecte)
        _afegir_boto("📁 Gestor de projectes", "#3498db", self._obrir_gestor_projectes)
        _afegir_boto("🔗 Associar IRI a clau IRC", "#3498db", self._associar_iri_existent)
        
        layout_panel.addSpacing(10)
        layout_panel.addWidget(QLabel("<b>Calculs:</b>"))
        
        _afegir_boto("🔋 Calculador bateria", "#e67e22", self._obrir_calculador_bateria)
        _afegir_boto("📊 Calculador consum", "#27ae60", self._obrir_calculador_consum)
        
        layout_panel.addStretch()
        
        # ---- Panel dret: pestanyes ----
        self.tabs = QTabWidget()
        self.tabs.addTab(self._crear_tab_aparells(), "DB Aparells")
        self.tabs.addTab(self._crear_tab_db_accessoris(), "DB Accessoris")
        self.tabs.addTab(self._crear_tab_xarxa(), "Disseny Xarxa")
        self.tabs.addTab(self._crear_tab_materials(), "Materials")
        # Tambe afegim info
        self.tabs.addTab(self._crear_tab_info_projecte(), "Info Projecte")
        
        # Afegir al layout principal
        layout_principal.addWidget(panel_esquerre)
        layout_principal.addWidget(self.tabs, 1)  # stretch=1 per que ocupi la resta
        
        # Inicialitzar dades
        self._refrescar_llista_projectes()
        self._refrescar_dades_db()
        self._refrescar_vista_xarxa()
    
    def _carregar_dades_inicials(self):
        self._actualitzar_cb_aparells()
        self._actualitzar_cb_elements_acc()
        self._actualitzar_cb_gas()
        self._omplir_cb_tipus_gas()
    
    # ------------------------------------------------------------
    # Pestanya 1: Projecte i Gestió (amb informació de Wobbe)
    # ------------------------------------------------------------
    
    # ------------------------------------------------------------
    # Mètode auxiliar per obtenir l'adreça completa
    # ------------------------------------------------------------
    def _obtenir_adreca_completa(self):
        parts = []
        if self.in_carrer.text().strip():
            parts.append(self.in_carrer.text().strip())
        cp_pob = []
        if self.in_cp.text().strip():
            cp_pob.append(self.in_cp.text().strip())
        if self.in_poblacio.text().strip():
            cp_pob.append(self.in_poblacio.text().strip())
        if cp_pob:
            parts.append(" ".join(cp_pob))
        if self.in_provincia.text().strip():
            parts.append(self.in_provincia.text().strip())
        return ", ".join(parts)
    
    # ------------------------------------------------------------
    # Visibilitat dels camps segons tipus d'instal·lació
    # ------------------------------------------------------------
    def _actualitzar_visibilitat_camp_pressio(self):
        """Mostra el camp de pressió d'entrada només quan sigui IRC."""
        es_irc = (self.cb_tipus_inst.currentIndex() == 1)
        self.widget_pressio_entrada.setVisible(es_irc)
    
    def _actualitzar_visibilitat_elements_iri(self):
        """Mostra els checkboxes d'IRI només quan sigui IRI."""
        es_iri = (self.cb_tipus_inst.currentIndex() == 0)
        self.widget_elements_iri.setVisible(es_iri)
    
    def _actualitzar_estat_camp_pressio_iri(self):
        """Si la IRI està associada, el camp de pressió es posa read‑only."""
        if self.controlador.tipus_instalacio == "IRI":
            xarxa = self.controlador.obtenir_xarxa()
            if xarxa and xarxa.nodes.get("Comptador", None) and xarxa.nodes["Comptador"].clau_associada_id:
                self.in_pressio_entrada.setReadOnly(True)
                self.in_pressio_entrada.setToolTip("Aquest valor prové de la IRC associada. Per canviar-lo, modifica la pressió a la clau de la IRC.")
                self.in_pressio_entrada.setStyleSheet("background-color: #f0f0f0;")
            else:
                self.in_pressio_entrada.setReadOnly(False)
                self.in_pressio_entrada.setToolTip("Pressió d'entrada a la instal·lació (només si no depèn d'una IRC)")
                self.in_pressio_entrada.setStyleSheet("")
    
    # ------------------------------------------------------------
    # Carregar / guardar projectes
    # ------------------------------------------------------------
    @slot_segur
    def _carregar_projecte_des_de_combo(self, index):
        if index < 0:
            return
        ruta = self.cb_projectes.currentData()
        if ruta:
            try:
                info = self.controlador.carregar_projecte(Path(ruta))
                if info:
                    self._refrescar_vista_xarxa()
                else:
                    QMessageBox.warning(self, "Error", "No s'ha pogut carregar el projecte.")
            except Exception as e:
                QMessageBox.critical(self, "Error", f"Error inesperat: {e}")
    
    @slot_segur
    def _guardar_projecte(self):
        comptador_der = getattr(self.controlador.obtenir_xarxa(), 'comptador_derivacions', 1) if self.controlador.obtenir_xarxa() else 1
        dades = {
            "client": self.in_client.text(),
            "projecte": self.in_projecte.text(),
            "dissenyador": self.in_dissenyador.text(),
            "carrer": self.in_carrer.text(),
            "cp": self.in_cp.text(),
            "poblacio": self.in_poblacio.text(),
            "provincia": self.in_provincia.text(),
            "gas_id": self.cb_gas.currentData(),
            "pressio": self.in_pressio.text(),
            "pressio_entrada": self.in_pressio_entrada.text(),
            "dp_max": self.in_dp_max.text(),
            "marge_futur": self.in_marge.text(),
            "marge_leq": self.in_leq.text(),
            "comptador_derivacions": comptador_der,
            "te_clau_comptador": self.chk_clau_comptador.isChecked(),
            "te_regulador_entrada": self.chk_regulador_entrada.isChecked(),
            "te_regulador_sortida": self.chk_regulador_sortida.isChecked(),
            "comptadors_centralitzats": (self.cb_ubicacio_comptadors.currentIndex() == 1),
            "pcs_personalitzat": self.controlador.obtenir_pcs_efectiu() if self.in_pcs.text() else None,
            "densitat_personalitzada": self.controlador.obtenir_densitat_efectiva() if self.in_densitat.text() else None
        }
        client = dades["client"]
        projecte = dades["projecte"]
        carpeta_base = self.controlador._carpeta_projectes / self.controlador._safe_folder_name(client) / self.controlador._safe_folder_name(projecte)
        if carpeta_base.exists():
            reply = QMessageBox.question(self, "Sobrescriure?",
                                         f"Ja existeix un projecte amb el nom '{projecte}' per al client '{client}'.\nVols sobreescriure'l?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if reply != QMessageBox.StandardButton.Yes:
                return
            import shutil
            shutil.rmtree(carpeta_base)
        ok, msg, _ = self.controlador.guardar_projecte(dades, autosave=False)
        if ok:
            QMessageBox.information(self, "Guarda", msg)
            self._refrescar_llista_projectes()
        else:
            QMessageBox.warning(self, "Error", msg)
    
    @slot_segur
    def _nou_pis_associat(self):
        claus = self.controlador.obtenir_claus_associables()
        if not claus:
            QMessageBox.warning(self, "No hi ha claus", "Primer has de dissenyar i guardar una instal·lació comunitària (IRC) amb claus de tall.")
            return
        dlg = DialogSeleccioClau(claus, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            clau_info = dlg.get_clau_seleccionada()
            client = self.in_client.text().strip()
            projecte = self.in_projecte.text().strip()
            if not client or not projecte:
                client = "Nou Client"
                projecte = "Instal·lació Individual"
                self.in_client.setText(client)
                self.in_projecte.setText(projecte)
            self.controlador.crear_iri_des_de_clau(clau_info, client, projecte)
            self._refrescar_vista_xarxa()
            self._refrescar_llista_projectes()
            QMessageBox.information(self, "Creat", f"Nova instal·lació individual creada a partir de la clau {clau_info['nom_clau']} amb potència {clau_info['potencia_kw']} kW.")
    
    @slot_segur
    def _esborrar_projecte(self):
        ruta = self.cb_projectes.currentData()
        if not ruta:
            QMessageBox.warning(self, "Error", "No hi ha cap projecte seleccionat.")
            return
        reply = QMessageBox.question(self, "Confirmar esborrat",
                                     f"Eliminar permanentment el projecte '{self.cb_projectes.currentText()}'?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply != QMessageBox.StandardButton.Yes:
            return
        ok, msg = self.controlador.esborrar_projecte(Path(ruta))
        if ok:
            QMessageBox.information(self, "Esborrat", msg)
            self._refrescar_llista_projectes()
        else:
            QMessageBox.critical(self, "Error", msg)
    
    # ------------------------------------------------------------
    # Pestanya: Informacio del Projecte
    # ------------------------------------------------------------
    def _crear_tab_info_projecte(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)
        
        # ----- Dades de la Instal·lació -----
        box_dades = QGroupBox("📝 Dades de la Instal·lació")
        lay_dades = QFormLayout(box_dades)
        
        # Camps per Client, Projecte, Dissenyador (ja creats a l'init)
        self.in_client.setPlaceholderText("Nom del client")
        lay_dades.addRow("Client:", self.in_client)
        
        self.in_projecte.setPlaceholderText("Nom del projecte")
        lay_dades.addRow("Projecte:", self.in_projecte)
        
        self.in_dissenyador.setPlaceholderText("Dissenyador")
        lay_dades.addRow("Dissenyador:", self.in_dissenyador)
        
        # Adreça
        self.in_carrer.setPlaceholderText("Carrer i número")
        lay_dades.addRow("Carrer:", self.in_carrer)
        
        fila_cp = QHBoxLayout()
        self.in_cp.setFixedWidth(80)
        self.in_cp.setPlaceholderText("CP")
        fila_cp.addWidget(self.in_cp)
        self.in_poblacio.setPlaceholderText("Població")
        fila_cp.addWidget(self.in_poblacio, 1)
        lay_dades.addRow("CP / Població:", fila_cp)
        
        self.in_provincia.setPlaceholderText("Província")
        lay_dades.addRow("Província:", self.in_provincia)
        
        # Tipus d'instal·lacio (IRI / IRC)
        self.cb_tipus_inst.setToolTip("Selecciona el tipus d'instal·lació")
        self.cb_tipus_inst.currentIndexChanged.connect(self._canvi_tipus_inst)
        lay_dades.addRow("Tipus instal·lació:", self.cb_tipus_inst)

        # Tipus de gas
        self.cb_tipus_gas = QComboBox()
        self.cb_tipus_gas.currentIndexChanged.connect(self._canvi_tipus_gas)
        lay_dades.addRow("Tipus de gas:", self.cb_tipus_gas)
        
        # Pressio (mbar)
        self.in_pressio.setToolTip("Pressió de treball de la instal·lació (mbar)")
        lay_dades.addRow("Pressió treball (mbar):", self.in_pressio)
        
        # Pressio entrada
        self.in_pressio_entrada.setToolTip("Pressió d'entrada (pot venir de la IRC)")
        lay_dades.addRow("Pressió entrada (mbar):", self.in_pressio_entrada)
        
        # DP max
        self.in_dp_max.setToolTip("Caiguda de pressió màxima permesa (mbar)")
        lay_dades.addRow("ΔP màxim (mbar):", self.in_dp_max)
        
        # Separador
        lay_dades.addRow(QLabel(""), QLabel(""))
        
        # PCS
        fila_pcs = QHBoxLayout()
        self.in_pcs.setFixedWidth(80)
        fila_pcs.addWidget(self.in_pcs)
        fila_pcs.addWidget(self.cb_unitats_pcs)
        lay_dades.addRow("PCS:", fila_pcs)
        
        # Densitat
        fila_dens = QHBoxLayout()
        self.in_densitat.setFixedWidth(80)
        fila_dens.addWidget(self.in_densitat)
        self.cb_tipus_gas.currentIndexChanged.connect(self._canvi_tipus_gas)
        self.in_pcs.editingFinished.connect(self._actualitzar_info_gas)
        self.in_densitat.editingFinished.connect(self._actualitzar_info_gas)
        fila_dens.addWidget(self.cb_unitats_densitat)
        lay_dades.addRow("Densitat:", fila_dens)
        
        # Velocitat maxima
        self.in_velocitat_max.setToolTip("Velocitat màxima permesa (m/s)")
        lay_dades.addRow("Vel. màxima (m/s):", self.in_velocitat_max)
        
        # Cabal minim
        self.in_cabal_minim.setToolTip("Cabal mínim de càlcul (m³/h)")
        lay_dades.addRow("Cabal mínim (m³/h):", self.in_cabal_minim)
        
        # Connexions per actualitzar Wobbe en editar
        self.in_pcs.editingFinished.connect(self._actualitzar_info_gas)
        self.in_densitat.editingFinished.connect(self._actualitzar_info_gas)
        
        # Wobbe i classificacio
        lay_dades.addRow("Índex de Wobbe:", self.label_wobbe)
        
        lay_dades.addRow("Classificació:", self.label_classificacio)
        
        lay.addWidget(box_dades)
        
        # ----- Informacio de la xarxa -----
        box_xarxa = QGroupBox("🌐 Informació de la Xarxa")
        lay_xarxa = QFormLayout(box_xarxa)
        
        self.info_nodes = QLabel("Nodes: 0")
        lay_xarxa.addRow(self.info_nodes)
        
        self.info_trams = QLabel("Trams: 0")
        lay_xarxa.addRow(self.info_trams)
        
        self.info_longitud = QLabel("Longitud total: 0 m")
        lay_xarxa.addRow(self.info_longitud)
        
        lay.addWidget(box_xarxa)
        lay.addStretch()
        
        # Actualitzar info gas al crear la pestanya
        self._actualitzar_info_gas()
        
        return tab
    
    # ------------------------------------------------------------
    # Pestanya 2: DB Aparells
    # ------------------------------------------------------------
    def _crear_tab_aparells(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)
        self.taula_ap = QTableWidget(0, 4)
        self.taula_ap.setHorizontalHeaderLabels(["Nom", "Tipus", "Potència (kW)", "Hores/dia"])
        self.taula_ap.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.taula_ap.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        form = QHBoxLayout()
        self.ap_nom = QLineEdit(placeholderText="Nom Aparell")
        self.ap_tipus = QComboBox()
        self.ap_tipus.addItems(["caldera", "cuina", "escalfador", "forn"])
        self.ap_pot = QLineEdit(placeholderText="kW")
        self.ap_hores = QDoubleSpinBox()
        self.ap_hores.setRange(0, 24)
        self.ap_hores.setValue(2)
        self.ap_hores.setSuffix(" h")
        self.ap_hores.setSingleStep(0.5)
        self.ap_hores.setToolTip("Hores de funcionament al dia")
        btn_afegir = QPushButton("➕ Afegir")
        btn_afegir.clicked.connect(self._afegir_aparell)
        btn_elim = QPushButton("🗑️ Eliminar Seleccionat")
        btn_elim.clicked.connect(self._eliminar_aparell)
        form.addWidget(self.ap_nom)
        form.addWidget(self.ap_tipus)
        form.addWidget(self.ap_pot)
        form.addWidget(self.ap_hores)
        form.addWidget(btn_afegir)
        form.addWidget(btn_elim)
        btn_obrir_gestor = QPushButton("📂 Obrir Gestor de Catàlegs")
        btn_obrir_gestor.setStyleSheet("background-color: #3498db; color: white; font-weight: bold; padding: 8px;")
        btn_obrir_gestor.clicked.connect(self._obrir_gestor_catalegs)
        lay.addWidget(QLabel("Manteniment d'aparells:"))
        lay.addWidget(self.taula_ap)
        lay.addLayout(form)
        lay.addWidget(btn_obrir_gestor)
        return tab
    
    # ------------------------------------------------------------
    # Pestanya 3: DB Accessoris
    # ------------------------------------------------------------
    def _crear_tab_db_accessoris(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)
        self.taula_db_acc = QTableWidget(0, 3)
        self.taula_db_acc.setHorizontalHeaderLabels(["Nom", "Categoria", "Descripció"])
        self.taula_db_acc.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.taula_db_acc.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        form = QHBoxLayout()
        self.db_acc_nom = QLineEdit(placeholderText="Nom vàlvula")
        self.db_acc_cat = QComboBox()
        self.db_acc_cat.addItems(["origen", "regulacio", "valvula", "accessori"])
        self.db_acc_desc = QLineEdit(placeholderText="Descripció")
        btn_afegir = QPushButton("➕ Afegir")
        btn_afegir.clicked.connect(self._afegir_element_db)
        btn_elim = QPushButton("🗑️ Eliminar")
        btn_elim.clicked.connect(self._eliminar_element_db)
        form.addWidget(self.db_acc_nom)
        form.addWidget(self.db_acc_cat)
        form.addWidget(self.db_acc_desc)
        form.addWidget(btn_afegir)
        form.addWidget(btn_elim)
        lay.addWidget(QLabel("Catàleg d'accessoris:"))
        lay.addWidget(self.taula_db_acc)
        lay.addLayout(form)
        return tab
    
    # ------------------------------------------------------------
    # Pestanya 4: Disseny Xarxa (amb desplegable d'escenaris)
    # ------------------------------------------------------------
    def _crear_tab_xarxa(self):
        tab = QWidget()
        lay_main = QVBoxLayout(tab)
        splitter = QSplitter(Qt.Orientation.Horizontal)
        widget_esq = QWidget()
        lay_esq = QVBoxLayout(widget_esq)
        lay_esq.setContentsMargins(0,0,5,0)
        
        # Barra superior
        barra = QHBoxLayout()
        btn_recalcular = QPushButton("🔄 Recalcular Xarxa")
        btn_recalcular.clicked.connect(self._recalcular_xarxa)
        barra.addWidget(btn_recalcular)
        btn_centralitzacio = QPushButton("🏢 Centralització comptadors")
        btn_centralitzacio.setStyleSheet("background-color: #9b59b6; color: white; font-weight: bold;")
        btn_centralitzacio.clicked.connect(self._afegir_centralitzacio)
        barra.addWidget(btn_centralitzacio)
        
        # Botons Undo/Redo
        self.btn_undo = QPushButton("↩ Desfer")
        self.btn_undo.setEnabled(False)
        self.btn_undo.setStyleSheet("background-color: #e67e22; color: white; font-weight: bold;")
        self.btn_undo.clicked.connect(self._desfer)
        barra.addWidget(self.btn_undo)
        
        self.btn_redo = QPushButton("↪ Refer")
        self.btn_redo.setEnabled(False)
        self.btn_redo.setStyleSheet("background-color: #3498db; color: white; font-weight: bold;")
        self.btn_redo.clicked.connect(self._refer)
        barra.addWidget(self.btn_redo)
        
        # Desplegable d'escenaris
        barra.addWidget(QLabel("  Escenari:"))
        self.cb_factor_demanda = QComboBox()
        self.cb_factor_demanda.addItems(["25%", "50%", "75%", "100%"])
        self.cb_factor_demanda.setCurrentText("100%")
        self.cb_factor_demanda.currentIndexChanged.connect(self._canvi_factor_demanda)
        barra.addWidget(self.cb_factor_demanda)
        
        barra.addStretch()
        
        # Camp dp_max
        barra.addWidget(QLabel("ΔP màx. (mbar):"))
        self.in_dp_max_disseny = QLineEdit()
        self.in_dp_max_disseny.setFixedWidth(80)
        self.in_dp_max_disseny.setText(self.in_dp_max.text())
        self.in_dp_max_disseny.editingFinished.connect(self._canvi_dp_max_disseny)
        barra.addWidget(self.in_dp_max_disseny)
        
        # Camp pressio de treball (editable)
        barra.addWidget(QLabel("Pressio xarxa (mbar):"))
        self.in_pressio_disseny = QLineEdit()
        self.in_pressio_disseny.setFixedWidth(60)
        self.in_pressio_disseny.setText(self.in_pressio.text())
        self.in_pressio_disseny.editingFinished.connect(self._canvi_pressio_disseny)
        barra.addWidget(self.in_pressio_disseny)
        
        # Botó actualitzar claus
        self.btn_actualitzar_claus = QPushButton("🔄 Actualitzar potències de claus")
        self.btn_actualitzar_claus.setStyleSheet("background-color: #8e44ad; color: white; font-weight: bold;")
        self.btn_actualitzar_claus.clicked.connect(self._actualitzar_potencies_claus)
        barra.addWidget(self.btn_actualitzar_claus)
        
        btn_pdf = QPushButton("📄 Generar PDF")
        btn_pdf.setStyleSheet("background-color: #2e86c1; color: white; font-weight: bold;")
        btn_pdf.clicked.connect(self._generar_pdf)
        barra.addWidget(btn_pdf)
        
        lay_esq.addLayout(barra)
        
        # Constructor i llista coordenades
        lay_superior = QHBoxLayout()
        lay_superior.addWidget(self._crear_formulari_constructor(), stretch=2)
        lay_superior.addWidget(self._crear_llista_coordenades(), stretch=1)
        lay_esq.addLayout(lay_superior)
        
        lay_esq.addWidget(self._crear_taula_resultats_widget())
        splitter.addWidget(widget_esq)
        
        self.visor_svg = QSvgWidget()
        self.visor_svg.setMinimumSize(200,250)
        self.visor_svg.setStyleSheet("background-color: #f0f0f0;")
        splitter.addWidget(self.visor_svg)
        splitter.setSizes([500,350])
        splitter.setStretchFactor(0, 1)  # Part esquerra s'expandeix 1
        splitter.setStretchFactor(1, 2)  # SVG s'expandeix 2 (mes proporcio)
        splitter.setChildrenCollapsible(False)
        lay_main.addWidget(splitter)
        return tab
    
    def _crear_llista_coordenades(self):
        box = QGroupBox("📍 Historial XYZ")
        lay = QVBoxLayout(box)
        self.taula_coords = QTableWidget(0, 6)
        self.taula_coords.setHorizontalHeaderLabels(["ID", "Tipus", "X", "Y", "Z", "Potència (kW)"])
        # Amplada adaptable
        self.taula_coords.setMinimumWidth(150)
        self.taula_coords.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.taula_coords.verticalHeader().setVisible(False)
        self.taula_coords.setStyleSheet("font-size:10px;")
        lay.addWidget(self.taula_coords)
        return box
    
    def _actualitzar_potencies_claus(self):
        if self.controlador.tipus_instalacio != "IRC":
            QMessageBox.warning(self, "Atenció", "Aquesta funció només està disponible per a instal·lacions comunitàries (IRC).")
            return
        num, claus = self.controlador.actualitzar_potencies_claus_des_de_iris()
        if num == 0:
            QMessageBox.information(self, "Actualització", 
                                    "No s'ha trobat cap IRI associada a les claus d'aquesta IRC.\n\n"
                                    "Possibles causes:\n"
                                    "- Cap IRI té l'atribut 'clau_associada_id' (has d'associar-les primer amb el botó 'Associar IRI existent' o 'Nou Pis').\n"
                                    "- Les IRI associades no s'han guardat després de l'associació.\n\n"
                                    "Recorda guardar les IRI després d'associar-les i després tornar a carregar la IRC.")
        else:
            QMessageBox.information(self, "Actualització", f"S'han actualitzat {num} claus: {', '.join(claus)}\nLa xarxa s'ha recalculat. No oblidis guardar la IRC per desar els canvis.")
            self._refrescar_vista_xarxa()
    
    def _crear_formulari_constructor(self):
        box = QGroupBox("🛠️ Constructor")
        lay = QGridLayout(box)
        estil_input = "font-size:11px; padding:1px;"
        lay.addWidget(QLabel("📍 Origen:"),0,0)
        self.cb_origen = QComboBox()
        self.cb_origen.setMinimumWidth(80)
        self.cb_origen.currentTextChanged.connect(self._actualitzar_coords_origen_ui)
        lay.addWidget(self.cb_origen,0,1)
        for i,(label,attr) in enumerate([("X:","in_ori_x"),("Y:","in_ori_y"),("Z:","in_ori_z")]):
            cont = QHBoxLayout()
            lbl = QLabel(label)
            lbl.setFixedWidth(12)
            edit = QLineEdit("0" if "z" not in attr else "120")
            edit.setFixedWidth(35)
            edit.setStyleSheet(estil_input)
            setattr(self,attr,edit)
            cont.addWidget(lbl)
            cont.addWidget(edit)
            lay.addLayout(cont,0,2+i)
        lay.addWidget(QLabel("🎯 Destí (Δ):"),1,0)
        lay_desti = QHBoxLayout()
        self.cb_tipus_desti = QComboBox()
        self.cb_tipus_desti.addItems([
            "Colze / Canvi direcció",
            "Derivació (T)",
            "Clau de tall",
            "Regulador de pressió",
            "Armari de regulació",
            "Clau d'abonat...",
            "Clau d'edifici...",
            "Aparell..."
        ])
        self.cb_tipus_desti.currentIndexChanged.connect(self._toggle_opcions_constructor)
        lay_desti.addWidget(self.cb_tipus_desti)
        self.label_aparell = QLabel("Ap:")
        self.label_aparell.setVisible(False)
        lay_desti.addWidget(self.label_aparell)
        self.cb_aparell_desti = QComboBox()
        self.cb_aparell_desti.setVisible(False)
        lay_desti.addWidget(self.cb_aparell_desti)
        self.label_distancia_hab = QLabel("Distància (m):")
        self.label_distancia_hab.setVisible(False)
        lay_desti.addWidget(self.label_distancia_hab)
        self.in_distancia_hab = QDoubleSpinBox()
        self.in_distancia_hab.setRange(0, 500)
        self.in_distancia_hab.setValue(10)
        self.in_distancia_hab.setVisible(False)
        lay_desti.addWidget(self.in_distancia_hab)
        lay.addLayout(lay_desti,1,1)
        for i,(label,attr) in enumerate([("ΔX:","in_x"),("ΔY:","in_y"),("ΔZ:","in_z")]):
            cont = QHBoxLayout()
            lbl = QLabel(label)
            lbl.setFixedWidth(22)
            edit = QLineEdit("0")
            edit.setFixedWidth(35)
            edit.setStyleSheet(estil_input)
            setattr(self,attr,edit)
            cont.addWidget(lbl)
            cont.addWidget(edit)
            lay.addLayout(cont,1,2+i)
        btn_afegir = QPushButton("➕ Afegir Tram")
        btn_afegir.setStyleSheet("background-color:#28b463; color:white; font-weight:bold; height:22px;")
        btn_afegir.clicked.connect(self._afegir_tram_amb_dialegs)
        lay.addWidget(btn_afegir,2,0,1,5)
        return box
    
    def _toggle_opcions_constructor(self, _=None):
        text = self.cb_tipus_desti.currentText()
        self.label_aparell.setVisible("Aparell" in text)
        self.cb_aparell_desti.setVisible("Aparell" in text)
        es_habitatge = ("Habitatge" in text or "Abonat" in text)
        centralitzats = self.controlador.obtenir_ubicacio_comptadors()
        self.label_distancia_hab.setVisible(es_habitatge and centralitzats)
        self.in_distancia_hab.setVisible(es_habitatge and centralitzats)
    
    def _afegir_tram_amb_dialegs(self):
        origen = self.cb_origen.currentText()
        try:
            dx = float(self.in_x.text().replace(',','.'))
            dy = float(self.in_y.text().replace(',','.'))
            dz = float(self.in_z.text().replace(',','.'))
        except:
            QMessageBox.warning(self, "Error", "Valors numèrics invàlids")
            return
        tipus = self.cb_tipus_desti.currentText()
        ap_data = self.cb_aparell_desti.currentData() if "Aparell" in tipus else None
        
        pressio_sortida = None
        distancia_hab = None
        te_comptador_armari = False
        
        if "Regulador" in tipus:
            pressio_xarxa = self.controlador.obtenir_pressio_treball()
            dlg = DialogRegulador(self, es_armari=False, pressio_xarxa=pressio_xarxa)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
            pressio_entrada = dlg.get_pressio_entrada()
            pressio_sortida = dlg.get_pressio_sortida()
        elif "Armari de regulació" in tipus:
            pressio_xarxa = self.controlador.obtenir_pressio_treball()
            dlg = DialogRegulador(self, es_armari=True, pressio_xarxa=pressio_xarxa)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
            pressio_entrada = dlg.get_pressio_entrada()
            pressio_sortida = dlg.get_pressio_sortida()
        elif "Armari" in tipus and "regulació" not in tipus:
            pressio_xarxa = self.controlador.obtenir_pressio_treball()
            dlg = DialogRegulador(self, es_armari=True, pressio_xarxa=pressio_xarxa)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
            pressio_entrada = dlg.get_pressio_entrada()
            pressio_sortida = dlg.get_pressio_sortida()
        elif ("Habitatge" in tipus or "Abonat" in tipus) and self.controlador.obtenir_ubicacio_comptadors():
            dlg = DialogDistanciaHabitatge(self)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return
            distancia_hab = dlg.get_distancia()
        
        ok, msg, nou = self.controlador.afegir_tram_manual(
            origen, dx, dy, dz, tipus, ap_data,
            pressio_entrada=pressio_entrada if 'pressio_entrada' in dir() else None,
            pressio_sortida=pressio_sortida,
            distancia_habitatge=distancia_hab
        )
        if ok:
            self.in_x.setText("0"); self.in_y.setText("0"); self.in_z.setText("0")
            if "Aparell" not in tipus and nou:
                idx = self.cb_origen.findText(nou)
                if idx>=0: self.cb_origen.setCurrentIndex(idx)
            logger.info(msg)
            if te_comptador_armari and nou:
                xarxa = self.controlador.obtenir_xarxa()
                if xarxa and nou in xarxa.nodes:
                    xarxa.nodes[nou].te_comptador_integrat = True
        else:
            QMessageBox.warning(self, "Error", msg)
    
    def _crear_taula_resultats_widget(self):
        widget = QWidget()
        lay = QVBoxLayout(widget)
        self.taula_res = QTableWidget(0, 9)
        self.taula_res.setHorizontalHeaderLabels(["Tram","L Real","L Eq.","Q(m3/h)","Ø Teòric","Tub Comercial","ΔP Real","ΔP Acum.","Accessoris"])
        self.taula_res.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.taula_res.setAlternatingRowColors(True)
        self.taula_res.verticalHeader().setVisible(False)
        self.taula_res.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        lay.addWidget(self.taula_res)
        botons = QHBoxLayout()
        btn_mod = QPushButton("✏️ Modificar Longitud")
        btn_mod.clicked.connect(self._modificar_longitud)
        btn_elim = QPushButton("🗑️ Eliminar Tram")
        btn_pressio = QPushButton("🔧 Editar Pressions")
        btn_pressio.setStyleSheet("background-color:#9b59b6; color:white; font-weight:bold;")
        btn_pressio.clicked.connect(self._editar_pressio_node)
        botons.addWidget(btn_pressio)
        
        btn_elim.setStyleSheet("background-color:#e74c3c; color:white; font-weight:bold;")
        btn_elim.clicked.connect(self._eliminar_tram)
        botons.addWidget(btn_mod)
        botons.addWidget(btn_elim)
        lay.addLayout(botons)
        return widget
    
    # ------------------------------------------------------------
    # Pestanya 5: Materials per Tram
    # ------------------------------------------------------------
    def _crear_tab_materials(self):
        tab = QWidget()
        lay = QVBoxLayout(tab)
        
        box_assign = QGroupBox("Afegeix vàlvules i accessoris a cada tram")
        form = QHBoxLayout(box_assign)
        self.cb_tram_acc = QComboBox()
        self.cb_element_acc = QComboBox()
        self.in_quantitat = QSpinBox()
        self.in_quantitat.setMinimum(1)
        btn_afegir = QPushButton("➕ Assignar")
        btn_afegir.setStyleSheet("background-color:#f39c12; color:white; font-weight:bold;")
        btn_afegir.clicked.connect(self._afegir_accessori_tram)
        form.addWidget(QLabel("Tram:"))
        form.addWidget(self.cb_tram_acc)
        form.addWidget(QLabel("Material:"))
        form.addWidget(self.cb_element_acc)
        form.addWidget(QLabel("Unitats:"))
        form.addWidget(self.in_quantitat)
        form.addWidget(btn_afegir)
        self.taula_acc = QTableWidget(0,4)
        self.taula_acc.setHorizontalHeaderLabels(["Tram","Categoria","Element","Unitats"])
        self.taula_acc.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.taula_acc.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        btn_elim_acc = QPushButton("🗑️ Eliminar Assignació")
        btn_elim_acc.clicked.connect(self._eliminar_accessori_assignat)
        lay.addWidget(box_assign)
        lay.addWidget(self.taula_acc)
        lay.addWidget(btn_elim_acc)
        
        box_pm = QGroupBox("🧱 Passa-murs")
        lay_pm = QVBoxLayout(box_pm)
        self.llista_passamurs = QListWidget()
        self.llista_passamurs.setMaximumHeight(120)
        self.llista_passamurs.itemDoubleClicked.connect(self._editar_passamur)
        btn_afegir_pm = QPushButton("➕ Afegir Passa-murs")
        btn_afegir_pm.clicked.connect(self._afegir_passamur)
        btn_editar_pm = QPushButton("✏️ Editar")
        btn_editar_pm.clicked.connect(self._editar_passamur)
        btn_eliminar_pm = QPushButton("🗑️ Eliminar")
        btn_eliminar_pm.setStyleSheet("background-color:#e74c3c; color:white;")
        btn_eliminar_pm.clicked.connect(self._eliminar_passamur)
        botons_pm = QHBoxLayout()
        botons_pm.addWidget(btn_afegir_pm)
        botons_pm.addWidget(btn_editar_pm)
        botons_pm.addWidget(btn_eliminar_pm)
        lay_pm.addWidget(QLabel("Passa-murs actuals:"))
        lay_pm.addWidget(self.llista_passamurs)
        lay_pm.addLayout(botons_pm)
        lay.addWidget(box_pm)
        return tab
    
    # ------------------------------------------------------------
    # Mètodes d'acció (deleguen al controlador)
    # ------------------------------------------------------------
    @slot_segur
    def _eliminar_tram(self):
        fila = self.taula_res.currentRow()
        if fila<0: return
        tram_key = self.taula_res.item(fila,0).text()
        ok,msg = self.controlador.eliminar_tram(tram_key)
        if not ok:
            QMessageBox.warning(self, "Error", msg)
    
    @slot_segur
    def _editar_pressio_node(self):
        """Obre el dialog per editar les pressions d'un node seleccionat."""
        fila = self.taula_res.currentRow()
        if fila < 0:
            QMessageBox.warning(self, "Atenció", "Selecciona un tram de la taula de resultats.")
            return
        
        tram_text = self.taula_res.item(fila, 0).text()
        if " → " not in tram_text:
            return
        origen, desti = tram_text.split(" → ")
        
        xarxa = self.controlador.obtenir_xarxa()
        if not xarxa or desti not in xarxa.nodes:
            QMessageBox.warning(self, "Error", "No es troba el node de desti.")
            return
        
        node = xarxa.nodes[desti]
        # Nomes permetem editar pressions en reguladors i armaris
        if node.tipus not in ("regulador", "armari"):
            QMessageBox.information(self, "Info", f"El node '{desti}' ({node.tipus}) no te pressions editables.\nAquesta funcio es per a reguladors i armaris de regulacio.")
            return
        
        info = {
            'nom': node.nom,
            'tipus': node.tipus,
            'pressio_entrada': node.pressio_entrada if hasattr(node, 'pressio_entrada') else 0,
            'pressio_sortida_mbar': node.pressio_sortida_mbar if hasattr(node, 'pressio_sortida_mbar') else 0,
        }
        
        dlg = DialogEditarPressio(info, self)
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        
        # Guardar els canvis
        self.controlador.guardar_snapshot_per_undo()
        node.pressio_entrada = dlg.get_pressio_entrada()
        node.pressio_sortida_mbar = dlg.get_pressio_sortida()
        
        self.controlador.recalcular_xarxa_complet()
        self.controlador._marcar_canvis()
        self._refrescar_vista_xarxa()
        self._actualitzar_estat_undo_redo()
        
        QMessageBox.information(self, "Fet", f"Pressions del node '{desti}' actualitzades:\nEntrada: {node.pressio_entrada} mbar\nSortida: {node.pressio_sortida_mbar} mbar")

    @slot_segur
    def _modificar_longitud(self):
        fila = self.taula_res.currentRow()
        if fila<0: return
        tram_key = self.taula_res.item(fila,0).text()
        xarxa = self.controlador.obtenir_xarxa()
        if not xarxa: return
        tram = next((t for t in xarxa.trams if f"{t.origen} → {t.desti}"==tram_key), None)
        if not tram: return
        nova, ok = QInputDialog.getDouble(self,"Modificar L","Nova longitud (m):", tram.longitud, 0.1, 10000, 2)
        if ok:
            ok,msg = self.controlador.modificar_longitud_tram(tram_key, nova)
            if not ok: QMessageBox.warning(self,"Error",msg)
    
    @slot_segur
    def _desfer(self):
        self.controlador.desfer()
        self._refrescar_vista_xarxa()
        self._actualitzar_estat_undo_redo()

    @slot_segur
    def _refer(self):
        self.controlador.refer()
        self._refrescar_vista_xarxa()
        self._actualitzar_estat_undo_redo()

    @slot_segur
    def _actualitzar_estat_undo_redo(self):
        self.btn_undo.setEnabled(self.controlador.pot_desfer())
        self.btn_redo.setEnabled(self.controlador.pot_refer())
        self.btn_undo.setText(f"↩ Desfer" + (f" ({self.controlador._undo_manager.get_undo_count()})" if self.controlador.pot_desfer() else ""))
        self.btn_redo.setText(f"↪ Refer" + (f" ({self.controlador._undo_manager.get_redo_count()})" if self.controlador.pot_refer() else ""))

    def _recalcular_xarxa(self):
        try:
            dp = float(self.in_dp_max.text().replace(',', '.'))
            self.controlador.definir_dp_max(dp)
        except:
            pass
        if hasattr(self, 'in_dp_max_disseny'):
            try:
                dp2 = float(self.in_dp_max_disseny.text().replace(',', '.'))
                self.in_dp_max.setText(str(dp2))
                self.controlador.definir_dp_max(dp2)
            except:
                pass
        factor = 1.0
        if hasattr(self, 'cb_factor_demanda'):
            factors = {"25%": 0.25, "50%": 0.5, "75%": 0.75, "100%": 1.0}
            factor = factors.get(self.cb_factor_demanda.currentText(), 1.0)
        self.controlador.recalcular_xarxa_complet(factor)
    
    def _canvi_factor_demanda(self, _=None):
        factors = {"25%": 0.25, "50%": 0.5, "75%": 0.75, "100%": 1.0}
        text = self.cb_factor_demanda.currentText()
        factor = factors.get(text, 1.0)
        self.controlador.recalcular_xarxa_complet(factor)
    
    def _afegir_aparell(self):
        nom = self.ap_nom.text().strip()
        tipus = self.ap_tipus.currentText()
        try:
            pot = float(self.ap_pot.text().replace(',','.'))
        except:
            QMessageBox.warning(self,"Error","Potència invàlida")
            return
        hores = self.ap_hores.value()
        self.controlador.afegir_aparell(nom, tipus, pot, hores)
        self.ap_nom.clear(); self.ap_pot.clear()
    
    def _eliminar_aparell(self):
        fila = self.taula_ap.currentRow()
        if fila<0: return
        id_ap = self.taula_ap.item(fila,0).data(Qt.ItemDataRole.UserRole)
        self.controlador.eliminar_aparell(id_ap)
    
    def _afegir_element_db(self):
        nom = self.db_acc_nom.text().strip()
        cat = self.db_acc_cat.currentText()
        desc = self.db_acc_desc.text().strip()
        if nom:
            self.controlador.afegir_element_cataleg(nom, cat, desc)
            self.db_acc_nom.clear(); self.db_acc_desc.clear()
    
    def _eliminar_element_db(self):
        fila = self.taula_db_acc.currentRow()
        if fila<0: return
        id_el = self.taula_db_acc.item(fila,0).data(Qt.ItemDataRole.UserRole)
        self.controlador.eliminar_element_cataleg(id_el)
    
    def _afegir_accessori_tram(self):
        tram = self.cb_tram_acc.currentText()
        if not tram:
            return
        el = self.cb_element_acc.currentData()
        quant = self.in_quantitat.value()
        if self.controlador.afegir_accessori_tram(tram, el[1], el[2], quant):
            self._actualitzar_taula_accessoris()
        else:
            QMessageBox.warning(self, "Error", "No s'ha pogut afegir l'accessori al tram.")
    
    def _eliminar_accessori_assignat(self):
        fila = self.taula_acc.currentRow()
        if fila < 0:
            return
        tram = self.taula_acc.item(fila, 0).text()
        nom_acc = self.taula_acc.item(fila, 2).text()
        if self.controlador.eliminar_accessori_tram(tram, nom_acc):
            self._actualitzar_taula_accessoris()
        else:
            QMessageBox.warning(self, "Error", "No s'ha pogut eliminar l'accessori.")
    
    # ---------- Passamurs ----------
    def _actualitzar_llista_passamurs(self):
        self.llista_passamurs.clear()
        for i,pm in enumerate(self.controlador.passamurs):
            item = QListWidgetItem(f"{pm['nom']} | {pm['origen']}→{pm['desti']} | dist={pm['distancia']}m | llarg={pm['llargada']}m")
            item.setData(Qt.ItemDataRole.UserRole, i)
            self.llista_passamurs.addItem(item)
    
    def _afegir_passamur(self):
        xarxa = self.controlador.obtenir_xarxa()
        if not xarxa or not xarxa.trams:
            QMessageBox.warning(self,"Error","No hi ha trams.")
            return
        dlg = DialogPassamurs(xarxa.trams, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            data = dlg.get_data()
            self.controlador.afegir_passamur(data['origen'], data['desti'], data['distancia'], data['llargada'], data['nom'])
            self._actualitzar_llista_passamurs()
            self._actualitzar_dibuix_isometric()
    
    def _editar_passamur(self):
        item = self.llista_passamurs.currentItem()
        if not item: return
        idx = item.data(Qt.ItemDataRole.UserRole)
        pm = self.controlador.passamurs[idx]
        xarxa = self.controlador.obtenir_xarxa()
        if not xarxa: return
        dlg = DialogPassamurs(xarxa.trams, self)
        dlg.cb_tram.setCurrentText(f"{pm['origen']} → {pm['desti']}")
        dlg.in_distancia.setValue(pm['distancia'])
        dlg.in_llargada.setValue(pm['llargada'])
        dlg.in_nom.setText(pm['nom'])
        if dlg.exec() == QDialog.DialogCode.Accepted:
            self.controlador.actualitzar_passamur(idx, dlg.get_data())
            self._actualitzar_llista_passamurs()
            self._actualitzar_dibuix_isometric()
    
    def _eliminar_passamur(self):
        item = self.llista_passamurs.currentItem()
        if not item: return
        idx = item.data(Qt.ItemDataRole.UserRole)
        self.controlador.eliminar_passamur(idx)
        self._actualitzar_llista_passamurs()
        self._actualitzar_dibuix_isometric()
    
    # ---------- Refrescos ----------
    @slot_segur
    def _refrescar_vista_xarxa(self):
        try:
            self._actualitzar_taula_coords()
            self._actualitzar_taula_resultats()
            self._actualitzar_cb_origens()
            self._actualitzar_cb_trams_acc()
            self._actualitzar_dibuix_isometric()
            self._actualitzar_taula_accessoris()
            self._actualitzar_llista_passamurs()
            self._actualitzar_info_xarxa()
        except Exception as e:
            logger.warning(f"Error refrescant vista xarxa: {e}")
    
    def _refrescar_dades_db(self):
        self._actualitzar_taula_aparells()
        self._actualitzar_taula_db_accessoris()
        self._actualitzar_cb_aparells()
        self._actualitzar_cb_elements_acc()
    
    def _refrescar_llista_projectes(self):
        self.cb_projectes.clear()
        projectes = self.controlador.llistar_projectes()
        for nom, ruta in projectes:
            self.cb_projectes.addItem(nom, str(ruta))
    
    def _actualitzar_info_xarxa(self):
        try:
            xarxa = self.controlador.obtenir_xarxa()
            if xarxa:
                self.info_nodes.setText(f"Nodes: {len(xarxa.nodes)}")
                self.info_trams.setText(f"Trams: {len(xarxa.trams)}")
                long_total = sum(t.longitud for t in xarxa.trams) if xarxa.trams else 0
                self.info_longitud.setText(f"Longitud total: {long_total:.1f} m")
            else:
                self.info_nodes.setText("Nodes: 0")
                self.info_trams.setText("Trams: 0")
                self.info_longitud.setText("Longitud total: 0 m")
        except Exception as e:
            logger.warning(f"Error actualitzant info xarxa: {e}")
    
    def _actualitzar_taula_coords(self):
        nodes = self.controlador.obtenir_nodes_per_taula()
        self.taula_coords.setRowCount(0)
        for node in nodes:
            row = self.taula_coords.rowCount()
            self.taula_coords.insertRow(row)
            self.taula_coords.setItem(row, 0, QTableWidgetItem(node["id"]))
            self.taula_coords.setItem(row, 1, QTableWidgetItem(node["tipus"]))
            self.taula_coords.setItem(row, 2, QTableWidgetItem(f"{node['x']:.1f}"))
            self.taula_coords.setItem(row, 3, QTableWidgetItem(f"{node['y']:.1f}"))
            self.taula_coords.setItem(row, 4, QTableWidgetItem(f"{node['z']:.1f}"))
            self.taula_coords.setItem(row, 5, QTableWidgetItem(f"{node['potencia_kw']:.1f}" if node['potencia_kw'] else "0"))
    
    @slot_segur
    def _aplicar_dades_projecte(self, info):
        tipus = info.get("tipus_instalacio","IRI")
        self.cb_tipus_inst.blockSignals(True)
        self.cb_tipus_inst.setCurrentIndex(0 if tipus=="IRI" else 1)
        self.cb_tipus_inst.blockSignals(False)
        self.in_projecte.setText(info.get("projecte",""))
        self.in_client.setText(info.get("client",""))
        self.in_dissenyador.setText(info.get("dissenyador",""))
        # Carregar adreça
        self.in_carrer.setText(info.get("carrer", info.get("adreca", "")))
        self.in_cp.setText(info.get("cp", ""))
        self.in_poblacio.setText(info.get("poblacio", ""))
        self.in_provincia.setText(info.get("provincia", ""))
        idx = self.cb_gas.findData(info.get("gas_id",1))
        if idx>=0: self.cb_gas.setCurrentIndex(idx)
        self.in_pressio.setText(str(info.get("pressio","")))
        self.in_pressio_entrada.setText(str(info.get("pressio_entrada", info.get("pressio",""))))
        self.in_dp_max.setText(str(info.get("dp_max","")))
        self.in_marge.setText(str(info.get("marge_futur","")))
        self.in_leq.setText(str(info.get("marge_leq","")))
        self.chk_clau_comptador.setChecked(info.get("te_clau_comptador",False))
        self.chk_regulador_entrada.setChecked(info.get("te_regulador_entrada",False))
        self.chk_regulador_sortida.setChecked(info.get("te_regulador_sortida",False))
        centralitzats = info.get("comptadors_centralitzats", False)
        self.cb_ubicacio_comptadors.setCurrentIndex(1 if centralitzats else 0)
        self.controlador.definir_ubicacio_comptadors(centralitzats)
        
        pcs_pers = info.get("pcs_personalitzat")
        if pcs_pers is not None:
            self.in_pcs.setText(str(pcs_pers))
            self.cb_unitats_pcs.setCurrentIndex(0)
        else:
            self.in_pcs.clear()
        dens_pers = info.get("densitat_personalitzada")
        if dens_pers is not None:
            self.in_densitat.setText(str(dens_pers))
            # La densitat es guarda com a relativa, posem unitat "densitat relativa"
            idx = self.cb_unitats_densitat.findText("densitat relativa")
            self.cb_unitats_densitat.setCurrentIndex(idx if idx >= 0 else 1)
        else:
            self.in_densitat.clear()
        
        self._actualitzar_info_gas()
        
        if hasattr(self, 'in_dp_max_disseny'):
            self.in_dp_max_disseny.setText(str(info.get("dp_max","")))
        
        # Actualitzar visibilitats
        self._actualitzar_visibilitat_camp_pressio()
        self._actualitzar_visibilitat_elements_iri()
        self._actualitzar_estat_camp_pressio_iri()
    
    def _actualitzar_taula_resultats(self):
        trams = self.controlador.obtenir_trams_amb_resultats()
        self.taula_res.setRowCount(0)
        for tram in trams:
            row = self.taula_res.rowCount()
            self.taula_res.insertRow(row)
            self.taula_res.setItem(row, 0, QTableWidgetItem(tram["nom"]))
            self.taula_res.setItem(row, 1, QTableWidgetItem(f"{tram['longitud']:.1f}"))
            self.taula_res.setItem(row, 2, QTableWidgetItem(f"{tram['longitud_eq']:.2f}"))
            self.taula_res.setItem(row, 3, QTableWidgetItem(f"{tram['cabal']:.2f}"))
            self.taula_res.setItem(row, 4, QTableWidgetItem(f"{tram['diam_teoric']:.2f}"))
            self.taula_res.setItem(row, 5, QTableWidgetItem(tram['diam_comercial']))
            self.taula_res.setItem(row, 6, QTableWidgetItem(f"{tram['dp_tram']:.3f}"))
            self.taula_res.setItem(row, 7, QTableWidgetItem(f"{tram['dp_acum']:.3f}"))
            self.taula_res.setItem(row, 8, QTableWidgetItem(str(tram['num_accessoris'])))
    
    def _actualitzar_taula_aparells(self):
        self.taula_ap.setRowCount(0)
        for ap in self.controlador.obtenir_aparells():
            row = self.taula_ap.rowCount()
            self.taula_ap.insertRow(row)
            item = QTableWidgetItem(ap[1])
            item.setData(Qt.ItemDataRole.UserRole, ap[0])
            self.taula_ap.setItem(row,0,item)
            self.taula_ap.setItem(row,1,QTableWidgetItem(ap[2].capitalize()))
            self.taula_ap.setItem(row,2,QTableWidgetItem(f"{ap[3]:.1f}"))
            hores = ap[4] if len(ap) > 4 else 0
            self.taula_ap.setItem(row,3,QTableWidgetItem(f"{hores:.1f} h"))
    
    def _actualitzar_taula_db_accessoris(self):
        self.taula_db_acc.setRowCount(0)
        for el in self.controlador.obtenir_cataleg_elements():
            row = self.taula_db_acc.rowCount()
            self.taula_db_acc.insertRow(row)
            item = QTableWidgetItem(el[1])
            item.setData(Qt.ItemDataRole.UserRole, el[0])
            self.taula_db_acc.setItem(row,0,item)
            self.taula_db_acc.setItem(row,1,QTableWidgetItem(el[2].capitalize()))
            self.taula_db_acc.setItem(row,2,QTableWidgetItem(el[3]))
    
    def _actualitzar_taula_accessoris(self):
        trams = self.controlador.obtenir_trams_amb_resultats()
        self.taula_acc.setRowCount(0)
        for tram_info in trams:
            tram_key = tram_info["nom"]
            accessoris = self.controlador.obtenir_accessoris_tram(tram_key)
            for acc in accessoris:
                row = self.taula_acc.rowCount()
                self.taula_acc.insertRow(row)
                self.taula_acc.setItem(row, 0, QTableWidgetItem(tram_key))
                self.taula_acc.setItem(row, 1, QTableWidgetItem(acc['categoria'].capitalize()))
                self.taula_acc.setItem(row, 2, QTableWidgetItem(acc['nom']))
                self.taula_acc.setItem(row, 3, QTableWidgetItem(str(acc['quantitat'])))
    
    def _actualitzar_cb_origens(self):
        self.cb_origen.clear()
        self.cb_origen.addItems(self.controlador.obtenir_origens_per_desplegable())
    
    def _actualitzar_cb_trams_acc(self):
        self.cb_tram_acc.clear()
        for tram in self.controlador.obtenir_trams_per_desplegable():
            self.cb_tram_acc.addItem(tram, tram)
    
    def _actualitzar_cb_aparells(self):
        self.cb_aparell_desti.clear()
        for ap in self.controlador.obtenir_aparells():
            self.cb_aparell_desti.addItem(f"{ap[1]} ({ap[3]} kW)", ap)
    
    def _actualitzar_cb_elements_acc(self):
        self.cb_element_acc.clear()
        for el in self.controlador.obtenir_cataleg_elements():
            self.cb_element_acc.addItem(f"{el[1]} ({el[2].capitalize()})", el)
    
    def _actualitzar_cb_gas(self):
        self.cb_gas.clear()
        for g in self.controlador.obtenir_gasos():
            self.cb_gas.addItem(g[1], g[0])
    
    def _actualitzar_pressio_gas(self):
        gas_id = self.cb_gas.currentData()
        self.in_pressio.setText(str(self.controlador.obtenir_pressio_per_gas(gas_id)))
    
    def _actualitzar_dibuix_isometric(self):
        try:
            import tempfile, os, logging
            info = {
                "projecte": self.in_projecte.text(),
                "client": self.in_client.text(),
                "adreca": self._obtenir_adreca_completa(),
                "gas_nom": self.cb_gas.currentText(),
                "pressio": self.in_pressio.text(),
                "tipus_instalacio": self.controlador.tipus_instalacio,
                "passamurs": self.controlador.passamurs
            }
            svg = self.controlador.generar_svg_isometric(info)
            if svg:
                # Guardar a fitxer temporal
                fd, path = tempfile.mkstemp(suffix=".svg", prefix="gaspro_")
                with os.fdopen(fd, 'w', encoding='utf-8') as f:
                    f.write(svg)
                self.visor_svg.load(path)
                try:
                    os.unlink(path)
                except:
                    pass
            else:
                self.visor_svg.renderer().load(b'')
        except Exception as e:
            logger.error(f"Error actualitzant dibuix isometric: {e}")
    
    def _sincronitzar_comptador(self):
        self.controlador.actualitzar_propietats_arrel(
            self.chk_clau_comptador.isChecked(),
            self.chk_regulador_entrada.isChecked(),
            self.chk_regulador_sortida.isChecked()
        )
    
    @slot_segur
    def _netejar_xarxa(self, _=None):
        tipus = "IRI" if self.cb_tipus_inst.currentIndex()==0 else "IRC"
        self.controlador.inicialitzar_xarxa_buida(tipus)
        self.chk_clau_comptador.setChecked(False)
        self.chk_regulador_entrada.setChecked(False)
        self.chk_regulador_sortida.setChecked(False)
        self.in_projecte.clear()
        self.in_client.clear()
        self.in_carrer.clear()
        self.in_cp.clear()
        self.in_poblacio.clear()
        self.in_provincia.clear()
        self.in_pressio.setText("20")
        self.in_pressio_entrada.setText("20")
        self.in_dp_max.setText("1.0")
        self.in_marge.setText("0")
        self.in_leq.setText("20")
        self.cb_ubicacio_comptadors.setCurrentIndex(0)
        if hasattr(self, 'in_dp_max_disseny'):
            self.in_dp_max_disseny.setText("1.0")
        idx = self.cb_gas.findData(1)
        if idx>=0: self.cb_gas.setCurrentIndex(idx)
        self._refrescar_vista_xarxa()
        self._actualitzar_visibilitat_camp_pressio()
        self._actualitzar_visibilitat_elements_iri()
        self._actualitzar_estat_camp_pressio_iri()
    
    def _actualitzar_coords_origen_ui(self, nom):
        xarxa = self.controlador.obtenir_xarxa()
        if xarxa and nom in xarxa.nodes:
            node = xarxa.nodes[nom]
            self.in_ori_x.setText(str(round(node.x,1)))
            self.in_ori_y.setText(str(round(node.y,1)))
            self.in_ori_z.setText(str(round(node.z,1)))
        else:
            self.in_ori_x.setText("0"); self.in_ori_y.setText("0"); self.in_ori_z.setText("0")
        self.in_x.setText("0"); self.in_y.setText("0"); self.in_z.setText("0")

    def _afegir_centralitzacio(self):
        # Diàleg per configurar l'armari de centralització
        dlg = QDialog(self)
        dlg.setWindowTitle("Configurar centralització de comptadors")
        dlg.setMinimumWidth(500)
        layout = QVBoxLayout(dlg)
        
        # Nombre de comptadors
        layout_num = QHBoxLayout()
        layout_num.addWidget(QLabel("Nombre de comptadors (habitatges):"))
        spin_num = QSpinBox()
        spin_num.setRange(1, 100)
        spin_num.setValue(2)
        layout_num.addWidget(spin_num)
        layout.addLayout(layout_num)
        
        # Disposició
        layout_disp = QHBoxLayout()
        layout_disp.addWidget(QLabel("Disposició dels comptadors:"))
        combo_disp = QComboBox()
        combo_disp.addItems(["Horitzontal (amplada variable)", "Vertical (alçada variable)"])
        layout_disp.addWidget(combo_disp)
        layout.addLayout(layout_disp)
        
        # Model estàndard o personalitzat
        group_model = QGroupBox("Model d'armari")
        layout_model = QHBoxLayout(group_model)
        self.cb_model_armari = QComboBox()
        self.cb_model_armari.addItem("-- Estimar per proporcionalitat (basat en A6) --", None)
        # Carregar models de la base de dades
        armaris = self.controlador.obtenir_armaris_centralitzacio()
        for arm in armaris:
            id_, model, min_c, max_c, amplada_mm, alcada_mm, fond_mm, ref, disp = arm
            text = f"{model} ({min_c}-{max_c} comptadors, {amplada_mm}x{alcada_mm}x{fond_mm} mm, {disp})"
            self.cb_model_armari.addItem(text, (id_, model, amplada_mm, alcada_mm, fond_mm, ref, disp))
        layout_model.addWidget(self.cb_model_armari)
        layout.addWidget(group_model)
        
        # Mides (editables)
        group_mides = QGroupBox("Mides de l'armari (cm)")
        form_mides = QFormLayout(group_mides)
        self.in_amplada = QDoubleSpinBox()
        self.in_amplada.setRange(10, 500)
        self.in_amplada.setSuffix(" cm")
        self.in_alcada = QDoubleSpinBox()
        self.in_alcada.setRange(10, 500)
        self.in_alcada.setSuffix(" cm")
        self.in_fondaria = QDoubleSpinBox()
        self.in_fondaria.setRange(10, 200)
        self.in_fondaria.setSuffix(" cm")
        form_mides.addRow("Amplada:", self.in_amplada)
        form_mides.addRow("Alçada:", self.in_alcada)
        form_mides.addRow("Fondària:", self.in_fondaria)
        layout.addWidget(group_mides)
        
        # Ventilació
        group_vent = QGroupBox("Ventilació (normativa 10% de la superfície del fons)")
        layout_vent = QHBoxLayout(group_vent)
        self.label_ventilacio = QLabel("---")
        layout_vent.addWidget(self.label_ventilacio)
        btn_calc_vent = QPushButton("Calcular ventilació")
        btn_calc_vent.clicked.connect(self._calcular_ventilacio_dlg)
        layout_vent.addWidget(btn_calc_vent)
        layout.addWidget(group_vent)
        
        # Botons Acceptar/Cancel·lar
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg.accept)
        buttons.rejected.connect(dlg.reject)
        layout.addWidget(buttons)
        
        # Funció per actualitzar mides segons model seleccionat
        def actualitza_mides_des_de_model():
            data = self.cb_model_armari.currentData()
            if data:
                _, _, amplada_mm, alcada_mm, fond_mm, _, _ = data
                self.in_amplada.setValue(amplada_mm / 10.0)
                self.in_alcada.setValue(alcada_mm / 10.0)
                self.in_fondaria.setValue(fond_mm / 10.0)
            else:
                # Estimació per proporcionalitat basada en A6 (53.6x52.0x23.0 cm per 1 comptador)
                num = spin_num.value()
                disp = combo_disp.currentText()
                if "Horitzontal" in disp:
                    amplada = 53.6 + (num - 1) * 30.0
                    alcada = 52.0
                else:
                    amplada = 53.6
                    alcada = 52.0 + (num - 1) * 35.0
                self.in_amplada.setValue(round(amplada, 1))
                self.in_alcada.setValue(round(alcada, 1))
                self.in_fondaria.setValue(23.0)
        
        self.cb_model_armari.currentIndexChanged.connect(lambda: actualitza_mides_des_de_model())
        spin_num.valueChanged.connect(lambda: actualitza_mides_des_de_model())
        combo_disp.currentIndexChanged.connect(lambda: actualitza_mides_des_de_model())
        actualitza_mides_des_de_model()
        
        if dlg.exec() != QDialog.DialogCode.Accepted:
            return
        
        # Recollir dades
        num = spin_num.value()
        disposicio = combo_disp.currentText()
        amplada = self.in_amplada.value()
        alcada = self.in_alcada.value()
        fondaria = self.in_fondaria.value()
        ventilacio = (amplada * alcada) * 0.10  # cm²
        model_data = self.cb_model_armari.currentData()
        model = model_data[1] if model_data else None
        referencia = model_data[5] if model_data else None
        # Demanar origen i desplaçament
        origen = self.cb_origen.currentText()
        if not origen:
            QMessageBox.warning(self, "Error", "Selecciona un punt d'origen primer.")
            return
        dx, ok = QInputDialog.getDouble(self, "Posició", "Desplaçament X (cm):", 0, -1000, 1000, 1)
        if not ok: return
        dy, ok = QInputDialog.getDouble(self, "Posició", "Desplaçament Y (cm):", 0, -1000, 1000, 1)
        if not ok: return
        dz, ok = QInputDialog.getDouble(self, "Posició", "Desplaçament Z (cm):", 0, -1000, 1000, 1)
        if not ok: return
        node_nom = self.controlador.afegir_centralitzacio(
            origen, dx, dy, dz, num, amplada, alcada, fondaria, ventilacio, model, referencia
        )
        if node_nom:
            QMessageBox.information(self, "Centralització", f"S'ha afegit l'armari de centralització '{node_nom}' amb {num} comptadors.\nVentilació necessària: {ventilacio:.1f} cm²")
            self._refrescar_vista_xarxa()
        else:
            QMessageBox.warning(self, "Error", "No s'ha pogut afegir la centralització.")
    
    def _calcular_ventilacio_dlg(self):
        """Calcula la ventilació a partir de l'amplada i alçada actuals del diàleg."""
        try:
            amplada = self.in_amplada.value()
            alcada = self.in_alcada.value()
            superficie_fons_cm2 = amplada * alcada
            ventilacio = superficie_fons_cm2 * 0.10
            self.label_ventilacio.setText(f"{ventilacio:.1f} cm² (mínim 10% del fons)")
        except Exception as e:
            self.label_ventilacio.setText("Error en el càlcul")
    
    def _obrir_gestor_catalegs(self):
        from gestor_catalegs import GestorCatalegs
        self.gestor = GestorCatalegs(conn=self.controlador._db.get_connection())
        self.gestor.dades_actualitzades.connect(self._refrescar_dades_db)
        self.gestor.show()
    
    def _obrir_gestor_projectes(self):
        from gestor_projectes import GestorProjectes
        dlg = GestorProjectes(self.controlador, self)
        dlg.projecte_modificat.connect(self._refrescar_llista_projectes)
        dlg.exec()
    
    def _obrir_calculador_bateria(self):
        """Obre el dialeg per calcular bateries de bombones."""
        from PyQt6.QtWidgets import QDialog, QVBoxLayout, QFormLayout, QComboBox, QDoubleSpinBox, QDialogButtonBox, QTextEdit, QLabel, QGroupBox, QHBoxLayout, QSpinBox
        
        dlg = QDialog(self)
        dlg.setWindowTitle("🔋 Calculador de bateria de bombones")
        dlg.setMinimumWidth(500)
        layout = QVBoxLayout(dlg)
        
        form = QFormLayout()
        
        self.bat_gas = QComboBox()
        self.bat_gas.addItems(["Propa", "Buta"])
        form.addRow("Gas:", self.bat_gas)
        
        self.bat_temp = QDoubleSpinBox()
        self.bat_temp.setRange(-20, 60)
        self.bat_temp.setValue(20)
        self.bat_temp.setSuffix(" °C")
        form.addRow("Temperatura ambient:", self.bat_temp)
        
        self.bat_potencia = QDoubleSpinBox()
        self.bat_potencia.setRange(0, 500)
        self.bat_potencia.setValue(24)
        self.bat_potencia.setSuffix(" kW")
        form.addRow("Potencia total aparells:", self.bat_potencia)
        
        self.bat_bombona = QComboBox()
        self.bat_bombona.addItems(["Propa 11 kg", "Propa 35 kg", "Buta 12.5 kg", "Buta 35 kg"])
        form.addRow("Tipus bombona:", self.bat_bombona)
        
        self.bat_hores_diaries = QDoubleSpinBox()
        self.bat_hores_diaries.setRange(1, 24)
        self.bat_hores_diaries.setValue(12)
        self.bat_hores_diaries.setSuffix(" h/dia")
        self.bat_hores_diaries.setToolTip("Hores de funcionament dels aparells al dia (per defecte 12 h)")
        form.addRow("Hores funcionament/dia:", self.bat_hores_diaries)
        
        self.bat_pressio_sortida = QComboBox()
        self.bat_pressio_sortida.addItems(["1.7 bar (estandard)", "0.7 bar (llarga distancia)", "37 mbar (directe aparells)"])
        form.addRow("Pressio sortida 1a etapa:", self.bat_pressio_sortida)
        
        layout.addLayout(form)
        
        self.bat_resultat = QTextEdit()
        self.bat_resultat.setReadOnly(True)
        self.bat_resultat.setMinimumHeight(300)
        self.bat_resultat.setStyleSheet("font-family: monospace; font-size: 11px;")
        layout.addWidget(self.bat_resultat)
        
        boto_calcular = QDialogButtonBox()
        btn_calc = boto_calcular.addButton("Calcular", QDialogButtonBox.ButtonRole.ActionRole)
        btn_calc.clicked.connect(lambda: self._executar_calcul_bateria(dlg))
        btn_tancar = boto_calcular.addButton("Tancar", QDialogButtonBox.ButtonRole.RejectRole)
        boto_calcular.rejected.connect(dlg.reject)
        layout.addWidget(boto_calcular)
        
        dlg.exec()
    
    def _executar_calcul_bateria(self, dlg):
        gas = "propa" if self.bat_gas.currentText() == "Propa" else "buta"
        temp = self.bat_temp.value()
        potencia = self.bat_potencia.value()
        bombona_map = {"Propa 11 kg": "propa_11", "Propa 35 kg": "propa_35",
                       "Buta 12.5 kg": "buta_12.5", "Buta 35 kg": "buta_35"}
        bombona = bombona_map[self.bat_bombona.currentText()]
        pressio_map = {"1.7 bar (estandard)": 1.7, "0.7 bar (llarga distancia)": 0.7,
                       "37 mbar (directe aparells)": 0.037}
        pressio_sortida = pressio_map[self.bat_pressio_sortida.currentText()]
        hores = self.bat_hores_diaries.value()
        result = calcular_bateria_completa(potencia, gas, temp, bombona, pressio_sortida, hores_diaries=hores)
        self.bat_resultat.setText(format_resultat(result))

    def _obrir_calculador_consum(self):
        """Obre el dialeg per calcular consum diari segons hores d'us."""
        from PyQt6.QtWidgets import (QDialog, QVBoxLayout, QFormLayout, QComboBox,
                                     QDoubleSpinBox, QDialogButtonBox, QTextEdit,
                                     QTableWidget, QHeaderView, QPushButton,
                                     QHBoxLayout, QGroupBox, QLabel, QSpinBox,
                                     QAbstractItemView)
        
        dlg = QDialog(self)
        dlg.setWindowTitle("📊 Calculador de consum diari")
        dlg.setMinimumWidth(650)
        dlg.setMinimumHeight(500)
        layout = QVBoxLayout(dlg)
        
        form_top = QHBoxLayout()
        form_top.addWidget(QLabel("Gas:"))
        self.cons_gas = QComboBox()
        self.cons_gas.addItems(["Propa", "Buta"])
        form_top.addWidget(self.cons_gas)
        form_top.addWidget(QLabel("  Bombona:"))
        self.cons_bombona = QComboBox()
        self.cons_bombona.addItems(["Propa 11 kg", "Propa 35 kg", "Buta 12.5 kg", "Buta 35 kg"])
        form_top.addWidget(self.cons_bombona)
        form_top.addStretch()
        layout.addLayout(form_top)
        
        self.cons_taula = QTableWidget(0, 4)
        self.cons_taula.setHorizontalHeaderLabels(["Aparell", "Potencia (kW)", "Hores/dia", "Dies/setmana"])
        self.cons_taula.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.Stretch)
        self.cons_taula.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
        layout.addWidget(self.cons_taula)
        
        btn_box = QHBoxLayout()
        btn_afegir = QPushButton("➕ Afegir aparell")
        btn_afegir.clicked.connect(lambda: self._afegir_fila_consum())
        btn_box.addWidget(btn_afegir)
        btn_eliminar = QPushButton("🗑️ Eliminar seleccionat")
        btn_eliminar.clicked.connect(lambda: self._eliminar_fila_consum())
        btn_box.addWidget(btn_eliminar)
        btn_precarregar = QPushButton("📋 Exemple tipic")
        btn_precarregar.clicked.connect(lambda: self._precarregar_exemple_consum())
        btn_box.addWidget(btn_precarregar)
        btn_importar = QPushButton("📂 Importar de la instal·lació")
        btn_importar.setStyleSheet("background-color: #3498db; color: white; font-weight: bold;")
        btn_importar.clicked.connect(lambda: self._importar_aparells_consum())
        btn_box.addWidget(btn_importar)
        layout.addLayout(btn_box)
        
        grup_res = QGroupBox("Resultats")
        res_layout = QVBoxLayout(grup_res)
        self.cons_resultat = QTextEdit()
        self.cons_resultat.setReadOnly(True)
        self.cons_resultat.setMinimumHeight(200)
        self.cons_resultat.setStyleSheet("font-family: monospace; font-size: 10px;")
        res_layout.addWidget(self.cons_resultat)
        layout.addWidget(grup_res)
        
        boto_calcular = QDialogButtonBox()
        btn_calc = boto_calcular.addButton("🔢 Calcular consum", QDialogButtonBox.ButtonRole.ActionRole)
        btn_calc.clicked.connect(lambda: self._executar_calcul_consum())
        btn_tancar = boto_calcular.addButton("Tancar", QDialogButtonBox.ButtonRole.RejectRole)
        boto_calcular.rejected.connect(dlg.reject)
        layout.addWidget(boto_calcular)
        
        dlg.exec()
    
    def _afegir_fila_consum(self):
        fila = self.cons_taula.rowCount()
        self.cons_taula.insertRow(fila)
        self.cons_taula.setItem(fila, 0, QTableWidgetItem("Aparell"))
        pot_s = QDoubleSpinBox()
        pot_s.setRange(0, 100); pot_s.setValue(24); pot_s.setSuffix(" kW")
        self.cons_taula.setCellWidget(fila, 1, pot_s)
        hor_s = QDoubleSpinBox()
        hor_s.setRange(0, 24); hor_s.setValue(2); hor_s.setSuffix(" h"); hor_s.setSingleStep(0.5)
        self.cons_taula.setCellWidget(fila, 2, hor_s)
        die_s = QSpinBox()
        die_s.setRange(1, 7); die_s.setValue(7); die_s.setSuffix(" d")
        self.cons_taula.setCellWidget(fila, 3, die_s)
    
    def _eliminar_fila_consum(self):
        fila = self.cons_taula.currentRow()
        if fila >= 0:
            self.cons_taula.removeRow(fila)
    
    def _importar_aparells_consum(self):
        self.cons_taula.setRowCount(0)
        aparells = self.controlador.obtenir_aparells()
        for ap in aparells:
            nom = ap[1]
            pot = ap[3]
            hores = ap[4] if len(ap) > 4 else 0
            fila = self.cons_taula.rowCount()
            self.cons_taula.insertRow(fila)
            self.cons_taula.setItem(fila, 0, QTableWidgetItem(nom))
            pot_s = QDoubleSpinBox()
            pot_s.setRange(0, 100); pot_s.setValue(pot); pot_s.setSuffix(" kW")
            self.cons_taula.setCellWidget(fila, 1, pot_s)
            hor_s = QDoubleSpinBox()
            hor_s.setRange(0, 24); hor_s.setValue(hores); hor_s.setSuffix(" h"); hor_s.setSingleStep(0.5)
            self.cons_taula.setCellWidget(fila, 2, hor_s)
            die_s = QSpinBox()
            die_s.setRange(1, 7); die_s.setValue(7); die_s.setSuffix(" d")
            self.cons_taula.setCellWidget(fila, 3, die_s)
    
    def _precarregar_exemple_consum(self):
        self.cons_taula.setRowCount(0)
        exemples = [
            ("Caldera condensacio 24 kW", 24.0, 6, 7),
            ("Cuina 4 focs 7.5 kW", 7.5, 2, 7),
            ("Escalfador 15L 26.8 kW", 26.8, 2, 7),
        ]
        for nom, pot, hores, dies in exemples:
            fila = self.cons_taula.rowCount()
            self.cons_taula.insertRow(fila)
            self.cons_taula.setItem(fila, 0, QTableWidgetItem(nom))
            pot_s = QDoubleSpinBox()
            pot_s.setRange(0, 100); pot_s.setValue(pot); pot_s.setSuffix(" kW")
            self.cons_taula.setCellWidget(fila, 1, pot_s)
            hor_s = QDoubleSpinBox()
            hor_s.setRange(0, 24); hor_s.setValue(hores); hor_s.setSuffix(" h"); hor_s.setSingleStep(0.5)
            self.cons_taula.setCellWidget(fila, 2, hor_s)
            die_s = QSpinBox()
            die_s.setRange(1, 7); die_s.setValue(dies); die_s.setSuffix(" d")
            self.cons_taula.setCellWidget(fila, 3, die_s)
    
    def _executar_calcul_consum(self):
        gas = "propa" if self.cons_gas.currentText() == "Propa" else "buta"
        bombona_map = {"Propa 11 kg": "propa_11", "Propa 35 kg": "propa_35",
                       "Buta 12.5 kg": "buta_12_5", "Buta 35 kg": "buta_35"}
        tipus_bombona = bombona_map[self.cons_bombona.currentText()]
        
        calc = CalculadorConsum(gas)
        for fila in range(self.cons_taula.rowCount()):
            nom = self.cons_taula.item(fila, 0).text() if self.cons_taula.item(fila, 0) else "Aparell"
            pot = self.cons_taula.cellWidget(fila, 1).value() if self.cons_taula.cellWidget(fila, 1) else 0
            hores = self.cons_taula.cellWidget(fila, 2).value() if self.cons_taula.cellWidget(fila, 2) else 0
            dies = self.cons_taula.cellWidget(fila, 3).value() if self.cons_taula.cellWidget(fila, 3) else 7
            calc.afegir_aparell(nom, pot, hores, dies_setmana=dies)
        
        self.cons_resultat.setText(calc.resum_text(tipus_bombona))
    
    
    def _generar_pdf(self):
        xarxa = self.controlador.obtenir_xarxa()
        if not xarxa or not xarxa.trams:
            QMessageBox.warning(self,"Error","Dissenya la xarxa primer.")
            return
        client = self.in_client.text().strip()
        proj = self.in_projecte.text().strip()
        if not client or not proj:
            QMessageBox.warning(self,"Error","Cal client i projecte.")
            return
        
        dades_irc = None
        if self.controlador.tipus_instalacio == "IRI":
            node_arrel = xarxa.nodes.get("Comptador")
            if node_arrel and node_arrel.clau_associada_id:
                dades_irc = self.controlador.obtenir_dades_irc_associada(node_arrel.clau_associada_id)
        
        info = {
            'projecte': proj, 'client': client, 'adreca': self._obtenir_adreca_completa(),
            'gas_nom': self.cb_gas.currentText(), 'pressio': self.in_pressio.text(),
            'dp_max': self.in_dp_max.text(), 'tipus_instalacio': self.controlador.tipus_instalacio,
            'passamurs': self.controlador.passamurs
        }
        svg = self.controlador.generar_svg_isometric(info)
        svg_b64 = base64.b64encode(svg.encode('utf-8')).decode('utf-8')
        
        html = f"""
        <html>
        <head><style>
            @page {{ size: A4; margin: 2cm; }}
            .page-break {{ page-break-before: always; }}
            table {{ border-collapse: collapse; width: 100%; margin-top: 10px; }}
            th, td {{ border: 1px solid #ccc; padding: 6px; text-align: center; }}
            th {{ background-color: #d3d3d3; }}
        </style></head>
        <body>
        <h1>Memòria Tècnica d'Instal·lació de Gas</h1>
        <h2>1. Dades de la instal·lació individual</h2>
        <p><b>Projecte:</b> {proj}</p>
        <p><b>Client:</b> {client}</p>
        <p><b>Adreça:</b> {self._obtenir_adreca_completa()}</p>
        <p><b>Dissenyador:</b> {self.in_dissenyador.text()}</p>
        <p><b>Tipus:</b> {info['tipus_instalacio']}</p>
        <p><b>Gas:</b> {info['gas_nom']} - Pressió de treball: {info['pressio']} mbar</p>
        <p><b>Pèrdua de càrrega màxima admesa:</b> {info['dp_max']} mbar</p>
        """
        if dades_irc:
            html += f"""
        <h2>2. Dades de la instal·lació comunitària associada</h2>
        <p><b>Client / Comunitat:</b> {dades_irc.get('client_irc', '')}</p>
        <p><b>Projecte IRC:</b> {dades_irc.get('projecte_irc', '')}</p>
        <p><b>Adreça de la comunitat:</b> {dades_irc.get('adreca_irc', '')}</p>
        <p><b>Pressió al ramal (mbar):</b> {dades_irc.get('pressio_irc', '')}</p>
        <p><b>Potència assignada a l'habitatge (kW):</b> {dades_irc.get('potencia_clau', 0)}</p>
        <p><b>Cota de la clau (z):</b> {dades_irc.get('z_clau', 0)} cm</p>
            """
        html += f"""
        <div class="page-break"></div>
        <h2>3. Esquema isomètric de la instal·lació</h2>
        <div style="text-align:center;">
            <img src="data:image/svg+xml;base64,{svg_b64}" style="width:100%; max-width:700px;"/>
        </div>
        <div class="page-break"></div>
        <h2>4. Resultats de càlcul de trams</h2>
        <table>
            <thead><tr><th>Tram</th><th>L real (m)</th><th>L eq. (m)</th><th>Cabal (m³/h)</th><th>Ø teòric (mm)</th><th>Tub comercial</th><th>ΔP tram (mbar)</th><th>ΔP acum. (mbar)</th></tr></thead>
            <tbody>
        """
        for t in xarxa.trams:
            html += f"<tr><td>{t.origen} → {t.desti}</td><td>{t.longitud:.1f}</td><td>{getattr(t,'longitud_eq',t.longitud):.2f}</td><td>{getattr(t,'cabal_m3h',0):.2f}</td><td>{getattr(t,'diam_teoric',0):.2f}</td><td><b>{getattr(t,'diam_comercial','-')}</b></td><td>{getattr(t,'dp_tram',0):.3f}</td><td>{getattr(t,'dp_acumulada',0):.3f}</td></tr>"
        html += """
            </tbody>
        </table>
        <p><i>Document generat per GasPro v6.0 (armari de regulació, velocitat)</i></p>
        </body>
        </html>
        """
        
        doc = QTextDocument()
        doc.setHtml(html)
        printer = QPrinter()
        printer.setOutputFormat(QPrinter.OutputFormat.PdfFormat)
        c_dir = client.replace("/","-").replace("\\","-").replace(" ","_")
        p_dir = proj.replace("/","-").replace("\\","-").replace(" ","_")
        ruta_dir = self.controlador._carpeta_projectes / c_dir / p_dir
        ruta_dir.mkdir(parents=True, exist_ok=True)
        pdf_path = ruta_dir / f"Memoria_Tecnica_{p_dir}.pdf"
        printer.setOutputFileName(str(pdf_path))
        doc.print(printer)
        QMessageBox.information(self, "PDF generat", f"PDF guardat a:\n{pdf_path}")
    
    # ---------- Mètodes per a Wobbe i classificació ----------
    @slot_segur
    def _omplir_cb_tipus_gas(self):
        self.cb_tipus_gas.blockSignals(True)
        self.cb_tipus_gas.clear()
        self.cb_tipus_gas.addItem("-- Automàtic --", None)
        for (fam, grp), (tecnic, desc) in GasClassifier.GAS_DESIGNACIONS.items():
            etiqueta = f"{tecnic} - {desc}"
            self.cb_tipus_gas.addItem(etiqueta, (fam, grp))
        self.cb_tipus_gas.blockSignals(False)

    def _canvi_tipus_gas(self):
        """Quan lusuari selecciona un gas al combo, omple PCS i densitat."""
        data = self.cb_tipus_gas.currentData()
        if data is None:
            return  # "-- Automatic --" seleccionat
        familia, grup = data
        nom_tecnic = GasClassifier.obtenir_nom_tecnic(familia, grup)
        vals = GasClassifier.obtenir_valors_estandard(nom_tecnic)
        if vals is None:
            return
        self.in_pcs.blockSignals(True)
        self.in_densitat.blockSignals(True)
        si = self.cb_unitats_pcs.currentText()
        if si == "kWh/m3":
            self.in_pcs.setText("{:.2f}".format(vals["pcs_kwh"]))
        else:
            self.in_pcs.setText("{:.1f}".format(vals["pcs_mj"]))
        si = self.cb_unitats_densitat.currentText()
        if si == "kg/m3":
            self.in_densitat.setText("{:.3f}".format(vals["densitat"] * 1.225))
        else:
            self.in_densitat.setText("{:.2f}".format(vals["densitat"]))
        self.in_pcs.blockSignals(False)
        self.in_densitat.blockSignals(False)
        self._actualitzar_info_gas()

    def _auto_seleccionar_gas(self, familia: str, grup: str):
        """Selecciona automàticament el gas al cb_tipus_gas segons la classificació."""
        self.cb_tipus_gas.blockSignals(True)
        for i in range(self.cb_tipus_gas.count()):
            data = self.cb_tipus_gas.itemData(i)
            if data and data[0] == familia and data[1] == grup:
                self.cb_tipus_gas.setCurrentIndex(i)
                break
        self.cb_tipus_gas.blockSignals(False)

    def _actualitzar_info_gas(self, _=None):
        try:
            pcs_text = self.in_pcs.text().strip()
            dens_text = self.in_densitat.text().strip()
            if not pcs_text or not dens_text:
                self.label_wobbe.setText("--")
                self.label_classificacio.setText("--")
                return
            pcs = float(pcs_text.replace(',', '.'))
            dens = float(dens_text.replace(',', '.'))
            
            if self.cb_unitats_pcs.currentText() == "kWh/m3":
                pcs_mj = pcs * 3.6
            else:
                pcs_mj = pcs
            
            if self.cb_unitats_densitat.currentText() == "kg/m3":
                dens_rel = dens / 1.225
            else:
                dens_rel = dens
            
            info = GasClassifier.classificar_gas_complet(pcs_mj, pcs_mj * 0.9, dens_rel)
            logger.info(f"Wobbe: PCS={pcs_mj} MJ/m3, dens_rel={dens_rel:.3f}, ws={info['ws_mj_m3']}, dins_rang={info['dins_rang']}")
            # Mostrar Wobbe en la mateixa unitat que el PCS
            ws = info['ws_mj_m3']
            if self.cb_unitats_pcs.currentText() == "kWh/m3":
                ws_mostrat = ws / 3.6
                unitat = "kWh/m3"
            else:
                ws_mostrat = ws
                unitat = "MJ/m3"
            self.label_wobbe.setText(f"{ws_mostrat:.2f} {unitat}")
            if info['dins_rang']:
                self.label_classificacio.setText(f"{info['familia']} família - Grup {info['grup']} ({info['nom_tecnic']})")
                self.label_classificacio.setStyleSheet("color: #27ae60; font-weight: bold;")
                # Auto-seleccionar el gas al combo
                self._auto_seleccionar_gas(info['familia'], info['grup'])
            else:
                self.label_classificacio.setText("Fora de rang (no classificat)")
                self.label_classificacio.setStyleSheet("color: #e74c3c; font-weight: bold;")
        except Exception as e:
            logger.warning(f"Error actualitzant info gas: {e}\n{traceback.format_exc()}")
            self.label_wobbe.setText("Error")
            self.label_classificacio.setText("Error")
    
    def _aplicar_pcs(self):
        try:
            pcs = float(self.in_pcs.text().replace(',', '.'))
            if self.cb_unitats_pcs.currentText() == "kWh/m3":
                pcs = pcs * 3.6  # convertir a MJ/m3 per guardar
            self.controlador.definir_pcs_projecte(pcs)
            self._actualitzar_info_gas()
        except:
            pass
    
    def _aplicar_densitat(self):
        try:
            dens = float(self.in_densitat.text().replace(',', '.'))
            if self.cb_unitats_densitat.currentText() == "kg/m3":
                dens = dens / 1.225  # convertir a relativa per guardar
            self.controlador.definir_densitat_projecte(dens)
            self._actualitzar_info_gas()
        except:
            pass
    
    def _on_unitat_pcs_changed(self):
        if not self.in_pcs.text():
            self._actualitzar_info_gas()
            return
        try:
            valor = float(self.in_pcs.text().replace(',', '.'))
            si = self.cb_unitats_pcs.currentText()
            if si == "kWh/m3":
                self.in_pcs.setText("{:.2f}".format(valor / 3.6))
            else:
                self.in_pcs.setText("{:.1f}".format(valor * 3.6))
            self._actualitzar_info_gas()
        except:
            pass
    
    def _on_unitat_densitat_changed(self):
        if not self.in_densitat.text():
            self._actualitzar_info_gas()
            return
        try:
            valor = float(self.in_densitat.text().replace(',', '.'))
            si = self.cb_unitats_densitat.currentText()
            if si == "kg/m3":
                self.in_densitat.setText("{:.3f}".format(valor * 1.225))
            else:
                self.in_densitat.setText("{:.3f}".format(valor / 1.225))
            self._actualitzar_info_gas()
        except:
            pass
    
    # ------------------------------------------------------------
    # Gestió de paràmetres
    # ------------------------------------------------------------
    def _canvi_tipus_inst(self):
        idx = self.cb_tipus_inst.currentIndex()
        tipus = "IRI" if idx == 0 else "IRC"
        if self.controlador.tipus_instalacio == tipus:
            return
        self.controlador.inicialitzar_xarxa_buida(tipus)
        self._refrescar_vista_xarxa()
        self._actualitzar_visibilitat_camp_pressio()
        self._actualitzar_visibilitat_elements_iri()
        self._actualitzar_estat_camp_pressio_iri()
    
    def _canvi_gas(self):
        gas_id = self.cb_gas.currentData()
        self.controlador.definir_gas(gas_id)
    
    def _canvi_pressio(self):
        try:
            p = float(self.in_pressio.text().replace(',','.'))
            self.controlador.definir_pressio(p)
        except:
            pass
    
    def _canvi_pressio_entrada(self):
        try:
            p = float(self.in_pressio_entrada.text().replace(',','.'))
            self.controlador.definir_pressio_entrada(p)
        except:
            pass
    
    def _canvi_ubicacio_comptadors(self):
        centralitzat = (self.cb_ubicacio_comptadors.currentIndex() == 1)
        self.controlador.definir_ubicacio_comptadors(centralitzat)
        self._toggle_opcions_constructor()
    
    def _canvi_dp_max(self):
        try:
            dp = float(self.in_dp_max.text().replace(',','.'))
            if hasattr(self, 'in_dp_max_disseny'):
                self.in_dp_max_disseny.setText(str(dp))
            self.controlador.definir_dp_max(dp)
        except:
            pass
    
    def _canvi_dp_max_disseny(self):
        try:
            dp = float(self.in_dp_max_disseny.text().replace(',','.'))
            self.in_dp_max.setText(str(dp))
            self.controlador.definir_dp_max(dp)
        except:
            pass

    def _canvi_pressio_disseny(self):
        try:
            p = float(self.in_pressio_disseny.text().replace(',','.'))
            self.in_pressio.setText(str(p))
            self.controlador.definir_pressio(p)
            self.controlador.recalcular_xarxa_complet()
            self._refrescar_vista_xarxa()
        except ValueError:
            pass

        try:
            dp = float(self.in_dp_max_disseny.text().replace(',','.'))
            self.in_dp_max.setText(str(dp))
            self.controlador.definir_dp_max(dp)
        except:
            pass
    
    def _canvi_marge_futur(self):
        try:
            m = float(self.in_marge.text().replace(',','.'))
            self.controlador.definir_marge_futur(m)
        except:
            pass
    
    def _canvi_marge_leq(self):
        try:
            m = float(self.in_leq.text().replace(',','.'))
            self.controlador.definir_marge_leq(m)
        except:
            pass
    
    @slot_segur
    def _associar_iri_existent(self):
        import json
        from pathlib import Path
        
        ruta_irc_actual = self.controlador.obtenir_ruta_projecte_actual()
        if not ruta_irc_actual:
            QMessageBox.warning(self, "Error", "No hi ha cap instal·lació comunitària (IRC) carregada.")
            return
        
        iris = []
        for nom, ruta in self.controlador.llistar_projectes():
            if nom.startswith("IRI"):
                iris.append((nom, ruta))
        if not iris:
            QMessageBox.warning(self, "No hi ha IRI", "No tens cap instal·lació individual guardada.")
            return

        dlg_iri = QDialog(self)
        dlg_iri.setWindowTitle("Selecciona la instal·lació individual")
        layout = QVBoxLayout(dlg_iri)
        layout.addWidget(QLabel("Projecte IRI:"))
        cb_iri = QComboBox()
        for nom, ruta in iris:
            cb_iri.addItem(nom, ruta)
        layout.addWidget(cb_iri)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dlg_iri.accept)
        buttons.rejected.connect(dlg_iri.reject)
        layout.addWidget(buttons)

        if dlg_iri.exec() != QDialog.DialogCode.Accepted:
            return

        ruta_iri = cb_iri.currentData()

        claus = self.controlador.obtenir_claus_associables(ruta_irc=ruta_irc_actual)
        if not claus:
            QMessageBox.warning(self, "No hi ha claus", "La IRC actual no té claus de tall (claus d'abonat o claus d'edifici).")
            return

        dlg_clau = DialogSeleccioClau(claus, self)
        if dlg_clau.exec() != QDialog.DialogCode.Accepted:
            return

        clau_info = dlg_clau.get_clau_seleccionada()
        nom_clau = clau_info["nom_clau"]

        potencia_iri = self.controlador.calcular_potencia_iri(ruta_iri)
        print(f"Potència calculada de la IRI: {potencia_iri} kW")

        xarxa = self.controlador.obtenir_xarxa()
        if not xarxa:
            QMessageBox.warning(self, "Error", "No hi ha xarxa carregada.")
            return
        
        node_clau = xarxa.nodes.get(nom_clau)
        if not node_clau:
            QMessageBox.warning(self, "Error", f"La clau {nom_clau} no existeix a la IRC actual.")
            return
        
        node_clau.potencia_kw = potencia_iri
        node_clau.potencia_base_kw = potencia_iri
        print(f"Clau {nom_clau} actualitzada a {potencia_iri} kW a la IRC actual")

        try:
            with open(ruta_iri, 'r', encoding='utf-8') as f:
                data_iri = json.load(f)
            nodes_iri = data_iri.get("nodes", {})
            if "Comptador" in nodes_iri:
                nodes_iri["Comptador"]["clau_associada_id"] = nom_clau
                with open(ruta_iri, 'w', encoding='utf-8') as f:
                    json.dump(data_iri, f, indent=4, ensure_ascii=False)
                print(f"Afegit clau_associada_id = {nom_clau} a la IRI")
        except Exception as e:
            QMessageBox.warning(self, "Error", f"No s'ha pogut actualitzar la IRI: {e}")
            return

        self.controlador.recalcular_xarxa_complet()
        
        reply = QMessageBox.question(self, "Guardar canvis?",
                                     f"S'ha associat la IRI a la clau {nom_clau} amb potència {potencia_iri:.1f} kW.\n"
                                     "Vols guardar els canvis a la IRC actual?",
                                     QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if reply == QMessageBox.StandardButton.Yes:
            self._guardar_projecte()
        else:
            QMessageBox.information(self, "Associació completada",
                                    "Recorda guardar la IRC manualment per desar els canvis.")
    
    def _mostrar_info(self, titol, missatge):
        QMessageBox.information(self, titol, missatge)
    
    def _mostrar_error(self, missatge):
        QMessageBox.critical(self, "Error", missatge)
    
    def closeEvent(self, event):
        if self.controlador.hi_ha_canvis_pendents():
            reply = QMessageBox.question(self, "Canvis sense guardar",
                                         "Hi ha canvis no desats. Voleu guardar abans de sortir?",
                                         QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No | QMessageBox.StandardButton.Cancel)
            if reply == QMessageBox.StandardButton.Yes:
                self._guardar_projecte()
                event.accept()
            elif reply == QMessageBox.StandardButton.Cancel:
                event.ignore()
            else:
                event.accept()
        else:
            event.accept()


if __name__ == "__main__":
    import traceback
    
    class AppSegura(QApplication):
        """QApplication que no mostra el dialog 'main.py' d'errors."""
        def notify(self, receiver, event):
            try:
                return super().notify(receiver, event)
            except Exception as e:
                traceback.print_exc()
                logger.error(f"Error en proces d'event: {e}")
                return False
    
    def _excepthook(cls, exc, tb):
        msg = ''.join(traceback.format_exception(cls, exc, tb))
        logger.critical(f"Excepció no controlada:\n{msg}")
    sys.excepthook = _excepthook
    
    app = AppSegura(sys.argv)
    
    # Aplica el tema modern
    UIMejorasAvanzadas.aplicar_tema('Clar')
    
    # Integra totes les millores a la classe principal
    AplicacioGas = integrar_todas_mejoras(AplicacioGas)
    
    finestra = AplicacioGas()
    finestra.show()
    sys.exit(app.exec())

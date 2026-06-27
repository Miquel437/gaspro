# controlador.py
"""Controlador de l'aplicació GasPro - Versió amb guardat manual, classificació de gasos, associació IRC-IRI,
càlcul de velocitat, detecció d'alta pressió, gestió d'armari de regulació i associació correcta de IRI existent.
"""

import os
import json
import shutil
import math
import hashlib
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List, Tuple
from datetime import datetime

from PyQt6.QtCore import QObject, pyqtSignal

from config import DEFAULT_PROJECTS_DIR
from model import XarxaGas, Node, Tram, CalculadorHidraulic
from database_service import DatabaseService
from generador_isometric import generar_svg_isometric
from gas_utils import GasClassifier
from undo_manager import UndoManager

logger = logging.getLogger(__name__)


class ControladorGas(QObject):
    xarxa_actualitzada = pyqtSignal()
    dades_db_actualitzades = pyqtSignal()
    projecte_carregat = pyqtSignal(dict)
    info_per_usuari = pyqtSignal(str, str)
    error = pyqtSignal(str)
    undo_redo_updated = pyqtSignal()

    def __init__(self, db_service: Optional[DatabaseService] = None) -> None:
        super().__init__()
        self._db = db_service or DatabaseService()
        self._xarxa: Optional[XarxaGas] = None
        self._carpeta_projectes: Path = DEFAULT_PROJECTS_DIR
        self._carpeta_projectes.mkdir(parents=True, exist_ok=True)
        self._undo_manager = UndoManager(max_undos=50)
        self._undo_manager.set_on_change_callback(lambda: self.undo_redo_updated.emit())

        self.gas_actual_id: Optional[int] = None
        self.gas_actual_nom: Optional[str] = None
        self.pressio_treball: float = 20.0
        self.dp_max_permesa: float = 1.0
        self.marge_futur: float = 0.0
        self.marge_leq: float = 20.0
        self.tipus_instalacio: str = "IRI"
        self._comptadors_centralitzats: bool = False

        self._ultim_hash_guardat: Optional[str] = None
        self._projecte_actual_guardat: bool = True
        self._client_actual: str = ""
        self._projecte_actual: str = ""
        self._dades_projecte_actual: Dict[str, Any] = {}

        self.inicialitzar_xarxa_buida()

    # --- Inicialització ---
    def inicialitzar_xarxa_buida(self, tipus_inst: str = "IRI") -> None:
        self.tipus_instalacio = tipus_inst
        gasos = self._db.obtenir_gasos()
        if gasos and self.gas_actual_id is None:
            gas_id, nom, pcs_kwh, densitat, pressio, pcs_mj = gasos[0]
            self.gas_actual_id = gas_id
            self.gas_actual_nom = nom
            self.pressio_treball = float(pressio) if pressio is not None else 20.0
            pcs = float(pcs_mj) if pcs_mj is not None else 41.9
        else:
            pcs, densitat = 41.9, 0.6

        self._xarxa = XarxaGas(
            pcs_mj_m3=pcs, densitat=densitat, tipus_inst=tipus_inst,
            pressio_treball=self.pressio_treball,
            dp_maxima_permesa=self.dp_max_permesa,
            marge_futur_pct=self.marge_futur,
            marge_leq_pct=self.marge_leq
        )

        self._marcar_canvis()
        self.xarxa_actualitzada.emit()

    def obtenir_xarxa(self) -> Optional[XarxaGas]:
        return self._xarxa

    # --- Paràmetres (amb recàlcul automàtic) ---
    def definir_pressio_entrada(self, pressio_mbar: float) -> None:
        try:
            pressio = float(pressio_mbar)
        except (TypeError, ValueError):
            pressio = 20.0
        self.pressio_treball = pressio
        if self._xarxa:
            self._xarxa.pressio_treball = pressio
        self._marcar_canvis()
        self.recalcular_xarxa_complet()
        if self.tipus_instalacio == "IRC" and pressio > 150:
            self.info_per_usuari.emit(
                "Alta pressió detectada",
                f"La pressió d'entrada és {pressio} mbar (>150).\n"
                "Recorda que has de definir un armari de regulació (node 'Armari de regulació')\n"
                "abans de connectar els trams de baixa pressió.\n"
                "Pots afegir-lo des del constructor seleccionant 'Armari de regulació'."
            )

    def definir_pressio(self, pressio_mbar: float) -> None:
        self.definir_pressio_entrada(pressio_mbar)

    def definir_dp_max(self, dp_max: float) -> None:
        self.dp_max_permesa = dp_max
        if self._xarxa:
            self._xarxa.dp_maxima_permesa = dp_max
        self._marcar_canvis()
        self.recalcular_xarxa_complet()

    def definir_marge_futur(self, marge_pct: float) -> None:
        self.marge_futur = marge_pct
        if self._xarxa:
            self._xarxa.marge_futur_pct = marge_pct
        self._marcar_canvis()
        self.recalcular_xarxa_complet()

    def definir_marge_leq(self, marge_pct: float) -> None:
        self.marge_leq = marge_pct
        if self._xarxa:
            self._xarxa.marge_leq_pct = marge_pct
        self._marcar_canvis()
        self.recalcular_xarxa_complet()

    def definir_gas(self, gas_id: int) -> None:
        for g in self._db.obtenir_gasos():
            if g[0] == gas_id:
                self.gas_actual_id = g[0]
                self.gas_actual_nom = g[1]
                self.pressio_treball = float(g[4]) if g[4] is not None else 20.0
                pcs_mj = float(g[5]) if g[5] is not None else 41.9
                densitat = float(g[3]) if g[3] is not None else 0.6
                if self._xarxa:
                    self._xarxa.pcs = pcs_mj
                    self._xarxa.densitat = densitat
                    self._xarxa.pressio_treball = self.pressio_treball
                self._marcar_canvis()
                self.recalcular_xarxa_complet()
                break

    def definir_pcs_projecte(self, pcs_mj_m3: float) -> None:
        if self._xarxa:
            self._xarxa.pcs_personalitzat = pcs_mj_m3
            self._marcar_canvis()
            self.recalcular_xarxa_complet()

    def definir_densitat_projecte(self, densitat_relativa: float) -> None:
        if self._xarxa:
            self._xarxa.densitat_personalitzada = densitat_relativa
            self._marcar_canvis()
            self.recalcular_xarxa_complet()

    def obtenir_pcs_efectiu(self) -> float:
        return self._xarxa.obtenir_pcs_efectiu() if self._xarxa else 41.9

    def obtenir_densitat_efectiva(self) -> float:
        return self._xarxa.obtenir_densitat_efectiva() if self._xarxa else 0.6

    def definir_ubicacio_comptadors(self, centralitzat: bool) -> None:
        self._comptadors_centralitzats = centralitzat
        self._marcar_canvis()

    def obtenir_ubicacio_comptadors(self) -> bool:
        return self._comptadors_centralitzats

    # --- Classificació del gas (Wobbe) ---
    def obtenir_pcs_mj_m3_efectiu(self) -> float:
        return self.obtenir_pcs_efectiu()

    def obtenir_densitat_relativa_efectiva(self) -> float:
        return self.obtenir_densitat_efectiva()

    def classificar_gas_actual(self) -> dict:
        pcs_mj = self.obtenir_pcs_mj_m3_efectiu()
        dens = self.obtenir_densitat_relativa_efectiva()
        hi_mj = pcs_mj * 0.9
        return GasClassifier.classificar_gas_complet(pcs_mj, hi_mj, dens)

    # --- Recàlcul ---
    def recalcular_xarxa_complet(self, factor_demanda: float = 1.0) -> None:
        if self._xarxa:
            if self._xarxa.pressio_treball is None:
                self._xarxa.pressio_treball = self.pressio_treball
            self._xarxa.recalcular(factor_demanda)
            self._marcar_canvis()
            self.xarxa_actualitzada.emit()

    def recalcular_xarxa_incremental(self) -> None:
        self.recalcular_xarxa_complet()

    # --- Afegir tram ---
    def afegir_tram_manual(
        self,
        origen_nom: str,
        dx: float,
        dy: float,
        dz: float,
        tipus_desti: str,
        aparell_data: Optional[tuple] = None,
        pressio_entrada: Optional[float] = None,
        pressio_sortida: Optional[float] = None,
        distancia_habitatge: Optional[float] = None
    ) -> Tuple[bool, str, Optional[str]]:
        self.guardar_snapshot_per_undo()
        if not self._xarxa or origen_nom not in self._xarxa.nodes:
            return False, "Selecciona un punt d'origen vàlid.", None

        node_ori = self._xarxa.nodes[origen_nom]
        dist_directa = math.sqrt(dx**2 + dy**2 + dz**2)
        longitud_m = dist_directa / 100.0
        if longitud_m <= 0:
            return False, "L'increment no pot ser zero.", None

        nou_x, nou_y, nou_z = node_ori.x + dx, node_ori.y + dy, node_ori.z + dz

        if "Colze" in tipus_desti:
            desti_nom = self._xarxa.obtenir_proper_nom("C")
            nou_node = Node(desti_nom, "colze", x=nou_x, y=nou_y, z=nou_z)
        elif "Derivació" in tipus_desti:
            desti_nom = self._xarxa.obtenir_proper_nom("D")
            nou_node = Node(desti_nom, "derivacio", x=nou_x, y=nou_y, z=nou_z)
        elif "Clau d'abonat" in tipus_desti or "Abonat" in tipus_desti:
            desti_nom = self._xarxa.obtenir_proper_nom("V")
            nou_node = Node(desti_nom, "abonat", x=nou_x, y=nou_y, z=nou_z, potencia_kw=30.0)
            if self._comptadors_centralitzats and distancia_habitatge is not None:
                nou_node.distancia_habitatge = distancia_habitatge
        elif "Clau d'edifici" in tipus_desti:
            desti_nom = self._xarxa.obtenir_proper_nom("Ed")
            nou_node = Node(desti_nom, "clau_edifici", x=nou_x, y=nou_y, z=nou_z, potencia_kw=30.0)
        elif "Clau" in tipus_desti and "Abonat" not in tipus_desti and "edifici" not in tipus_desti:
            desti_nom = self._xarxa.obtenir_proper_nom("V")
            nou_node = Node(desti_nom, "clau", x=nou_x, y=nou_y, z=nou_z)
        elif "Armari de regulació" in tipus_desti or "Armari" in tipus_desti:
            desti_nom = self._xarxa.obtenir_proper_nom("Armari")
            nou_node = Node(desti_nom, "armari", x=nou_x, y=nou_y, z=nou_z)
            nou_node.es_armari_regulacio = True
            if pressio_sortida is None:
                pressio_sortida = 50.0
            nou_node.pressio_sortida_mbar = pressio_sortida
            nou_node.pressio_entrada = pressio_entrada if pressio_entrada is not None else self.pressio_treball
        elif "Regulador" in tipus_desti:
            desti_nom = self._xarxa.obtenir_proper_nom("Reg")
            nou_node = Node(desti_nom, "regulador", x=nou_x, y=nou_y, z=nou_z)
            if pressio_sortida is None:
                pressio_sortida = 20.0
            nou_node.pressio_sortida_mbar = pressio_sortida
            nou_node.pressio_entrada = pressio_entrada if pressio_entrada is not None else self.pressio_treball
        else:  # Aparell (IRI)
            if not aparell_data:
                return False, "Cal seleccionar un aparell.", None
            nom_base = aparell_data[1][:3]
            desti_nom = self._xarxa.obtenir_proper_nom(nom_base)
            nou_node = Node(desti_nom, "aparell", x=nou_x, y=nou_y, z=nou_z, potencia_kw=aparell_data[3])

        self._xarxa.afegir_node(nou_node)
        self._xarxa.afegir_tram(Tram(origen_nom, desti_nom, longitud_m))
        self._marcar_canvis()
        self.recalcular_xarxa_complet()
        return True, f"Afegit correctament: {origen_nom} -> {desti_nom}", desti_nom

    # --- Eliminar tram ---
    def eliminar_tram(self, tram_key: str) -> Tuple[bool, str]:
        self.guardar_snapshot_per_undo()
        try:
            origen, desti = tram_key.split(" → ")
        except ValueError:
            return False, "Format de tram invàlid."
        if not self._xarxa:
            return False, "Xarxa no inicialitzada."
        self._eliminar_branca_recursiva(desti)
        if self._xarxa.eliminar_tram(origen, desti):
            self._xarxa.netejar_passamurs_orfes()
            self._marcar_canvis()
            self.recalcular_xarxa_complet()
            return True, f"Tram '{tram_key}' eliminat."
        return False, "Tram no trobat."

    def _eliminar_branca_recursiva(self, id_node: str) -> None:
        if not self._xarxa or id_node == self._xarxa.id_arrel:
            return
        fills = [t for t in self._xarxa.trams if t.origen == id_node]
        for f in fills:
            self._eliminar_branca_recursiva(f.desti)
            self._xarxa.eliminar_tram(f.origen, f.desti)
        self._xarxa.eliminar_node(id_node)

    # --- Modificar longitud ---
    def modificar_longitud_tram(self, tram_key: str, nova_longitud: float) -> Tuple[bool, str]:
        self.guardar_snapshot_per_undo()
        try:
            origen, desti = tram_key.split(" → ")
        except ValueError:
            return False, "Format de tram invàlid."
        if not self._xarxa:
            return False, "Xarxa no inicialitzada."
        for t in self._xarxa.trams:
            if t.origen == origen and t.desti == desti:
                t.longitud = nova_longitud
                self._xarxa.marcar_tram_brut(origen, desti)
                self._marcar_canvis()
                self.recalcular_xarxa_complet()
                return True, "Longitud modificada."
        return False, "Tram no trobat."

        # --- Centralització de comptadors ---
    def afegir_centralitzacio(self, origen_nom: str, dx: float, dy: float, dz: float, 
                              num_comptadors: int, amplada_cm: float, alcada_cm: float, 
                              fondaria_cm: float, ventilacio_cm2: float,
                              model: Optional[str] = None, referencia: Optional[str] = None) -> Optional[str]:
        """Crea un node de tipus centralitzacio amb les dimensions i ventilació indicades."""
        self.guardar_snapshot_per_undo()
        if not self._xarxa or origen_nom not in self._xarxa.nodes:
            self.error.emit("Origen no vàlid.")
            return None
        node_ori = self._xarxa.nodes[origen_nom]
        nou_x = node_ori.x + dx
        nou_y = node_ori.y + dy
        nou_z = node_ori.z + dz
        desti_nom = self._xarxa.obtenir_proper_nom("Central")
        nou_node = Node(desti_nom, "centralitzacio", x=nou_x, y=nou_y, z=nou_z)
        nou_node.num_comptadors = num_comptadors
        nou_node.amplada_cm = amplada_cm
        nou_node.alcada_cm = alcada_cm
        nou_node.fondaria_cm = fondaria_cm
        nou_node.ventilacio_cm2 = ventilacio_cm2
        nou_node.model_armari = model
        nou_node.referencia_armari = referencia
        self._xarxa.afegir_node(nou_node)
        # Tram simbòlic per connectar-lo a l'origen
        self._xarxa.afegir_tram(Tram(origen_nom, desti_nom, 0.1))
        self._marcar_canvis()
        self.recalcular_xarxa_complet()
        return desti_nom

    def obtenir_armaris_centralitzacio(self) -> List[Tuple]:
        """Retorna els models d'armari disponibles a la base de dades."""
        return self._db.obtenir_armaris_centralitzacio()

    # --- Gestió d'accessoris als trams ---
    def afegir_accessori_tram(self, tram_key: str, nom: str, categoria: str, quantitat: int) -> bool:
        self.guardar_snapshot_per_undo()
        if not self._xarxa:
            return False
        try:
            origen, desti = tram_key.split(" → ")
        except ValueError:
            return False
        for t in self._xarxa.trams:
            if t.origen == origen and t.desti == desti:
                t.accessoris.append({'nom': nom, 'categoria': categoria, 'quantitat': quantitat})
                self._marcar_canvis()
                self.recalcular_xarxa_complet()
                return True
        return False

    def eliminar_accessori_tram(self, tram_key: str, nom_accessori: str) -> bool:
        self.guardar_snapshot_per_undo()
        if not self._xarxa:
            return False
        try:
            origen, desti = tram_key.split(" → ")
        except ValueError:
            return False
        for t in self._xarxa.trams:
            if t.origen == origen and t.desti == desti:
                for acc in t.accessoris[:]:
                    if acc['nom'] == nom_accessori:
                        t.accessoris.remove(acc)
                        self._marcar_canvis()
                        self.recalcular_xarxa_complet()
                        return True
        return False

    def obtenir_accessoris_tram(self, tram_key: str) -> List[Dict[str, Any]]:
        if not self._xarxa:
            return []
        try:
            origen, desti = tram_key.split(" → ")
        except ValueError:
            return []
        for t in self._xarxa.trams:
            if t.origen == origen and t.desti == desti:
                return t.accessoris.copy()
        return []

    # --- Sincronització de propietats del node arrel ---
    def actualitzar_propietats_arrel(self, te_clau: bool, te_reg_entrada: bool, te_reg_sortida: bool) -> None:
        self.guardar_snapshot_per_undo()
        if not self._xarxa:
            return
        arrel = self._xarxa.id_arrel
        if arrel in self._xarxa.nodes:
            node = self._xarxa.nodes[arrel]
            node.te_clau_comptador = te_clau
            node.te_regulador_entrada = te_reg_entrada
            node.te_regulador_sortida = te_reg_sortida
            self._marcar_canvis()
            self.xarxa_actualitzada.emit()

    # --- Obtenir dades per a les taules ---
    def obtenir_trams_amb_resultats(self) -> List[Dict[str, Any]]:
        if not self._xarxa:
            return []
        resultats = []
        for t in self._xarxa.trams:
            resultats.append({
                "nom": f"{t.origen} → {t.desti}",
                "longitud": t.longitud,
                "longitud_eq": getattr(t, 'longitud_eq', t.longitud),
                "cabal": getattr(t, 'cabal_m3h', 0.0),
                "diam_teoric": getattr(t, 'diam_teoric', 0.0),
                "diam_comercial": getattr(t, 'diam_comercial', '-'),
                "dp_tram": getattr(t, 'dp_tram', 0.0),
                "dp_acum": getattr(t, 'dp_acumulada', 0.0),
                "num_accessoris": len(getattr(t, 'accessoris', []))
            })
        return resultats

    def obtenir_nodes_per_taula(self) -> List[Dict[str, Any]]:
        if not self._xarxa:
            return []
        nodes = []
        for nom, node in self._xarxa.nodes.items():
            nodes.append({
                "id": nom,
                "tipus": node.tipus,
                "x": node.x,
                "y": node.y,
                "z": node.z,
                "potencia_kw": getattr(node, 'potencia_kw', 0.0)
            })
        return nodes

    # --- Guardat i càrrega de projectes ---
    def _safe_folder_name(self, text: str) -> str:
        return text.replace("/", "-").replace("\\", "-").replace(" ", "_")

    def guardar_projecte(self, dades_projecte: Dict[str, Any], autosave: bool = False) -> Tuple[bool, str, Optional[Path]]:
        if not self._xarxa:
            return False, "No hi ha xarxa activa.", None

        client = dades_projecte.get("client", "").strip()
        projecte = dades_projecte.get("projecte", "").strip()
        if not client or not projecte:
            if not autosave:
                return False, "Cal Nom del Client i Nom del Projecte.", None
            else:
                return False, "", None

        c_dir = self._safe_folder_name(client)
        p_dir = self._safe_folder_name(projecte)
        ruta_directori = self._carpeta_projectes / c_dir / p_dir

        if not autosave and ruta_directori.exists():
            return False, "Ja existeix un projecte amb el mateix client i nom. Vols sobreescriure? (des de la vista)", None

        ruta_directori.mkdir(parents=True, exist_ok=True)

        info_guardar = {
            "tipus_instalacio": self.tipus_instalacio,
            "projecte": projecte,
            "client": client,
            "dissenyador": dades_projecte.get("dissenyador", ""),
            "carrer": dades_projecte.get("carrer", ""),
            "cp": dades_projecte.get("cp", ""),
            "poblacio": dades_projecte.get("poblacio", ""),
            "provincia": dades_projecte.get("provincia", ""),
            "gas_id": dades_projecte.get("gas_id"),
            "pressio": dades_projecte.get("pressio", ""),
            "pressio_entrada": dades_projecte.get("pressio_entrada", self.pressio_treball),
            "dp_max": dades_projecte.get("dp_max", ""),
            "marge_futur": dades_projecte.get("marge_futur", ""),
            "marge_leq": dades_projecte.get("marge_leq", ""),
            "comptador_derivacions": dades_projecte.get("comptador_derivacions", 1),
            "te_clau_comptador": dades_projecte.get("te_clau_comptador", False),
            "te_regulador_entrada": dades_projecte.get("te_regulador_entrada", False),
            "te_regulador_sortida": dades_projecte.get("te_regulador_sortida", False),
            "passamurs": self._xarxa.passamurs,
            "comptadors_centralitzats": self._comptadors_centralitzats,
            "pcs_personalitzat": self._xarxa.pcs_personalitzat,
            "densitat_personalitzada": self._xarxa.densitat_personalitzada
        }

        arrel = self._xarxa.id_arrel
        if arrel in self._xarxa.nodes:
            node_arrel = self._xarxa.nodes[arrel]
            node_arrel.te_clau_comptador = info_guardar["te_clau_comptador"]
            node_arrel.te_regulador_entrada = info_guardar["te_regulador_entrada"]
            node_arrel.te_regulador_sortida = info_guardar["te_regulador_sortida"]

        dades = {
            "info": info_guardar,
            "nodes": {k: v.to_dict() for k, v in self._xarxa.nodes.items()},
            "trams": [t.to_dict() for t in self._xarxa.trams]
        }

        ruta_arxiu = ruta_directori / "dades_projecte.json"
        try:
            with open(ruta_arxiu, 'w', encoding='utf-8') as f:
                json.dump(dades, f, indent=4, ensure_ascii=False)
        except IOError as e:
            self.error.emit(f"No s'ha pogut escriure el fitxer: {e}")
            return False, f"Error d'escriptura: {e}", None

        self._netejar_marca_canvis()
        if not autosave:
            return True, f"Guardat correctament a:\n{ruta_directori}", ruta_directori
        else:
            return True, "", ruta_directori

    def carregar_projecte(self, ruta_arxiu: Path, clau_associada_id: Optional[str] = None) -> Optional[Dict[str, Any]]:
        if self._client_actual and self._projecte_actual and self.hi_ha_canvis_pendents():
            pass

        if not ruta_arxiu.exists():
            self.error.emit("La ruta del projecte no existeix.")
            return None

        try:
            with open(ruta_arxiu, 'r', encoding='utf-8') as f:
                dades = json.load(f)
        except FileNotFoundError:
            self.error.emit(f"No s'ha trobat el fitxer: {ruta_arxiu}")
            return None
        except json.JSONDecodeError as e:
            self.error.emit(f"Error de format JSON: {e}")
            return None

        info = dades.get("info", {})
        tipus = info.get("tipus_instalacio", "IRI")

        gas_id = info.get("gas_id", 1)
        gasos = self._db.obtenir_gasos()
        gas_sel = next((g for g in gasos if g[0] == gas_id), gasos[0])
        _, gas_nom, _, densitat, pressio, pcs_mj = gas_sel

        pressio_llegida = info.get("pressio_entrada")
        if pressio_llegida is None:
            pressio_llegida = info.get("pressio")
        if pressio_llegida is None:
            pressio_llegida = pressio
        try:
            pressio_final = float(pressio_llegida)
        except (TypeError, ValueError):
            pressio_final = 20.0

        pcs_pers = info.get("pcs_personalitzat")
        if pcs_pers is None:
            pcs_pers = float(pcs_mj) if pcs_mj is not None else 41.9

        dens_pers = info.get("densitat_personalitzada")
        if dens_pers is None:
            dens_pers = float(densitat) if densitat is not None else 0.6

        self._xarxa = XarxaGas(
            pcs_mj_m3=pcs_pers, densitat=dens_pers, tipus_inst=tipus,
            pressio_treball=pressio_final,
            dp_maxima_permesa=float(info.get("dp_max", 1.0)),
            marge_futur_pct=float(info.get("marge_futur", 0)),
            marge_leq_pct=float(info.get("marge_leq", 20))
        )

        self._xarxa.nodes = {k: Node.from_dict(v) for k, v in dades["nodes"].items()}
        self._xarxa.trams = [Tram.from_dict(t) for t in dades["trams"]]
        self._xarxa.passamurs = info.get("passamurs", [])
        self._xarxa.comptador_derivacions = info.get("comptador_derivacions", 1)
        self._comptadors_centralitzats = info.get("comptadors_centralitzats", False)
        self._xarxa.pcs_personalitzat = info.get("pcs_personalitzat")
        self._xarxa.densitat_personalitzada = info.get("densitat_personalitzada")

        # ---------- MIGRACIÓ PER A IRI: assegurar que hi ha un node aparell ----------
        if tipus == "IRI":
            comptador = self._xarxa.id_arrel
            te_aparell = False
            for tram in self._xarxa.trams:
                if tram.origen == comptador:
                    node_desti = self._xarxa.nodes.get(tram.desti)
                    if node_desti and node_desti.tipus == "aparell":
                        te_aparell = True
                        break
            if not te_aparell and comptador in self._xarxa.nodes:
                pot_clau = self._xarxa.nodes[comptador].potencia_kw
                if pot_clau <= 0:
                    pot_clau = 30.0
                nom_ap = self._xarxa.obtenir_proper_nom("Dem")
                node_ap = Node(nom_ap, "aparell", x=1, y=0, z=0, potencia_kw=pot_clau)
                self._xarxa.afegir_node(node_ap)
                self._xarxa.afegir_tram(Tram(comptador, nom_ap, 1.0))
                logger.info(f"Migració: afegit aparell per defecte a IRI {self._projecte_actual}")

        # ---------- MIGRACIÓ: IRC antic Clau_Edifici a Clau_Escomesa ----------
        if tipus == "IRC" and "Clau_Edifici" in self._xarxa.nodes and "Clau_Escomesa" not in self._xarxa.nodes:
            node_antic = self._xarxa.nodes.pop("Clau_Edifici")
            node_antic.nom = "Clau_Escomesa"
            self._xarxa.nodes["Clau_Escomesa"] = node_antic
            for tram in self._xarxa.trams:
                if tram.origen == "Clau_Edifici":
                    tram.origen = "Clau_Escomesa"
                if tram.desti == "Clau_Edifici":
                    tram.desti = "Clau_Escomesa"
            self._xarxa.id_arrel = "Clau_Escomesa"
            logger.info("Migració automàtica: node 'Clau_Edifici' reanomenat a 'Clau_Escomesa'")

        # Assegurar que el node arrel existeix
        if self._xarxa.id_arrel not in self._xarxa.nodes:
            self._xarxa.nodes[self._xarxa.id_arrel] = Node(self._xarxa.id_arrel, "origen", x=0, y=0, z=0)

        node_arrel = self._xarxa.nodes[self._xarxa.id_arrel]
        node_arrel.te_clau_comptador = info.get("te_clau_comptador", False)
        node_arrel.te_regulador_entrada = info.get("te_regulador_entrada", False)
        node_arrel.te_regulador_sortida = info.get("te_regulador_sortida", False)

        self._xarxa.netejar_passamurs_orfes()

        self.gas_actual_id = gas_id
        self.gas_actual_nom = gas_nom
        self.pressio_treball = pressio_final
        self.dp_max_permesa = float(info.get("dp_max", 1.0))
        self.marge_futur = float(info.get("marge_futur", 0))
        self.marge_leq = float(info.get("marge_leq", 20))
        self.tipus_instalacio = tipus

        # ---------- CREACIÓ DE NODES CLAU A LA IRC ----------
        if tipus == "IRC":
            for nom_visible, ruta_iri in self.llistar_projectes():
                if not nom_visible.startswith("IRI"):
                    continue
                try:
                    with open(ruta_iri, 'r', encoding='utf-8') as f:
                        data_iri = json.load(f)
                    comptador = data_iri.get("nodes", {}).get("Comptador", {})
                    clau_assoc = comptador.get("clau_associada_id")
                    if clau_assoc and clau_assoc not in self._xarxa.nodes:
                        node_clau = Node(clau_assoc, "abonat", x=0, y=0, z=0, potencia_kw=30.0)
                        node_clau.potencia_base_kw = 30.0
                        self._xarxa.afegir_node(node_clau)
                        logger.info(f"Node clau {clau_assoc} creat automàticament a la IRC")
                except Exception as e:
                    logger.error(f"Error processant IRI {ruta_iri}: {e}")

        # ---------- ACTUALITZACIÓ DE POTÈNCIES DE CLAUS ----------
        if tipus == "IRC":
            num, claus_act = self.actualitzar_potencies_claus_des_de_iris()
            if num > 0:
                logger.info(f"Actualització automàtica: {num} claus actualitzades ({', '.join(claus_act)})")

        self.recalcular_xarxa_complet()
        self._netejar_marca_canvis()

        self._client_actual = info.get("client", "")
        self._projecte_actual = info.get("projecte", "")
        self._dades_projecte_actual = info
        self._projecte_actual_guardat = True

        self.projecte_carregat.emit(info)
        return info

    # --- Esborrar projecte ---
    def esborrar_projecte(self, ruta_arxiu: Path) -> Tuple[bool, str]:
        if not ruta_arxiu or not ruta_arxiu.exists():
            return False, "El projecte no existeix."

        # Si el projecte a esborrar és el mateix que el que està carregat, el tanquem
        if self._client_actual and self._projecte_actual:
            ruta_actual = self._carpeta_projectes / self._safe_folder_name(self._client_actual) / self._safe_folder_name(self._projecte_actual) / "dades_projecte.json"
            if ruta_actual.resolve() == ruta_arxiu.resolve():
                self._xarxa = None
                self._client_actual = ""
                self._projecte_actual = ""
                self._dades_projecte_actual = {}
                self._projecte_actual_guardat = True
                self.inicialitzar_xarxa_buida(self.tipus_instalacio)

        carpeta_projecte = ruta_arxiu.parent
        carpeta_client = carpeta_projecte.parent

        try:
            # Eliminar la carpeta del projecte
            shutil.rmtree(carpeta_projecte)
            logger.info(f"Carpeta del projecte eliminada: {carpeta_projecte}")

            # Si la carpeta del client ha quedat buida, eliminar-la també
            if carpeta_client.exists() and not any(carpeta_client.iterdir()):
                shutil.rmtree(carpeta_client)
                logger.info(f"Carpeta del client buida eliminada: {carpeta_client}")

            return True, "Projecte eliminat correctament."
        except PermissionError as e:
            logger.error(f"Error de permisos en esborrar {carpeta_projecte}: {e}")
            return False, f"No tens permisos per esborrar la carpeta:\n{e}"
        except OSError as e:
            logger.error(f"Error del sistema en esborrar {carpeta_projecte}: {e}")
            return False, f"No s'ha pogut esborrar el projecte (OS error):\n{e}"
        except Exception as e:
            logger.error(f"Error inesperat en esborrar {carpeta_projecte}: {e}")
            return False, f"Error inesperat:\n{e}"

    # --- Llistar projectes ---
    def llistar_projectes(self) -> List[Tuple[str, Path]]:
        projectes = []
        if not self._carpeta_projectes.exists():
            return projectes
        for client_dir in self._carpeta_projectes.iterdir():
            if not client_dir.is_dir():
                continue
            for proj_dir in client_dir.iterdir():
                arxiu_dades = proj_dir / "dades_projecte.json"
                if not arxiu_dades.exists():
                    continue
                try:
                    with open(arxiu_dades, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    info = data.get("info", {})
                    tipus = info.get("tipus_instalacio", "?")
                    adreca = info.get("carrer", info.get("adreca", ""))
                    projecte_nom = info.get("projecte", proj_dir.name)
                    client_nom = info.get("client", client_dir.name)

                    clau_info = ""
                    if tipus == "IRI":
                        nodes = data.get("nodes", {})
                        comptador = nodes.get("Comptador", {})
                        clau_id = comptador.get("clau_associada_id", "")
                        if clau_id:
                            clau_info = f" [clau: {clau_id}]"

                    nom_visible = f"{tipus} - {client_nom} / {projecte_nom}"
                    if adreca:
                        nom_visible += f" ({adreca})"
                    nom_visible += clau_info
                    projectes.append((nom_visible, arxiu_dades))
                except Exception as e:
                    nom_visible = f"❓ {client_dir.name} / {proj_dir.name}"
                    projectes.append((nom_visible, arxiu_dades))
        return projectes

    # --- Associació IRC -> IRI ---
    def obtenir_claus_associables(self, ruta_irc: Optional[Path] = None) -> List[Dict[str, Any]]:
        claus = []
        if not self._carpeta_projectes.exists():
            return claus
        for client_dir in self._carpeta_projectes.iterdir():
            if not client_dir.is_dir():
                continue
            for proj_dir in client_dir.iterdir():
                json_file = proj_dir / "dades_projecte.json"
                if not json_file.exists():
                    continue
                if ruta_irc is not None and json_file != ruta_irc:
                    continue
                try:
                    with open(json_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    info = data.get("info", {})
                    if info.get("tipus_instalacio") != "IRC":
                        continue
                    nodes = data.get("nodes", {})
                    for nom_node, node_data in nodes.items():
                        if node_data.get("tipus") in ("clau", "clau_edifici"):
                            claus.append({
                                "client": info.get("client", client_dir.name),
                                "nom_clau": nom_node,
                                "potencia_kw": node_data.get("potencia_kw", 0.0),
                                "z": node_data.get("z", 0),
                                "ruta_irc": str(json_file)
                            })
                except Exception as e:
                    logger.error(f"Error llegint {json_file}: {e}")
                    continue
        return claus

    def obtenir_dades_irc_associada(self, clau_associada_id: str) -> Optional[Dict[str, Any]]:
        if not clau_associada_id:
            return None
        for client_dir in self._carpeta_projectes.iterdir():
            if not client_dir.is_dir():
                continue
            for proj_dir in client_dir.iterdir():
                json_file = proj_dir / "dades_projecte.json"
                if not json_file.exists():
                    continue
                try:
                    with open(json_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    info = data.get("info", {})
                    if info.get("tipus_instalacio") != "IRC":
                        continue
                    nodes = data.get("nodes", {})
                    for nom_node, node_data in nodes.items():
                        if nom_node == clau_associada_id and node_data.get("tipus") in ("clau", "clau_edifici"):
                            return {
                                "client_irc": info.get("client", ""),
                                "projecte_irc": info.get("projecte", ""),
                                "adreca_irc": info.get("carrer", info.get("adreca", "")),
                                "pressio_irc": info.get("pressio_entrada", info.get("pressio", "")),
                                "potencia_clau": node_data.get("potencia_kw", 0.0),
                                "z_clau": node_data.get("z", 0)
                            }
                except:
                    continue
        return None

    def actualitzar_gas_irc_des_de_iri(self, ruta_iri: Path, ruta_irc: Path) -> bool:
        try:
            with open(ruta_iri, 'r', encoding='utf-8') as f:
                data_iri = json.load(f)
            with open(ruta_irc, 'r', encoding='utf-8') as f:
                data_irc = json.load(f)
            info_iri = data_iri.get("info", {})
            info_irc = data_irc.get("info", {})
            pcs_iri = info_iri.get("pcs_personalitzat")
            dens_iri = info_iri.get("densitat_personalitzada")
            if pcs_iri is not None or dens_iri is not None:
                if pcs_iri is not None:
                    info_irc["pcs_personalitzat"] = pcs_iri
                if dens_iri is not None:
                    info_irc["densitat_personalitzada"] = dens_iri
                with open(ruta_irc, 'w', encoding='utf-8') as f:
                    json.dump(data_irc, f, indent=4, ensure_ascii=False)
                return True
        except Exception as e:
            logger.error(f"Error actualitzant gas de la IRC: {e}")
        return False

    def calcular_potencia_iri(self, ruta_iri: Path) -> float:
        try:
            with open(ruta_iri, 'r', encoding='utf-8') as f:
                data = json.load(f)
            nodes = data.get("nodes", {})
            potencia_total = 0.0
            for node_id, node_data in nodes.items():
                if node_data.get("tipus") == "aparell":
                    potencia_total += node_data.get("potencia_kw", 0.0)
            return max(potencia_total, 30.0)
        except Exception as e:
            logger.error(f"Error calculant potència de la IRI {ruta_iri}: {e}")
            return 30.0

    def crear_iri_des_de_clau(self, clau_info: Dict[str, Any], client: str, projecte: str) -> None:
        self.inicialitzar_xarxa_buida("IRI")
        if self._xarxa and "Comptador" in self._xarxa.nodes:
            node_arrel = self._xarxa.nodes["Comptador"]
            node_arrel.potencia_kw = clau_info.get("potencia_kw", 30.0)
            node_arrel.clau_associada_id = clau_info["nom_clau"]
            node_arrel.potencia_base_kw = node_arrel.potencia_kw

            nom_aparell = self._xarxa.obtenir_proper_nom("Dem")
            node_aparell = Node(nom_aparell, "aparell", x=1, y=0, z=0, potencia_kw=node_arrel.potencia_kw)
            self._xarxa.afegir_node(node_aparell)
            tram_principal = Tram("Comptador", nom_aparell, 1.0)
            self._xarxa.afegir_tram(tram_principal)

            nom_clau = clau_info["nom_clau"]
            if nom_clau not in self._xarxa.nodes:
                node_clau = Node(nom_clau, "clau", x=0, y=0, z=0, potencia_kw=node_arrel.potencia_kw)
                node_clau.clau_associada_id = nom_clau
                self._xarxa.afegir_node(node_clau)

        self._client_actual = client
        self._projecte_actual = projecte
        self._dades_projecte_actual = {
            "client": client,
            "projecte": projecte,
            "tipus_instalacio": "IRI",
            "gas_id": self.gas_actual_id,
            "pressio": self.pressio_treball,
            "dp_max": self.dp_max_permesa,
            "marge_futur": self.marge_futur,
            "marge_leq": self.marge_leq
        }
        self._projecte_actual_guardat = False
        self.guardar_projecte(self._dades_projecte_actual, autosave=False)

        for nom_visible, ruta_irc in self.llistar_projectes():
            if not nom_visible.startswith("IRC"):
                continue
            try:
                with open(ruta_irc, 'r', encoding='utf-8') as f:
                    data_irc = json.load(f)
                nodes_irc = data_irc.get("nodes", {})
                if clau_info["nom_clau"] in nodes_irc:
                    ruta_iri = self._carpeta_projectes / self._safe_folder_name(client) / self._safe_folder_name(projecte) / "dades_projecte.json"
                    self.actualitzar_gas_irc_des_de_iri(ruta_iri, ruta_irc)
                    break
            except:
                continue

        self.recalcular_xarxa_complet()
        self.projecte_carregat.emit(self._dades_projecte_actual)

    def actualitzar_potencies_claus_des_de_iris(self) -> Tuple[int, List[str]]:
        print("=== ACTUALITZANT POTÈNCIES DE CLAUS ===")
        if self.tipus_instalacio != "IRC" or not self._xarxa:
            print("No és IRC o xarxa buida")
            return 0, []
        claus = {nom: node for nom, node in self._xarxa.nodes.items() if node.tipus == "abonat"}
        print(f"Claus a la IRC: {list(claus.keys())}")
        if not claus:
            return 0, []
        actualitzades = []
        for client_dir in self._carpeta_projectes.iterdir():
            if not client_dir.is_dir():
                continue
            for proj_dir in client_dir.iterdir():
                json_file = proj_dir / "dades_projecte.json"
                if not json_file.exists():
                    continue
                try:
                    with open(json_file, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                    info = data.get("info", {})
                    tipus = info.get("tipus_instalacio", "")
                    if tipus != "IRI":
                        continue
                    comptador = data.get("nodes", {}).get("Comptador", {})
                    clau_assoc = comptador.get("clau_associada_id")
                    print(f"Examinant IRI: {proj_dir.name} -> clau_assoc={clau_assoc}")
                    if clau_assoc and clau_assoc in claus:
                        potencia_total = 0.0
                        for node_id, node_data in data.get("nodes", {}).items():
                            if node_data.get("tipus") == "aparell":
                                pot = node_data.get("potencia_kw", 0.0)
                                potencia_total += pot
                                print(f"    Aparell {node_id}: {pot} kW")
                        potencia_total *= 1.10
                        print(f"  Potència total (amb marge) = {potencia_total} kW")
                        if self._xarxa.actualitzar_potencia_clau(clau_assoc, potencia_total):
                            actualitzades.append(clau_assoc)
                            print(f"  Clau {clau_assoc} actualitzada")
                except Exception as e:
                    print(f"Error llegint {json_file}: {e}")
        if actualitzades:
            print("Forçant recàlcul complet de la IRC...")
            self.recalcular_xarxa_complet()
            self.xarxa_actualitzada.emit()
        else:
            print("No s'ha actualitzat cap clau. Comprova que les IRI tenen clau_associada_id i que coincideixen amb les claus de la IRC.")
        print(f"Actualitzades: {actualitzades}")
        return len(actualitzades), actualitzades

    # --- Mètodes auxiliars per a la vista ---
    def obtenir_origens_per_desplegable(self) -> List[str]:
        if not self._xarxa or not self._xarxa.nodes:
            return [self.tipus_instalacio]
        if self.tipus_instalacio == "IRI":
            return [nom for nom, node in self._xarxa.nodes.items() if node.tipus != "aparell"]
        else:
            return [nom for nom, node in self._xarxa.nodes.items() if node.tipus not in ["aparell", "abonat"]]

    def obtenir_trams_per_desplegable(self) -> List[str]:
        if not self._xarxa:
            return []
        return [f"{t.origen} → {t.desti}" for t in self._xarxa.trams]

    def obtenir_dades_xarxa(self) -> Tuple[Dict[str, Node], List[Tram]]:
        if not self._xarxa:
            return {}, []
        return self._xarxa.nodes, self._xarxa.trams

    def obtenir_longitud_tram(self, tram_key: str) -> Optional[float]:
        if not self._xarxa:
            return None
        try:
            origen, desti = tram_key.split(" → ")
            for t in self._xarxa.trams:
                if t.origen == origen and t.desti == desti:
                    return t.longitud
        except:
            pass
        return None

    def generar_svg_isometric(self, info_proj: Dict[str, Any]) -> str:
        if not self._xarxa:
            return ""
        info_proj['tipus_instalacio'] = self.tipus_instalacio
        info_proj['passamurs'] = self._xarxa.passamurs
        return generar_svg_isometric(self._xarxa, info_proj)

    # --- Passamurs ---
    @property
    def passamurs(self) -> List[Dict[str, Any]]:
        return self._xarxa.passamurs if self._xarxa else []

    def afegir_passamur(self, origen: str, desti: str, distancia: float, llargada: float, nom: str) -> None:
        self.guardar_snapshot_per_undo()
        if self._xarxa:
            self._xarxa.afegir_passamur(origen, desti, distancia, llargada, nom)
            self._marcar_canvis()
            self.recalcular_xarxa_complet()

    def eliminar_passamur(self, index: int) -> None:
        self.guardar_snapshot_per_undo()
        if self._xarxa:
            self._xarxa.eliminar_passamur(index)
            self._marcar_canvis()
            self.xarxa_actualitzada.emit()

    def actualitzar_passamur(self, index: int, data: Dict[str, Any]) -> None:
        self.guardar_snapshot_per_undo()
        if self._xarxa:
            self._xarxa.actualitzar_passamur(index, data)
            self._marcar_canvis()
            self.recalcular_xarxa_complet()

    # --- Base de dades ---
    def obtenir_gasos(self) -> List[Tuple]:
        return self._db.obtenir_gasos()

    def obtenir_aparells(self) -> List[Tuple]:
        return self._db.obtenir_aparells()

    def afegir_aparell(self, nom: str, tipus: str, pot: float, hores_dia: float = 0.0) -> None:
        self._db.afegir_aparell(nom, tipus, pot, hores_dia)
        self.dades_db_actualitzades.emit()

    def eliminar_aparell(self, id_ap: int) -> None:
        self._db.eliminar_aparell(id_ap)
        self.dades_db_actualitzades.emit()

    def obtenir_cataleg_elements(self) -> List[Tuple]:
        return self._db.obtenir_cataleg_elements()

    def afegir_element_cataleg(self, nom: str, cat: str, desc: str) -> None:
        self._db.afegir_element_cataleg(nom, cat, desc)
        self.dades_db_actualitzades.emit()

    def eliminar_element_cataleg(self, id_el: int) -> None:
        self._db.eliminar_element_cataleg(id_el)
        self.dades_db_actualitzades.emit()

    def obtenir_pressio_treball(self) -> float:
        return self.pressio_treball

    def obtenir_pressio_per_gas(self, gas_id: int) -> float:
        return self._db.obtenir_pressio_per_gas(gas_id)

    # --- Control de canvis no desats ---
    def _calcular_hash_estat(self) -> str:
        if not self._xarxa:
            return ""
        try:
            estat = {
                "nodes": {k: v.to_dict() for k, v in self._xarxa.nodes.items()},
                "trams": [t.to_dict() for t in self._xarxa.trams],
                "params": (self.pressio_treball, self.dp_max_permesa, self.marge_futur, self.marge_leq),
                "passamurs": self._xarxa.passamurs
            }
            return hashlib.md5(json.dumps(estat, sort_keys=True, default=str).encode()).hexdigest()
        except Exception:
            return ""

    def hi_ha_canvis_pendents(self) -> bool:
        if not self._ultim_hash_guardat:
            return True
        return self._calcular_hash_estat() != self._ultim_hash_guardat

    def _marcar_canvis(self) -> None:
        self._projecte_actual_guardat = False

    def _netejar_marca_canvis(self) -> None:
        self._ultim_hash_guardat = self._calcular_hash_estat()
        self._projecte_actual_guardat = True

    # ============= UNDO / REDO =============

    def guardar_snapshot_per_undo(self) -> None:
        """Guarda l'estat actual de la xarxa per poder desfer despres."""
        self._undo_manager.save_snapshot(self._xarxa)

    def desfer(self) -> bool:
        """Desfa l'ultima accio."""
        snapshot = self._undo_manager.undo(self._xarxa)
        if snapshot is not None:
            self._xarxa = snapshot
            self.recalcular_xarxa_complet()
            self._marcar_canvis()
            self.xarxa_actualitzada.emit()
            return True
        return False

    def refer(self) -> bool:
        """Refa l'ultima accio desfeta."""
        snapshot = self._undo_manager.redo(self._xarxa)
        if snapshot is not None:
            self._xarxa = snapshot
            self.recalcular_xarxa_complet()
            self._marcar_canvis()
            self.xarxa_actualitzada.emit()
            return True
        return False

    def pot_desfer(self) -> bool:
        return self._undo_manager.can_undo()

    def pot_refer(self) -> bool:
        return self._undo_manager.can_redo()

    def obtenir_ruta_projecte_actual(self) -> Optional[Path]:
        if not self._client_actual or not self._projecte_actual:
            return None
        return self._carpeta_projectes / self._safe_folder_name(self._client_actual) / self._safe_folder_name(self._projecte_actual) / "dades_projecte.json"
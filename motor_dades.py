# motor_dades.py (part 1/2)
"""Mòdul de dades i càlculs hidràulics per a xarxes de gas.

Conté les classes Node, Tram, BaseDades (accés SQLite) i CalculadorHidraulic.
Refactoritzat per a complir amb R01 (type hints, docstrings) i unificar càlculs.
"""

import sqlite3
import math
import logging
from typing import List, Dict, Optional, Any, Tuple, Union

logger = logging.getLogger(__name__)


class Node:
    """Representa un node de la xarxa (origen, colze, aparell, etc.)."""
    
    def __init__(
        self,
        nom: str = "",
        tipus: str = "",
        cota_z: float = 0.0,
        x: float = 0.0,
        y: float = 0.0,
        z: float = 0.0,
        element: str = "Cap",
        te_clau_comptador: bool = False,
        te_regulador_entrada: bool = False,
        te_regulador_sortida: bool = False,
        potencia_kw: float = 0.0
    ) -> None:
        """Inicialitza un node.
        
        Args:
            nom: Identificador únic del node.
            tipus: Tipus de node ('origen', 'colze', 'derivacio', 'aparell', 'abonat', etc.)
            cota_z: Cota altimètrica (per compatibilitat, millor usar 'z').
            x, y, z: Coordenades 3D en cm.
            element: Descripció de l'element instal·lat.
            te_clau_comptador: Indica si té clau de tall.
            te_regulador_entrada: Indica si té regulador d'entrada.
            te_regulador_sortida: Indica si té regulador de sortida.
            potencia_kw: Potència assignada (per a aparells o habitatges).
        """
        self.nom = nom
        self.tipus = tipus
        self.cota_z = cota_z
        self.x = x
        self.y = y
        self.z = z
        self.element = element
        self.potencia_kw = float(potencia_kw)
        self.te_clau_comptador = te_clau_comptador
        self.te_regulador_entrada = te_regulador_entrada
        self.te_regulador_sortida = te_regulador_sortida

    def to_dict(self) -> Dict[str, Any]:
        """Converteix el node a un diccionari per a serialització JSON."""
        return {
            'nom': self.nom,
            'tipus': self.tipus,
            'cota_z': self.cota_z,
            'x': self.x,
            'y': self.y,
            'z': self.z,
            'element': self.element,
            'potencia_kw': self.potencia_kw,
            'te_clau_comptador': self.te_clau_comptador,
            'te_regulador_entrada': self.te_regulador_entrada,
            'te_regulador_sortida': self.te_regulador_sortida,
        }


class Tram:
    """Representa un tram de canonada entre dos nodes."""
    
    def __init__(
        self,
        origen: str,
        desti: str,
        longitud: float,
        diam_comercial: str = "",
        id_tram: Optional[str] = None,
        accessoris: Optional[List[Dict[str, Any]]] = None,
        potencia_kw: float = 0.0,
        cabal_m3h: float = 0.0,
        perdua_pa: float = 0.0,
        vel_ms: float = 0.0,
        diam_int: float = 0.0,
        longitud_eq: Optional[float] = None,
        diam_teoric: float = 0.0,
        dp_tram: float = 0.0,
        dp_acumulada: float = 0.0
    ) -> None:
        """Inicialitza un tram.
        
        Args:
            origen: Nom del node origen.
            desti: Nom del node destí.
            longitud: Longitud real del tram en metres.
            diam_comercial: Diàmetre comercial seleccionat.
            id_tram: Identificador únic (per defecte f"{origen}_{desti}_{longitud}").
            accessoris: Llista de diccionaris amb accessoris assignats.
            potencia_kw: Potència que circula pel tram (kW).
            cabal_m3h: Cabal en m³/h.
            perdua_pa: Pèrdua de càrrega en Pa (obsolet, usar dp_tram).
            vel_ms: Velocitat del gas en m/s.
            diam_int: Diàmetre interior real en mm.
            longitud_eq: Longitud equivalent (amb marges) en metres.
            diam_teoric: Diàmetre teòric calculat en mm.
            dp_tram: Pèrdua de càrrega del tram en mbar.
            dp_acumulada: Pèrdua acumulada des de l'arrel en mbar.
        """
        self.origen = origen
        self.desti = desti
        self.longitud = float(longitud)
        self.diam_comercial = diam_comercial
        self.id_tram = id_tram or f"{origen}_{desti}_{longitud}"
        self.accessoris = accessoris if accessoris is not None else []
        self.potencia_kw = float(potencia_kw)
        self.cabal_m3h = float(cabal_m3h)
        self.perdua_pa = float(perdua_pa)
        self.vel_ms = float(vel_ms)
        self.diam_int = float(diam_int)
        self.longitud_eq = float(longitud_eq) if longitud_eq is not None else float(longitud)
        self.diam_teoric = float(diam_teoric)
        self.dp_tram = float(dp_tram)
        self.dp_acumulada = float(dp_acumulada)

    def to_dict(self) -> Dict[str, Any]:
        """Converteix el tram a un diccionari per a serialització JSON."""
        return {
            'origen': self.origen,
            'desti': self.desti,
            'longitud': self.longitud,
            'diam_comercial': self.diam_comercial,
            'id_tram': self.id_tram,
            'accessoris': self.accessoris,
            'potencia_kw': self.potencia_kw,
            'cabal_m3h': self.cabal_m3h,
            'perdua_pa': self.perdua_pa,
            'vel_ms': self.vel_ms,
            'diam_int': self.diam_int,
            'longitud_eq': self.longitud_eq,
            'diam_teoric': self.diam_teoric,
            'dp_tram': self.dp_tram,
            'dp_acumulada': self.dp_acumulada,
        }


class BaseDades:
    """Gestor de la base de dades SQLite per a gasos, aparells i catàlegs."""
    
    def __init__(self, db_name: str = "gas_canonades.db") -> None:
        """Inicialitza la connexió i crea les taules si no existeixen."""
        self.conn = sqlite3.connect(db_name)
        self._crear_taules()
        self._inserir_dades_base()

    def _crear_taules(self) -> None:
        """Crea les taules necessàries si no existeixen."""
        c = self.conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS gasos 
                     (id INTEGER PRIMARY KEY, nom TEXT, pcs REAL, densitat REAL, pressio_mbar REAL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS aparells (
                     id INTEGER PRIMARY KEY, nom TEXT, tipus TEXT, potencia_kw REAL,
                     fabricant TEXT DEFAULT '', model_exacte TEXT DEFAULT '',
                     pressio_nom_mbar REAL DEFAULT 20.0, pressio_min_mbar REAL DEFAULT 17.0,
                     pressio_max_mbar REAL DEFAULT 25.0, cabal_max_m3h REAL DEFAULT 0.0,
                     observacions TEXT DEFAULT '')''')
        c.execute('''CREATE TABLE IF NOT EXISTS projectes 
                     (id INTEGER PRIMARY KEY, client TEXT, adreca TEXT, gas_id INTEGER, pressio_treball REAL)''')
        c.execute('''CREATE TABLE IF NOT EXISTS cataleg_elements (
                     id INTEGER PRIMARY KEY, nom TEXT, categoria TEXT, descripcio TEXT,
                     fabricant TEXT DEFAULT '', model TEXT DEFAULT '', observacions TEXT DEFAULT '')''')
        self.conn.commit()

    def _inserir_dades_base(self) -> None:
        """Insereix dades inicials si les taules estan buides."""
        c = self.conn.cursor()
        c.execute("SELECT COUNT(*) FROM gasos")
        if c.fetchone()[0] == 0:
            c.executemany("INSERT INTO gasos (nom, pcs, densitat, pressio_mbar) VALUES (?,?,?,?)", [
                ('Gas Natural', 11.63, 0.6, 20.0),
                ('Butà', 32.22, 2.0, 36.0),
                ('Propà', 27.78, 1.6, 29.0)
            ])
        c.execute("SELECT COUNT(*) FROM aparells")
        if c.fetchone()[0] == 0:
            aparells_reals = [
                ('Saunier Duval ThemaCondens F 25', 'caldera', 25.0),
                ('Junkers Cerapur Comfort 24', 'caldera', 24.0),
                ('Baxi (Roca) Victoria Condens 24', 'caldera', 24.0),
                ('Placa Gas Balay 4 Focs', 'cuina', 7.5),
                ('Junkers Hydronext 15L', 'escalfador', 26.8)
            ]
            c.executemany("INSERT INTO aparells (nom, tipus, potencia_kw) VALUES (?,?,?)", aparells_reals)
        c.execute("SELECT COUNT(*) FROM cataleg_elements")
        if c.fetchone()[0] == 0:
            elements_instalacio = [
                ('Connexió a xarxa (Escomesa)', 'origen', 'Connexió xarxa distribució'),
                ('Bateria d\'ampolles', 'origen', 'Conjunt bombones'),
                ('Regulador 2a etapa', 'regulacio', 'Regulador d\'abonat'),
                ('Comptador de gas', 'regulacio', 'Equip de mesura'),
                ('Clau d\'Abonat (C.A.)', 'valvula', 'Tall habitatge'),
                ('Clau d\'Edifici (C.E.)', 'valvula', 'Tall general edifici'),
                ('Presa de pressió (P.T.)', 'accessori', 'Proves d\'estanquitat'),
                ('Passamurs', 'accessori', 'Protecció per travessar parets')
            ]
            c.executemany("INSERT INTO cataleg_elements (nom, categoria, descripcio) VALUES (?,?,?)", elements_instalacio)
        self.conn.commit()

    # --- Mètodes de consulta i modificació ---
    def obtenir_gasos(self) -> List[Tuple]:
        """Retorna tots els gasos com a llista de tuples (id, nom, pcs, densitat, pressio_mbar)."""
        return self.conn.cursor().execute(
            "SELECT id, nom, pcs, densitat, pressio_mbar FROM gasos"
        ).fetchall()

    def obtenir_aparells(self) -> List[Tuple]:
        """Retorna tots els aparells com a (id, nom, tipus, potencia_kw)."""
        return self.conn.cursor().execute(
            "SELECT id, nom, tipus, potencia_kw FROM aparells ORDER BY tipus, nom"
        ).fetchall()

    def afegir_aparell(self, nom: str, tipus: str, potencia: float) -> None:
        """Afegeix un nou aparell a la base de dades."""
        self.conn.cursor().execute(
            "INSERT INTO aparells (nom, tipus, potencia_kw) VALUES (?,?,?)",
            (nom, tipus, potencia)
        )
        self.conn.commit()

    def eliminar_aparell(self, id_ap: int) -> None:
        """Elimina l'aparell amb l'ID especificat."""
        self.conn.cursor().execute("DELETE FROM aparells WHERE id=?", (id_ap,))
        self.conn.commit()

    def obtenir_cataleg_elements(self) -> List[Tuple]:
        """Retorna el catàleg d'elements com a (id, nom, categoria, descripcio)."""
        return self.conn.cursor().execute(
            "SELECT id, nom, categoria, descripcio FROM cataleg_elements ORDER BY categoria, nom"
        ).fetchall()

    def afegir_element_cataleg(self, nom: str, cat: str, desc: str) -> None:
        """Afegeix un element al catàleg."""
        self.conn.cursor().execute(
            "INSERT INTO cataleg_elements (nom, categoria, descripcio) VALUES (?,?,?)",
            (nom, cat, desc)
        )
        self.conn.commit()

    def eliminar_element_cataleg(self, id_el: int) -> None:
        """Elimina un element del catàleg per ID."""
        self.conn.cursor().execute("DELETE FROM cataleg_elements WHERE id=?", (id_el,))
        self.conn.commit()
# motor_dades.py (part 2/2) – Continuació del mateix fitxer

# ============================================================================
# Classe unificada per als càlculs hidràulics
# ============================================================================

class CalculadorHidraulic:
    """Càlculs de dimensionament de canonades de gas segons UNE 60670-1.
    
    Aquesta classe unifica la lògica que abans estava duplicada entre
    CalculadorGas i XarxaGas.calcular_tram.
    """
    
    # Llista de materials comercials (nom, diàmetre interior en mm)
    MATERIALS: List[Tuple[str, float]] = [
        ("Coure 15x1 (13 int)", 13.0),
        ("Coure 18x1 (16 int)", 16.0),
        ("Coure 22x1.1 (19.8 int)", 19.8),
        ("Coure 28x1.5 (25 int)", 25.0),
        ("Coure 35x1.5 (32 int)", 32.0),
        ("Coure 42x1.5 (39 int)", 39.0),
        ("Coure 54x1.5 (51 int)", 51.0),
        ("Acero DN25 (28 int)", 28.0),
        ("Acero DN32 (36 int)", 36.0),
        ("Acero DN40 (42 int)", 42.0)
    ]
    
    @classmethod
    def calcular_tram(
        cls,
        potencia_kw: float,
        longitud: float,
        dp_limit_mbar: float,
        pcs: float,
        densitat: float,
        pressio_treball_mbar: float
    ) -> Tuple[float, float, str, float, float]:
        """Calcula el diàmetre, pèrdua i cabal per a un tram.
        
        Args:
            potencia_kw: Potència que circula pel tram (kW).
            longitud: Longitud real del tram (m).
            dp_limit_mbar: Límit de pèrdua de càrrega disponible per al tram (mbar).
            pcs: Poder calorífic superior del gas (kWh/m³).
            densitat: Densitat relativa del gas (respecte a l'aire).
            pressio_treball_mbar: Pressió de treball en mbar.
        
        Returns:
            Tupla amb (cabal_m3h, diam_int_mm, nom_tub_comercial, dp_real_mbar, diam_teoric_mm)
        """
        if potencia_kw <= 0 or longitud <= 0:
            return 0.0, 0.0, "-", 0.0, 0.0
        
        cabal = potencia_kw / pcs if pcs > 0 else 0.0
        pressio_bar = pressio_treball_mbar / 1000.0
        d_teoric = 0.0
        
        # Càlcul del diàmetre teòric segons règim de pressió
        if pressio_treball_mbar <= 50:  # Baixa pressió
            numerador = 48600 * densitat * longitud * pow(cabal, 1.82)
            if dp_limit_mbar > 0:
                d_teoric = pow(numerador / dp_limit_mbar, 1 / 4.82)
        else:  # Mitjana pressió
            p1_abs = pressio_bar + 1.01325
            p2_abs_min = p1_abs - (dp_limit_mbar / 1000.0)
            numerador = 48600 * densitat * longitud * pow(cabal, 1.82)
            den_p = pow(p1_abs, 2) - pow(p2_abs_min, 2)
            if den_p > 0:
                d_teoric = pow(numerador / den_p, 1 / 4.82)
        
        # Selecció del diàmetre comercial
        tub_escollit = ("Massa Gran", 999.0)
        dp_real = 0.0
        for nom, d_int in cls.MATERIALS:
            if d_int >= d_teoric:
                tub_escollit = (nom, d_int)
                if pressio_treball_mbar <= 50:
                    numerador = 48600 * densitat * longitud * pow(cabal, 1.82)
                    dp_real = numerador / pow(d_int, 4.82)
                else:
                    p1_abs = pressio_bar + 1.01325
                    numerador = 48600 * densitat * longitud * pow(cabal, 1.82)
                    terme_dreta = numerador / pow(d_int, 4.82)
                    p2_quadrat = pow(p1_abs, 2) - terme_dreta
                    if p2_quadrat > 0:
                        dp_real = (p1_abs - math.sqrt(p2_quadrat)) * 1000.0
                break
        
        return cabal, tub_escollit[1], tub_escollit[0], dp_real, d_teoric
    
    @classmethod
    def factor_simultaneitat_irc(cls, num_habitatges: int) -> float:
        """Retorna el factor de simultaneïtat per a instal·lacions comunitàries (IRC).
        
        Basat en UNE 60670-1.
        
        Args:
            num_habitatges: Nombre d'habitatges a la instal·lació.
        
        Returns:
            Factor entre 0.5 i 1.0.
        """
        if num_habitatges <= 1:
            return 1.0
        if num_habitatges <= 5:
            return 0.8
        if num_habitatges <= 10:
            return 0.7
        if num_habitatges <= 20:
            return 0.6
        return 0.5


# ============================================================================
# (Opcional) Si cal afegir algun mètode que faltava a BaseDades
# ============================================================================

# (Ja estan tots els mètodes a la part 1; no cal afegir res més)
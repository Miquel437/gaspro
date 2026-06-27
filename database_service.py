"""Servei de persistència per a la base de dades SQLite de GasPro.
Ara suporta PCS en MJ/m³, densitat absoluta (kg/m³) i catàleg d'armaris de centralització.
"""

import sqlite3
import json
import logging
from typing import List, Tuple, Dict, Any, Optional
from pathlib import Path

from config import DATABASE_PATH, DEFAULT_PROJECTS_DIR

logger = logging.getLogger(__name__)


class DatabaseService:
    def __init__(self, db_path: Optional[Path] = None) -> None:
        self.db_path = db_path or DATABASE_PATH
        self._conn: Optional[sqlite3.Connection] = None
        self._init_db()
    
    def _get_connection(self) -> sqlite3.Connection:
        if self._conn is None:
            self._conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            self._conn.row_factory = sqlite3.Row
        return self._conn
    
    def get_connection(self) -> sqlite3.Connection:
        """Retorna la connexió activa a la base de dades."""
        return self._get_connection()
    
    def close(self) -> None:
        if self._conn:
            self._conn.close()
            self._conn = None
    
    def _init_db(self) -> None:
        conn = self._get_connection()
        c = conn.cursor()
        c.execute('''CREATE TABLE IF NOT EXISTS gasos 
                     (id INTEGER PRIMARY KEY, nom TEXT, pcs REAL, densitat REAL, pressio_mbar REAL,
                      pcs_mj_m3 REAL, densitat_kg_m3 REAL)''')
        try:
            c.execute("ALTER TABLE gasos ADD COLUMN pcs_mj_m3 REAL")
        except sqlite3.OperationalError:
            pass
        try:
            c.execute("ALTER TABLE gasos ADD COLUMN densitat_kg_m3 REAL")
        except sqlite3.OperationalError:
            pass
        
        c.execute('''CREATE TABLE IF NOT EXISTS aparells (
                     id INTEGER PRIMARY KEY, nom TEXT, tipus TEXT, potencia_kw REAL,
                     hores_dia REAL DEFAULT 0.0,
                     fabricant TEXT DEFAULT '', model_exacte TEXT DEFAULT '',
                     pressio_nom_mbar REAL DEFAULT 20.0, pressio_min_mbar REAL DEFAULT 17.0,
                     pressio_max_mbar REAL DEFAULT 25.0, cabal_max_m3h REAL DEFAULT 0.0,
                     observacions TEXT DEFAULT '')''')
        c.execute('''CREATE TABLE IF NOT EXISTS projectes (
                     id INTEGER PRIMARY KEY, client TEXT, adreca TEXT, gas_id INTEGER, pressio_treball REAL,
                     dades_json TEXT, clau_associada TEXT)''')
        c.execute('''CREATE TABLE IF NOT EXISTS cataleg_elements (
                     id INTEGER PRIMARY KEY, nom TEXT, categoria TEXT, descripcio TEXT,
                     fabricant TEXT DEFAULT '', model TEXT DEFAULT '', observacions TEXT DEFAULT '')''')
        
        # Taula per a armaris de centralització de comptadors
        c.execute('''CREATE TABLE IF NOT EXISTS armaris_centralitzacio (
            id INTEGER PRIMARY KEY,
            model TEXT,
            num_comptadors_min INTEGER,
            num_comptadors_max INTEGER,
            amplada_mm INTEGER,
            alcada_mm INTEGER,
            fondaria_mm INTEGER,
            referencia TEXT,
            disposicio TEXT,
            notes TEXT
        )''')
        
        self._inserir_dades_base(c)
        self._inserir_armaris_centralitzacio(c)
        # Migracio: afegir hores_dia si no existeix
        try:
            conn.execute("ALTER TABLE aparells ADD COLUMN hores_dia REAL DEFAULT 0.0")
        except:
            pass  # Ja existeix
        conn.commit()
    
    def _inserir_dades_base(self, cursor: sqlite3.Cursor) -> None:
        cursor.execute("SELECT COUNT(*) FROM gasos")
        if cursor.fetchone()[0] == 0:
            cursor.executemany("INSERT INTO gasos (nom, pcs, densitat, pressio_mbar, pcs_mj_m3, densitat_kg_m3) VALUES (?,?,?,?,?,?)", [
                ('Gas Natural', 11.63, 0.6, 20.0, 41.9, 0.735),
                ('Butà', 32.22, 2.0, 36.0, 116.0, 2.5),
                ('Propà', 27.78, 1.6, 29.0, 100.0, 2.0)
            ])
        else:
            cursor.execute("UPDATE gasos SET pcs_mj_m3 = pcs * 3.6 WHERE pcs_mj_m3 IS NULL")
            cursor.execute("UPDATE gasos SET densitat_kg_m3 = densitat * 1.225 WHERE densitat_kg_m3 IS NULL")
        
        cursor.execute("SELECT COUNT(*) FROM aparells")
        if cursor.fetchone()[0] == 0:
            aparells_reals = [
                ('Saunier Duval ThemaCondens F 25', 'caldera', 25.0),
                ('Junkers Cerapur Comfort 24', 'caldera', 24.0),
                ('Baxi (Roca) Victoria Condens 24', 'caldera', 24.0),
                ('Placa Gas Balay 4 Focs', 'cuina', 7.5),
                ('Junkers Hydronext 15L', 'escalfador', 26.8)
            ]
            cursor.executemany("INSERT INTO aparells (nom, tipus, potencia_kw) VALUES (?,?,?)", aparells_reals)
        
        cursor.execute("SELECT COUNT(*) FROM cataleg_elements")
        if cursor.fetchone()[0] == 0:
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
            cursor.executemany("INSERT INTO cataleg_elements (nom, categoria, descripcio) VALUES (?,?,?)", elements_instalacio)
    
    def _inserir_armaris_centralitzacio(self, cursor: sqlite3.Cursor) -> None:
        cursor.execute("SELECT COUNT(*) FROM armaris_centralitzacio")
        if cursor.fetchone()[0] == 0:
            cursor.executemany("""INSERT INTO armaris_centralitzacio 
                (model, num_comptadors_min, num_comptadors_max, amplada_mm, alcada_mm, fondaria_mm, referencia, disposicio, notes)
                VALUES (?,?,?,?,?,?,?,?,?)""", [
                ('A6', 1, 1, 536, 520, 230, 'AR006A11MV11A', 'vertical', '1 comptador G4 amb regulador'),
                ('A10', 2, 2, 578, 698, 240, 'AR10BA11MV11A', 'vertical', '2 comptadors G4'),
                ('A10-U', 1, 1, 578, 698, 240, 'AR010A11MV11A', 'vertical', '1 comptador G6'),
                ('A25', 1, 1, 485, 350, 195, 'AR025A11MM10A', 'horitzontal', 'versió compacta sense regulador?'),
                ('A50', 1, 1, 485, 350, 195, 'AR050A11MM10A', 'horitzontal', 'versió compacta'),
                ('A100', 3, 3, 578, 698, 240, 'AR100A11MM10A', 'vertical', '3 comptadors Ac 3'),
            ])
    
    # --- Gasos ---
    def obtenir_gasos(self) -> List[Tuple]:
        conn = self._get_connection()
        return conn.execute("SELECT id, nom, pcs, densitat, pressio_mbar, pcs_mj_m3 FROM gasos").fetchall()
    
    def obtenir_pressio_per_gas(self, gas_id: int) -> float:
        conn = self._get_connection()
        row = conn.execute("SELECT pressio_mbar FROM gasos WHERE id=?", (gas_id,)).fetchone()
        return row[0] if row else 20.0
    
    def obtenir_pcs_mj_m3(self, gas_id: int) -> float:
        conn = self._get_connection()
        row = conn.execute("SELECT pcs_mj_m3 FROM gasos WHERE id=?", (gas_id,)).fetchone()
        return row[0] if row else 0.0
    
    def obtenir_densitat_kg_m3(self, gas_id: int) -> float:
        conn = self._get_connection()
        row = conn.execute("SELECT densitat_kg_m3 FROM gasos WHERE id=?", (gas_id,)).fetchone()
        return row[0] if row else 0.0
    
    # --- Aparells ---
    def obtenir_aparells(self) -> List[Tuple]:
        conn = self._get_connection()
        return conn.execute(
            "SELECT id, nom, tipus, potencia_kw, hores_dia FROM aparells ORDER BY tipus, nom"
        ).fetchall()
    
    def afegir_aparell(self, nom: str, tipus: str, potencia: float, hores_dia: float = 0.0) -> None:
        conn = self._get_connection()
        conn.execute(
            "INSERT INTO aparells (nom, tipus, potencia_kw, hores_dia) VALUES (?,?,?,?)",
            (nom, tipus, potencia, hores_dia)
        )
        conn.commit()
    
    def eliminar_aparell(self, id_ap: int) -> None:
        conn = self._get_connection()
        conn.execute("DELETE FROM aparells WHERE id=?", (id_ap,))
        conn.commit()
    
    # --- Catàleg d'elements ---
    def obtenir_cataleg_elements(self) -> List[Tuple]:
        conn = self._get_connection()
        return conn.execute(
            "SELECT id, nom, categoria, descripcio FROM cataleg_elements ORDER BY categoria, nom"
        ).fetchall()
    
    def afegir_element_cataleg(self, nom: str, cat: str, desc: str) -> None:
        conn = self._get_connection()
        conn.execute(
            "INSERT INTO cataleg_elements (nom, categoria, descripcio) VALUES (?,?,?)",
            (nom, cat, desc)
        )
        conn.commit()
    
    def eliminar_element_cataleg(self, id_el: int) -> None:
        conn = self._get_connection()
        conn.execute("DELETE FROM cataleg_elements WHERE id=?", (id_el,))
        conn.commit()
    
    # --- Projectes ---
    def guardar_projecte_json(self, client: str, projecte: str, dades: Dict[str, Any], clau_associada: Optional[str] = None) -> None:
        conn = self._get_connection()
        conn.execute(
            "INSERT OR REPLACE INTO projectes (client, adreca, gas_id, pressio_treball, dades_json, clau_associada) VALUES (?,?,?,?,?,?)",
            (client, dades.get('adreca', ''), dades.get('gas_id', 1), dades.get('pressio', 20.0), json.dumps(dades), clau_associada)
        )
        conn.commit()
    
    def carregar_projecte_json(self, client: str) -> Optional[Dict[str, Any]]:
        conn = self._get_connection()
        row = conn.execute("SELECT dades_json, clau_associada FROM projectes WHERE client=?", (client,)).fetchone()
        if row:
            return json.loads(row[0])
        return None
    
    # --- Mètodes per a l'editor de catàlegs ---
    def obtenir_aparells_detall(self) -> List[Tuple]:
        conn = self._get_connection()
        return conn.execute(
            "SELECT id, nom, fabricant, model_exacte, tipus, potencia_kw, "
            "pressio_nom_mbar, pressio_min_mbar, pressio_max_mbar, cabal_max_m3h FROM aparells"
        ).fetchall()
    
    def afegir_aparell_detall(self, dades: Tuple) -> None:
        conn = self._get_connection()
        conn.execute("""INSERT INTO aparells 
                     (nom, tipus, potencia_kw, fabricant, model_exacte, pressio_nom_mbar,
                      pressio_min_mbar, pressio_max_mbar, cabal_max_m3h, observacions) 
                     VALUES (?,?,?,?,?,?,?,?,?,?)""", dades)
        conn.commit()
    
    # --- Llistar claus associables (amb ruta de la IRC) ---
    def llistar_claus_associables(self) -> List[Dict[str, Any]]:
        claus = []
        projects_dir = DEFAULT_PROJECTS_DIR
        if not projects_dir.exists():
            return claus
        for client_dir in projects_dir.iterdir():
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
                        if node_data.get("tipus") == "clau":
                            claus.append({
                                "client": info.get("client", client_dir.name),
                                "nom_clau": nom_node,
                                "potencia_kw": node_data.get("potencia_kw", 0.0),
                                "z": node_data.get("z", 0),
                                "ruta_irc": json_file
                            })
                except Exception as e:
                    logger.error(f"Error llegint {json_file}: {e}")
                    continue
        return claus
    
    # --- Armaris de centralització ---
    def obtenir_armaris_centralitzacio(self) -> List[Tuple]:
        conn = self._get_connection()
        return conn.execute(
            "SELECT id, model, num_comptadors_min, num_comptadors_max, amplada_mm, alcada_mm, fondaria_mm, referencia, disposicio FROM armaris_centralitzacio ORDER BY num_comptadors_min"
        ).fetchall()
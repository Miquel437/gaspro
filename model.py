# model.py
"""Model de dades i lògica de negoci per a xarxes de gas.
Correcció de Renouard: Separació de càlcul entre Mitjana i Baixa Pressió.
Inclou gestió de passamurs, potències simultànies i repartiment de pressió per camí crític.
"""

import math
import logging
from typing import List, Dict, Optional, Any, Tuple, Set

logger = logging.getLogger(__name__)


class Node:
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
        potencia_kw: float = 0.0,
        clau_associada_id: Optional[str] = None,
        pressio_sortida_mbar: Optional[float] = None,
        distancia_habitatge: float = 0.0,
        te_comptador_integrat: bool = False,
        potencia_base_kw: float = 0.0,
        pressio_entrada: Optional[float] = None,
        es_armari_regulacio: bool = False,
        # Nous atributs per a centralització de comptadors
        num_comptadors: int = 0,
        amplada_cm: float = 0.0,
        alcada_cm: float = 0.0,
        fondaria_cm: float = 0.0,
        ventilacio_cm2: float = 0.0,
        model_armari: Optional[str] = None,
        referencia_armari: Optional[str] = None
    ) -> None:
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
        self.clau_associada_id = clau_associada_id
        self.pressio_sortida_mbar = pressio_sortida_mbar
        self.distancia_habitatge = distancia_habitatge
        self.te_comptador_integrat = te_comptador_integrat
        self.potencia_base_kw = float(potencia_base_kw) if potencia_base_kw else float(potencia_kw)
        self.pressio_entrada = pressio_entrada
        self.es_armari_regulacio = es_armari_regulacio
        # Centralització
        self.num_comptadors = num_comptadors
        self.amplada_cm = amplada_cm
        self.alcada_cm = alcada_cm
        self.fondaria_cm = fondaria_cm
        self.ventilacio_cm2 = ventilacio_cm2
        self.model_armari = model_armari
        self.referencia_armari = referencia_armari

    def to_dict(self) -> Dict[str, Any]:
        return {
            'nom': self.nom, 'tipus': self.tipus, 'cota_z': self.cota_z,
            'x': self.x, 'y': self.y, 'z': self.z, 'element': self.element,
            'potencia_kw': self.potencia_kw, 'te_clau_comptador': self.te_clau_comptador,
            'te_regulador_entrada': self.te_regulador_entrada,
            'te_regulador_sortida': self.te_regulador_sortida,
            'clau_associada_id': self.clau_associada_id,
            'pressio_sortida_mbar': self.pressio_sortida_mbar,
            'distancia_habitatge': self.distancia_habitatge,
            'te_comptador_integrat': self.te_comptador_integrat,
            'potencia_base_kw': self.potencia_base_kw,
            'pressio_entrada': self.pressio_entrada,
            'es_armari_regulacio': self.es_armari_regulacio,
            'num_comptadors': self.num_comptadors,
            'amplada_cm': self.amplada_cm,
            'alcada_cm': self.alcada_cm,
            'fondaria_cm': self.fondaria_cm,
            'ventilacio_cm2': self.ventilacio_cm2,
            'model_armari': self.model_armari,
            'referencia_armari': self.referencia_armari
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Node':
        return cls(**data)


class Tram:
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
        return {
            'origen': self.origen, 'desti': self.desti, 'longitud': self.longitud,
            'diam_comercial': self.diam_comercial, 'id_tram': self.id_tram,
            'accessoris': self.accessoris, 'potencia_kw': self.potencia_kw,
            'cabal_m3h': self.cabal_m3h, 'perdua_pa': self.perdua_pa,
            'vel_ms': self.vel_ms, 'diam_int': self.diam_int,
            'longitud_eq': self.longitud_eq, 'diam_teoric': self.diam_teoric,
            'dp_tram': self.dp_tram, 'dp_acumulada': self.dp_acumulada,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'Tram':
        return cls(**data)


class CalculadorHidraulic:
    MATERIALS: List[Tuple[str, float]] = [
        ("Coure 12x1 (10 int)", 10.0),
        ("Coure 15x1 (13 int)", 13.0),
        ("Coure 18x1 (16 int)", 16.0),
        ("Coure 22x1 (20 int)", 20.0),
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
        pcs_kwh_m3: float,
        densitat_relativa: float,
        pressio_treball_mbar: float
    ) -> Tuple[float, float, str, float, float, float]:
        if potencia_kw <= 0 or longitud <= 0:
            return 0.0, 0.0, "-", 0.0, 0.0, 0.0
        
        cabal = potencia_kw / pcs_kwh_m3 if pcs_kwh_m3 > 0 else 0.0
        pressio_bar = pressio_treball_mbar / 1000.0 
        d_teoric = 0.0
        
        if pressio_treball_mbar <= 150:
            numerador = 23200.0 * densitat_relativa * longitud * pow(cabal, 1.82)
            if dp_limit_mbar > 0:
                d_teoric = pow(numerador / dp_limit_mbar, 1 / 4.82)
        else:
            p1_abs = pressio_bar + 1.01325
            p2_abs_min = p1_abs - (dp_limit_mbar / 1000.0)
            numerador = 48.6 * densitat_relativa * longitud * pow(cabal, 1.82)
            den_p = pow(p1_abs, 2) - pow(p2_abs_min, 2)
            if den_p > 0:
                d_teoric = pow(numerador / den_p, 1 / 4.82)
            else:
                d_teoric = 10.0
        
        tub_escollit = ("Massa Gran", 999.0)
        dp_real = 0.0
        velocitat = 0.0
        
        for nom, d_int in cls.MATERIALS:
            if d_int >= d_teoric:
                tub_escollit = (nom, d_int)
                area_m2 = math.pi * pow(d_int / 2000.0, 2)
                factor_p = 1.01325 / (pressio_bar + 1.01325)
                cabal_real = cabal * factor_p
                if area_m2 > 0:
                    velocitat = (cabal_real / 3600.0) / area_m2
                
                if pressio_treball_mbar <= 150:
                    numerador = 23200.0 * densitat_relativa * longitud * pow(cabal, 1.82)
                    dp_real = numerador / pow(d_int, 4.82)
                else:
                    p1_abs = pressio_bar + 1.01325
                    numerador = 48.6 * densitat_relativa * longitud * pow(cabal, 1.82)
                    terme_dreta = numerador / pow(d_int, 4.82)
                    p2_quadrat = pow(p1_abs, 2) - terme_dreta
                    if p2_quadrat > 0:
                        dp_real = (p1_abs - math.sqrt(p2_quadrat)) * 1000.0
                break
        
        return cabal, tub_escollit[1], tub_escollit[0], dp_real, d_teoric, velocitat

    @classmethod
    def factor_simultaneitat_irc(cls, num_habitatges: int) -> float:
        if num_habitatges <= 1: return 1.0
        if num_habitatges <= 5: return 0.8
        if num_habitatges <= 10: return 0.7
        if num_habitatges <= 20: return 0.6
        return 0.5


class XarxaGas:
    def __init__(
        self,
        pcs_mj_m3: float,
        densitat: float,
        tipus_inst: str = "IRI",
        pressio_treball: float = 20.0,
        dp_maxima_permesa: float = 1.0,
        marge_futur_pct: float = 0.0,
        marge_leq_pct: float = 20.0
    ) -> None:
        self.pcs = pcs_mj_m3
        self.densitat = densitat
        self.tipus_inst = tipus_inst
        self.id_arrel = "Comptador" if tipus_inst == "IRI" else "Clau_Escomesa"
        self.nodes: Dict[str, Node] = {self.id_arrel: Node(self.id_arrel, "origen")}
        self.trams: List[Tram] = []
        self.pressio_treball = pressio_treball
        self.dp_maxima_permesa = dp_maxima_permesa
        self.marge_futur_pct = marge_futur_pct
        self.marge_leq_pct = marge_leq_pct
        self.passamurs: List[Dict[str, Any]] = []
        self.pcs_personalitzat: Optional[float] = None
        self.densitat_personalitzada: Optional[float] = None
        self._nodes_bruts: Set[str] = set()
        self._trams_bruts: Set[str] = set()
        self._comptador_derivacions: int = 1
        self._potencies_originals: Dict[str, float] = {}

    @property
    def comptador_derivacions(self) -> int:
        return self._comptador_derivacions

    @comptador_derivacions.setter
    def comptador_derivacions(self, value: int) -> None:
        self._comptador_derivacions = value

    def obtenir_pcs_efectiu(self) -> float:
        return self.pcs_personalitzat if self.pcs_personalitzat is not None else self.pcs

    def obtenir_densitat_efectiva(self) -> float:
        return self.densitat_personalitzada if self.densitat_personalitzada is not None else self.densitat

    # --- MÈTODES DE PASSAMURS ---
    def afegir_passamur(self, origen: str, desti: str, distancia: float, llargada: float, nom: str) -> None:
        self.passamurs.append({"origen": origen, "desti": desti, "distancia": distancia, "llargada": llargada, "nom": nom})
        self.marcar_tram_brut(origen, desti)

    def eliminar_passamur(self, index: int) -> None:
        if 0 <= index < len(self.passamurs):
            del self.passamurs[index]

    def actualitzar_passamur(self, index: int, data: Dict[str, Any]) -> None:
        if 0 <= index < len(self.passamurs):
            self.passamurs[index].update(data)
            self.marcar_tram_brut(data['origen'], data['desti'])

    def netejar_passamurs_orfes(self) -> None:
        trams_keys = {f"{t.origen}_{t.desti}" for t in self.trams}
        nous = []
        for pm in self.passamurs:
            if f"{pm['origen']}_{pm['desti']}" in trams_keys:
                nous.append(pm)
        self.passamurs = nous

    # --- MARCATGE DE BRUT ---
    def marcar_node_brut(self, nom_node: str) -> None:
        if nom_node not in self.nodes: return
        self._nodes_bruts.add(nom_node)
        ancestre = self._trobar_pare(nom_node)
        while ancestre:
            self._nodes_bruts.add(ancestre)
            ancestre = self._trobar_pare(ancestre)

    def _trobar_pare(self, nom_node: str) -> Optional[str]:
        for t in self.trams:
            if t.desti == nom_node: return t.origen
        return None

    def marcar_tram_brut(self, origen: str, desti: str) -> None:
        self._trams_bruts.add(f"{origen}→{desti}")
        self.marcar_node_brut(desti)

    # --- OBTENCIÓ DE PRESSIÓ EFECTIVA I DISTÀNCIES ---
    def obtenir_pressio_efectiva(self, node_id: str) -> float:
        node = self.nodes.get(node_id)
        if not node: return self.pressio_treball
        if (node.tipus == "regulador" and node.pressio_sortida_mbar is not None) or node.es_armari_regulacio:
            if node.pressio_sortida_mbar is not None: return node.pressio_sortida_mbar
        pare = self._trobar_pare(node_id)
        if pare: return self.obtenir_pressio_efectiva(pare)
        return self.pressio_treball

    def distancia_des_de_regulador(self, node_id: str, ac: float = 0.0) -> float:
        node = self.nodes.get(node_id)
        if not node or node.nom == self.id_arrel or node.tipus == "regulador" or node.es_armari_regulacio:
            return ac
        pare_id = self._trobar_pare(node_id)
        if not pare_id: return ac
        for t in self.trams:
            if t.origen == pare_id and t.desti == node_id:
                return self.distancia_des_de_regulador(pare_id, ac + t.longitud_eq)
        return ac

    def _trobar_arrels_reals(self) -> List[str]:
        destins = {t.desti for t in self.trams}
        arrels = {t.origen for t in self.trams if t.origen not in destins}
        if not arrels:
            arrels.add(self.id_arrel)
        return list(arrels)

    # --- RECÀLCUL PRINCIPAL AMB FACTOR DE DEMANDA ---
    def recalcular(self, factor_demanda: float = 1.0) -> None:
        if not self.nodes or not self.trams:
            return
        
        if not self._potencies_originals:
            for nom, node in self.nodes.items():
                if node.tipus in ("abonat", "aparell", "clau_edifici"):
                    self._potencies_originals[nom] = node.potencia_kw
        
        for nom, node in self.nodes.items():
            if node.tipus in ("abonat", "aparell", "clau_edifici"):
                node.potencia_kw = self._potencies_originals.get(nom, 0.0) * factor_demanda
        
        arrels_reals = self._trobar_arrels_reals()
        
        for node in self.nodes.values():
            if node.tipus not in ("abonat", "aparell", "clau_edifici"):
                node.potencia_kw = 0.0
                
        for arrel in arrels_reals:
            self._calcular_potencies_recursives(arrel)
        
        self._calcular_longituds_equivalents()
        pcs_ef = self.obtenir_pcs_efectiu() / 3.6
        dens_ef = self.obtenir_densitat_efectiva()
        
        suma_longituds_baixa = 0.0
        for tram in self.trams:
            if self.obtenir_pressio_efectiva(tram.origen) <= 150:
                suma_longituds_baixa += tram.longitud_eq
        
        for tram in self.trams:
            pressio_origen = self.obtenir_pressio_efectiva(tram.origen)
            if pressio_origen > 150:
                dp_limit = max(pressio_origen * 0.05, 0.5)
            else:
                if suma_longituds_baixa > 0:
                    dp_limit = self.dp_maxima_permesa * (tram.longitud_eq / suma_longituds_baixa)
                else:
                    dp_limit = 0.01
            
            node_desti = self.nodes.get(tram.desti)
            if not node_desti:
                continue
            
            pot_base = node_desti.potencia_kw
            if self.tipus_inst == "IRC":
                num_hab = self._comptar_habitatges(tram.desti)
                factor_sim = CalculadorHidraulic.factor_simultaneitat_irc(num_hab)
            else:
                factor_sim = 1.0
            
            pot_calc = pot_base * (1.0 + self.marge_futur_pct / 100.0) * factor_sim
            
            cabal, d_int, tub, dp_real, d_teo, vel = CalculadorHidraulic.calcular_tram(
                pot_calc, tram.longitud_eq, dp_limit, pcs_ef, dens_ef, pressio_origen
            )
            
            tram.cabal_m3h = cabal
            tram.diam_int = d_int
            tram.diam_comercial = tub
            tram.dp_tram = dp_real
            tram.vel_ms = vel
            tram.diam_teoric = d_teo
        
        self._calcular_dp_acumulades()

    def _calcular_dp_acumulades(self) -> None:
        arrels = self._trobar_arrels_reals()
        dp_acum = {arrel: 0.0 for arrel in arrels}
        cua = list(arrels)
        while cua:
            actual = cua.pop(0)
            for tram in self.trams:
                if tram.origen == actual:
                    tram.dp_acumulada = dp_acum[actual] + tram.dp_tram
                    dp_acum[tram.desti] = tram.dp_acumulada
                    cua.append(tram.desti)
    
    def _calcular_longituds_equivalents(self) -> None:
        for t in self.trams:
            leq = t.longitud * (1.0 + self.marge_leq_pct / 100.0)
            for pm in self.passamurs:
                if pm['origen'] == t.origen and pm['desti'] == t.desti:
                    leq += pm['llargada']
            t.longitud_eq = leq

    def _calcular_potencies_recursives(self, id_origen: str, visitats=None) -> float:
        if visitats is None: visitats = set()
        if id_origen in visitats: return 0.0
        visitats.add(id_origen)
        node = self.nodes.get(id_origen)
        if not node: return 0.0
        total = node.potencia_kw
        for t in self.trams:
            if t.origen == id_origen:
                total += self._calcular_potencies_recursives(t.desti, visitats)
        node.potencia_kw = total
        return total

    def _comptar_habitatges(self, node_id: str) -> int:
        node = self.nodes.get(node_id)
        if not node: return 0
        if node.tipus == "abonat": return 1
        return sum(self._comptar_habitatges(t.desti) for t in self.trams if t.origen == node_id)

    def afegir_node(self, node: Node) -> None:
        self.nodes[node.nom] = node
        self.marcar_node_brut(node.nom)

    def afegir_tram(self, tram: Tram) -> None:
        self.trams.append(tram)
        self.marcar_tram_brut(tram.origen, tram.desti)

    def eliminar_tram(self, origen: str, desti: str) -> bool:
        for i, t in enumerate(self.trams):
            if t.origen == origen and t.desti == desti:
                del self.trams[i]
                self.marcar_node_brut(desti)
                return True
        return False

    def eliminar_node(self, node_id: str) -> None:
        if node_id in self.nodes:
            del self.nodes[node_id]

    def actualitzar_potencia_clau(self, nom_clau: str, nova_potencia: float) -> bool:
        node = self.nodes.get(nom_clau)
        if node and node.tipus == "abonat":
            node.potencia_kw = nova_potencia
            node.potencia_base_kw = nova_potencia
            if nom_clau in self._potencies_originals:
                self._potencies_originals[nom_clau] = nova_potencia
            return True
        return False

    def obtenir_proper_nom(self, prefix: str = "C") -> str:
        i = 1
        while True:
            nom = f"{prefix}{i}"
            if nom not in self.nodes:
                return nom
            i += 1

    def to_dict(self) -> Dict[str, Any]:
        return {
            'pcs': self.pcs, 'densitat': self.densitat, 'tipus_inst': self.tipus_inst,
            'pressio_treball': self.pressio_treball, 'dp_maxima_permesa': self.dp_maxima_permesa,
            'marge_futur_pct': self.marge_futur_pct, 'marge_leq_pct': self.marge_leq_pct,
            'id_arrel': self.id_arrel, 'nodes': {k: v.to_dict() for k, v in self.nodes.items()},
            'trams': [t.to_dict() for t in self.trams], 'passamurs': self.passamurs,
            'comptador_derivacions': self._comptador_derivacions,
            'pcs_personalitzat': self.pcs_personalitzat, 'densitat_personalitzada': self.densitat_personalitzada
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> 'XarxaGas':
        xarxa = cls(
            pcs_mj_m3=data['pcs'], densitat=data['densitat'], tipus_inst=data['tipus_inst'],
            pressio_treball=data['pressio_treball'], dp_maxima_permesa=data['dp_maxima_permesa'],
            marge_futur_pct=data['marge_futur_pct'], marge_leq_pct=data['marge_leq_pct']
        )
        xarxa.id_arrel = data.get('id_arrel', xarxa.id_arrel)
        if xarxa.tipus_inst == "IRC" and xarxa.id_arrel == "Clau_Edifici":
            xarxa.id_arrel = "Clau_Escomesa"
        xarxa.nodes = {k: Node.from_dict(v) for k, v in data['nodes'].items()}
        xarxa.trams = [Tram.from_dict(t) for t in data['trams']]
        xarxa.passamurs = data.get('passamurs', [])
        xarxa._comptador_derivacions = data.get('comptador_derivacions', 1)
        xarxa.pcs_personalitzat = data.get('pcs_personalitzat')
        xarxa.densitat_personalitzada = data.get('densitat_personalitzada')
        return xarxa
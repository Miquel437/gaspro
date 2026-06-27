"""
Appliance Schedule - Calcul de consum diari basat en hores d'us dels aparells.
Permet determinar el consum real de gas i el nombre de bombones necessaries.
"""

import math
from typing import Dict, List, Optional, Tuple
from dataclasses import dataclass, field


# =============================================================================
# DADES DE GASOS
# =============================================================================

GAS_DATA = {
    "propa": {
        "nom": "Propà",
        "pcs_kwh_kg": 12.8,      # kWh/kg (poder calorific superior)
        "pcs_kwh_m3": 27.78,     # kWh/m³
        "densitat_relativa": 1.6,
        "densitat_kg_m3": 1.85,  # kg/m³ a 15°C
    },
    "buta": {
        "nom": "Butà",
        "pcs_kwh_kg": 12.7,      # kWh/kg
        "pcs_kwh_m3": 32.22,     # kWh/m³
        "densitat_relativa": 2.0,
        "densitat_kg_m3": 2.5,   # kg/m³ a 15°C
    },
}

# =============================================================================
# BOMBONES COMERCIALS
# =============================================================================

BOMBONES_DISPONIBLES = {
    "propa_11":  {"gas": "propa", "pes_kg": 11,  "nom": "Propà 11 kg"},
    "propa_35":  {"gas": "propa", "pes_kg": 35,  "nom": "Propà 35 kg"},
    "buta_12_5": {"gas": "buta",  "pes_kg": 12.5,"nom": "Butà 12.5 kg"},
    "buta_35":   {"gas": "buta",  "pes_kg": 35,  "nom": "Butà 35 kg"},
}


@dataclass
class AparellProgramat:
    """Un aparell amb les seves hores d'us diari."""
    nom: str
    potencia_kw: float
    tipus: str = "generic"        # caldera, cuina, escalfador, etc.
    hores_dia: float = 0.0        # hores d'us al dia
    dies_setmana: int = 7         # dies d'us a la setmana
    
    def consum_diari_kwh(self) -> float:
        """Energia consumida per dia (kWh)."""
        return self.potencia_kw * self.hores_dia
    
    def consum_setmanal_kwh(self) -> float:
        return self.consum_diari_kwh() * self.dies_setmana
    
    def consum_diari_kg(self, gas: str = "propa") -> float:
        """Gas consumit per dia (kg)."""
        pcs = GAS_DATA[gas]["pcs_kwh_kg"]
        return self.consum_diari_kwh() / pcs if pcs > 0 else 0


# =============================================================================
# CALCULADOR DE CONSUM
# =============================================================================

class CalculadorConsum:
    """
    Calcula el consum diari/setmanal/mensual d'una instal·lacio
    a partir dels aparells i les seves hores d'us.
    """
    
    def __init__(self, gas: str = "propa"):
        self.gas = gas
        self.aparells: List[AparellProgramat] = []
    
    def afegir_aparell(self, nom: str, potencia_kw: float, hores_dia: float,
                       tipus: str = "generic", dies_setmana: int = 7):
        self.aparells.append(AparellProgramat(
            nom=nom, potencia_kw=potencia_kw, tipus=tipus,
            hores_dia=hores_dia, dies_setmana=dies_setmana
        ))
    
    def esborrar_aparell(self, index: int):
        if 0 <= index < len(self.aparells):
            self.aparells.pop(index)
    
    def consum_total_diari_kwh(self) -> float:
        return sum(a.consum_diari_kwh() for a in self.aparells)
    
    def consum_total_setmanal_kwh(self) -> float:
        return sum(a.consum_setmanal_kwh() for a in self.aparells)
    
    def consum_total_diari_kg(self) -> float:
        return sum(a.consum_diari_kg(self.gas) for a in self.aparells)
    
    def consum_total_setmanal_kg(self) -> float:
        return sum(a.consum_setmanal_kg(self.gas) for a in self.aparells)
    
    def consum_total_mensual_kg(self) -> float:
        """30 dies."""
        return self.consum_total_diari_kg() * 30
    
    def calcular_bombones(self, tipus_bombona: str = "propa_11",
                          factor_seguretat: float = 1.2,
                          normativa_autonomia: bool = True) -> dict:
        """
        Calcula quantes bombones es necessiten per a:
        - 1 setmana
        - 1 mes
        - 1 any
        
        Si normativa_autonomia=True (per defecte):
        - 15 dies d'autonomia de servei
        - 15 dies de reserva (mateixa quantitat)
        - Total: 30 dies de consum en bombones instal·lades
        """
        bombona = BOMBONES_DISPONIBLES.get(tipus_bombona)
        if not bombona:
            return {"error": "Tipus de bombona no trobat"}
        
        gas_bombona = bombona["gas"]
        if gas_bombona != self.gas:
            # Si el gas no coincideix, convertim
            pcs_actual = GAS_DATA[self.gas]["pcs_kwh_kg"]
            pcs_desti = GAS_DATA[gas_bombona]["pcs_kwh_kg"]
            factor_conv = pcs_actual / pcs_desti
            consum_diari_kg_bombona = self.consum_total_diari_kg() * factor_conv
        else:
            consum_diari_kg_bombona = self.consum_total_diari_kg()
        
        consum_setmanal = consum_diari_kg_bombona * 7
        consum_mensual = consum_diari_kg_bombona * 30
        consum_anual = consum_diari_kg_bombona * 365
        
        pes_bombona = bombona["pes_kg"]
        
        # Calcul normatiu: 15 dies d'us + 15 dies de reserva
        consum_15_dies = consum_diari_kg_bombona * 15 * factor_seguretat
        consum_30_dies = consum_diari_kg_bombona * 30 * factor_seguretat
        
        bombones_15_dies = math.ceil(consum_15_dies / pes_bombona) if pes_bombona > 0 else 0
        bombones_30_dies = math.ceil(consum_30_dies / pes_bombona) if pes_bombona > 0 else 0
        
        # La bateria minima ha de tenir: servei (15 dies) + reserva (15 dies)
        # Pero es poden compartir: si tens 4 bombones, 2 son servei + 2 son reserva
        # El minim absolut son 2 bombones (1 servei + 1 reserva)
        
        return {
            "gas": gas_bombona,
            "tipus_bombona": bombona["nom"],
            "pes_bombona_kg": pes_bombona,
            "consum_diari_kg": round(consum_diari_kg_bombona * factor_seguretat, 2),
            "consum_setmanal_kg": round(consum_setmanal * factor_seguretat, 2),
            "consum_mensual_kg": round(consum_mensual * factor_seguretat, 2),
            "consum_anual_kg": round(consum_anual * factor_seguretat, 2),
            "bombones_setmana": math.ceil(consum_setmanal * factor_seguretat / pes_bombona),
            "bombones_mes": math.ceil(consum_mensual * factor_seguretat / pes_bombona),
            "bombones_any": math.ceil(consum_anual * factor_seguretat / pes_bombona),
            "autonomia_dies": round(pes_bombona / (consum_diari_kg_bombona * factor_seguretat), 1) if consum_diari_kg_bombona > 0 else 0,
            "factor_seguretat": factor_seguretat,
            # Normativa 15 dies + reserva
            "normativa_15_dies_kg": round(consum_15_dies, 2),
            "normativa_30_dies_kg": round(consum_30_dies, 2),
            "bombones_15_dies_servei": bombones_15_dies,
            "bombones_15_dies_reserva": bombones_15_dies,
            "bombones_totals_normativa": max(bombones_30_dies, 2),
            "compleix_normativa": bombones_30_dies >= 2,
        }
    
    def obtenir_taula_consum(self) -> List[dict]:
        """Retorna una taula detallada amb el consum de cada aparell."""
        taula = []
        for a in self.aparells:
            taula.append({
                "nom": a.nom,
                "tipus": a.tipus,
                "potencia_kw": a.potencia_kw,
                "hores_dia": a.hores_dia,
                "dies_setmana": a.dies_setmana,
                "kwh_dia": round(a.consum_diari_kwh(), 2),
                "kwh_setmana": round(a.consum_setmanal_kwh(), 2),
                "kg_dia": round(a.consum_diari_kg(self.gas), 3),
                "kg_setmana": round(a.consum_diari_kg(self.gas) * a.dies_setmana, 3),
            })
        return taula
    
    def resum_text(self, tipus_bombona: str = "propa_11") -> str:
        """Retorna un resum en text formatat."""
        lines = []
        lines.append("=" * 60)
        lines.append(f"  CONSUM DIARI D'APARELLS - {GAS_DATA[self.gas]['nom'].upper()}")
        lines.append("=" * 60)
        lines.append(f"{'Aparell':<20} {'Pot':>6} {'H/d':>5} {'kWh/d':>8} {'kg/d':>8}")
        lines.append("-" * 60)
        for a in self.aparells:
            lines.append(f"{a.nom:<20} {a.potencia_kw:>5.1f}kW {a.hores_dia:>4.1f}h "
                        f"{a.consum_diari_kwh():>7.2f} {a.consum_diari_kg(self.gas):>7.3f}")
        lines.append("-" * 60)
        total_kwh = self.consum_total_diari_kwh()
        total_kg = self.consum_total_diari_kg()
        lines.append(f"{'TOTAL':>20} {'':>6} {'':>5} {total_kwh:>8.2f} {total_kg:>8.3f}")
        lines.append("")
        
        result = self.calcular_bombones(tipus_bombona)
        if "error" not in result:
            lines.append(f"  Bombona: {result['tipus_bombona']} ({result['pes_bombona_kg']} kg)")
            lines.append(f"  Consum diari:      {result['consum_diari_kg']} kg")
            lines.append(f"  Consum setmanal:   {result['consum_setmanal_kg']} kg")
            lines.append(f"  Consum mensual:    {result['consum_mensual_kg']} kg")
            lines.append(f"  Consum anual:      {result['consum_anual_kg']} kg")
            lines.append(f"  Bombones/setmana:  {result['bombones_setmana']}")
            lines.append(f"  Bombones/mes:      {result['bombones_mes']}")
            lines.append(f"  Bombones/any:      {result['bombones_any']}")
            lines.append(f"  Autonomia/bombona: {result['autonomia_dies']} dies")
            lines.append("")
            lines.append("  NORMATIVA (15 dies servei + 15 dies reserva):")
            lines.append(f"  Consum 15 dies:    {result['normativa_15_dies_kg']} kg")
            lines.append(f"  Necessites:        {result['bombones_15_dies_servei']} servei + {result['bombones_15_dies_reserva']} reserva")
            lines.append(f"  BATERIA TOTAL:     {result['bombones_totals_normativa']} bombones")
            if result.get('compleix_normativa'):
                lines.append("  ✅ Compleix la normativa (minim 2 bombones)")
        lines.append("=" * 60)
        return "\n".join(lines)


# =============================================================================
# EXEMPLES TIPICS D'HORES D'US
# =============================================================================

HORES_TIPIQUES = {
    "caldera": {
        "hivern_feina": {"hores": 5, "desc": "Hivern (feina): calefaccio 3h + aigua 2h"},
        "hivern_casa":  {"hores": 8, "desc": "Hivern (casa): calefaccio 6h + aigua 2h"},
        "estiu_feina":  {"hores": 2, "desc": "Estiu (feina): nomes aigua calenta"},
        "estiu_casa":   {"hores": 3, "desc": "Estiu (casa): aigua + algunes hores"},
    },
    "cuina": {
        "minim":   {"hores": 1, "desc": "Cuina minima: 1h/dia"},
        "normal":  {"hores": 2, "desc": "Cuina normal: 2h/dia"},
        "maxim":   {"hores": 3, "desc": "Cuina intensiva: 3h/dia"},
    },
    "escalfador": {
        "estalvi": {"hores": 1, "desc": "Estalvi: 1h/dia"},
        "normal":  {"hores": 2, "desc": "Normal: 2h/dia"},
        "familia": {"hores": 3, "desc": "Familia nombrosa: 3h/dia"},
    },
}


if __name__ == "__main__":
    # Test amb exemple real
    calc = CalculadorConsum("propa")
    calc.afegir_aparell("Caldera Baxi 24", 24.0, 6, "caldera")
    calc.afegir_aparell("Cuina 4 focs", 7.5, 2, "cuina")
    calc.afegir_aparell("Escalfador 15L", 26.8, 2, "escalfador")
    
    print(calc.resum_text("propa_35"))
    
    print()
    print("Amb bombones de 11 kg de propa:")
    result = calc.calcular_bombones("propa_11")
    for k, v in result.items():
        print(f"  {k}: {v}")

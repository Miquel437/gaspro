"""
Gas Battery Designer - Calcul de bateries de bombones de propa/buta.
Permet determinar pressions segons temperatura, cabals, nombre de bombones
i seleccio de regulador adequat.
"""

import math
from typing import Dict, List, Tuple, Optional
from dataclasses import dataclass


# =============================================================================
# DADES DE PRESSIO DE VAPOR SEGONS TEMPERATURA
# =============================================================================

# Buta: Pressio de vapor (bar) a diferents temperatures
BUTA_PRESSIO_TEMP: Dict[float, float] = {
    -10: 0.5,
    0:   1.0,
    10:  1.5,
    20:  2.1,
    30:  2.8,
    40:  3.8,
    50:  5.0,
    60:  6.5,
}

# Propa: Pressio de vapor (bar) a diferents temperatures
PROPA_PRESSIO_TEMP: Dict[float, float] = {
    -20: 1.5,
    -10: 2.5,
    0:   3.8,
    10:  5.5,
    20:  7.5,
    30:  10.0,
    40:  13.0,
    50:  16.5,
    60:  20.0,
}

# =============================================================================
# DADES DE BOMBONES COMERCIALS
# =============================================================================

@dataclass
class Bombona:
    nom: str
    gas: str          # "propa" o "buta"
    pes_kg: float     # kg de gas
    poder_calorific_kwh_kg: float  # kWh per kg
    cabal_max_kg_h: float          # Cabal maxim continu (kg/h)
    diametre_connexio: str         # "1/2\"", "3/4\"", etc.

BOMBONES: Dict[str, Bombona] = {
    "buta_12.5": Bombona("Buta 12.5 kg", "buta", 12.5, 12.7, 0.8, "1/2\""),
    "buta_35":   Bombona("Buta 35 kg",   "buta", 35.0, 12.7, 1.5, "3/4\""),
    "propa_11":  Bombona("Propa 11 kg",  "propa", 11.0, 12.8, 1.5, "1/2\""),
    "propa_35":  Bombona("Propa 35 kg",  "propa", 35.0, 12.8, 3.0, "3/4\""),
}

# =============================================================================
# REGULADORS SEGONS PRESSIO I CABAL
# =============================================================================

@dataclass
class ReguladorGas:
    nom: str
    pressio_entrada_min_bar: float
    pressio_entrada_max_bar: float
    pressio_sortida_bar: float
    cabal_max_kg_h: float
    us_recomanat: str

REGULADORS: List[ReguladorGas] = [
    ReguladorGas("Regulador baixa pressio (NL-20)", 0.5, 2.5, 0.020, 1.0, "Buta: fins 2 bombones en paral·lel, clima temperat"),
    ReguladorGas("Regulador 1a etapa (RBE 1.7 bar)", 1.0, 16.0, 1.7, 6.0, "Propa/Buta: 1a etapa per a instal·lacions domesticos"),
    ReguladorGas("Regulador 1a etapa (RBE 0.7 bar)", 1.0, 16.0, 0.7, 6.0, "Propa: 1a etapa per a instal·lacions amb llarga distancia"),
    ReguladorGas("Regulador media pressio (30 mbar)", 0.5, 2.5, 0.030, 2.0, "2a etapa: per a aparells domestics estandard"),
    ReguladorGas("Regulador mitjana-alta (RBM 37 mbar)", 0.5, 5.0, 0.037, 4.0, "2a etapa: per a instal·lacions amb caldera + cuina"),
    ReguladorGas("Regulador industrial 1a etapa (10 bar)", 1.0, 25.0, 10.0, 30.0, "Us industrial o bateries grans"),
    ReguladorGas("Regulador alta pressio sortida 4 bar", 1.0, 25.0, 4.0, 20.0, "Xarxes de distribucio en baixa pressio"),
]


# =============================================================================
# FUNCIONS DE CALCUL
# =============================================================================

def interpolar_pressio(temperatura: float, gas: str = "buta") -> float:
    """
    Interpola la pressio de vapor (bar) per a una temperatura donada.
    """
    taula = BUTA_PRESSIO_TEMP if gas == "buta" else PROPA_PRESSIO_TEMP
    temps = sorted(taula.keys())
    
    if temperatura <= temps[0]:
        return taula[temps[0]]
    if temperatura >= temps[-1]:
        return taula[temps[-1]]
    
    for i in range(len(temps) - 1):
        t1, t2 = temps[i], temps[i + 1]
        if t1 <= temperatura <= t2:
            p1, p2 = taula[t1], taula[t2]
            # Interpolacio lineal
            fraccio = (temperatura - t1) / (t2 - t1)
            return p1 + (p2 - p1) * fraccio
    
    return taula[temps[-1]]


def potencia_a_cabal_kg_h(potencia_kw: float, gas: str = "propa") -> float:
    """
    Converteix potencia (kW) a consum de gas (kg/h).
    """
    poder = 12.8 if gas == "propa" else 12.7  # kWh/kg
    return potencia_kw / poder


def cabal_a_bombones(cabal_kg_h: float, tipus_bombona: str = "propa_11", 
                     factor_seguretat: float = 1.3) -> Tuple[int, float]:
    """
    Calcula el nombre de bombones necessaries.
    - factor_seguretat: 1.3 per evitar condensacio (no superar el 70-80% del cabal max)
    """
    bombona = BOMBONES.get(tipus_bombona)
    if not bombona:
        return 0, 0.0
    
    cabal_amb_seguretat = cabal_kg_h * factor_seguretat
    num_bombones = math.ceil(cabal_amb_seguretat / bombona.cabal_max_kg_h)
    
    # Minim 2 bombones per a bateria (alternancia)
    num_bombones = max(num_bombones, 2)
    
    autonomia_h = (num_bombones * bombona.pes_kg) / cabal_kg_h if cabal_kg_h > 0 else 0
    
    return num_bombones, autonomia_h


def seleccionar_regulador(pressio_entrada_bar: float, cabal_kg_h: float, 
                          pressio_sortida_desitjada: Optional[float] = None) -> List[ReguladorGas]:
    """
    Selecciona els reguladors compatibles amb la pressio d'entrada i cabal.
    """
    compatibles = []
    for reg in REGULADORS:
        if reg.pressio_entrada_min_bar <= pressio_entrada_bar <= reg.pressio_entrada_max_bar:
            if reg.cabal_max_kg_h >= cabal_kg_h:
                if pressio_sortida_desitjada is None:
                    compatibles.append(reg)
                elif abs(reg.pressio_sortida_bar - pressio_sortida_desitjada) < 0.1:
                    compatibles.append(reg)
    
    return compatibles


def calcular_bateria_completa(
    potencia_total_kw: float,
    gas: str = "propa",
    temperatura_ambient: float = 20.0,
    tipus_bombona: str = "propa_11",
    pressio_sortida_desitjada: float = 1.7,
    hores_diaries: float = 12.0,
) -> dict:
    """
    Calcul complet per a una bateria de bombones.
    """
    # 1. Pressio disponible segons temperatura
    pressio_bateria_bar = interpolar_pressio(temperatura_ambient, gas)
    
    # 2. Cabal necessari
    cabal_kg_h = potencia_a_cabal_kg_h(potencia_total_kw, gas)
    
    # 3. Nombre de bombones
    num_bombones, autonomia_h = cabal_a_bombones(cabal_kg_h, tipus_bombona)
    bombona = BOMBONES.get(tipus_bombona)
    
    # 4. Regulador adequat
    reguladors = seleccionar_regulador(pressio_bateria_bar, cabal_kg_h, pressio_sortida_desitjada)
    
    # 5. Regulador de 2a etapa (per a aparells)
    reguladors_2a = seleccionar_regulador(pressio_sortida_desitjada, cabal_kg_h, 0.037)
    
    # 6. Calcul per normativa (15 dies servei + 15 dies reserva)
    # Es usa hores_diaries per al calcul real de consum (no 24h continues)
    consum_diari_real_kg = cabal_kg_h * hores_diaries  # consum real al dia
    consum_diari_continu_kg = cabal_kg_h * 24  # consum si fos 24h continua
    # Segons normativa: 15 dies de servei + 15 dies de reserva
    dies_servei = 15
    dies_reserva = 15
    kg_servei = consum_diari_real_kg * dies_servei
    kg_reserva = consum_diari_real_kg * dies_reserva
    kg_totals = kg_servei + kg_reserva
    
    bombona_pes = bombona.pes_kg if bombona else 0
    bombones_servei = math.ceil(kg_servei / bombona_pes) if bombona_pes > 0 else 0
    bombones_reserva = math.ceil(kg_reserva / bombona_pes) if bombona_pes > 0 else 0
    bombones_totals_normativa = bombones_servei + bombones_reserva
    
    # Les bombones per cabal (minim 2) tambe son valides
    bombones_finals = max(num_bombones, bombones_totals_normativa)
    autonomia_final_h = (bombones_finals * bombona_pes) / cabal_kg_h if cabal_kg_h > 0 else 0
    autonomia_final_dies = autonomia_final_h / hores_diaries if hores_diaries > 0 else 0
    
    return {
        "gas": gas,
        "temperatura": temperatura_ambient,
        "pressio_bateria_bar": round(pressio_bateria_bar, 2),
        "potencia_total_kw": potencia_total_kw,
        "cabal_kg_h": round(cabal_kg_h, 3),
        "cabal_m3_h": round(cabal_kg_h / (1.85 if gas == "propa" else 2.5), 3),
        "tipus_bombona": bombona.nom if bombona else tipus_bombona,
        "num_bombones": num_bombones,
        "autonomia_h": round(autonomia_h, 1),
        "autonomia_dies": round(autonomia_h / 24, 1),
        "normativa_15_dies_kg": round(kg_servei, 1),
        "normativa_15_reserva_kg": round(kg_reserva, 1),
        "bombones_15_dies_servei": bombones_servei,
        "bombones_15_dies_reserva": bombones_reserva,
        "bombones_totals_normativa": bombones_totals_normativa,
        "bombones_finals_recomanades": bombones_finals,
        "hores_diaries": hores_diaries,
        "consum_diari_real_kg": round(consum_diari_real_kg, 2),
        "autonomia_final_h": round(autonomia_final_h, 1),
        "autonomia_final_dies": round(autonomia_final_dies, 1),
        "reguladors_1a_etapa": [r.nom for r in reguladors],
        "reguladors_2a_etapa": [r.nom for r in reguladors_2a],
        "advertencies": _generar_advertencies(
            pressio_bateria_bar, temperatura_ambient, gas, num_bombones, cabal_kg_h
        ),
    }


def _generar_advertencies(pressio_bar: float, temperatura: float, 
                          gas: str, num_bombones: int, cabal_kg_h: float) -> List[str]:
    """Genera advertencies per al disseny de la bateria."""
    warns = []
    
    if pressio_bar < 1.0:
        warns.append(f"⚠️ Pressio molt baixa ({pressio_bar} bar). Risc de condensacio i mal funcionament.")
        warns.append(f"   Recomanacio: Utilitzar propa en lloc de buta, o protegir les bombones del fred.")
    elif pressio_bar < 1.5:
        warns.append(f"⚠️ Pressio feble ({pressio_bar} bar). Cal regulador de baixa perdua de carrega.")
    
    if temperatura < 0:
        warns.append(f"❄️ Temperatura sota zero. El buta pot no vaporitzar correctament.")
        warns.append(f"   Solucio: Usar propa o afegir un vaporitzador.")
    
    if num_bombones <= 2 and cabal_kg_h > 1.0:
        warns.append(f"ℹ️ Només {num_bombones} bombones. Per cabals alts, considera augmentar-ne el nombre.")
    
    if temperatura > 40:
        warns.append(f"🔥 Temperatura alta ({temperatura}°C). Pressio elevada ({pressio_bar} bar).")
        warns.append(f"   Cal verificar que el regulador admet aquesta pressio d'entrada.")
    
    return warns


def format_resultat(result: dict) -> str:
    """Formata els resultats per a visualitzacio."""
    lines = []
    lines.append("=" * 50)
    lines.append(f"  DISSENY DE BATERIA DE {result['gas'].upper()}")
    lines.append("=" * 50)
    lines.append(f"  Temperatura ambient:      {result['temperatura']}°C")
    lines.append(f"  Pressio bateria:          {result['pressio_bateria_bar']} bar")
    lines.append(f"  Potencia total:           {result['potencia_total_kw']} kW")
    lines.append(f"  Consum:                   {result['cabal_kg_h']} kg/h")
    lines.append(f"  Consum volumetric:        {result['cabal_m3_h']} m³/h")
    lines.append("-" * 50)
    lines.append(f"  Bombona:                  {result['tipus_bombona']}")
    lines.append(f"  Quantitat:                {result['num_bombones']} unitats")
    lines.append(f"  Autonomia:                {result['autonomia_h']} h ({result['autonomia_dies']} dies)")
    lines.append("-" * 50)
    if result['reguladors_1a_etapa']:
        lines.append("  Reguladors 1a etapa:")
        for r in result['reguladors_1a_etapa']:
            lines.append(f"    ✅ {r}")
    else:
        lines.append("  ❌ Cap regulador de 1a etapa compatible!")
    if result['reguladors_2a_etapa']:
        lines.append("  Reguladors 2a etapa (37 mbar):")
        for r in result['reguladors_2a_etapa']:
            lines.append(f"    ✅ {r}")
    else:
        lines.append("  ⚠️ Cap regulador de 2a etapa compatible")
    lines.append("-" * 50)
    lines.append("  NORMATIVA (15 dies servei + 15 dies reserva):")
    lines.append(f"  Consum 15 dies servei: {result.get('normativa_15_dies_kg', '?')} kg")
    lines.append(f"  Consum 15 dies reserva: {result.get('normativa_15_reserva_kg', '?')} kg")
    lines.append(f"  Bombones servei:    {result.get('bombones_15_dies_servei', '?')} ud")
    lines.append(f"  Bombones reserva:   {result.get('bombones_15_dies_reserva', '?')} ud")
    lines.append(f"  TOTAL normativa:    {result.get('bombones_totals_normativa', '?')} bombones")
    lines.append(f"  Recomanacio final:  {result.get('bombones_finals_recomanades', '?')} bombones")
    lines.append(f"  Autonomia real:     {result.get('autonomia_final_h', '?')} h ({result.get('autonomia_final_dies', '?')} dies)")
    lines.append("-" * 50)
    for w in result.get('advertencies', []):
        lines.append(f"  {w}")
    lines.append("=" * 50)
    return "\n".join(lines)


if __name__ == "__main__":
    # Test: instal·lacio tipica
    print("Exemple: Casa amb caldera (24 kW) + cuina (7.5 kW) + escalfador (26 kW)")
    print()
    result = calcular_bateria_completa(
        potencia_total_kw=24 + 7.5 + 26,
        gas="propa",
        temperatura_ambient=15.0,
        tipus_bombona="propa_35",
        pressio_sortida_desitjada=1.7
    )
    print(format_resultat(result))
    
    print()
    print("=" * 50)
    print("Exemple 2: Buta a 5°C (hivern)")
    print()
    result2 = calcular_bateria_completa(
        potencia_total_kw=24,
        gas="buta",
        temperatura_ambient=5.0,
        tipus_bombona="buta_12.5",
        pressio_sortida_desitjada=0.030
    )
    print(format_resultat(result2))

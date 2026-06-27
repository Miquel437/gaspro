# gas_utils.py
"""Utilitats per a la classificació de gasos segons UNE-EN 437:2022.
Calcula l'índex de Wobbe i determina la família i grup a partir del PCS i la densitat.
"""

import math
from typing import Tuple, Optional, Dict, Any


class GasClassifier:
    """Classifica un gas segons el seu poder calorífic superior (MJ/m³) i densitat relativa."""

    # Taula 1 de UNE-EN 437:2022 (índex de Wobbe superior, gas sec a 15°C i 1013,25 mbar)
    RANGES = [
        ("Primera", "a", 22.4, 24.8),
        ("Segona", "L", 39.1, 44.8),
        ("Segona", "E", 40.9, 54.7),
        ("Segona", "H", 45.7, 54.7),
        ("Tercera", "P", 72.9, 76.8),
        ("Tercera", "B", 81.8, 87.3),
        ("Tercera", "B/P", 72.9, 87.3),
    ]

    # Designacions comercials estàndard per (família, grup)
    # Segons UNE-EN 437:2022
    GAS_DESIGNACIONS = {
        ("Primera", "a"):       ("G110",        "Gas de ciutat"),
        ("Segona", "L"):        ("G25",         "Gas natural L"),
        ("Segona", "E"):        ("G20",         "Gas natural E"),
        ("Segona", "H"):        ("G20",         "Gas natural H"),
        ("Tercera", "P"):       ("G31",         "Propà"),
        ("Tercera", "B"):       ("G30",         "Butà"),
        ("Tercera", "B/P"):     ("G30/G31",     "Barreja butà/propà"),
    }

    # Valors estàndard per cada nom tècnic (PCS en MJ/m³ i kWh/m³, densitat relativa)
    VALORS_ESTANDARD = {
        "G110":   {"pcs_mj": 17.0,  "pcs_kwh": 4.72,  "densitat": 0.50,  "desc": "Gas de ciutat"},
        "G25":    {"pcs_mj": 34.5,  "pcs_kwh": 9.58,  "densitat": 0.65,  "desc": "Gas natural L"},
        "G20":    {"pcs_mj": 38.7,  "pcs_kwh": 10.75, "densitat": 0.60,  "desc": "Gas natural H/E"},
        "G31":    {"pcs_mj": 93.0,  "pcs_kwh": 25.83, "densitat": 1.55,  "desc": "Propà"},
        "G30":    {"pcs_mj": 122.0, "pcs_kwh": 33.89, "densitat": 2.00,  "desc": "Butà"},
        "G30/G31":{"pcs_mj": 107.0, "pcs_kwh": 29.72, "densitat": 1.75,  "desc": "Barreja butà/propà"},
    }

    @staticmethod
    def convertir_kwh_a_mj(valor_kwh: float) -> float:
        return valor_kwh * 3.6

    @staticmethod
    def convertir_mj_a_kwh(valor_mj: float) -> float:
        return valor_mj / 3.6

    @staticmethod
    def calcular_wobbe(pcs_mj_m3: float, densitat_relativa: float) -> float:
        if densitat_relativa <= 0:
            return 0.0
        return pcs_mj_m3 / math.sqrt(densitat_relativa)

    @classmethod
    def obtenir_nom_tecnic(cls, familia: Optional[str], grup: Optional[str]) -> Optional[str]:
        """Retorna el nom tècnic del gas (G20, G31, etc.) donada la família i grup."""
        if not familia or not grup:
            return None
        return cls.GAS_DESIGNACIONS.get((familia, grup), (None,))[0]

    @classmethod
    def obtenir_designacio_completa(cls, familia: Optional[str], grup: Optional[str]) -> Optional[str]:
        """Retorna la designació completa (ex: 'G20 - Gas natural H')."""
        if not familia or not grup:
            return None
        parell = cls.GAS_DESIGNACIONS.get((familia, grup))
        if not parell:
            return None
        nom_tecnic, desc = parell
        return f"{nom_tecnic} - {desc}"

    @classmethod
    def classificar(cls, pcs_mj_m3: float, densitat_relativa: float) -> Tuple[Optional[str], Optional[str], Optional[float]]:
        ws = cls.calcular_wobbe(pcs_mj_m3, densitat_relativa)
        for familia, grup, ws_min, ws_max in cls.RANGES:
            if ws_min <= ws <= ws_max:
                return familia, grup, ws
        return None, None, ws

    @classmethod
    def obtenir_valors_estandard(cls, nom_tecnic: Optional[str]) -> Optional[Dict[str, Any]]:
        """Retorna els valors estàndard de PCS i densitat per un nom tècnic (G20, G31...)."""
        if not nom_tecnic:
            return None
        return cls.VALORS_ESTANDARD.get(nom_tecnic)

    @classmethod
    def classificar_gas_complet(cls, hs_mj_m3: float, hi_mj_m3: float, densitat_relativa: float) -> dict:
        familia, grup, ws = cls.classificar(hs_mj_m3, densitat_relativa)
        wi = cls.calcular_wobbe(hi_mj_m3, densitat_relativa) if hi_mj_m3 > 0 else 0.0
        nom_tecnic = cls.obtenir_nom_tecnic(familia, grup)
        designacio = cls.obtenir_designacio_completa(familia, grup)
        return {
            "ws_mj_m3": round(ws, 2) if ws else 0.0,
            "wi_mj_m3": round(wi, 2),
            "familia": familia if familia else "No classificat",
            "grup": grup if grup else "-",
            "dins_rang": familia is not None,
            "nom_tecnic": nom_tecnic,
            "designacio": designacio,
        }
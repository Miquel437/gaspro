# generador_isometric.py
"""Mòdul de generació d'esquemes isomètrics en SVG per a xarxes de gas.

Conté les classes per projectar coordenades 3D, dibuixar nodes i trams,
i generar el fitxer SVG final. Inclou suport per a centralització de comptadors.
"""

import math
from typing import List, Tuple, Dict, Any, Optional, Set

# Constants de projecció isomètrica
ANG = math.radians(30)
COS_ANG = math.cos(ANG)
SIN_ANG = math.sin(ANG)


class Projector3D:
    """Responsable de la projecció isomètrica i càlcul d'escala a pantalla."""

    @staticmethod
    def projectar(x: float, y: float, z: float) -> Tuple[float, float]:
        """Projecta coordenades 3D a 2D isomètric.

        Args:
            x, y, z: Coordenades en cm.

        Returns:
            Tupla (px, py) en coordenades de pantalla (flotants).
        """
        px = (x - y) * COS_ANG
        py = (x + y) * SIN_ANG - z
        return px, py
    
    @staticmethod
    def clear_cache():
        Projector3D._cache.clear()

    @staticmethod
    def calcular_escala_i_offset(
        punts_2d: Dict[str, Tuple[float, float]],
        ample_max: int = 700,
        alt_max: int = 500
    ) -> Tuple[float, float, float, int, int]:
        """Calcula l'escala i els desplaçaments perquè el dibuix càpiga a la vista.

        Args:
            punts_2d: Diccionari {nom_node: (px, py)}.
            ample_max, alt_max: Dimensions màximes desitjades en píxels.

        Returns:
            (escala, offset_x, offset_y, width, height) on width/height són les
            dimensions finals en píxels.
        """
        xs = [p[0] for p in punts_2d.values()]
        ys = [p[1] for p in punts_2d.values()]
        if not xs:
            return 1.0, 0.0, 0.0, 800, 600

        min_x, max_x = min(xs), max(xs)
        min_y, max_y = min(ys), max(ys)
        amplada = max_x - min_x
        alcada = max_y - min_y

        if amplada == 0 and alcada == 0:
            escala = 1.0
        else:
            escala = ample_max / max(amplada, alcada)
            escala = min(escala, 5.0)

        w = int(amplada * escala) + 200
        h = int(alcada * escala) + 300
        offset_x = -min_x * escala + 100
        offset_y = -min_y * escala + 100

        return escala, offset_x, offset_y, w, h


class DibuixantNodes:
    """Dibuix dels diferents tipus de nodes en coordenades de pantalla."""

    @staticmethod
    def comptador(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]]) -> str:
        """Dibuixa un node de tipus 'Comptador' (IRI)."""
        parts = []
        parts.append(f'<rect x="{cx-22.5}" y="{cy-20}" width="30" height="40" fill="#d6eaf8" stroke="#2980b9" stroke-width="2"/>')
        parts.append(f'<line x1="{cx-15}" y1="{cy-20}" x2="{cx-15}" y2="{cy-40}" stroke="#2c3e50" stroke-width="2"/>')
        if getattr(node, 'te_regulador_entrada', False):
            parts.append(DibuixantNodes._simbol_regulacio(cx-15, cy-40, 10))
            parts.append(f'<text class="accessori-label" x="{cx-30}" y="{cy-42}">NL-20</text>')
        if getattr(node, 'te_clau_comptador', False):
            parts.append(DibuixantNodes._clau_tall(cx-15, cy-28, 90))

        y_sortida = cy - 20
        if getattr(node, 'te_regulador_sortida', False):
            parts.append(f'<line x1="{cx}" y1="{y_sortida}" x2="{cx}" y2="{y_sortida-16}" stroke="#2c3e50" stroke-width="2"/>')
            parts.append(DibuixantNodes._simbol_regulacio(cx, y_sortida-8, 10))
            parts.append(f'<text class="accessori-label" x="{cx+16}" y="{y_sortida-5}">VIS</text>')
            y_sortida -= 16

        parts.append(f'<line x1="{cx}" y1="{y_sortida}" x2="{cx}" y2="{y_sortida-10}" stroke="#2c3e50" stroke-width="2"/>')
        parts.append(DibuixantNodes._presa_calibre(cx, y_sortida-10, 0))
        parts.append(f'<text class="node-label" style="fill: #111;" x="{cx}" y="{cy+32}" text-anchor="middle">Comptador</text>')
        parts.append(f'<text class="tc" style="fill: #111;" x="{cx}" y="{cy+45}" text-anchor="middle">z={node.z}cm</text>')
        return "\n".join(parts)

    @staticmethod
    def clau_edifici(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]]) -> str:
        """Dibuixa un node de tipus 'Clau_Edifici' (IRC)."""
        parts = []
        y_start = cy - 8 if getattr(node, 'te_clau_comptador', False) else cy
        parts.append(f'<line x1="{cx}" y1="{y_start}" x2="{cx}" y2="{cy-15}" stroke="#2c3e50" stroke-width="2"/>')

        if getattr(node, 'te_clau_comptador', False):
            parts.append(f'<line x1="{cx}" y1="{cy+12}" x2="{cx}" y2="{cy+8}" stroke="#2c3e50" stroke-width="2"/>')
            parts.append(DibuixantNodes._tallo(cx, cy))
            parts.append(f'<text class="accessori-label" x="{cx+12}" y="{cy-5}">Talló/A escomesa</text>')
        else:
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="4" fill="#34495e"/>')

        y_sortida = cy - 15
        if getattr(node, 'te_regulador_sortida', False):
            parts.append(f'<line x1="{cx}" y1="{y_sortida}" x2="{cx}" y2="{y_sortida-16}" stroke="#2c3e50" stroke-width="2"/>')
            parts.append(DibuixantNodes._simbol_regulacio(cx, y_sortida-8, 10))
            parts.append(f'<text class="accessori-label" x="{cx+16}" y="{y_sortida-5}">Reg. Edifici</text>')
            y_sortida -= 16

        parts.append(f'<text class="node-label" style="fill: #111;" x="{cx}" y="{cy+20}" text-anchor="middle">Inici Escomesa</text>')
        parts.append(f'<text class="tc" style="fill: #111;" x="{cx}" y="{cy+32}" text-anchor="middle">z={node.z}cm</text>')
        return "\n".join(parts)

    @staticmethod
    def armari(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]]) -> str:
        """Dibuixa un node de tipus 'armari' (IRC)."""
        parts = []
        parts.append(f'<rect x="{cx-16}" y="{cy-18}" width="32" height="36" fill="#fdebd0" stroke="#d35400" stroke-width="2"/>')
        parts.append(DibuixantNodes._simbol_regulacio(cx, cy-4, 12))
        parts.append(f'<text class="accessori-label" x="{cx}" y="{cy+14}" text-anchor="middle">Reg.</text>')
        linies_text = [(node.nom, "#d35400", True), (f"z={node.z}cm", "#111", False)]
        parts.append(DibuixantNodes._text_multilinia(cx, cy, connexions, linies_text, offset_base=28))
        return "\n".join(parts)

    @staticmethod
    def aparell(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]]) -> str:
        """Dibuixa un node de tipus 'aparell' (IRI)."""
        parts = [DibuixantNodes._aparell(cx, cy)]
        linies_text = [(node.nom, "#c0392b", True)]
        if hasattr(node, 'potencia_kw') and float(node.potencia_kw) > 0:
            linies_text.append((f"{node.potencia_kw} kW", "#c0392b", True))
        linies_text.append((f"z={node.z} cm", "#111", False))
        parts.append(DibuixantNodes._text_multilinia(cx, cy, connexions, linies_text, offset_base=20))
        return "\n".join(parts)

    @staticmethod
    def abonat(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]]) -> str:
        """Dibuixa un node de tipus 'abonat' (IRC)."""
        parts = [f'<rect x="{cx-8}" y="{cy-8}" width="16" height="16" fill="#fcf3cf" stroke="#d4ac0d" stroke-width="2"/>']
        linies_text = [(node.nom, "#b9770e", True), (f"z={node.z} cm", "#111", False)]
        parts.append(DibuixantNodes._text_multilinia(cx, cy, connexions, linies_text, offset_base=18))
        return "\n".join(parts)

    @staticmethod
    def clau(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]], angle: float = 0) -> str:
        """Dibuixa un node de tipus 'clau'."""
        parts = [DibuixantNodes._clau_tall(cx, cy, angle)]
        lx, ly, anc = DibuixantNodes._posicio_etiqueta(cx, cy, connexions)
        parts.append(f'<text class="node-label" style="fill: #111;" x="{lx}" y="{ly}" text-anchor="{anc}">{node.nom}</text>')
        return "\n".join(parts)

    @staticmethod
    def colze(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]]) -> str:
        """Dibuixa un node de tipus 'colze'."""
        parts = [DibuixantNodes._colze_dinamic(cx, cy, connexions)]
        lx, ly, anc = DibuixantNodes._posicio_etiqueta(cx, cy, connexions)
        parts.append(f'<text class="node-label" style="fill: #111;" x="{lx}" y="{ly}" text-anchor="{anc}">{node.nom}</text>')
        return "\n".join(parts)

    @staticmethod
    def derivacio(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]]) -> str:
        """Dibuixa un node de tipus 'derivacio'."""
        parts = [DibuixantNodes._derivacio_dinamic(cx, cy, connexions)]
        lx, ly, anc = DibuixantNodes._posicio_etiqueta(cx, cy, connexions)
        parts.append(f'<text class="node-label" style="fill: #111;" x="{lx}" y="{ly}" text-anchor="{anc}">{node.nom}</text>')
        return "\n".join(parts)

    @staticmethod
    def generic(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]]) -> str:
        """Dibuixa un node genèric (cercle petit)."""
        parts = [f'<circle cx="{cx}" cy="{cy}" r="4" fill="#34495e"/>']
        lx, ly, anc = DibuixantNodes._posicio_etiqueta(cx, cy, connexions)
        parts.append(f'<text class="node-label" style="fill: #111;" x="{lx}" y="{ly}" text-anchor="{anc}">{node.nom}</text>')
        return "\n".join(parts)

    @staticmethod
    def centralitzacio(cx: float, cy: float, node: Any, connexions: List[Tuple[float, float]]) -> str:
        """Dibuixa un node de tipus 'centralitzacio' (rectangle amb dades de l'armari)."""
        parts = []
        # Dimensions en píxels (si no en té, mida per defecte 80x80)
        w = node.amplada_cm * 2.0 if node.amplada_cm > 0 else 80
        h = node.alcada_cm * 2.0 if node.alcada_cm > 0 else 80
        parts.append(f'<rect x="{cx - w/2}" y="{cy - h/2}" width="{w}" height="{h}" fill="#f5deb3" stroke="#8b5a2b" stroke-width="2" rx="5"/>')
        # Informació principal
        parts.append(f'<text class="node-label" style="fill: #4a2e1a;" x="{cx}" y="{cy - 10}" text-anchor="middle" font-weight="bold">Centralització</text>')
        parts.append(f'<text class="node-label" style="fill: #4a2e1a;" x="{cx}" y="{cy + 5}" text-anchor="middle">{node.num_comptadors} comptadors</text>')
        if node.amplada_cm and node.alcada_cm:
            parts.append(f'<text class="tc" style="fill: #4a2e1a;" x="{cx}" y="{cy + 18}" text-anchor="middle">{node.amplada_cm:.0f}x{node.alcada_cm:.0f} cm</text>')
        if hasattr(node, 'ventilacio_cm2') and node.ventilacio_cm2 > 0:
            parts.append(f'<text class="tc" style="fill: #4a2e1a;" x="{cx}" y="{cy + 30}" text-anchor="middle">Vent: {node.ventilacio_cm2:.0f} cm²</text>')
        # Opcional: si hi ha model i referència, mostrar-los
        if hasattr(node, 'model_armari') and node.model_armari:
            parts.append(f'<text class="tc" style="fill: #4a2e1a;" x="{cx}" y="{cy + 42}" text-anchor="middle">{node.model_armari}</text>')
        return "\n".join(parts)

    # ---------- Mètodes auxiliars privats ----------
    @staticmethod
    def _tallo(px: float, py: float, escala: float = 1.0) -> str:
        return f'''
        <g transform="translate({px},{py}) scale({escala})">
            <rect x="-8" y="-8" width="16" height="16" fill="#fdedec" stroke="#c0392b" stroke-width="1.5" rx="2"/>
            <path d="M 0,0 L -5,-5 L 5,-5 Z" fill="#c0392b" />
            <path d="M 0,0 L -5,5 L 5,5 Z" fill="#c0392b" />
            <circle cx="0" cy="0" r="1.5" fill="#ffffff"/>
        </g>
        '''

    @staticmethod
    def _clau_tall(px: float, py: float, angle: float = 0) -> str:
        w, h = 10, 6
        return f'''
        <g transform="translate({px},{py}) rotate({angle})">
            <path d="M 0,0 L -{w},-{h/2} L -{w},{h/2} Z" fill="#ecf0f1" stroke="#2c3e50" stroke-width="1.5"/>
            <path d="M 0,0 L {w},-{h/2} L {w},{h/2} Z" fill="#ecf0f1" stroke="#2c3e50" stroke-width="1.5"/>
            <circle cx="0" cy="0" r="2" fill="#2c3e50" />
        </g>
        '''

    @staticmethod
    def _simbol_regulacio(cx: float, cy: float, mida: float = 6) -> str:
        return f'''
        <g transform="translate({cx},{cy})">
            <polygon points="0,{-mida/2} {mida/2},{mida/2} {-mida/2},{mida/2}" fill="#f39c12" stroke="#2c3e50" stroke-width="1.2"/>
            <text x="0" y="{mida/3}" font-size="{mida-2}" fill="white" text-anchor="middle" font-weight="bold">R</text>
        </g>
        '''

    @staticmethod
    def _presa_calibre(px: float, py: float, angle: float = 0) -> str:
        return f'''
        <g transform="translate({px},{py}) rotate({angle})">
            <circle r="5" fill="white" stroke="#e67e22" stroke-width="1.5"/>
            <text x="0" y="2" font-size="7" fill="#e67e22" text-anchor="middle" font-weight="bold">T</text>
        </g>
        '''

    @staticmethod
    def _aparell(px: float, py: float, escala: float = 1.0) -> str:
        return f'''
        <g transform="translate({px},{py}) scale({escala})">
            <rect x="-10" y="-12" width="20" height="24" fill="#fcf3f2" stroke="#c0392b" stroke-width="1.5" rx="2"/>
            <path d="M -5,3 L 5,3 L 0,-5 Z" fill="#c0392b" stroke-linejoin="round"/>
            <line x1="-6" y1="6" x2="6" y2="6" stroke="#c0392b" stroke-width="1.5" stroke-linecap="round"/>
        </g>
        '''

    @staticmethod
    def _colze_dinamic(cx: float, cy: float, connexions: List[Tuple[float, float]]) -> str:
        w = 8
        parts = []
        if len(connexions) == 2:
            p1, p2 = connexions[0], connexions[1]
            v1x, v1y = p1[0] - cx, p1[1] - cy
            h1 = math.hypot(v1x, v1y)
            u1x, u1y = (v1x/h1, v1y/h1) if h1 > 0 else (0, 0)
            v2x, v2y = p2[0] - cx, p2[1] - cy
            h2 = math.hypot(v2x, v2y)
            u2x, u2y = (v2x/h2, v2y/h2) if h2 > 0 else (0, 0)
            x1, y1 = cx + u1x*w, cy + u1y*w
            x2, y2 = cx + u2x*w, cy + u2y*w
            parts.append(f'<path d="M {x1},{y1} Q {cx},{cy} {x2},{y2}" fill="none" stroke="#2c3e50" stroke-width="2.5" stroke-linecap="round"/>')
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="2" fill="#2c3e50"/>')
        else:
            parts.append(f'<circle cx="{cx}" cy="{cy}" r="4" fill="white" stroke="#2c3e50" stroke-width="1.5"/>')
        return "\n".join(parts)

    @staticmethod
    def _derivacio_dinamic(cx: float, cy: float, connexions: List[Tuple[float, float]]) -> str:
        w = 8
        parts = []
        for p in connexions:
            vx, vy = p[0] - cx, p[1] - cy
            h = math.hypot(vx, vy)
            if h > 0:
                x1, y1 = cx + (vx/h)*w, cy + (vy/h)*w
                parts.append(f'<line x1="{cx}" y1="{cy}" x2="{x1}" y2="{y1}" stroke="#2c3e50" stroke-width="2.5" stroke-linecap="round"/>')
        parts.append(f'<circle cx="{cx}" cy="{cy}" r="2.5" fill="#2c3e50"/>')
        return "\n".join(parts)

    @staticmethod
    def _passamur_mostra(cx: float, cy: float, angle: float = 0, amplada: float = 12) -> str:
        h = 8
        return f'''
        <g transform="translate({cx},{cy}) rotate({angle})">
            <rect x="{-amplada/2}" y="{-h/2}" width="{amplada}" height="{h}" fill="#ecf0f1" stroke="#34495e" stroke-width="1.5" rx="2"/>
            <line x1="0" y1="{-h/2 - 4}" x2="0" y2="{h/2 + 4}" stroke="#7f8c8d" stroke-width="1.5" stroke-dasharray="3,2"/>
        </g>
        '''

    @staticmethod
    def _posicio_etiqueta(cx: float, cy: float, connexions: List[Tuple[float, float]], offset_base: float = 12) -> Tuple[float, float, str]:
        if not connexions:
            return cx + offset_base, cy - 5, "start"
        angles = [math.degrees(math.atan2(p[1] - cy, p[0] - cx)) for p in connexions]
        angles.sort()
        max_gap = 0
        best_angle = 0
        if len(angles) == 1:
            best_angle = angles[0] + 180
        else:
            for i in range(len(angles)):
                ang1 = angles[i]
                ang2 = angles[(i + 1) % len(angles)]
                gap = (ang2 - ang1) % 360
                if gap > max_gap:
                    max_gap = gap
                    best_angle = ang1 + gap / 2
        rad = math.radians(best_angle)
        ox = cx + math.cos(rad) * offset_base
        oy = cy + math.sin(rad) * offset_base
        if math.cos(rad) > 0.3:
            anchor = "start"
            ox += 2
        elif math.cos(rad) < -0.3:
            anchor = "end"
            ox -= 2
        else:
            anchor = "middle"
        if math.sin(rad) > 0.3:
            oy += 8
        elif math.sin(rad) < -0.3:
            oy -= 3
        else:
            oy += 4
        return ox, oy, anchor

    @staticmethod
    def _text_multilinia(cx: float, cy: float, connexions: List[Tuple[float, float]],
                         linies: List[Tuple[str, str, bool]], offset_base: float = 22) -> str:
        if not connexions:
            rad = math.pi / 2
        else:
            angles = [math.degrees(math.atan2(p[1] - cy, p[0] - cx)) for p in connexions]
            angles.sort()
            if len(angles) == 1:
                best_angle = angles[0] + 180
            else:
                max_gap = 0
                best_angle = 0
                for i in range(len(angles)):
                    a1 = angles[i]
                    a2 = angles[(i + 1) % len(angles)]
                    gap = (a2 - a1) % 360
                    if gap > max_gap:
                        max_gap = gap
                        best_angle = a1 + gap / 2
            rad = math.radians(best_angle)
        ox = cx + math.cos(rad) * offset_base
        oy = cy + math.sin(rad) * offset_base
        if math.cos(rad) > 0.3:
            anchor = "start"
            ox += 4
        elif math.cos(rad) < -0.3:
            anchor = "end"
            ox -= 4
        else:
            anchor = "middle"
        stack_dir = 1 if math.sin(rad) >= -0.1 else -1
        if stack_dir == 1:
            oy += 6
        else:
            oy -= (len(linies) - 1) * 12 + 4
        parts = []
        for i, (text, color, es_titol) in enumerate(linies):
            cur_y = oy + i * 12
            cls = "node-label" if es_titol else "tc"
            parts.append(f'<text class="{cls}" style="fill: {color};" x="{ox}" y="{cur_y}" text-anchor="{anchor}">{text}</text>')
        return "\n".join(parts)


class DibuixantTrams:
    """Dibuix dels trams, etiquetes i accessoris (passa-murs)."""

    @staticmethod
    def ajustar_punts_per_simbol(ox: float, oy: float, dx: float, dy: float,
                                 node_origen: Any, node_desti: Any) -> Tuple[float, float, float, float]:
        radi = {
            "Comptador": 0,
            "Clau_Edifici": 0,
            "armari": 22,
            "aparell": 14,
            "abonat": 10,
            "clau": 10,
            "colze": 8,
            "derivacio": 8,
            "centralitzacio": 30,   # radi virtual per a la centralització
            "default": 4
        }

        def obtenir_radi(node: Any) -> float:
            if node is None:
                return radi["default"]
            nom = getattr(node, 'nom', '')
            tipus = getattr(node, 'tipus', '')
            if nom == "Clau_Edifici" and getattr(node, 'te_clau_comptador', False):
                return 8
            if tipus == "origen":
                if nom in radi:
                    return radi[nom]
            return radi.get(tipus, radi["default"])

        r_orig = obtenir_radi(node_origen)
        r_dest = obtenir_radi(node_desti)

        vx = dx - ox
        vy = dy - oy
        longitud = math.hypot(vx, vy)
        if longitud == 0:
            return ox, oy, dx, dy

        if r_orig > 0:
            ox_aj = ox + (r_orig / longitud) * vx
            oy_aj = oy + (r_orig / longitud) * vy
        else:
            ox_aj, oy_aj = ox, oy

        if r_dest > 0:
            dx_aj = dx - (r_dest / longitud) * vx
            dy_aj = dy - (r_dest / longitud) * vy
        else:
            dx_aj, dy_aj = dx, dy

        return ox_aj, oy_aj, dx_aj, dy_aj

    @staticmethod
    def tram_simple(ox: float, oy: float, dx: float, dy: float, gruix: float) -> str:
        return f'<line x1="{ox}" y1="{oy}" x2="{dx}" y2="{dy}" stroke="#2c3e50" stroke-width="{gruix}" stroke-linecap="round"/>'

    @staticmethod
    def tram_amb_tall(ox: float, oy: float, dx: float, dy: float, gruix: float) -> str:
        vxl_real = dx - ox
        vyl_real = dy - oy
        screen_len = math.hypot(vxl_real, vyl_real)
        mx_line = (ox + dx) / 2
        my_line = (oy + dy) / 2
        parts = []
        if screen_len > 0:
            ux, uy = vxl_real / screen_len, vyl_real / screen_len
            nx, ny = -uy, ux
            gap = 8
            amp = 5
            curve = 4
            x1_e = mx_line - ux * gap
            y1_e = my_line - uy * gap
            x2_s = mx_line + ux * gap
            y2_s = my_line + uy * gap
            parts.append(f'<line x1="{ox}" y1="{oy}" x2="{x1_e}" y2="{y1_e}" stroke="#2c3e50" stroke-width="{gruix}" stroke-linecap="round"/>')
            parts.append(f'<line x1="{x2_s}" y1="{y2_s}" x2="{dx}" y2="{dy}" stroke="#2c3e50" stroke-width="{gruix}" stroke-linecap="round"/>')
            parts.append(f'<path d="M {x1_e+nx*amp},{y1_e+ny*amp} C {x1_e+nx*amp+ux*curve},{y1_e+ny*amp+uy*curve} {x1_e-nx*amp-ux*curve},{y1_e-ny*amp-uy*curve} {x1_e-nx*amp},{y1_e-ny*amp}" stroke="#2c3e50" stroke-width="1.5" fill="none"/>')
            parts.append(f'<path d="M {x2_s+nx*amp},{y2_s+ny*amp} C {x2_s+nx*amp+ux*curve},{y2_s+ny*amp+uy*curve} {x2_s-nx*amp-ux*curve},{y2_s-ny*amp-uy*curve} {x2_s-nx*amp},{y2_s-ny*amp}" stroke="#2c3e50" stroke-width="1.5" fill="none"/>')
        else:
            parts.append(f'<line x1="{ox}" y1="{oy}" x2="{dx}" y2="{dy}" stroke="#2c3e50" stroke-width="{gruix}" stroke-linecap="round"/>')
        return "\n".join(parts)

    @staticmethod
    def etiqueta_tram(cx: float, cy: float, text: str, angle_rad: float, offset_idx: int) -> str:
        anchor = "middle"
        dx = 0
        dy = -18 - (offset_idx % 3) * 12
        return f'<text class="tc" style="fill: #111;" x="{cx+dx}" y="{cy+dy}" text-anchor="{anchor}">{text}</text>'

    @staticmethod
    def dibuixar_passamur(cx: float, cy: float, angle_graus: float, amplada_px: float, nom: str = "") -> str:
        h = 14
        parts = [f'''
        <g transform="translate({cx},{cy}) rotate({angle_graus})">
            <rect x="{-amplada_px/2}" y="{-h/2}" width="{amplada_px}" height="{h}" fill="#ecf0f1" stroke="#34495e" stroke-width="1.5" rx="2"/>
            <line x1="0" y1="{-h/2 - 8}" x2="0" y2="{h/2 + 8}" stroke="#7f8c8d" stroke-width="1.5" stroke-dasharray="4,3"/>
        </g>
        ''']
        if nom:
            rad = math.radians(angle_graus)
            nx = -math.sin(rad)
            ny = math.cos(rad)
            anchor = "start" if nx > 0.1 else ("end" if nx < -0.1 else "middle")
            lx = cx + nx * 20
            ly = cy + ny * 20 + 4
            parts.append(f'<text class="node-label" style="fill: #7f8c8d;" x="{lx}" y="{ly}" text-anchor="{anchor}">{nom}</text>')
        return "\n".join(parts)


class LlegendaSVG:
    @staticmethod
    def generar(tipus_inst: str, x: int, y: int) -> str:
        parts = []
        parts.append(f'<rect x="{x}" y="{y}" width="220" height="120" fill="#f8f9fa" stroke="#bdc3c7" stroke-width="1.5"/>')
        parts.append(f'<text class="legenda-titol" x="{x+10}" y="{y+15}">Llegenda de símbols</text>')
        items = [
            ("tallo", "Talló / Llave de Acometida") if tipus_inst == "IRC" else None,
            ("clau_tall", "Clau de tall"),
            ("regulacio", "Regulació de pressió"),
            ("armari", "Armari de Regulació 1a Etapa") if tipus_inst == "IRC" else None,
            ("presa", "Presa de dèbil calibre"),
            ("colze", "Colze / Canvi direcció"),
            ("passamur", "Passa-murs (Paret/Forjat)"),
            ("derivacio", "Derivació"),
            ("aparell", "Aparell de gas (Cremador)") if tipus_inst == "IRI" else ("abonat", "Connexió Abonat / Habitatge"),
            ("centralitzacio", "Centralització comptadors") if tipus_inst == "IRC" else None
        ]
        items = [item for item in items if item is not None]
        row_y = y + 30
        for i, (simbol, desc) in enumerate(items):
            cx = x + 15
            cy = row_y + i * 13
            if simbol == "tallo":
                parts.append(DibuixantNodes._tallo(cx, cy, 0.7))
            elif simbol == "clau_tall":
                parts.append(DibuixantNodes._clau_tall(cx, cy, 0))
            elif simbol == "regulacio":
                parts.append(DibuixantNodes._simbol_regulacio(cx, cy, 6))
            elif simbol == "armari":
                parts.append(f'<rect x="{cx-7}" y="{cy-6}" width="14" height="12" fill="#fdebd0" stroke="#d35400" stroke-width="1.5"/>')
                parts.append(DibuixantNodes._simbol_regulacio(cx, cy, 6))
            elif simbol == "presa":
                parts.append(DibuixantNodes._presa_calibre(cx, cy, 0))
            elif simbol == "colze":
                p1 = (cx - 10, cy)
                p2 = (cx, cy + 10)
                parts.append(DibuixantNodes._colze_dinamic(cx, cy, [p1, p2]))
            elif simbol == "passamur":
                parts.append(DibuixantNodes._passamur_mostra(cx, cy, 0, 12))
            elif simbol == "derivacio":
                p1 = (cx - 10, cy)
                p2 = (cx + 10, cy)
                p3 = (cx, cy + 10)
                parts.append(DibuixantNodes._derivacio_dinamic(cx, cy, [p1, p2, p3]))
            elif simbol == "aparell":
                parts.append(DibuixantNodes._aparell(cx, cy, 0.6))
            elif simbol == "abonat":
                parts.append(f'<rect x="{cx-5}" y="{cy-4}" width="10" height="10" fill="#fcf3cf" stroke="#d4ac0d" stroke-width="1.5"/>')
            elif simbol == "centralitzacio":
                parts.append(f'<rect x="{cx-8}" y="{cy-6}" width="16" height="12" fill="#f5deb3" stroke="#8b5a2b" stroke-width="1.5" rx="2"/>')
                parts.append(f'<text class="legenda-text" x="{cx}" y="{cy+3}" text-anchor="middle" font-size="8">C</text>')
            parts.append(f'<text class="legenda-text" x="{x+30}" y="{cy+3}">{desc}</text>')
        return "\n".join(parts)


class RendererIsometric:
    def __init__(self, xarxa: Any, info: Dict[str, Any]) -> None:
        self.xarxa = xarxa
        self.info = info
        self.tipus_inst = info.get("tipus_instalacio", "IRI")
        self.id_arrel = "Comptador" if self.tipus_inst == "IRI" else "Clau_Edifici"
        self.punts_2d: Dict[str, Tuple[float, float]] = {}
        self.pantalla: Dict[str, Tuple[float, float]] = {}
        self.connexions: Dict[str, List[Tuple[float, float]]] = {}
        self.trams_amb_tall: Set[str] = set()
        self.angles_clau: Dict[str, float] = {}
        self.vis_coords: Dict[str, Tuple[float, float, float]] = {}

    def render(self) -> str:
        if not self.xarxa:
            return self._svg_buit("Error: La xarxa és buida.")

        nodes = self.xarxa.nodes
        if self.id_arrel not in nodes:
            class Dummy:
                pass
            dummy = Dummy()
            dummy.nom = self.id_arrel
            dummy.x, dummy.y, dummy.z = 0.0, 0.0, 0.0
            dummy.tipus = 'origen'
            nodes = dict(nodes)
            nodes[self.id_arrel] = dummy

        trams = self.xarxa.trams
        if not trams:
            return self._svg_buit("No hi ha trams definits a la xarxa. Afegeix un tram per veure l'esquema isomètric.")

        trams_valids = [t for t in trams if t.origen in nodes and t.desti in nodes]
        if not trams_valids:
            return self._svg_buit("No es poden dibuixar trams perquè falten nodes origen o destí.")

        self._calcular_coordenades_visibles(nodes, trams_valids)
        self._calcular_punts_2d(nodes)
        escala, offset_x, offset_y, W, H = Projector3D.calcular_escala_i_offset(self.punts_2d)
        self._calcular_pantalla(escala, offset_x, offset_y)
        self._calcular_connexions(trams_valids)
        self._calcular_angles_clau(trams_valids)

        svg_parts = []
        svg_parts.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}">')
        svg_parts.append('<rect width="100%" height="100%" fill="#ffffff" stroke="none" />')
        svg_parts.append(self._estils_css())
        svg_parts.extend(self._dibuixar_trams(trams_valids, nodes))
        svg_parts.extend(self._dibuixar_nodes(nodes))
        svg_parts.append(self._caixeti_info(W, H))
        svg_parts.append(LlegendaSVG.generar(self.tipus_inst, 420, H - 140))
        svg_parts.append('</svg>')
        return "\n".join(svg_parts)

    def _calcular_coordenades_visibles(self, nodes: Dict[str, Any], trams_valids: List[Any]) -> None:
        vis_coords = {}
        vis_coords[self.id_arrel] = (nodes[self.id_arrel].x, nodes[self.id_arrel].y, nodes[self.id_arrel].z)
        adj = {}
        for t in trams_valids:
            adj.setdefault(t.origen, []).append(t)
        queue = [self.id_arrel]
        visited = {self.id_arrel}
        MAX_VIS_LEN = 120.0
        while queue:
            curr = queue.pop(0)
            if curr in adj:
                for t in adj[curr]:
                    dest = t.desti
                    if dest not in visited:
                        visited.add(dest)
                        queue.append(dest)
                        n_o = nodes[curr]
                        n_d = nodes[dest]
                        real_dx = n_d.x - n_o.x
                        real_dy = n_d.y - n_o.y
                        real_dz = n_d.z - n_o.z
                        real_len = math.sqrt(real_dx**2 + real_dy**2 + real_dz**2)
                        if real_len > MAX_VIS_LEN:
                            scale = MAX_VIS_LEN / real_len
                            vis_dx = real_dx * scale
                            vis_dy = real_dy * scale
                            vis_dz = real_dz * scale
                            self.trams_amb_tall.add(f"{t.origen}_{t.desti}")
                        else:
                            vis_dx, vis_dy, vis_dz = real_dx, real_dy, real_dz
                        cx, cy, cz = vis_coords[curr]
                        vis_coords[dest] = (cx + vis_dx, cy + vis_dy, cz + vis_dz)
        for n in nodes:
            if n not in vis_coords:
                vis_coords[n] = (nodes[n].x, nodes[n].y, nodes[n].z)
        self.vis_coords = vis_coords

    def _calcular_punts_2d(self, nodes: Dict[str, Any]) -> None:
        for nom, (vx, vy, vz) in self.vis_coords.items():
            self.punts_2d[nom] = Projector3D.projectar(vx, vy, vz)

    def _calcular_pantalla(self, escala: float, offset_x: float, offset_y: float) -> None:
        self.pantalla = {nom: (px * escala + offset_x, py * escala + offset_y)
                         for nom, (px, py) in self.punts_2d.items()}

    def _calcular_connexions(self, trams_valids: List[Any]) -> None:
        self.connexions = {nom: [] for nom in self.xarxa.nodes}
        for t in trams_valids:
            self.connexions[t.origen].append(self.pantalla[t.desti])
            self.connexions[t.desti].append(self.pantalla[t.origen])

    def _calcular_angles_clau(self, trams_valids: List[Any]) -> None:
        nodes = self.xarxa.nodes
        for t in trams_valids:
            if t.origen in nodes and getattr(nodes[t.origen], 'tipus', '') == "clau" and t.origen not in self.angles_clau:
                ox, oy = self.pantalla[t.origen]
                dx, dy = self.pantalla[t.desti]
                self.angles_clau[t.origen] = math.degrees(math.atan2(dy - oy, dx - ox))
            if t.desti in nodes and getattr(nodes[t.desti], 'tipus', '') == "clau" and t.desti not in self.angles_clau:
                dx, dy = self.pantalla[t.desti]
                ox, oy = self.pantalla[t.origen]
                self.angles_clau[t.desti] = math.degrees(math.atan2(dy - oy, dx - ox))

    def _dibuixar_trams(self, trams_valids: List[Any], nodes: Dict[str, Any]) -> List[str]:
        parts = []
        for i, t in enumerate(trams_valids):
            ox_p, oy_p = self.pantalla[t.origen]
            dx_p, dy_p = self.pantalla[t.desti]
            node_orig = nodes.get(t.origen)
            node_dest = nodes.get(t.desti)

            if t.origen == "Comptador":
                oy_p -= 20
                if getattr(node_orig, 'te_regulador_sortida', False):
                    oy_p -= 16
                oy_p -= 10
            elif t.origen == "Clau_Edifici":
                oy_p -= 15
                if getattr(node_orig, 'te_regulador_sortida', False):
                    oy_p -= 16
            if t.desti == "Comptador" or t.desti == "Clau_Edifici":
                dy_p -= 20

            ox_aj, oy_aj, dx_aj, dy_aj = DibuixantTrams.ajustar_punts_per_simbol(
                ox_p, oy_p, dx_p, dy_p, node_orig, node_dest
            )
            sw = 1.5 if t.diam_int < 25 else (2.5 if t.diam_int < 35 else 4.0)
            tram_key = f"{t.origen}_{t.desti}"
            if tram_key in self.trams_amb_tall:
                parts.append(DibuixantTrams.tram_amb_tall(ox_aj, oy_aj, dx_aj, dy_aj, sw))
            else:
                parts.append(DibuixantTrams.tram_simple(ox_aj, oy_aj, dx_aj, dy_aj, sw))

            for pm in self.info.get("passamurs", []):
                pm_orig = pm.get("origen")
                pm_dest = pm.get("desti")
                if (pm_orig == t.origen and pm_dest == t.desti) or (pm_orig == t.desti and pm_dest == t.origen):
                    dist_req = float(pm.get("distancia", 0))
                    llarg_req = float(pm.get("llargada", 0.3))
                    nom_pm = pm.get("nom", "")
                    if pm_orig == t.desti:
                        dist_eff = t.longitud - dist_req - llarg_req
                    else:
                        dist_eff = dist_req
                    if t.longitud > 0:
                        vxl_real = dx_aj - ox_aj
                        vyl_real = dy_aj - oy_aj
                        screen_len = math.hypot(vxl_real, vyl_real)
                        if screen_len > 0:
                            ratio_center = (dist_eff + llarg_req/2.0) / t.longitud
                            cx_pm = ox_aj + ratio_center * vxl_real
                            cy_pm = oy_aj + ratio_center * vyl_real
                            w_px = max(10, (llarg_req / t.longitud) * screen_len)
                            angle_pm = math.degrees(math.atan2(vyl_real, vxl_real))
                            parts.append(DibuixantTrams.dibuixar_passamur(cx_pm, cy_pm, angle_pm, w_px, nom_pm))

            diam_net = t.diam_comercial
            if "Coure" in diam_net:
                parts_str = diam_net.split(" ")
                if len(parts_str) >= 3:
                    outer = parts_str[1].split("x")[0]
                    inner = parts_str[2].replace("(", "")
                    diam_net = f"Cu {outer}/{inner}"
            elif "Acero" in diam_net:
                parts_str = diam_net.split(" ")
                if len(parts_str) >= 2:
                    diam_net = f"Ac {parts_str[1]}"
            text_str = f"{diam_net} (L={t.longitud:.1f}m)"
            mx, my = (ox_p + dx_p) / 2, (oy_p + dy_p) / 2
            parts.append(f'<text class="tc" style="fill: #111;" x="{mx}" y="{my-15}" text-anchor="middle">{text_str}</text>')
        return parts

    def _dibuixar_nodes(self, nodes: Dict[str, Any]) -> List[str]:
        parts = []
        for nom, nd in nodes.items():
            if nom not in self.pantalla:
                continue
            cx, cy = self.pantalla[nom]
            tipus_node = getattr(nd, 'tipus', '')
            connex = self.connexions.get(nom, [])
            if nom == "Comptador":
                parts.append(DibuixantNodes.comptador(cx, cy, nd, connex))
            elif nom == "Clau_Edifici":
                parts.append(DibuixantNodes.clau_edifici(cx, cy, nd, connex))
            elif tipus_node == "armari":
                parts.append(DibuixantNodes.armari(cx, cy, nd, connex))
            elif tipus_node == "aparell":
                parts.append(DibuixantNodes.aparell(cx, cy, nd, connex))
            elif tipus_node == "abonat":
                parts.append(DibuixantNodes.abonat(cx, cy, nd, connex))
            elif tipus_node == "clau":
                angle = self.angles_clau.get(nom, 0)
                parts.append(DibuixantNodes.clau(cx, cy, nd, connex, angle))
            elif tipus_node == "colze":
                parts.append(DibuixantNodes.colze(cx, cy, nd, connex))
            elif tipus_node == "derivacio":
                parts.append(DibuixantNodes.derivacio(cx, cy, nd, connex))
            elif tipus_node == "centralitzacio":
                parts.append(DibuixantNodes.centralitzacio(cx, cy, nd, connex))
            else:
                parts.append(DibuixantNodes.generic(cx, cy, nd, connex))
        return parts

    def _caixeti_info(self, W: int, H: int) -> str:
        tipus_inst = self.tipus_inst
        titol = "ISOMÈTRIC INDIVIDUAL (IRI)" if tipus_inst == "IRI" else "ISOMÈTRIC COMUNITARI (IRC)"
        return f'''
        <rect x="20" y="{H-110}" width="380" height="90" fill="#f8f9fa" stroke="#bdc3c7" stroke-width="1.5"/>
        <text class="ts" style="fill: #111;" x="30" y="{H-90}" font-weight="bold">{titol}</text>
        <text class="tc" style="fill: #111;" x="30" y="{H-70}" font-weight="normal">Projecte: {self.info.get("projecte", "")}</text>
        <text class="tc" style="fill: #111;" x="30" y="{H-55}" font-weight="normal">Client: {self.info.get("client", "")}</text>
        <text class="tc" style="fill: #111;" x="30" y="{H-40}" font-weight="normal">Gas: {self.info.get("gas_nom", "")} - Pressió: {self.info.get("pressio", "")} mbar</text>
        <text class="tc" style="fill: #111;" x="30" y="{H-25}" font-weight="normal">Escala automàtica | Tubs llargs abreviats amb símbol de tall</text>
        '''

    def _estils_css(self) -> str:
        return '''
        <style>
            .ts { font-family: Arial, sans-serif; font-size: 12px; }
            .tc { font-size: 10px; font-weight: bold; font-family: Arial, sans-serif; }
            .accessori-label { font-size: 9px; fill: #2980b9; font-weight: bold; font-family: Arial, sans-serif;}
            .node-label { font-size: 11px; font-weight: bold; font-family: Arial, sans-serif;}
            .legenda-titol { font-size: 12px; font-weight: bold; fill: #2c3e50; font-family: Arial, sans-serif;}
            .legenda-text { font-size: 10px; fill: #222; font-family: Arial, sans-serif;}
        </style>
        '''

    def _svg_buit(self, missatge: str) -> str:
        return f'''
        <svg width="600" height="200" xmlns="http://www.w3.org/2000/svg">
            <rect width="100%" height="100%" fill="#ffffff" stroke="none"/>
            <text x="20" y="40" font-family="Arial" font-size="14" fill="#333">{missatge}</text>
        </svg>
        '''


# ---------- Funció de compatibilitat ----------
def generar_svg_isometric(xarxa: Any, info: Dict[str, Any]) -> str:
    renderer = RendererIsometric(xarxa, info)
    return renderer.render()
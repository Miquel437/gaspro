#!/usr/bin/env python3
"""
Integrador de Millores per GasPro
Combina totes les millores en un sol mòdul d'integració
"""

from mejoras_ui_gaspro_v2 import integrar_mejoras_avanzadas
from autosave_manager import integrar_autosave
from template_manager import integrar_plantillas
from export_manager import integrar_exportacion
from help_system import integrar_ayuda

def integrar_todas_mejoras(clase_principal):
    """
    Integra totes les millores a la classe principal de GasPro
    
    Aquesta funció aplica:
    1. Millores d'UI avançades
    2. Sistema d'autoguardat
    3. Gestor de plantilles
    4. Exportació multi-format
    5. Sistema d'ajuda contextual
    """
    
    # Aplicar millores en ordre
    clase_principal = integrar_mejoras_avanzadas(clase_principal)
    clase_principal = integrar_autosave(clase_principal)
    clase_principal = integrar_plantillas(clase_principal)
    clase_principal = integrar_exportacion(clase_principal)
    clase_principal = integrar_ayuda(clase_principal)
    
    # Afegir mètode per inicialitzar totes les millores
    def inicializar_mejoras_completas(self):
        """Inicialitza totes les millores integrades"""
        try:
            # Configurar tema per defecte
            self.aplicar_tema('Clar')
            
            # Configurar tooltips avançats
            self.configurar_tooltips_avanzados()
            
            # Iniciar autoguardat amb dades inicials
            datos_iniciales = self._obtener_datos_autosave()
            if datos_iniciales:
                self.iniciar_autosave(datos_iniciales)
            
            print("✅ Totes les millores inicialitzades correctament")
            
        except Exception as e:
            print(f"⚠️  Error inicialitzant millores: {e}")
    
    clase_principal.inicializar_mejoras_completas = inicializar_mejoras_completas
    
    return clase_principal

def _obtener_datos_autosave(self):
    """Mètode auxiliar per obtenir dades per a autosave"""
    try:
        return {
            'client': getattr(self, 'in_client', '').text(),
            'projecte': getattr(self, 'in_projecte', '').text(),
            'tipus_instalacio': getattr(self, 'cb_tipus_inst', '').currentText()
        }
    except AttributeError:
        return {}

# Afegir mètode auxiliar a la classe
integrar_todas_mejoras._obtener_datos_autosave = _obtener_datos_autosave

# Instruccions d'ús
USO = """
🎯 COM INTEGRAR TOTES LES MILLORES A GASPRO:

1. Al teu main.py, afegeix aquestes importacions:

   from integrador_mejoras import integrar_todas_mejoras
   from mejoras_ui_gaspro_v2 import UIMejorasAvanzadas

2. Abans de crear l'aplicació, afegeix:

   # Aplica el tema modern
   UIMejorasAvanzadas.aplicar_tema('Clar')

3. Després de la definició de la classe AplicacioGas, afegeix:

   # Integra totes les millores
   AplicacioGas = integrar_todas_mejoras(AplicacioGas)

4. Al constructor de AplicacioGas, afegeix al final:

   # Inicialitza totes les millores
   self.inicializar_mejoras_completas()

5. Afegeix botons addicionals a la UI:

   - Botó d'ajuda: self.btn_ayuda.clicked.connect(self.mostrar_ayuda)
   - Botó de plantilles: self.btn_plantillas.clicked.connect(self.abrir_gestor_plantillas)
   - Botó d'exportació: self.btn_exportar.clicked.connect(self.exportar_projecte)

🛠️ FUNCIONALITATS AFEGIDES:

• 🎨 Temes visuals (Clar, Fosc, Verd)
• 💾 Autoguardat automàtic cada 5 minuts
• 📁 Gestor de plantilles de projectes
• 📤 Exportació a PDF, Excel, JSON i CSV
• ❓ Sistema d'ajuda contextual integrat
• 🔧 Validacions avançades d'inputs
• 💡 Tooltips informatius
• ⚡ Shortcuts i accessos ràpids

¡La teva aplicació GasPro ara serà molt més potent i fàcil d'utilitzar!
"""

if __name__ == "__main__":
    print("Integrador de Millores per GasPro")
    print("=" * 50)
    print(USO)
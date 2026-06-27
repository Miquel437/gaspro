# config.py
"""Mòdul de configuració central del projecte GasPro.

Aquest mòdul conté totes les rutes, constants i paràmetres globals
de l'aplicació, utilitzant `pathlib` per a portabilitat Unix/Linux.
"""

from pathlib import Path
from typing import Final

# ============================================================================
# Directoris base
# ============================================================================
BASE_DIR: Final[Path] = Path(__file__).resolve().parent

# Directori per defecte dels projectes (es pot sobreescriure per l'usuari)
DEFAULT_PROJECTS_DIR: Final[Path] = BASE_DIR / "Projectes"

# Directori de logs
LOG_DIR: Final[Path] = BASE_DIR / "logs"

# Directori de traduccions (si s'utilitzen)
LOCALE_DIR: Final[Path] = BASE_DIR / "locale"

# ============================================================================
# Configuració de logs
# ============================================================================
LOG_FILE: Final[Path] = LOG_DIR / "gaspro.log"
LOG_MAX_BYTES: Final[int] = 5 * 1024 * 1024   # 5 MB
LOG_BACKUP_COUNT: Final[int] = 3
LOG_FORMAT: Final[str] = '%(asctime)s - %(name)s - %(levelname)s - %(message)s'

# ============================================================================
# Configuració de la base de dades
# ============================================================================
DATABASE_NAME: Final[str] = "gas_canonades.db"
DATABASE_PATH: Final[Path] = BASE_DIR / DATABASE_NAME

# ============================================================================
# Configuració gràfica (isomètric)
# ============================================================================
ISOMETRIC_MAX_WIDTH: Final[int] = 700
ISOMETRIC_MAX_HEIGHT: Final[int] = 500
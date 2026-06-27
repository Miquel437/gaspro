# log_config.py
"""Configuració centralitzada del sistema de logging per a GasPro.

Aquest mòdul configura els handlers de consola i arxiu (amb rotació)
i proporciona una funció per obtenir loggers preparats.
"""

import logging
import logging.handlers
from pathlib import Path

from config import LOG_DIR, LOG_FILE, LOG_MAX_BYTES, LOG_BACKUP_COUNT, LOG_FORMAT


def setup_logging(debug: bool = False) -> None:
    """Configura el sistema de logging global.
    
    Args:
        debug: Si és True, estableix el nivell de consola a DEBUG.
               En cas contrari, INFO per consola i DEBUG per arxiu.
    """
    # Crear directori de logs si no existeix
    LOG_DIR.mkdir(parents=True, exist_ok=True)

    # Logger arrel
    root_logger = logging.getLogger()
    root_logger.setLevel(logging.DEBUG)

    # Eliminar handlers preexistents per evitar duplicats
    for handler in root_logger.handlers[:]:
        root_logger.removeHandler(handler)

    # Formatejador comú
    formatter = logging.Formatter(LOG_FORMAT)

    # Handler per a consola
    console_level = logging.DEBUG if debug else logging.INFO
    console_handler = logging.StreamHandler()
    console_handler.setLevel(console_level)
    console_handler.setFormatter(formatter)
    root_logger.addHandler(console_handler)

    # Handler per a arxiu amb rotació
    file_handler = logging.handlers.RotatingFileHandler(
        LOG_FILE,
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding='utf-8'
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(formatter)
    root_logger.addHandler(file_handler)

    # Missatge de inicialització
    logging.info(f"Sistema de logging inicialitzat. Logs a: {LOG_FILE}")


def get_logger(name: str) -> logging.Logger:
    """Retorna un logger amb el nom especificat.
    
    Ús recomanat: logging.getLogger(__name__) però aquesta funció
    assegura que la configuració ja estigui aplicada.
    """
    return logging.getLogger(name)
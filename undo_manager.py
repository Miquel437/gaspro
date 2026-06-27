"""
Gestor d'Undo/Redo per al disseny de xarxes de GasPro.

Utilitza el patró Command per guardar l'estat complet de la xarxa
abans i després de cada operació.
"""

import copy
import logging
from typing import Optional, Callable

logger = logging.getLogger(__name__)


class UndoManager:
    """
    Gestor d'Undo/Redo.

    Guarda snapshots de l'estat de la xarxa per permetre desfer/refer accions.
    Cada acció guarda l'estat ABANS (per undo) i l'estat DESPRÉS (per redo).
    """

    def __init__(self, max_undos: int = 50):
        self._undo_stack: list = []
        self._redo_stack: list = []
        self._max_undos = max_undos
        self._current_state = None  # Estat actual de la xarxa
        self._on_change: Optional[Callable] = None  # Callback per actualitzar UI

    def set_on_change_callback(self, callback: Optional[Callable]) -> None:
        """Estableix un callback que es cridarà quan canviï la pila (per activar/desactivar botons)."""
        self._on_change = callback

    def _notify_change(self) -> None:
        if self._on_change:
            self._on_change()

    def save_snapshot(self, xarxa) -> None:
        """
        Guarda l'estat actual de la xarxa com a snapshot.
        S'ha de cridar ABANS de fer qualsevol canvi.
        """
        if xarxa is None:
            return

        # Guardem una còpia profunda de la xarxa
        snapshot = self._deep_copy_xarxa(xarxa)

        # Si ja teníem un estat actual, el guardem a la pila d'undo
        if self._current_state is not None:
            self._undo_stack.append(self._current_state)
            # Limitar la mida de la pila
            if len(self._undo_stack) > self._max_undos:
                self._undo_stack.pop(0)

        self._current_state = snapshot

        # En guardar un nou snapshot, netegem la pila de redo
        self._redo_stack.clear()
        self._notify_change()

    def undo(self, xarxa_actual) -> Optional[object]:
        """
        Desfà l'última acció.
        Retorna l'snapshot a restaurar, o None si no hi ha res per desfer.
        """
        if not self._undo_stack:
            logger.info("No hi ha accions per desfer.")
            return None

        # Guardem l'estat actual a la pila de redo
        if xarxa_actual is not None:
            self._redo_stack.append(self._deep_copy_xarxa(xarxa_actual))

        # Recuperem l'últim snapshot de la pila d'undo
        snapshot = self._undo_stack.pop()
        self._current_state = snapshot
        self._notify_change()
        logger.info(f"Undo: {len(self._undo_stack)} accions restants.")
        return snapshot

    def redo(self, xarxa_actual) -> Optional[object]:
        """
        Refà l'última acció desfeta.
        Retorna l'snapshot a restaurar, o None si no hi ha res per refer.
        """
        if not self._redo_stack:
            logger.info("No hi ha accions per refer.")
            return None

        # Guardem l'estat actual a la pila d'undo
        if xarxa_actual is not None:
            self._undo_stack.append(self._deep_copy_xarxa(xarxa_actual))

        # Recuperem l'últim snapshot de la pila de redo
        snapshot = self._redo_stack.pop()
        self._current_state = snapshot
        self._notify_change()
        logger.info(f"Redo: {len(self._redo_stack)} accions restants.")
        return snapshot

    def can_undo(self) -> bool:
        """Retorna True si hi ha accions per desfer."""
        return len(self._undo_stack) > 0

    def can_redo(self) -> bool:
        """Retorna True si hi ha accions per refer."""
        return len(self._redo_stack) > 0

    def clear(self) -> None:
        """Neteja totes les piles."""
        self._undo_stack.clear()
        self._redo_stack.clear()
        self._current_state = None
        self._notify_change()

    def get_undo_count(self) -> int:
        return len(self._undo_stack)

    def get_redo_count(self) -> int:
        return len(self._redo_stack)

    def _deep_copy_xarxa(self, xarxa) -> object:
        """
        Fa una còpia profunda de la xarxa.
        """
        try:
            return copy.deepcopy(xarxa)
        except Exception as e:
            logger.error(f"Error fent còpia de la xarxa: {e}")
            return None

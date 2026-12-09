"""Registro en memoria de tickets de WebSocket consumidos (uso único).

Un ticket de WebSocket solo puede abrir la conexión una vez (L-01): al usarse
se registra su ``jti`` y cualquier reintento con el mismo ticket se rechaza.
Los tickets viven pocos segundos (``CRM_WS_TICKET_TTL_SEGUNDOS``), así que el
registro se purga solo. Vive en el proceso (una sola réplica del backend).
"""

import time
from threading import Lock

from app.core.config import settings


class TicketsWebsocket:
    def __init__(self, ttl_segundos: float):
        self._ttl = ttl_segundos
        # jti -> instante (monotónico) en que deja de estar bloqueado
        self._consumidos: dict[str, float] = {}
        self._lock = Lock()

    def consumir(self, jti: str) -> bool:
        """Marca ``jti`` como usado.

        Devuelve ``True`` si es el primer uso y ``False`` si el ticket ya se
        había usado (reintento / replay).
        """
        ahora = time.monotonic()
        with self._lock:
            for clave in [k for k, exp in self._consumidos.items() if exp <= ahora]:
                del self._consumidos[clave]
            if jti in self._consumidos:
                return False
            self._consumidos[jti] = ahora + self._ttl
            return True


# El registro dura lo que vive el ticket (y un margen): basta para bloquear
# cualquier replay dentro de la vigencia del ticket.
tickets_websocket = TicketsWebsocket(
    ttl_segundos=float(settings.CRM_WS_TICKET_TTL_SEGUNDOS) + 10.0
)
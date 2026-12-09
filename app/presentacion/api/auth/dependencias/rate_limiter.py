"""Rate limiter en memoria para endpoints sensibles (login).

No requiere dependencias externas. Los contadores viven en el proceso y se
limpian al expirar su ventana (válido para una sola réplica del backend; con
más réplicas habría que compartirlos en Redis o BD).

Dos capas:
  * Límite por petición (ventana deslizante) por RUT normalizado e IP real.
  * Bloqueo progresivo por cuenta: tras varios fallos de login se bloquea la
    cuenta durante unos minutos; un login exitoso lo reinicia.

Uso:
    from app.presentacion.api.auth.dependencias.rate_limiter import (
        rate_limit_login, registrar_fallo_login, registrar_exito_login,
    )

    @router.post('/login', dependencies=[Depends(rate_limit_login)])
    def login(...): ...
"""

import json
import logging
import time
from collections import defaultdict
from threading import Lock

from fastapi import HTTPException, Request, status

from app.infraestructura.auditoria.resolucion_ip import resolver_ip_origen
from app.infraestructura.lib.normalizar_rut import normalizar_rut

logger = logging.getLogger(__name__)


class _ContadorRateLimit:
    """Ventana deslizante simple por clave."""

    def __init__(self, max_intentos: int, ventana_segundos: int):
        self.max_intentos = max_intentos
        self.ventana_segundos = ventana_segundos
        self._intentos: dict[str, list[float]] = defaultdict(list)
        self._lock = Lock()

    def verificar(self, clave: str) -> None:
        ahora = time.monotonic()
        limite = ahora - self.ventana_segundos

        with self._lock:
            intentos = self._intentos[clave]
            # Limpiar intentos fuera de la ventana
            self._intentos[clave] = [t for t in intentos if t > limite]
            intentos = self._intentos[clave]

            if len(intentos) >= self.max_intentos:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="Demasiados intentos. Intente nuevamente en un minuto.",
                )

            intentos.append(ahora)


class _BloqueoProgresivo:
    """Bloquea una cuenta tras varios fallos de login y la libera al entrar."""

    def __init__(self, max_fallos: int, ventana_segundos: int, bloqueo_segundos: int):
        self.max_fallos = max_fallos
        self.ventana_segundos = ventana_segundos
        self.bloqueo_segundos = bloqueo_segundos
        self._fallos: dict[str, list[float]] = defaultdict(list)
        self._bloqueado_hasta: dict[str, float] = {}
        self._lock = Lock()

    def verificar(self, clave: str) -> None:
        ahora = time.monotonic()
        with self._lock:
            hasta = self._bloqueado_hasta.get(clave)
            if hasta is None:
                return
            if ahora < hasta:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=(
                        "Cuenta bloqueada temporalmente por intentos fallidos. "
                        "Intente más tarde."
                    ),
                )
            del self._bloqueado_hasta[clave]

    def registrar_fallo(self, clave: str) -> None:
        ahora = time.monotonic()
        limite = ahora - self.ventana_segundos
        with self._lock:
            fallos = [t for t in self._fallos[clave] if t > limite]
            fallos.append(ahora)
            self._fallos[clave] = fallos
            if len(fallos) >= self.max_fallos:
                self._bloqueado_hasta[clave] = ahora + self.bloqueo_segundos
                self._fallos[clave] = []

    def registrar_exito(self, clave: str) -> None:
        with self._lock:
            self._fallos.pop(clave, None)
            self._bloqueado_hasta.pop(clave, None)


# 5 intentos por RUT por minuto
_limit_rut = _ContadorRateLimit(max_intentos=5, ventana_segundos=60)
# 20 intentos por IP por minuto
_limit_ip = _ContadorRateLimit(max_intentos=20, ventana_segundos=60)
# Bloqueo progresivo: 10 fallos en 15 minutos bloquean la cuenta 15 minutos.
_bloqueo = _BloqueoProgresivo(
    max_fallos=10,
    ventana_segundos=15 * 60,
    bloqueo_segundos=15 * 60,
)


def _clave_rut(rut: str | None) -> str | None:
    """Clave normalizada: distintos formatos del mismo RUT comparten límite."""
    rut_normalizado = normalizar_rut(rut)
    return f"rut:{rut_normalizado}" if rut_normalizado else None


def verificar_bloqueo_login(rut: str) -> None:
    """Lanza 429 si la cuenta está bloqueada por intentos fallidos."""
    clave = _clave_rut(rut)
    if clave:
        _bloqueo.verificar(clave)


def registrar_fallo_login(rut: str) -> None:
    """Registra un intento fallido (acumula hacia el bloqueo progresivo)."""
    clave = _clave_rut(rut)
    if clave:
        _bloqueo.registrar_fallo(clave)


def registrar_exito_login(rut: str) -> None:
    """Reinicia el contador de fallos y el bloqueo tras un login exitoso."""
    clave = _clave_rut(rut)
    if clave:
        _bloqueo.registrar_exito(clave)


async def rate_limit_login(request: Request) -> None:
    """Dependencia de FastAPI que limita intentos de login por RUT e IP.

    El RUT se normaliza antes de usarse como clave y la IP se resuelve con el
    mismo criterio anti-spoofing de la auditoría (M-06).
    """
    rut = ''
    try:
        body = await request.body()
        if body:
            datos = json.loads(body)
            if isinstance(datos, dict):
                rut = datos.get('rut', '')
    except (json.JSONDecodeError, UnicodeDecodeError, RuntimeError) as exc:
        # Body ilegible o cliente desconectado: fail-open solo al límite por RUT
        # (el límite por IP se aplica igual). Un body malformado no autentica.
        logger.debug('No se pudo leer el RUT del body para rate limit: %s', exc)

    ip = resolver_ip_origen(
        request.headers, request.client.host if request.client else None
    )

    clave_rut = _clave_rut(rut)
    if clave_rut:
        verificar_bloqueo_login(rut)
        _limit_rut.verificar(clave_rut)
    _limit_ip.verificar(f"ip:{ip}")

"""Endpoint WebSocket que avisa a los clientes cuándo refrescar sus alertas.

No recibe cookies de sesión: el navegador no envía la cookie ``token`` (que fija
Next.js en su propio origen) al conectar directo con el backend. Por eso el
cliente pide antes un ticket efímero a ``POST /auth/ws-ticket`` y lo manda como
query string.

El handshake de un WebSocket **no está cubierto por CORS**: el ``Origin`` se
valida manualmente contra ``settings.origenes_permitidos``.

El ticket incluye ``sid`` (id de sesión); el handshake valida que la sesión
sigua viva (no revocada) antes de aceptar la conexión.
"""

import asyncio
import logging
from uuid import UUID

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.aplicacion.auth.authentication_service import AuthenticationService
from app.core.config import settings
from app.core.hub_notificaciones import (
    EVENTO_CONEXION_ABIERTA,
    EVENTO_PING,
    EVENTO_SESION_REVOCADA,
    hub,
)
from app.core.tickets_websocket import tickets_websocket
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.dominio.usuario.usuario import Usuario
from app.presentacion.api.auth.dependencias.get_authentication_service import get_authentication_service_dependency
from app.presentacion.api.usuario.deps import get_repositorio_usuarios

logger = logging.getLogger(__name__)

router = APIRouter(prefix='/ws', tags=['WebSocket'])

PERMISO_REQUERIDO = 'VER_ALERTAS'
CODIGO_NO_AUTORIZADO = 1008


def _origen_permitido(websocket: WebSocket) -> bool:
    origen = websocket.headers.get('origin')
    # En producción el navegador siempre envía Origin: su ausencia se rechaza.
    # Solo en desarrollo se tolera (wscat, TestClient, que no plantean el riesgo
    # de un sitio cruzado).
    if not origen:
        return settings.CRM_ENTORNO != 'produccion'
    return origen in settings.origenes_permitidos


def _usuario_autorizado(
    repositorio_usuarios: RepositorioUsuarios,
    rut: str,
) -> Usuario | None:
    """Usuario habilitado con el permiso de alertas; ``None`` si no corresponde."""
    usuario = repositorio_usuarios.buscar(rut)
    if not usuario:
        logger.exception('No se pudo cargar el usuario %s para el WebSocket', rut)
        return None

    if not usuario.habilitado or usuario.eliminado:
        return None

    for rol in getattr(usuario, 'roles', []):
        for permiso in getattr(rol, 'permisos', []):
            if getattr(permiso, 'codigo', None) == PERMISO_REQUERIDO:
                return usuario

    return None


def _desempaquetar_ticket(
    ticket: str | None,
    authentication_service: AuthenticationService,
) -> tuple[str | None, str | None, str | None]:
    """Extrae (rut, sid, jti) del ticket. (None, None, None) si no es válido.

    L-01: solo sirve un ticket de WebSocket (``typ: ws`` / ``proposito: ws``) con
    ``sid`` y ``jti`` (fail-closed: sin sesión que validar ni identificador de
    uso único no se acepta la conexión).
    """
    if not ticket:
        return None, None, None
    payload = authentication_service.decodificar_token(ticket)
    if not payload or (
        payload.get('typ') != 'ws' and payload.get('proposito') != 'ws'
    ):
        return None, None, None
    rut = payload.get('rut')
    sid = payload.get('sid')
    jti = payload.get('jti')
    if not isinstance(rut, str) or not rut:
        return None, None, None
    if not isinstance(sid, str) or not sid:
        return None, None, None
    if not isinstance(jti, str) or not jti:
        return None, None, None
    return rut, sid, jti


async def _reenviar(
    websocket: WebSocket,
    cola: asyncio.Queue,
    sid: str,
    authentication_service: AuthenticationService,
) -> None:
    """Pasa los eventos del hub al cliente y mantiene viva la conexión.

    L-01 (3.5): ante la señal de sesión revocada, cada conexión revalida su
    propia sesión; si ya no está viva, cierra el canal (1008).
    """
    while True:
        try:
            payload = await asyncio.wait_for(
                cola.get(),
                timeout=settings.CRM_WS_HEARTBEAT_SEGUNDOS,
            )
        except asyncio.TimeoutError:
            await websocket.send_json({'evento': EVENTO_PING})
            continue
        if payload.get('evento') == EVENTO_SESION_REVOCADA:
            try:
                sesion = authentication_service.obtener_sesion_viva(UUID(sid))
            except Exception:
                sesion = None
            if sesion is None:
                await websocket.close(code=CODIGO_NO_AUTORIZADO)
                raise WebSocketDisconnect(CODIGO_NO_AUTORIZADO)
            continue
        await websocket.send_json(payload)


async def _escuchar(websocket: WebSocket) -> None:
    """Espera mensajes del cliente (o su desconexión)."""
    while True:
        await websocket.receive_text()


@router.websocket('/notificaciones')
async def ws_notificaciones(
    websocket: WebSocket,
    authentication_service: AuthenticationService = Depends(get_authentication_service_dependency),
    repositorio_usuarios: RepositorioUsuarios = Depends(get_repositorio_usuarios)
) -> None:
    if not _origen_permitido(websocket):
        await websocket.close(code=CODIGO_NO_AUTORIZADO)
        return

    rut, sid, jti = _desempaquetar_ticket(
        websocket.query_params.get('ticket'), authentication_service
    )
    if not rut or not sid or not jti:
        await websocket.close(code=CODIGO_NO_AUTORIZADO)
        return

    # L-01 (3.4): el ticket es de uso único. Un reintento con el mismo jti se
    # rechaza antes de validar nada más.
    if not tickets_websocket.consumir(jti):
        await websocket.close(code=CODIGO_NO_AUTORIZADO)
        return

    # Validar que la sesión siga viva (no revocada, no expirada).
    # Cualquier error (UUID inválido, BD caída, etc.) cierra con 1008 (fail-closed).
    try:
        sesion = authentication_service.obtener_sesion_viva(UUID(sid))
    except Exception:
        sesion = None
    if sesion is None:
        await websocket.close(code=CODIGO_NO_AUTORIZADO)
        return

    usuario = _usuario_autorizado(repositorio_usuarios, rut)
    if usuario is None:
        await websocket.close(code=CODIGO_NO_AUTORIZADO)
        return

    await websocket.accept()
    cola = hub.suscribir(usuario.rut)
    logger.info(
        'WebSocket de notificaciones abierto para %s (%s conexiones)',
        usuario.rut,
        hub.conexiones_de(usuario.rut),
    )

    try:
        await websocket.send_json({'evento': EVENTO_CONEXION_ABIERTA})

        while True:
            tareas = {
                asyncio.create_task(
                    _reenviar(websocket, cola, sid, authentication_service)
                ),
                asyncio.create_task(_escuchar(websocket)),
            }
            hechas, pendientes = await asyncio.wait(
                tareas,
                return_when=asyncio.FIRST_COMPLETED,
            )
            for tarea in pendientes:
                tarea.cancel()
            # Propaga WebSocketDisconnect / RuntimeError de la conexión cerrada.
            for tarea in hechas:
                tarea.result()
    except WebSocketDisconnect:
        logger.info(
            'WebSocket de notificaciones cerrado para %s (%s conexiones)',
            usuario.rut,
            hub.conexiones_de(usuario.rut),
        )
    finally:
        hub.desuscribir(usuario.rut, cola)

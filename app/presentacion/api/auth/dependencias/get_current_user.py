import re
from uuid import UUID

from fastapi import Depends, HTTPException, status, Request

from app.aplicacion.auth.authentication_service import AuthenticationService
from app.dominio.exceptions.cambio_password_requerido import CambioPasswordRequeridoException
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.dominio.usuario.usuario import Usuario
from app.infraestructura.auth.jwt_authentication_service import JwtAuthenticationService
from app.infraestructura.auth.repositorio_sesiones_postgres import RepositorioSesionesPostgres
from app.presentacion.api.usuario.deps import get_repositorio_usuarios


def get_authentication_service() -> AuthenticationService:
    return JwtAuthenticationService(RepositorioSesionesPostgres())


# Rutas permitidas mientras el usuario tenga un cambio de contraseña pendiente
# (flag marcada o contraseña vencida). Solo lo indispensable para cambiar la
# contraseña y cerrar la sesión: todo lo demás queda bloqueado.
_RUTA_PASSWORD_PROPIA = re.compile(r'^/usuarios/[^/]+/password$')
_RUTAS_PERMITIDAS_CAMBIO_PENDIENTE = (
    '/auth/me',
    '/auth/logout',
    '/auth/logout-all',
)


def _puede_operar_con_cambio_pendiente(path: str) -> bool:
    return (
        path in _RUTAS_PERMITIDAS_CAMBIO_PENDIENTE
        or bool(_RUTA_PASSWORD_PROPIA.match(path))
    )


def get_current_user(
    request: Request,
    authentication_service: AuthenticationService = Depends(get_authentication_service),
    repositorio_usuarios: RepositorioUsuarios = Depends(get_repositorio_usuarios)
) -> Usuario:

    token = request.cookies.get("token")

    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario no autenticado"
        )

    payload = authentication_service.decodificar_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario no autenticado"
        )

    # L-01: los tickets del WebSocket (claim `proposito`) no sirven como access
    # token: cada token tiene un único propósito.
    if payload.get("proposito") is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario no autenticado"
        )

    rut: str | None = payload.get("rut")
    sid_raw: str | None = payload.get("sid")

    if rut is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario no autenticado"
        )

    # L-01: todo access token debe estar ligado a una sesión (sin fail-open).
    if not sid_raw:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión inválida"
        )

    try:
        sesion_id = UUID(sid_raw)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión inválida"
        )

    sesion = authentication_service.obtener_sesion_viva(sesion_id)
    if sesion is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Sesión revocada o expirada"
        )

    # Expone el sid para que endpoints como ws-ticket lo usen
    request.state.sid = sid_raw

    usuario = repositorio_usuarios.buscar(rut)

    if not usuario:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario no autenticado"
        )

    if not usuario.habilitado:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario deshabilitado"
        )

    if usuario.eliminado:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Usuario eliminado"
        )

    # Cambio de contraseña pendiente (flag forzada o contraseña vencida): el
    # usuario no puede ejecutar ninguna acción hasta que la cambie. Solo se
    # permiten las rutas para cambiar la contraseña y cerrar la sesión.
    if usuario.requiere_cambio_password and not _puede_operar_con_cambio_pendiente(
        request.url.path
    ):
        raise CambioPasswordRequeridoException(
            'Debes cambiar tu contraseña para poder continuar'
        )

    # Expone la identidad en request.state para que el middleware de auditoría
    # pueda atribuir la petición sin volver a consultar la base de datos.
    request.state.usuario = usuario

    return usuario

"""Reautenticación con contraseña para acciones sensibles (L-10).

Antes de una acción sensible (cambio de roles, revocación de sesiones ajenas) se
exige la contraseña actual del actor: no basta una sesión abierta que pudo ser
robada. Es el equivalente al "sudo" o al "verifica que eres tú".
"""

from app.dominio.exceptions.usuario_no_autorizado import UsuarioNoAutorizadoException
from app.dominio.usuario.usuario import Usuario
from app.infraestructura.auth.jwt_authentication_service import JwtAuthenticationService

_verificador = JwtAuthenticationService()


def verificar_reautenticacion(usuario: Usuario, contrasena: str | None) -> None:
    """Lanza 401/403 si `contrasena` no es la contraseña actual de `usuario`."""
    if not contrasena or usuario.password_hash is None:
        raise UsuarioNoAutorizadoException('Reautenticación requerida')
    if not _verificador.verificar_password(contrasena, usuario.password_hash):
        raise UsuarioNoAutorizadoException('Contraseña de reautenticación incorrecta')
import re

from pydantic import BaseModel, field_validator

from app.presentacion.api.rol.dto.rol_json import RolJson
from app.presentacion.api.usuario.dto.usuario_json import UsuarioJson


class IniciarSesionRequest(BaseModel):
    rut: str
    password: str

    @field_validator('rut')
    @classmethod
    def normalizar_rut(cls, v: str) -> str:
        clean = re.sub(r'[^0-9kK]', '', v).upper()
        if len(clean) <= 1:
            return clean
        return f"{clean[:-1]}-{clean[-1]}"


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expire_minutes: int
    usuario: UsuarioJson


class RefreshRequest(BaseModel):
    refresh_token: str


class RefreshResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expire_minutes: int


class SesionUsuarioResponse(BaseModel):
    """Sesión del usuario autenticado con roles y permisos frescos desde BD.

    Los permisos no viajan en el JWT (la lista es O(100+) y su peso en las
    cookies de rotación disparaba los 502 de nginx por proxy_buffer_size):
    el frontend los obtiene de aquí para el renderizado condicional.
    """
    rut: str
    nombre: str
    roles: list[RolJson]
    permisos: list[str]
    # Rotación de contraseñas: true cuando el usuario tiene el cambio de
    # contraseña pendiente (flag forzada o contraseña vencida). El frontend
    # lo usa para obligar el cambio antes de dejarlo operar.
    requiere_cambio_password: bool = False

import re

from pydantic import BaseModel, ConfigDict, field_validator


class RegistrarUsuarioRequest(BaseModel):
    """Datos básicos para el alta de usuario.

    Decisión D-B: no incluye roles. Se asignan en un paso posterior con
    USUARIO_ASIGNAR_ROLES. La contraseña temporal la genera el sistema
    (decisión D-C) y se devuelve una sola vez en la respuesta.

    `extra='forbid'` hace que un campo prohibido (password, codigo_roles,
    habilitado) llegue como error de validación en lugar de ignorarse en
    silencio.
    """

    model_config = ConfigDict(extra='forbid')

    rut: str
    nombre: str
    correo: str | None
    telefono: str | None
    id_sucursal: int
    meta_mensual_uf: int | None
    porcentaje_comision: float | None

    @field_validator('rut')
    @classmethod
    def normalizar_rut(cls, v: str) -> str:
        clean = re.sub(r'[^0-9kK]', '', v).upper()
        if len(clean) <= 1:
            return clean
        return f"{clean[:-1]}-{clean[-1]}"

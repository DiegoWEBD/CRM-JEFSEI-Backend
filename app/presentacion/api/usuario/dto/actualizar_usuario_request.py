import re

from pydantic import BaseModel, ConfigDict, field_validator


class ActualizarUsuarioRequest(BaseModel):
    """Datos básicos de un usuario.

    Decisión D-1a: la contraseña, los roles y el estado habilitado se
    gestionan por endpoints separados. `extra='forbid'` hace que un campo
    prohibido llegue como error de validación en lugar de ignorarse en
    silencio, que era el vector de escalada de M-08.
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

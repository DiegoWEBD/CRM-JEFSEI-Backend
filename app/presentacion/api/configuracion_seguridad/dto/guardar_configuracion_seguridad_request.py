from pydantic import BaseModel


class GuardarConfiguracionSeguridadRequest(BaseModel):
    """Vigencia máxima de la contraseña.

    `vigencia_password_unidad` es 'DIAS' o 'MESES'. Ambos en null desactivan
    la vigencia (las contraseñas no vencen).
    """
    vigencia_password_valor: int | None = None
    vigencia_password_unidad: str | None = None

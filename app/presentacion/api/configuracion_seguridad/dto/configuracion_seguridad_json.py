from pydantic import BaseModel


class ConfiguracionSeguridadJson(BaseModel):
    """Política de contraseñas del sistema.

    Con `vigencia_password_valor` y `vigencia_password_unidad` en null la
    vigencia máxima está desactivada (las contraseñas no vencen).
    """
    vigencia_password_valor: int | None = None
    vigencia_password_unidad: str | None = None
    actualizado_por: str | None = None
    actualizado_en: str | None = None

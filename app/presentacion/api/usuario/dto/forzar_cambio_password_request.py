from pydantic import BaseModel


class ForzarCambioPasswordRequest(BaseModel):
    """Con `obligatorio=true` el usuario debe cambiar su contraseña antes de
    volver a usar el sistema; con `false` se quita esa obligación."""
    obligatorio: bool = True

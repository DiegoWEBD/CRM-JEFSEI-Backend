from pydantic import BaseModel


class RegistrarUsuarioResponse(BaseModel):
    message: str
    # Contraseña temporal generada por el sistema. Se devuelve una sola vez
    # y no se almacena en claro en ningún lado (decisión D-C).
    contrasena_temporal: str


class RestablecerPasswordTemporalResponse(BaseModel):
    message: str
    contrasena_temporal: str

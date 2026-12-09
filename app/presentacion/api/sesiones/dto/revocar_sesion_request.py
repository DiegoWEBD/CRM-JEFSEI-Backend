from pydantic import BaseModel


class RevocarSesionRequest(BaseModel):
    # L-10: contraseña actual del actor para reautenticarse (revocar sesiones
    # ajenas es una acción sensible).
    contrasena_reautenticacion: str
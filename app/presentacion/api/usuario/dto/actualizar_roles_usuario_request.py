from pydantic import BaseModel


class ActualizarRolesUsuarioRequest(BaseModel):
    codigo_roles: list[str]
    # L-10: contraseña actual del actor para reautenticarse (cambiar roles es
    # una acción sensible).
    contrasena_reautenticacion: str

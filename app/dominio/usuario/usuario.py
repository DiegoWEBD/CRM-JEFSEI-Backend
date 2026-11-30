from datetime import datetime, timezone
from app.dominio.rol.rol import Rol
from app.dominio.sucursal.sucursal import Sucursal

class Usuario:
    def __init__(
        self, 
        rut: str, 
        nombre: str, 
        correo: str | None = None, 
        telefono: str | None = None, 
        sucursal: Sucursal | None = None,
        habilitado: bool = True,
        eliminado: bool = False,
        meta_mensual_uf: int | None = None,
        roles: list[Rol] = [], 
        password_hash: str | None = None,
        fecha_registro: datetime = datetime.now(tz=timezone.utc),
        porcentaje_comision: float | None = None,
        fecha_cambio_password: datetime | None = None,
        cambio_password_obligatorio: bool = False,
        requiere_cambio_password: bool = False,
    ):
        self.rut = rut
        self.correo = correo
        self.nombre = nombre
        self.telefono = telefono
        self.sucursal = sucursal
        self.password_hash = password_hash
        self.roles = roles
        self.meta_mensual_uf = meta_mensual_uf
        self.fecha_registro = fecha_registro
        self.habilitado = habilitado
        self.eliminado = eliminado
        self.porcentaje_comision = porcentaje_comision
        # Rotación de contraseñas: última vez que el usuario cambió su
        # contraseña y flag de cambio obligatorio forzado por un administrador.
        self.fecha_cambio_password = fecha_cambio_password
        self.cambio_password_obligatorio = cambio_password_obligatorio
        # Calculado por el repositorio contra la política vigente: true cuando
        # la flag está marcada o la contraseña venció.
        self.requiere_cambio_password = requiere_cambio_password

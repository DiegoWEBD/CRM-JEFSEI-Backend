from datetime import datetime, timezone

from app.aplicacion.auth.authentication_service import AuthenticationService
from app.dominio.exceptions.recurso_ya_existe import RecursoYaExisteException
from app.dominio.sucursal.sucursal import Sucursal
from app.dominio.usuario.generar_password_temporal import generar_password_temporal
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.dominio.usuario.usuario import Usuario


class RegistrarUsuarioUseCase:
    """Alta de usuario con datos básicos.

    Decisiones D-B y D-C: el usuario se crea sin roles (se asignan en un
    paso posterior, con USUARIO_ASIGNAR_ROLES) y la contraseña temporal la
    genera el sistema y se muestra una sola vez.
    """

    def __init__(self, repositorio_usuarios: RepositorioUsuarios, authentication_service: AuthenticationService):
        self.repositorio_usuarios = repositorio_usuarios
        self.authentication_service = authentication_service

    def ejecutar(
        self,
        rut: str,
        nombre: str,
        correo: str | None,
        telefono: str | None,
        id_sucursal: int,
        meta_mensual_uf: int | None,
        porcentaje_comision: float | None,
    ) -> tuple[bool, str]:
        """Devuelve (ok, contraseña temporal). La contraseña solo se conoce aquí."""
        usuario = self.repositorio_usuarios.buscar(rut)

        if usuario:
            raise RecursoYaExisteException("El usuario ya existe")

        if correo and self.repositorio_usuarios.existe_correo(correo):
            raise RecursoYaExisteException("El correo ya está en uso")

        if telefono and self.repositorio_usuarios.existe_telefono(telefono):
            raise RecursoYaExisteException("El teléfono ya está en uso")

        password_temporal = generar_password_temporal()
        password_hash = self.authentication_service.hash_password(password_temporal)

        sucursal = Sucursal(id=id_sucursal, nombre='')

        nuevo_usuario = Usuario(
            rut=rut,
            nombre=nombre,
            correo=correo,
            telefono=telefono,
            sucursal=sucursal,
            password_hash=password_hash,
            roles=[],
            meta_mensual_uf=meta_mensual_uf,
            habilitado=True,
            eliminado=False,
            porcentaje_comision=porcentaje_comision,
            fecha_cambio_password=datetime.now(tz=timezone.utc),
            # Contraseña temporal generada por el sistema: el usuario debe
            # cambiarla en su primer inicio de sesión.
            cambio_password_obligatorio=True,
        )

        registrado = self.repositorio_usuarios.registrar(nuevo_usuario)
        return registrado, password_temporal

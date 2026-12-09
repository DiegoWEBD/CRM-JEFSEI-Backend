from app.aplicacion.auth.authentication_service import AuthenticationService
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.exceptions.recurso_ya_existe import RecursoYaExisteException
from app.dominio.sucursal.sucursal import Sucursal
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.dominio.usuario.usuario import Usuario


class ActualizarUsuarioUseCase:
    """Actualiza solo los datos básicos de un usuario.

    Decisión D-1a: la contraseña, los roles y el estado habilitado se
    gestionan por endpoints separados, con permisos propios. Un campo
    prohibido llega rechazado por el DTO (`extra='forbid'`), no se ignora.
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
    ) -> bool:
        existente = self.repositorio_usuarios.buscar(rut)

        if not existente:
            raise RecursoNoEncontradoException("El usuario no existe")

        if correo and correo != existente.correo and self.repositorio_usuarios.existe_correo(correo):
            raise RecursoYaExisteException("El correo ya está en uso")

        if telefono and telefono != existente.telefono and self.repositorio_usuarios.existe_telefono(telefono):
            raise RecursoYaExisteException("El teléfono ya está en uso")

        sucursal = Sucursal(id=id_sucursal, nombre='')

        usuario = Usuario(
            rut=rut,
            nombre=nombre,
            correo=correo,
            telefono=telefono,
            sucursal=sucursal,
            password_hash=existente.password_hash,
            roles=existente.roles,
            meta_mensual_uf=meta_mensual_uf,
            habilitado=existente.habilitado,
            eliminado=existente.eliminado,
            porcentaje_comision=porcentaje_comision,
            fecha_cambio_password=existente.fecha_cambio_password,
            cambio_password_obligatorio=existente.cambio_password_obligatorio,
        )

        return self.repositorio_usuarios.actualizar(usuario)

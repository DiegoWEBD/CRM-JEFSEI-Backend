from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios


class EliminarUsuarioUseCase:
    def __init__(self, repositorio_usuarios: RepositorioUsuarios):
        self.repositorio_usuarios = repositorio_usuarios

    def ejecutar(self, rut: str, usuario_ejecutor_rut: str) -> None:
        usuario = self.repositorio_usuarios.buscar(rut)

        if usuario is None:
            raise RecursoNoEncontradoException("Usuario no encontrado")

        if rut == usuario_ejecutor_rut:
            raise ConflictoEnAccionException('No puede eliminar su propia cuenta')

        self.repositorio_usuarios.eliminar(rut)

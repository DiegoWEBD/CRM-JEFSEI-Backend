from app.aplicacion.auditoria.dtos.contexto_peticion import ContextoPeticion
from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.aplicacion.auth.authentication_service import AuthenticationService
from app.dominio.auditoria.eventos_auditoria import EventoAuditoria, ResultadoAuditoria
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios


class HabilitarUsuarioUseCase:
    """Habilita o deshabilita el acceso de un usuario.

    Al deshabilitar se revocan sus sesiones activas: si no, seguiría operando
    con el token vigente hasta que expire o se recargue la página.
    """

    def __init__(
        self,
        repositorio_usuarios: RepositorioUsuarios,
        authentication_service: AuthenticationService,
        servicio_auditoria: ServicioAuditoria,
    ):
        self.repositorio_usuarios = repositorio_usuarios
        self.authentication_service = authentication_service
        self.servicio_auditoria = servicio_auditoria

    def ejecutar(
        self,
        rut: str,
        habilitado: bool,
        usuario_ejecutor_rut: str,
        usuario_ejecutor_nombre: str,
        contexto: ContextoPeticion,
    ) -> bool:
        existente = self.repositorio_usuarios.buscar(rut)

        if not existente or existente.eliminado:
            raise RecursoNoEncontradoException('El usuario no existe')

        if rut == usuario_ejecutor_rut and not habilitado:
            raise ConflictoEnAccionException('No puede deshabilitar su propia cuenta')

        if not self.repositorio_usuarios.marcar_habilitado(rut, habilitado):
            return False

        if not habilitado:
            self.authentication_service.revocar_todas_las_sesiones(
                rut, motivo='usuario_deshabilitado'
            )

        self.servicio_auditoria.registrar_accion_negocio(
            evento=EventoAuditoria.ACTUALIZAR,
            resultado=ResultadoAuditoria.EXITO,
            contexto=contexto,
            rut_usuario=usuario_ejecutor_rut,
            nombre_usuario=usuario_ejecutor_nombre,
            entidad_tipo='USUARIO',
            entidad_id=rut,
            detalle=(
                f'{"Habilitó" if habilitado else "Deshabilitó"} el acceso '
                f'del usuario {rut}'
                + ('' if habilitado else '; se revocaron sus sesiones activas')
            ),
        )

        return True

from app.aplicacion.auditoria.dtos.contexto_peticion import ContextoPeticion
from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.aplicacion.auth.authentication_service import AuthenticationService
from app.dominio.auditoria.eventos_auditoria import EventoAuditoria, ResultadoAuditoria
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.usuario.generar_password_temporal import generar_password_temporal
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios


class RestablecerPasswordTemporalUseCase:
    """Genera una contraseña temporal para un usuario y la devuelve una sola vez.

    Decisión D-C: la contraseña la genera el sistema, se muestra una sola vez
    en la respuesta y obliga a cambiarla en el próximo inicio de sesión. Se
    revocan las sesiones activas del usuario para que la clave vieja deje de
    servir de inmediato.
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
        usuario_ejecutor_rut: str,
        usuario_ejecutor_nombre: str,
        contexto: ContextoPeticion,
    ) -> tuple[bool, str]:
        """Devuelve (ok, contraseña temporal). La contraseña no se registra en auditoría."""
        existente = self.repositorio_usuarios.buscar(rut)

        if not existente or existente.eliminado:
            raise RecursoNoEncontradoException('El usuario no existe')

        password_temporal = generar_password_temporal()
        password_hash = self.authentication_service.hash_password(password_temporal)

        if not self.repositorio_usuarios.restablecer_password_temporal(rut, password_hash):
            return False, ''

        self.authentication_service.revocar_todas_las_sesiones(
            rut, motivo='password_reset_admin'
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
                f'Restableció la contraseña del usuario {rut} con una '
                f'contraseña temporal; se revocaron sus sesiones activas'
            ),
        )

        return True, password_temporal

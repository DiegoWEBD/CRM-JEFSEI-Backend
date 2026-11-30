from app.aplicacion.auditoria.dtos.contexto_peticion import ContextoPeticion
from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.dominio.auditoria.eventos_auditoria import ResultadoAuditoria
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.dominio.usuario.usuario import Usuario

EVENTO_FORZAR_CAMBIO_PASSWORD = 'FORZAR_CAMBIO_PASSWORD'


class ForzarCambioPasswordUseCase:
    """Fuerza (o quita) la obligación de cambiar contraseña de un usuario.

    El usuario afectado queda bloqueado hasta que cambie su contraseña: el
    gate de autenticación no le deja ejecutar ninguna otra acción. Sus
    sesiones no se revocan para que aterrice directo en el formulario de
    cambio de contraseña.
    """

    def __init__(
        self,
        repositorio_usuarios: RepositorioUsuarios,
        servicio_auditoria: ServicioAuditoria,
    ):
        self.repositorio_usuarios = repositorio_usuarios
        self.servicio_auditoria = servicio_auditoria

    def ejecutar(
        self,
        rut: str,
        obligatorio: bool,
        usuario_ejecutor: Usuario,
        contexto: ContextoPeticion,
    ) -> bool:
        existente = self.repositorio_usuarios.buscar(rut)

        if not existente or existente.eliminado:
            raise RecursoNoEncontradoException('El usuario no existe')

        if not self.repositorio_usuarios.marcar_cambio_password_obligatorio(
            rut, obligatorio
        ):
            return False

        if obligatorio:
            detalle = (
                f'Forzó el cambio de contraseña del usuario {rut}: '
                'deberá cambiarla antes de volver a usar el sistema'
            )
        else:
            detalle = (
                f'Quitó la obligación de cambio de contraseña del usuario {rut}'
            )

        self.servicio_auditoria.registrar_accion_negocio(
            evento=EVENTO_FORZAR_CAMBIO_PASSWORD,
            resultado=ResultadoAuditoria.EXITO,
            contexto=contexto,
            rut_usuario=usuario_ejecutor.rut,
            nombre_usuario=usuario_ejecutor.nombre,
            entidad_tipo='USUARIO',
            entidad_id=rut,
            detalle=detalle,
        )

        return True

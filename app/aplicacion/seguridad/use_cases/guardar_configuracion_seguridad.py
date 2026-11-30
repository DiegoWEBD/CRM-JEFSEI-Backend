from app.aplicacion.auditoria.dtos.contexto_peticion import ContextoPeticion
from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.dominio.auditoria.eventos_auditoria import ResultadoAuditoria
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.seguridad.configuracion_seguridad import ConfiguracionSeguridad
from app.dominio.seguridad.repositorio_configuracion_seguridad import RepositorioConfiguracionSeguridad
from app.dominio.usuario.usuario import Usuario

EVENTO_ACTUALIZAR_POLITICA_PASSWORD = 'ACTUALIZAR_POLITICA_PASSWORD'


class GuardarConfiguracionSeguridadUseCase:
    """Actualiza la política de contraseñas del sistema (vigencia máxima).

    Al guardar, la vigencia se evalúa dinámicamente contra todas las
    contraseñas: los usuarios con la contraseña vencida quedan obligados a
    cambiarla en su próxima acción.
    """

    def __init__(
        self,
        repositorio_configuracion_seguridad: RepositorioConfiguracionSeguridad,
        servicio_auditoria: ServicioAuditoria,
    ):
        self.repositorio_configuracion_seguridad = repositorio_configuracion_seguridad
        self.servicio_auditoria = servicio_auditoria

    def ejecutar(
        self,
        vigencia_password_valor: int | None,
        vigencia_password_unidad: str | None,
        usuario_ejecutor: Usuario,
        contexto: ContextoPeticion,
    ) -> ConfiguracionSeguridad:
        configuracion = ConfiguracionSeguridad(
            vigencia_password_valor=vigencia_password_valor,
            vigencia_password_unidad=vigencia_password_unidad,
            actualizado_por=usuario_ejecutor.rut,
        )

        # Valida antes de persistir: también aplica si el caso de uso se
        # invoca fuera de la capa HTTP.
        configuracion.validar()

        if not self.repositorio_configuracion_seguridad.guardar(configuracion):
            raise ConflictoEnAccionException(
                'No se pudo guardar la política de contraseñas'
            )

        if configuracion.vigencia_habilitada:
            detalle = (
                f'Configuró la vigencia máxima de las contraseñas en '
                f'{vigencia_password_valor} {vigencia_password_unidad.lower()}'
            )
        else:
            detalle = 'Desactivó la vigencia máxima de las contraseñas'

        self.servicio_auditoria.registrar_accion_negocio(
            evento=EVENTO_ACTUALIZAR_POLITICA_PASSWORD,
            resultado=ResultadoAuditoria.EXITO,
            contexto=contexto,
            rut_usuario=usuario_ejecutor.rut,
            nombre_usuario=usuario_ejecutor.nombre,
            entidad_tipo='CONFIGURACION_SEGURIDAD',
            entidad_id='1',
            detalle=detalle,
        )

        return configuracion

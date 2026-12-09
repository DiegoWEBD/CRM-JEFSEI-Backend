from app.dominio.authorization.authorizacion_repository import AuthorizationRepository
from app.dominio.cuota.cuota import Cuota
from app.dominio.proceso_comercial.proceso_comercial import ProcesoComercial
from app.dominio.proceso_comercial.repositorio_procesos_comerciales import RepositorioProcesosComerciales
from app.dominio.prospecto.prospecto import Prospecto
from app.dominio.prospecto.repositorio_prospectos import RepositorioProspectos
from app.dominio.recordatorio.repositorio_recordatorios import RepositorioRecordatorios
from app.dominio.rol.repositorio_roles import RepositorioRoles
from app.dominio.solicitud_cotizacion.repositorio_solicitudes_cotizacion import RepositorioSolicitudesCotizacion
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.dominio.usuario.usuario import Usuario


class AuthorizationService:

    def __init__(
        self,
        authorization_repository: AuthorizationRepository,
        repositorio_prospectos: RepositorioProspectos,
        repositorio_usuarios: RepositorioUsuarios,
        repositorio_procesos_comerciales: RepositorioProcesosComerciales,
        repositorio_solicitudes_cotizacion: RepositorioSolicitudesCotizacion,
        repositorio_recordatorios: RepositorioRecordatorios | None = None,
        repositorio_roles: RepositorioRoles | None = None
    ):
        self.authorization_repository = authorization_repository
        self.repositorio_prospectos = repositorio_prospectos
        self.repositorio_usuarios = repositorio_usuarios
        self.repositorio_procesos_comerciales = repositorio_procesos_comerciales
        self.repositorio_solicitudes_cotizacion = repositorio_solicitudes_cotizacion
        self.repositorio_recordatorios = repositorio_recordatorios
        self.repositorio_roles = repositorio_roles

    def usuario_puede_asignar_roles(self, ejecutor: Usuario, codigo_roles: list[str]) -> bool:
        """Techo de privilegios (Fase 1.1): no se pueden otorgar roles cuyos
        permisos excedan los del ejecutor, salvo que tenga ADMINISTRAR_ROLES."""
        permisos_ejecutor = {p.codigo for r in ejecutor.roles for p in r.permisos}

        if 'ADMINISTRAR_ROLES' in permisos_ejecutor:
            return True

        if self.repositorio_roles is None:
            return False

        permisos_asignados = {
            p.codigo
            for r in self.repositorio_roles.obtener_con_permisos()
            if r.codigo in codigo_roles
            for p in r.permisos
        }

        return permisos_asignados.issubset(permisos_ejecutor)

    def usuario_puede_ver_prospecto(self, rut_usuario: str, id_prospecto) -> bool:
        return self.authorization_repository.usuario_puede_ver_prospecto(rut_usuario, id_prospecto)

    def usuario_puede_ver_solicitud_cotizacion(self, rut_usuario: str, id_solicitud: int) -> bool:
        return self.authorization_repository.usuario_puede_ver_solicitud_cotizacion(rut_usuario, id_solicitud)
    
    def usuario_puede_gestionar_renovacion(self, rut_usuario: str, numero_poliza: str) -> bool:
        return self.authorization_repository.usuario_puede_gestionar_renovacion(rut_usuario, numero_poliza)
    
    def usuario_puede_crear_proceso_comercial(self, usuario: Usuario, prospecto: Prospecto) -> bool:
        tiene_permiso = False

        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'ADMINISTRAR_PROCESOS_COMERCIALES'):
            tiene_permiso = True

        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'ADMINISTRAR_PROCESOS_COMERCIALES_PROPIOS'):
            tiene_permiso = True

        if not tiene_permiso:
            return False

        return True if prospecto.ejecutivo_comercial_asignado and prospecto.ejecutivo_comercial_asignado.rut == usuario.rut else False
    
    def usuario_puede_ver_procesos_comerciales(self, rut_usuario: str, id_prospecto: int) -> bool:
        return self.authorization_repository.usuario_puede_ver_procesos_comerciales(rut_usuario, id_prospecto)
    
    def usuario_puede_subir_poliza(self, rut_usuario: str, id_proceso_comercial: int) -> bool:
        return self.authorization_repository.usuario_puede_subir_poliza(rut_usuario, id_proceso_comercial)
    
    def usuario_puede_ver_poliza(self, rut_usuario: str, numero_poliza: str) -> bool:
        return self.authorization_repository.usuario_puede_ver_poliza(rut_usuario, numero_poliza)
    
    def usuario_puede_ver_plan_pago(self, rut_usuario: str, numero_poliza: str) -> bool:
        return self.authorization_repository.usuario_puede_ver_plan_pago(rut_usuario, numero_poliza)

    def usuario_puede_crear_plan_pago(self, rut_usuario: str, numero_poliza: str) -> bool:
        return self.authorization_repository.usuario_puede_crear_plan_pago(rut_usuario, numero_poliza)

    def usuario_puede_cancelar_poliza(self, rut_usuario: str, numero_poliza: str) -> bool:
        return self.authorization_repository.usuario_puede_cancelar_poliza(rut_usuario, numero_poliza)

    def usuario_puede_reactivar_poliza(self, rut_usuario: str, numero_poliza: str) -> bool:
        return self.authorization_repository.usuario_puede_reactivar_poliza(rut_usuario, numero_poliza)
    
    def usuario_puede_crear_estudio_comercial(self, rut_usuario: str, id_prospecto: int) -> bool:
        return self.authorization_repository.usuario_puede_crear_estudio_comercial(rut_usuario, id_prospecto)

    def usuario_puede_actualizar_poliza(self, rut_usuario: str, numero_poliza: str) -> bool:
        return self.authorization_repository.usuario_puede_actualizar_poliza(rut_usuario, numero_poliza)

    def usuario_puede_actualizar_fecha_estimada_cierre(self, rut_usuario: str, id_proceso_comercial: int) -> bool:
        return self.authorization_repository.usuario_puede_actualizar_fecha_estimada_cierre(rut_usuario, id_proceso_comercial)

    def usuario_puede_actualizar_probabilidad_cierre(self, rut_usuario: str, id_proceso_comercial: int) -> bool:
        return self.authorization_repository.usuario_puede_actualizar_probabilidad_cierre(rut_usuario, id_proceso_comercial)

    def usuario_puede_eliminar_cotizacion(self, rut_usuario: str, id_solicitud: int) -> bool:
        return self.authorization_repository.usuario_puede_eliminar_cotizacion(rut_usuario, id_solicitud)

    def usuario_puede_actualizar_cotizacion(self, rut_usuario: str, id_solicitud: int) -> bool:
        return self.authorization_repository.usuario_puede_actualizar_cotizacion(rut_usuario, id_solicitud)

    def usuario_puede_registrar_cotizacion(self, rut_usuario: str, id_solicitud: int) -> bool:
        return self.authorization_repository.usuario_puede_registrar_cotizacion(rut_usuario, id_solicitud)

    def usuario_puede_eliminar_solicitud_cotizacion(self, rut_usuario: str, id_solicitud: int) -> bool:
        return self.authorization_repository.usuario_puede_eliminar_solicitud_cotizacion(rut_usuario, id_solicitud)

    def usuario_puede_subir_estudio_comercial_a_solicitud(self, rut_usuario: str, id_solicitud: int) -> bool:
        return self.authorization_repository.usuario_puede_subir_estudio_comercial_a_solicitud(rut_usuario, id_solicitud)

    def usuario_puede_ver_estudios_comerciales(self, usuario: Usuario, id_solicitud: int) -> bool:
        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_ESTUDIOS_COMERCIALES_TODOS'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_ESTUDIOS_COMERCIALES_PROPIOS'):
            return False

        solicitud = self.repositorio_solicitudes_cotizacion.buscar(id_solicitud)

        if not solicitud or not solicitud.id:
            return False

        proceso = self.repositorio_procesos_comerciales.buscar_por_solicitud_cotizacion(solicitud.id)
        
        if not proceso:
            return False

        if proceso.renovacion:
            return proceso.ejecutivo_renovacion.rut == usuario.rut if proceso.ejecutivo_renovacion else False

        return any([
            proceso.ejecutivo_comercial and proceso.ejecutivo_comercial.rut == usuario.rut,
            proceso.ejecutivo_evaluacion and proceso.ejecutivo_evaluacion.rut == usuario.rut
        ])

    def usuario_puede_descargar_estudio_comercial(self, usuario: Usuario, id_solicitud: int) -> bool:
        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_ESTUDIOS_COMERCIALES_TODOS'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_ESTUDIOS_COMERCIALES_PROPIOS'):
            return False

        solicitud = self.repositorio_solicitudes_cotizacion.buscar(id_solicitud)

        if not solicitud or not solicitud.id:
            return False

        proceso = self.repositorio_procesos_comerciales.buscar_por_solicitud_cotizacion(solicitud.id)
        
        if not proceso:
            return False

        if proceso.renovacion:
            return proceso.ejecutivo_renovacion.rut == usuario.rut if proceso.ejecutivo_renovacion else False

        return any([
            proceso.ejecutivo_comercial and proceso.ejecutivo_comercial.rut == usuario.rut,
            proceso.ejecutivo_evaluacion and proceso.ejecutivo_evaluacion.rut == usuario.rut
        ])

    def usuario_puede_ver_cotizaciones(self, usuario: Usuario, id_solicitud: int) -> bool:
        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_COTIZACIONES_GLOBAL'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_COTIZACIONES_PROPIAS'):
            return False

        solicitud = self.repositorio_solicitudes_cotizacion.buscar(id_solicitud)

        if not solicitud or not solicitud.id:
            return False

        proceso = self.repositorio_procesos_comerciales.buscar_por_solicitud_cotizacion(solicitud.id)

        if not proceso:
            return False

        if not proceso.renovacion:
            return any([
                proceso.ejecutivo_comercial and proceso.ejecutivo_comercial.rut == usuario.rut,
                proceso.ejecutivo_evaluacion and proceso.ejecutivo_evaluacion.rut == usuario.rut
            ])

        else:
            return any([
                proceso.ejecutivo_renovacion and proceso.ejecutivo_renovacion.rut == usuario.rut,
                proceso.asistente_renovacion and proceso.asistente_renovacion.rut == usuario.rut
            ])


    def usuario_puede_solicitar_cotizacion(self, usuario: Usuario, id_proceso_comercial: int) -> bool:
        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'SOLICITAR_COTIZACION'):
            return False

        proceso = self.repositorio_procesos_comerciales.buscar(id_proceso_comercial)

        if not proceso:
            return False

        prospecto = self.repositorio_prospectos.buscar_prospecto_por_proceso_comercial(id_proceso_comercial)

        if not prospecto:
            return False

        if not proceso.renovacion:
            return prospecto.ejecutivo_comercial_asignado.rut == usuario.rut if prospecto.ejecutivo_comercial_asignado else False

        else:
            return prospecto.ejecutivo_renovacion_asignado.rut == usuario.rut if prospecto.ejecutivo_renovacion_asignado else False

    def usuario_puede_ver_solicitudes_cotizacion(self, usuario: Usuario, id_proceso_comercial: int) -> bool:
        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_SOLICITUDES_COTIZACION_GLOBAL'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_SOLICITUDES_COTIZACION_PROPIAS'):
            return False

        proceso = self.repositorio_procesos_comerciales.buscar(id_proceso_comercial)

        if not proceso:
            return False

        prospecto = self.repositorio_prospectos.buscar_prospecto_por_proceso_comercial(id_proceso_comercial)

        if not prospecto:
            return False

        if not proceso.renovacion:
            return any([
                prospecto.ejecutivo_comercial_asignado.rut == usuario.rut if prospecto.ejecutivo_comercial_asignado else False,
                prospecto.ejecutivo_evaluacion_asignado.rut == usuario.rut if prospecto.ejecutivo_evaluacion_asignado else False
            ])

        else:
            return any([
                prospecto.ejecutivo_renovacion_asignado.rut == usuario.rut if prospecto.ejecutivo_renovacion_asignado else False,
                prospecto.asistente_renovacion_asignado.rut == usuario.rut if prospecto.asistente_renovacion_asignado else False
            ])

    def usuario_puede_administrar_alicuotas(self, usuario: Usuario, id_proceso_comercial: int) -> bool:
        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'ADMINISTRAR_ALICUOTAS'):
            return False

        prospecto = self.repositorio_prospectos.buscar_prospecto_por_proceso_comercial(id_proceso_comercial)

        if not prospecto or not prospecto.ejecutivo_evaluacion_asignado:
            return False

        return prospecto.ejecutivo_evaluacion_asignado.rut == usuario.rut


    def usuario_puede_marcar_pago_cuota(self, usuario: Usuario, cuota: Cuota) -> bool:

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'MARCAR_PAGO_CUOTA'):
            return False

        return self.authorization_repository.usuario_puede_marcar_pago_cuota(usuario, cuota)

    def usuario_puede_descartar_proceso_comercial(self, oportunidad: ProcesoComercial, usuario: Usuario) -> bool:

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'DESCARTAR_PROCESO_COMERCIAL'):
            return False

        if oportunidad.renovacion:
            return oportunidad.ejecutivo_renovacion is not None and oportunidad.ejecutivo_renovacion.rut == usuario.rut

        return oportunidad.ejecutivo_comercial is not None and oportunidad.ejecutivo_comercial.rut == usuario.rut

    def usuario_puede_establecer_depreciacion_personalizada(self, prospecto: Prospecto, usuario: Usuario) -> bool:

        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'ESTABLECER_DEPRECIACION_PERSONALIZADA_TODOS'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'ESTABLECER_DEPRECIACION_PERSONALIZADA_PROPIOS'):
            return False

        return (prospecto.ejecutivo_evaluacion_asignado is not None
                and prospecto.ejecutivo_evaluacion_asignado.rut == usuario.rut)


    def usuario_puede_cambiar_linea_negocio(self, usuario: Usuario, prospecto: Prospecto) -> bool:
        if prospecto.ejecutivo_comercial_asignado and prospecto.ejecutivo_comercial_asignado.rut == usuario.rut:
            return True

        return False


    def usuario_puede_ver_perfil(self, usuario: Usuario, rut_perfil_consultado: str) -> bool:
        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'USUARIO_LISTAR'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'USUARIO_VER_DETALLE'):
            return False

        return usuario.rut == rut_perfil_consultado


    def usuario_puede_gestionar_recordatorio(self, usuario: Usuario, id_recordatorio: int) -> bool:

        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'GESTIONAR_RECORDATORIO_GLOBAL'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'GESTIONAR_RECORDATORIO_PROPIO'):
            return False

        if self.repositorio_recordatorios is None:
            return False

        propietarios = self.repositorio_recordatorios.buscar_propietarios(id_recordatorio)

        if propietarios is None:
            return False

        return usuario.rut in propietarios


    def usuario_puede_gestionar_recordatorio_ajeno(self, usuario: Usuario) -> bool:
        return self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'GESTIONAR_RECORDATORIO_GLOBAL')


    def usuario_puede_registrar_gestion_comercial(self, usuario: Usuario, id_prospecto: int) -> bool:

        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'REGISTRAR_GESTION_COMERCIAL_TODOS'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'REGISTRAR_GESTION_COMERCIAL_PROPIOS'):
            return False

        return self.authorization_repository.usuario_asignado_a_prospecto(usuario.rut, id_prospecto)


    def usuario_puede_ver_gestiones_comerciales_prospecto(self, usuario: Usuario, id_prospecto: int) -> bool:

        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_GESTIONES_COMERCIALES_TODOS'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_GESTIONES_COMERCIALES_PROPIOS'):
            return False

        return self.authorization_repository.usuario_asignado_a_prospecto(usuario.rut, id_prospecto)


    def usuario_puede_ver_todas_las_gestiones_comerciales(self, usuario: Usuario) -> bool:
        return self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_GESTIONES_COMERCIALES_TODOS')


    def usuario_puede_ver_archivos_prospecto(self, usuario: Usuario, id_prospecto: int) -> bool:

        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_ARCHIVOS_TODOS'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'VER_ARCHIVOS_PROPIOS'):
            return False

        return self.authorization_repository.usuario_asignado_a_prospecto(usuario.rut, id_prospecto)


    def usuario_puede_administrar_archivos_prospecto(self, usuario: Usuario, id_prospecto: int) -> bool:

        if self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'ADMINISTRAR_ARCHIVOS_TODOS'):
            return True

        if not self.repositorio_usuarios.usuario_tiene_permiso(usuario, 'ADMINISTRAR_ARCHIVOS_PROPIOS'):
            return False

        return self.authorization_repository.usuario_asignado_a_prospecto(usuario.rut, id_prospecto)
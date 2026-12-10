from app.aplicacion.archivo.servicios.servicio_archivos import ServicioArchivos
from app.aplicacion.authorization.authorization_service_factory import AuthorizationServiceFactory
from app.aplicacion.cotizacion.use_cases.actualizar_cotizacion import ActualizarCotizacionUseCase
from app.aplicacion.cotizacion.use_cases.eliminar_cotizacion import EliminarCotizacionUseCase
from app.aplicacion.cotizacion.use_cases.obtener_cotizaciones_por_solicitud import ObtenerCotizacionesPorSolicitudUseCase
from app.aplicacion.cotizacion.use_cases.registrar_cotizacion_a_solicitud import RegistrarCotizacionASolicitudUseCase
from app.aplicacion.evaluacion_proyectos.use_cases.listar_estudios_comerciales import ListarEstudiosComercialesUseCase
from app.aplicacion.evaluacion_proyectos.use_cases.subir_estudio_comercial import SubirEstudioComercialUseCase
from app.aplicacion.notificacion.servicios.servicio_alertas_proceso import ServicioAlertasProceso
from app.infraestructura.company_seguros.repositorio_company_seguros_postgres import RepositorioCompanySegurosPostgres
from app.infraestructura.cotizacion.repositorio_cotizaciones_postgres import RepositorioCotizacionesPostgres
from app.infraestructura.estudio_comercial_condominio.repositorio_estudios_comerciales_postgres import RepositorioEstudiosComercialesPostgres
from app.infraestructura.historial_estado.repositorio_historial_estado_procesos_comerciales_postgres import RepositorioHistorialEstadoProcesosComercialesPostgres
from app.infraestructura.notificacion.repositorio_notificaciones_postgres import RepositorioNotificacionesPostgres
from app.infraestructura.proceso_comercial.repositorio_procesos_comerciales_postgres import RepositorioProcesosComercialesPostgres
from app.infraestructura.solicitud_cotizacion.repositorio_solicitudes_cotizacion_postgres import RepositorioSolicitudesCotizacionPostgres


def get_obtener_cotizaciones_por_solicitud_use_case():
    repositorio_solicitudes_cotizacion = RepositorioSolicitudesCotizacionPostgres()
    repositorio_cotizaciones = RepositorioCotizacionesPostgres()
    authorization_service = AuthorizationServiceFactory.crear_authorization_service()

    return ObtenerCotizacionesPorSolicitudUseCase(
        repositorio_cotizaciones=repositorio_cotizaciones,
        authorization_service=authorization_service,
        repositorio_solicitudes_cotizacion=repositorio_solicitudes_cotizacion
    )


def get_repositorio_cotizaciones():
    return RepositorioCotizacionesPostgres()

def get_registrar_cotizacion_a_solicitud_use_case():
    repositorio_companies = RepositorioCompanySegurosPostgres()
    repositorio_solicitudes_cotizacion = RepositorioSolicitudesCotizacionPostgres()
    repositorio_cotizaciones = RepositorioCotizacionesPostgres()
    authorization_service = AuthorizationServiceFactory.crear_authorization_service()
    repositorio_notificaciones = RepositorioNotificacionesPostgres()

    return RegistrarCotizacionASolicitudUseCase(
        repositorio_cotizaciones=repositorio_cotizaciones,
        authorization_service=authorization_service,
        repositorio_solicitudes_cotizacion=repositorio_solicitudes_cotizacion,
        repositorio_companies=repositorio_companies,
        repositorio_procesos_comerciales=RepositorioProcesosComercialesPostgres(),
        repositorio_historial_estado=RepositorioHistorialEstadoProcesosComercialesPostgres(),
        servicio_alertas=ServicioAlertasProceso(repositorio_notificaciones),
        servicio_archivos=ServicioArchivos()
    )

def get_subir_estudio_comercial_use_case():
    repositorio_estudios = RepositorioEstudiosComercialesPostgres()
    repositorio_notificaciones = RepositorioNotificacionesPostgres()

    return SubirEstudioComercialUseCase(
        repositorio_estudios=repositorio_estudios,
        repositorio_procesos=RepositorioProcesosComercialesPostgres(),
        repositorio_historial_estado=RepositorioHistorialEstadoProcesosComercialesPostgres(),
        servicio_alertas=ServicioAlertasProceso(repositorio_notificaciones),
        servicio_archivos=ServicioArchivos(),
        authorization_service=AuthorizationServiceFactory.crear_authorization_service()
    )


def get_listar_estudios_comerciales_use_case():
    return ListarEstudiosComercialesUseCase(
        repositorio_solicitudes=RepositorioSolicitudesCotizacionPostgres(),
        repositorio_estudios=RepositorioEstudiosComercialesPostgres(),
        authorization_service=AuthorizationServiceFactory.crear_authorization_service()
    )


def get_eliminar_cotizacion_use_case():
    repositorio_notificaciones = RepositorioNotificacionesPostgres()

    return EliminarCotizacionUseCase(
        repositorio_cotizaciones=RepositorioCotizacionesPostgres(),
        repositorio_solicitudes_cotizacion=RepositorioSolicitudesCotizacionPostgres(),
        repositorio_procesos_comerciales=RepositorioProcesosComercialesPostgres(),
        repositorio_historial=RepositorioHistorialEstadoProcesosComercialesPostgres(),
        authorization_service=AuthorizationServiceFactory.crear_authorization_service(),
        repositorio_notificaciones=repositorio_notificaciones,
        servicio_alertas=ServicioAlertasProceso(repositorio_notificaciones),
        servicio_archivos=ServicioArchivos()
    )


def get_actualizar_cotizacion_use_case():
    repositorio_notificaciones = RepositorioNotificacionesPostgres()
    
    return ActualizarCotizacionUseCase(
        repositorio_cotizaciones=RepositorioCotizacionesPostgres(),
        repositorio_solicitudes_cotizacion=RepositorioSolicitudesCotizacionPostgres(),
        repositorio_procesos_comerciales=RepositorioProcesosComercialesPostgres(),
        repositorio_historial=RepositorioHistorialEstadoProcesosComercialesPostgres(),
        authorization_service=AuthorizationServiceFactory.crear_authorization_service(),
        servicio_alertas=ServicioAlertasProceso(repositorio_notificaciones),
        servicio_archivos=ServicioArchivos()
    )
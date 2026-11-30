from app.aplicacion.seguridad.use_cases.guardar_configuracion_seguridad import GuardarConfiguracionSeguridadUseCase
from app.aplicacion.seguridad.use_cases.obtener_configuracion_seguridad import ObtenerConfiguracionSeguridadUseCase
from app.infraestructura.seguridad.repositorio_configuracion_seguridad_postgres import RepositorioConfiguracionSeguridadPostgres
from app.presentacion.api.auditoria.dependencias.deps import get_servicio_auditoria


def get_repositorio_configuracion_seguridad():
    return RepositorioConfiguracionSeguridadPostgres()


def get_obtener_configuracion_seguridad_use_case():
    repositorio = RepositorioConfiguracionSeguridadPostgres()
    return ObtenerConfiguracionSeguridadUseCase(repositorio)


def get_guardar_configuracion_seguridad_use_case():
    repositorio = RepositorioConfiguracionSeguridadPostgres()
    servicio_auditoria = get_servicio_auditoria()
    return GuardarConfiguracionSeguridadUseCase(repositorio, servicio_auditoria)

from app.dominio.seguridad.configuracion_seguridad import ConfiguracionSeguridad
from app.dominio.seguridad.repositorio_configuracion_seguridad import RepositorioConfiguracionSeguridad


class ObtenerConfiguracionSeguridadUseCase:

    def __init__(self, repositorio_configuracion_seguridad: RepositorioConfiguracionSeguridad):
        self.repositorio_configuracion_seguridad = repositorio_configuracion_seguridad

    def ejecutar(self) -> ConfiguracionSeguridad:
        configuracion = self.repositorio_configuracion_seguridad.obtener()

        if configuracion is None:
            return ConfiguracionSeguridad()

        return configuracion

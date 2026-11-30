from abc import ABC, abstractmethod

from app.dominio.seguridad.configuracion_seguridad import ConfiguracionSeguridad


class RepositorioConfiguracionSeguridad(ABC):

    @abstractmethod
    def obtener(self) -> ConfiguracionSeguridad | None:
        pass

    @abstractmethod
    def guardar(self, configuracion: ConfiguracionSeguridad) -> bool:
        pass

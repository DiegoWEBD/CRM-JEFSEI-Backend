from datetime import datetime

from app.dominio.company_seguros.company_seguros import CompanySeguros
from app.dominio.cotizacion.opcion_cobertura import OpcionCobertura
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException


class Cotizacion:
    """Una cotización de una compañía sobre un monto asegurado.

    La cotización no tiene primas propias: cada opción de cobertura
    (`incendio`, `incendio_sismo` o `general`) trae su propio set de
    tasas, asistencias y primas. Una cotización de `unidades` o
    `espacios_comunes` puede traer `incendio` y `incendio_sismo` a la vez;
    cualquier otra solicitud trae una única opción `general`.
    """

    def __init__(
        self,
        id: int | None,
        monto_total_asegurado: float,
        company: CompanySeguros,
        fecha_emision: datetime,
        fecha_vencimiento: datetime,
        opciones: list[OpcionCobertura],
        nombre_archivo: str | None = None,
    ):
        if not opciones:
            raise DatoInvalidoException('La cotización debe tener al menos una opción de cobertura')

        tipos = [opcion.tipo_cobertura for opcion in opciones]
        if len(set(tipos)) != len(tipos):
            raise DatoInvalidoException('La cotización no puede repetir un tipo de cobertura')

        self.id = id
        self.monto_total_asegurado = monto_total_asegurado
        self.company = company
        self.fecha_emision = fecha_emision
        self.fecha_vencimiento = fecha_vencimiento
        self.nombre_archivo = nombre_archivo
        self.opciones = opciones

    def opcion_por_tipo(self, tipo_cobertura: str) -> OpcionCobertura | None:
        """Devuelve la opción de cobertura pedida, o None si no viene en la cotización."""
        for opcion in self.opciones:
            if opcion.tipo_cobertura == tipo_cobertura:
                return opcion
        return None

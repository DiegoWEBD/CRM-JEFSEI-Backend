from psycopg.rows import DictRow

from app.dominio.company_seguros.company_seguros import CompanySeguros
from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import OpcionCobertura


class DictRowCotizacionAdapter:

    def __init__(self, row: DictRow):
        self.row = row

    def to_cotizacion(self, opciones: list[OpcionCobertura]) -> Cotizacion:
        company = CompanySeguros(
            id=self.row['id_company'],
            nombre=self.row['nombre_company']
        )

        return Cotizacion(
            id=self.row['id'],
            monto_total_asegurado=self.row['monto_total_asegurado'],
            fecha_emision=self.row['fecha_emision'],
            fecha_vencimiento=self.row['fecha_vencimiento'],
            company=company,
            opciones=opciones,
            nombre_archivo=self.row['nombre_archivo'],
        )

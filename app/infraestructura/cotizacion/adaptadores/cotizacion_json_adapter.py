import base64
from datetime import datetime, timezone
import os

from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import OpcionCobertura
from app.dominio.cotizacion.servicio_estado_cotizacion import (
    calcular_estado_cotizacion,
)
from app.presentacion.api.cotizacion.dto.cotizacion_json import (
    CotizacionJson,
    OpcionCoberturaJson,
)
from app.presentacion.api.cotizacion.dto.estado_cotizacion import EstadoCotizacion


class CotizacionJsonAdapter:

    RUTA_BASE = 'documentos/cotizaciones'

    def __init__(self, cotizacion: Cotizacion) -> None:
        self.cotizacion = cotizacion

    def to_cotizacion_json(self, incluir_archivo: bool = False) -> CotizacionJson:
        """Serializa la cotización a su JSON.

        `incluir_archivo` embebe el PDF en base64 (lectura de disco). Por
        defecto es False: el listado solo lleva metadatos y el archivo se
        sirve bajo demanda vía `GET /{id}/cotizaciones/{id_cotizacion}/archivo`.
        """

        if self.cotizacion.id is None:
            raise Exception('Cotización inválida, indique id')

        archivo_base64 = None

        if incluir_archivo and self.cotizacion.nombre_archivo:
            ruta = os.path.join(self.RUTA_BASE, self.cotizacion.nombre_archivo)
            if os.path.exists(ruta):
                with open(ruta, 'rb') as f:
                    archivo_bytes = f.read()
                archivo_base64 = base64.b64encode(archivo_bytes).decode('utf-8')

        estado = EstadoCotizacion(
            calcular_estado_cotizacion(
                self.cotizacion.fecha_emision,
                self.cotizacion.fecha_vencimiento,
                datetime.now(tz=timezone.utc),
            )
        )

        return CotizacionJson(
            id=self.cotizacion.id,
            id_company=self.cotizacion.company.id,
            monto_total_asegurado=self.cotizacion.monto_total_asegurado,
            company=self.cotizacion.company.nombre,
            fecha_emision=self.cotizacion.fecha_emision.isoformat(),
            fecha_vencimiento=self.cotizacion.fecha_vencimiento.isoformat(),
            estado=estado,
            nombre_archivo=self.cotizacion.nombre_archivo,
            archivo_base64=archivo_base64,
            opciones=[
                self._opcion_a_json(opcion) for opcion in self.cotizacion.opciones
            ],
        )

    @staticmethod
    def _opcion_a_json(opcion: OpcionCobertura) -> OpcionCoberturaJson:
        return OpcionCoberturaJson(
            tipo_cobertura=opcion.tipo_cobertura,
            tasa_afecta=opcion.tasa_afecta,
            tasa_excenta=opcion.tasa_excenta,
            tasa_politica=opcion.tasa_politica,
            asistencia_afecta=opcion.asistencia_afecta,
            asistencia_excenta=opcion.asistencia_excenta,
            prima_afecta=opcion.prima_afecta,
            prima_excenta=opcion.prima_excenta,
            prima_neta=opcion.prima_neta,
            prima_iva=opcion.prima_iva,
            prima_bruta=opcion.prima_bruta,
        )

from datetime import datetime

from app.aplicacion.cotizacion.dto.datos_opcion_cotizacion import DatosOpcionCotizacion
from app.dominio.company_seguros.company_seguros import CompanySeguros
from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import INCENDIO, OpcionCobertura
from app.dominio.cotizacion.servicio_calculo_primas import ServicioCalculoPrimas
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException


class CotizacionFactory:
    """Construye la cotización con sus opciones de cobertura.

    Las primas se calculan siempre con ServicioCalculoPrimas: este factory
    no introduce fórmulas nuevas, solo decide si se parte de tasas o de
    primas y por qué monto asegurado.
    """

    @staticmethod
    def crear(
        id_company: int,
        monto_total_asegurado: float,
        fecha_emision: datetime,
        fecha_vencimiento: datetime,
        datos_opciones: list[DatosOpcionCotizacion],
        nombre_archivo: str | None = None,
    ) -> Cotizacion:
        company = CompanySeguros(id=id_company, nombre='')

        opciones = [
            CotizacionFactory._crear_opcion(monto_total_asegurado, datos)
            for datos in datos_opciones
        ]

        return Cotizacion(
            id=None,
            monto_total_asegurado=monto_total_asegurado,
            company=company,
            fecha_emision=fecha_emision,
            fecha_vencimiento=fecha_vencimiento,
            opciones=opciones,
            nombre_archivo=nombre_archivo,
        )

    @staticmethod
    def _crear_opcion(monto_asegurado: float, datos: DatosOpcionCotizacion) -> OpcionCobertura:
        if datos.tipo_cobertura == INCENDIO and (
            datos.tasa_excenta != 0 or datos.prima_excenta != 0 or datos.asistencia_excenta != 0
        ):
            raise DatoInvalidoException(
                'En la opción incendio la parte excenta (tasa, asistencia y prima) debe ser 0'
            )

        if datos.modo == 'tasa':
            tasa_afecta = datos.tasa_afecta
            tasa_excenta = datos.tasa_excenta
            tasa_politica = datos.tasa_politica

            prima_afecta = ServicioCalculoPrimas.calcular_prima_afecta(
                monto_asegurado, tasa_afecta, tasa_politica, datos.asistencia_afecta
            )
            prima_excenta = ServicioCalculoPrimas.calcular_prima_excenta(
                monto_asegurado, tasa_excenta, datos.asistencia_excenta
            )
        elif datos.modo == 'prima':
            prima_afecta = datos.prima_afecta + datos.asistencia_afecta
            prima_excenta = datos.prima_excenta + datos.asistencia_excenta

            tasa_afecta, tasa_excenta = ServicioCalculoPrimas.calcular_tasas_desde_primas(
                prima_afecta, prima_excenta, monto_asegurado
            )
            tasa_politica = 0.0
        else:
            raise DatoInvalidoException('El modo debe ser "tasa" o "prima"')

        prima_iva = ServicioCalculoPrimas.calcular_iva_prima_afecta(prima_afecta)
        prima_neta = ServicioCalculoPrimas.calcular_prima_neta(prima_afecta, prima_excenta)
        prima_bruta = ServicioCalculoPrimas.calcular_prima_bruta(prima_neta, prima_iva)

        return OpcionCobertura(
            id=None,
            tipo_cobertura=datos.tipo_cobertura,
            tasa_afecta=tasa_afecta,
            tasa_excenta=tasa_excenta,
            tasa_politica=tasa_politica,
            asistencia_afecta=datos.asistencia_afecta,
            asistencia_excenta=datos.asistencia_excenta,
            prima_afecta=prima_afecta,
            prima_excenta=prima_excenta,
            prima_neta=prima_neta,
            prima_iva=prima_iva,
            prima_bruta=prima_bruta,
        )

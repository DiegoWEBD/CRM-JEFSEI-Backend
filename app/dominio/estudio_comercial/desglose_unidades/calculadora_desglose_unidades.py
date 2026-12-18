from decimal import Decimal

from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import OpcionCobertura
from app.dominio.cotizacion.servicio_calculo_primas import ServicioCalculoPrimas
from app.dominio.cotizacion.servicio_calculo_valor_cuota import ServicioCalculoValorCuota
from app.dominio.estudio_comercial.desglose_unidades.desglose_unidad import DesgloseUnidad
from app.dominio.estudio_comercial.desglose_unidades.totales_prima import TotalesPrima
from app.dominio.factor_cuotas_company.factor_cuotas_company import FactorCuotasCompany
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.calculadora_desglose_reconstruccion import CalculadoraDesgloseReconstruccion
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.desglose_reconstruccion_unidad import DesgloseReconstruccionUnidad
from app.dominio.unidades.unidad_alicuota import UnidadAlicuota


class CalculadoraDesgloseUnidades:
    """Prorratea los valores de cada cotización sobre las unidades de la alícuota.

    Los cálculos mantienen precisión completa; el redondeo se aplica únicamente
    al mostrar cada resultado final (formatos numéricos del Excel).
    """

    @staticmethod
    def calcular_totales(
        cotizacion: Cotizacion,
        opcion: OpcionCobertura,
        monto_base: float | None = None,
    ) -> TotalesPrima:
        """Primer cálculo: primas totales de una opción de cobertura.

        Las tasas y asistencias salen de la opción; el monto asegurado, de la
        cotización (salvo que se indique otro monto base).
        """

        monto_asegurado = cotizacion.monto_total_asegurado if monto_base is None else monto_base

        prima_afecta = ServicioCalculoPrimas.calcular_prima_afecta(
            monto_asegurado,
            opcion.tasa_afecta,
            opcion.tasa_politica,
            opcion.asistencia_afecta,
        )

        prima_excenta = ServicioCalculoPrimas.calcular_prima_excenta(
            monto_asegurado,
            opcion.tasa_excenta,
            opcion.asistencia_excenta,
        )
        prima_iva = ServicioCalculoPrimas.calcular_iva_prima_afecta(prima_afecta)
        prima_neta = ServicioCalculoPrimas.calcular_prima_neta(prima_afecta, prima_excenta)
        prima_bruta = ServicioCalculoPrimas.calcular_prima_bruta(prima_neta, prima_iva)

        return TotalesPrima(
            monto_asegurado=monto_asegurado,
            prima_afecta=prima_afecta,
            prima_excenta=prima_excenta,
            prima_iva=prima_iva,
            prima_neta=prima_neta,
            prima_bruta=prima_bruta,
        )

    @staticmethod
    def calcular_desglose(
        totales: TotalesPrima,
        unidades: list[UnidadAlicuota],
    ) -> list[DesgloseUnidad]:
        """Multiplica los totales por el prorrateo decimal de cada unidad."""

        return [
            CalculadoraDesgloseUnidades.calcular_desglose_unidad(totales, unidad)
            for unidad in unidades
        ]

    @staticmethod
    def aplicar_prima_neta_minima(
        prima_afecta: float,
        prima_excenta: float,
        prima_neta_minima: float | None,
    ) -> tuple[float, float, float, float, float]:
        """Aplica el piso de prima neta del seguro individual de unidades.

        Si la prima neta (afecta + excenta) queda por debajo del minimo, el
        excedente se suma a la prima afecta (unicamente sobre la parte afecta se
        calcula el IVA) y se recalculan prima neta, IVA y prima bruta. El mismo
        minimo aplica por igual a las opciones de cobertura Incendio e
        Incendio + Sismo.

        Devuelve (prima_afecta, prima_excenta, prima_neta, prima_iva, prima_bruta).
        """

        prima_neta = ServicioCalculoPrimas.calcular_prima_neta(prima_afecta, prima_excenta)

        if prima_neta_minima is None or prima_neta >= prima_neta_minima:
            prima_iva = ServicioCalculoPrimas.calcular_iva_prima_afecta(prima_afecta)
            prima_bruta = ServicioCalculoPrimas.calcular_prima_bruta(prima_neta, prima_iva)
            return prima_afecta, prima_excenta, prima_neta, prima_iva, prima_bruta

        excedente = prima_neta_minima - prima_neta
        afecta = prima_afecta + excedente

        neta = ServicioCalculoPrimas.calcular_prima_neta(afecta, prima_excenta)
        iva = ServicioCalculoPrimas.calcular_iva_prima_afecta(afecta)
        bruta = ServicioCalculoPrimas.calcular_prima_bruta(neta, iva)

        return afecta, prima_excenta, neta, iva, bruta

    @staticmethod
    def calcular_desglose_unidades(
        cotizacion: Cotizacion,
        opcion: OpcionCobertura,
        desglose_reconstruccion: list[DesgloseReconstruccionUnidad],
        cantidad_cuotas: int,
        factores_cuotas: list[FactorCuotasCompany],
        valor_uf: float,
        prima_neta_minima: float | None = None,
    ) -> list[DesgloseUnidad]:
        """Reparte la prima de una opción de cobertura entre las unidades.

        El cálculo de primas se hace una única vez sobre el monto asegurado
        total de las unidades activas (la suma de sus montos asegurados: el
        personalizado si existe, si no el sugerido, redondeado a la centena
        superior); cada prima se multiplica luego por el `prorrateo_pago` de la
        unidad (monto asegurado de la unidad sobre el total), que es la
        porción de prima que paga cada propietario.

        Las unidades descartadas no aportan al total ni reparten prima
        (`prorrateo_pago` 0).

        Con la prima bruta de cada unidad se calcula además su valor de cuota
        (factor de la compañía o fórmula genérica) y su valor en pesos.

        Si se indica `prima_neta_minima` (seguro individual), la prima neta de
        cada unidad no puede bajar de ese piso: al aplicarse, el excedente se
        suma a la prima afecta y se recalculan IVA y prima bruta.
        """

        total_asegurado = CalculadoraDesgloseReconstruccion.total_monto_asegurado(desglose_reconstruccion)
        totales = CalculadoraDesgloseUnidades.calcular_totales(cotizacion, opcion, monto_base=total_asegurado)

        return [
            CalculadoraDesgloseUnidades.calcular_desglose_unidad_pago(
                totales, item, cantidad_cuotas, factores_cuotas, valor_uf, prima_neta_minima
            )
            for item in desglose_reconstruccion
        ]

    @staticmethod
    def calcular_desglose_unidad_pago(
        totales: TotalesPrima,
        item: DesgloseReconstruccionUnidad,
        cantidad_cuotas: int,
        factores_cuotas: list[FactorCuotasCompany],
        valor_uf: float,
        prima_neta_minima: float | None = None,
    ) -> DesgloseUnidad:
        prorrateo_pago = item.prorrateo_pago  # monto asegurado de la unidad / total de activas

        prima_afecta = CalculadoraDesgloseUnidades._prorratear(totales.prima_afecta, prorrateo_pago)
        prima_excenta = CalculadoraDesgloseUnidades._prorratear(totales.prima_excenta, prorrateo_pago)
        prima_neta = CalculadoraDesgloseUnidades._prorratear(totales.prima_neta, prorrateo_pago)
        prima_iva = CalculadoraDesgloseUnidades._prorratear(totales.prima_iva, prorrateo_pago)
        prima_bruta = CalculadoraDesgloseUnidades._prorratear(totales.prima_bruta, prorrateo_pago)

        if prima_neta_minima is not None:
            prima_afecta, prima_excenta, prima_neta, prima_iva, prima_bruta = (
                CalculadoraDesgloseUnidades.aplicar_prima_neta_minima(
                    prima_afecta, prima_excenta, prima_neta_minima
                )
            )

        valor_cuota_uf = ServicioCalculoValorCuota.calcular_valor_cuota(
            prima_bruta, cantidad_cuotas, factores_cuotas
        )

        return DesgloseUnidad(
            identificador_unidad=item.identificador_unidad,
            prorrateo=item.prorrateo,
            monto_asegurado=item.monto_asegurado,
            prima_afecta=prima_afecta,
            prima_excenta=prima_excenta,
            prima_neta=prima_neta,
            prima_iva=prima_iva,
            prima_bruta=prima_bruta,
            prorrateo_pago=prorrateo_pago,
            monto_reconstruccion=item.monto_reconstruccion,
            monto_asegurado_sugerido=item.monto_asegurado_sugerido,
            valor_cuota_uf=valor_cuota_uf,
            valor_cuota_pesos=ServicioCalculoValorCuota.calcular_valor_cuota_pesos(valor_cuota_uf, valor_uf),
            descartada=item.descartada,
        )

    @staticmethod
    def calcular_desglose_unidad(totales: TotalesPrima, unidad: UnidadAlicuota) -> DesgloseUnidad:
        prorrateo = unidad.prorrateo  # fracción decimal: 0,0085 representa 0,85 %

        return DesgloseUnidad(
            identificador_unidad=unidad.identificador_unidad,
            prorrateo=prorrateo,
            monto_asegurado=CalculadoraDesgloseUnidades._prorratear(totales.monto_asegurado, prorrateo),
            prima_afecta=CalculadoraDesgloseUnidades._prorratear(totales.prima_afecta, prorrateo),
            prima_excenta=CalculadoraDesgloseUnidades._prorratear(totales.prima_excenta, prorrateo),
            prima_neta=CalculadoraDesgloseUnidades._prorratear(totales.prima_neta, prorrateo),
            prima_iva=CalculadoraDesgloseUnidades._prorratear(totales.prima_iva, prorrateo),
            prima_bruta=CalculadoraDesgloseUnidades._prorratear(totales.prima_bruta, prorrateo),
        )

    @staticmethod
    def _prorratear(total: float, prorrateo: float) -> float:
        return float(Decimal(str(total)) * Decimal(str(prorrateo)))

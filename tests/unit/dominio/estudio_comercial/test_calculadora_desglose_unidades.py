from datetime import datetime
from unittest.mock import MagicMock

import pytest

from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import INCENDIO_SISMO, OpcionCobertura
from app.dominio.estudio_comercial.desglose_unidades.calculadora_desglose_unidades import CalculadoraDesgloseUnidades
from app.dominio.factor_cuotas_company.factor_cuotas_company import FactorCuotasCompany
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.calculadora_desglose_reconstruccion import CalculadoraDesgloseReconstruccion
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.desglose_reconstruccion_unidad import DesgloseReconstruccionUnidad
from app.dominio.unidades.unidad_alicuota import UnidadAlicuota

CANTIDAD_CUOTAS = 11
VALOR_UF = 38000.0
FACTORES_CUOTAS = [FactorCuotasCompany(numero_cuotas=CANTIDAD_CUOTAS, factor=2.0)]


def _opcion_de(cotizacion: Cotizacion) -> OpcionCobertura:
    return cotizacion.opciones[0]


def _calcular_desglose_unidades(cotizacion, opcion, desglose_reconstruccion):
    return CalculadoraDesgloseUnidades.calcular_desglose_unidades(
        cotizacion,
        opcion,
        desglose_reconstruccion,
        cantidad_cuotas=CANTIDAD_CUOTAS,
        factores_cuotas=FACTORES_CUOTAS,
        valor_uf=VALOR_UF,
    )


def _cotizacion(
    monto_total_asegurado=41500.0,
    tasa_afecta=0.6,
    tasa_excenta=1.92,
    tasa_politica=0.0,
    asistencia_afecta=0.0,
    asistencia_excenta=0.0,
) -> Cotizacion:
    opcion = OpcionCobertura(
        id=None,
        tipo_cobertura=INCENDIO_SISMO,
        tasa_afecta=tasa_afecta,
        tasa_excenta=tasa_excenta,
        tasa_politica=tasa_politica,
        asistencia_afecta=asistencia_afecta,
        asistencia_excenta=asistencia_excenta,
        prima_afecta=0.0,
        prima_excenta=0.0,
        prima_neta=0.0,
        prima_iva=0.0,
        prima_bruta=0.0,
    )

    return Cotizacion(
        id=7,
        monto_total_asegurado=monto_total_asegurado,
        company=MagicMock(),
        fecha_emision=datetime(2026, 1, 1),
        fecha_vencimiento=datetime(2026, 12, 31),
        opciones=[opcion],
    )


def _unidad(identificador='Depto 1', prorrateo=0.030456521, fila=2) -> UnidadAlicuota:
    return UnidadAlicuota(
        identificador_unidad=identificador,
        prorrateo=prorrateo,
        fila_origen=fila,
    )


@pytest.mark.unit
class TestCalcularTotales:

    def test_totales_del_ejemplo_con_tasas(self):
        # 41500 UF, tasa afecta 0,6 y tasa excenta 1,92 (sin redondear)
        totales = CalculadoraDesgloseUnidades.calcular_totales(_cotizacion(), _opcion_de(_cotizacion()))

        assert totales.monto_asegurado == 41500.0
        assert totales.prima_afecta == pytest.approx(24.9)
        assert totales.prima_excenta == pytest.approx(79.68)
        assert totales.prima_neta == pytest.approx(104.58)
        assert totales.prima_iva == pytest.approx(4.731)
        assert totales.prima_bruta == pytest.approx(109.311)

    def test_totales_con_monto_base_distinto(self):
        # Las tasas de la cotización aplicadas a otro monto (p. ej. el sugerido)
        totales = CalculadoraDesgloseUnidades.calcular_totales(_cotizacion(), _opcion_de(_cotizacion()), monto_base=20000.0)

        assert totales.monto_asegurado == 20000.0
        assert totales.prima_afecta == pytest.approx(12.0)
        assert totales.prima_excenta == pytest.approx(38.4)
        assert totales.prima_neta == pytest.approx(50.4)
        assert totales.prima_iva == pytest.approx(2.28)
        assert totales.prima_bruta == pytest.approx(52.68)

    def test_totales_incluyen_tasa_politica_y_asistencias(self):
        cotizacion = _cotizacion(
            monto_total_asegurado=1000.0,
            tasa_afecta=0.5,
            tasa_excenta=0.0,
            tasa_politica=0.1,
            asistencia_afecta=5.0,
            asistencia_excenta=3.0,
        )
        totales = CalculadoraDesgloseUnidades.calcular_totales(cotizacion, _opcion_de(cotizacion))

        assert totales.prima_afecta == pytest.approx(5.6)
        assert totales.prima_excenta == pytest.approx(3.0)
        assert totales.prima_neta == pytest.approx(8.6)
        assert totales.prima_iva == pytest.approx(1.064)
        assert totales.prima_bruta == pytest.approx(9.664)


@pytest.mark.unit
class TestCalcularDesglose:

    def test_desglose_del_ejemplo_por_unidad(self):
        totales = CalculadoraDesgloseUnidades.calcular_totales(_cotizacion(), _opcion_de(_cotizacion()))

        desglose = CalculadoraDesgloseUnidades.calcular_desglose(totales, [_unidad()])

        assert len(desglose) == 1
        unidad = desglose[0]
        assert unidad.identificador_unidad == 'Depto 1'
        assert unidad.prorrateo == 0.030456521
        # totales x prorrateo, sin redondear
        assert unidad.monto_asegurado == pytest.approx(1263.9456215)
        assert unidad.prima_afecta == pytest.approx(0.7583673729)
        assert unidad.prima_excenta == pytest.approx(2.42677559328)
        assert unidad.prima_neta == pytest.approx(3.18514296618)
        assert unidad.prima_iva == pytest.approx(0.144089800851)
        assert unidad.prima_bruta == pytest.approx(3.329232767031)

    def test_desglose_de_todas_las_unidades(self):
        totales = CalculadoraDesgloseUnidades.calcular_totales(_cotizacion(), _opcion_de(_cotizacion()))

        desglose = CalculadoraDesgloseUnidades.calcular_desglose(totales, [
            _unidad('Depto 1', 0.030456521, fila=2),
            _unidad('Depto 2', 0.069543479, fila=3),
        ])

        assert [u.identificador_unidad for u in desglose] == ['Depto 1', 'Depto 2']

    def test_unidad_con_prorrateo_cero(self):
        totales = CalculadoraDesgloseUnidades.calcular_totales(_cotizacion(), _opcion_de(_cotizacion()))

        desglose = CalculadoraDesgloseUnidades.calcular_desglose(totales, [_unidad(prorrateo=0.0)])

        assert desglose[0].monto_asegurado == 0.0
        assert desglose[0].prima_neta == 0.0
        assert desglose[0].prima_iva == 0.0
        assert desglose[0].prima_bruta == 0.0

    def test_prorrateo_total_reconstruye_los_totales(self):
        # Las unidades con prorrateos que cubren el todo suman
        # exactamente los totales de la cotización (sin redondeo por unidad)
        totales = CalculadoraDesgloseUnidades.calcular_totales(_cotizacion(), _opcion_de(_cotizacion()))

        desglose = CalculadoraDesgloseUnidades.calcular_desglose(totales, [
            _unidad('Depto 1', 0.5),
            _unidad('Depto 2', 0.5),
        ])

        assert sum(u.monto_asegurado for u in desglose) == pytest.approx(41500.0)
        assert sum(u.prima_bruta for u in desglose) == pytest.approx(109.311)


def _item_reconstruccion(
    identificador='Depto 1',
    prorrateo=0.5,
    fila=2,
    monto_reconstruccion=1500.0,
    monto_asegurado_sugerido=1500.0,
    prorrateo_pago=0.5,
) -> DesgloseReconstruccionUnidad:
    return DesgloseReconstruccionUnidad(
        identificador_unidad=identificador,
        prorrateo=prorrateo,
        fila_origen=fila,
        monto_reconstruccion=monto_reconstruccion,
        monto_asegurado_sugerido=monto_asegurado_sugerido,
        prorrateo_pago=prorrateo_pago,
    )


def _desglose_reconstruccion_200_400() -> list[DesgloseReconstruccionUnidad]:
    # sugerido 200 y 400 (total 600) -> prorrateo de pago 1/3 y 2/3
    return CalculadoraDesgloseReconstruccion.calcular(4760.0, [
        UnidadAlicuota(identificador_unidad='Depto 1', prorrateo=0.030456521, fila_origen=2),
        UnidadAlicuota(identificador_unidad='Depto 2', prorrateo=0.069543479, fila_origen=3),
    ])


@pytest.mark.unit
class TestCalcularDesgloseUnidades:

    def test_calcula_las_primas_por_unidad_usando_la_tasa_de_la_cotizacion(self):
        # Cada unidad se calcula con su monto asegurado y la tasa de la cotización.
        # Depto 1 (200 UF): afecta 0,12 | excenta 0,384 | neta 0,504 | IVA 0,0228 | bruta 0,5268
        # Depto 2 (400 UF): afecta 0,24  | excenta 0,768 | neta 1,008 | IVA 0,0456 | bruta 1,0536
        cotizacion = _cotizacion()

        desglose = _calcular_desglose_unidades(
            cotizacion, _opcion_de(cotizacion), _desglose_reconstruccion_200_400()
        )

        assert [u.identificador_unidad for u in desglose] == ['Depto 1', 'Depto 2']

        unidad = desglose[0]
        assert unidad.prorrateo_pago == pytest.approx(1 / 3)
        assert unidad.monto_asegurado == 200.0
        assert unidad.prima_afecta == pytest.approx(0.12)
        assert unidad.prima_excenta == pytest.approx(0.384)
        assert unidad.prima_neta == pytest.approx(0.504)
        assert unidad.prima_iva == pytest.approx(0.0228)
        assert unidad.prima_bruta == pytest.approx(0.5268)

        unidad = desglose[1]
        assert unidad.prorrateo_pago == pytest.approx(2 / 3)
        assert unidad.monto_asegurado == 400.0
        assert unidad.prima_afecta == pytest.approx(0.24)
        assert unidad.prima_excenta == pytest.approx(0.768)
        assert unidad.prima_neta == pytest.approx(1.008)
        assert unidad.prima_iva == pytest.approx(0.0456)
        assert unidad.prima_bruta == pytest.approx(1.0536)

    def test_prorrateo_de_pago_difiere_del_prorrateo_de_alicuota(self):
        # Dos unidades con la misma alícuota (0,5) pero distinto monto asegurado
        # sugerido: el reparto de la prima sigue al monto, no a la alícuota
        desglose_reconstruccion = [
            _item_reconstruccion('Depto 1', prorrateo=0.5, fila=2, monto_asegurado_sugerido=200.0, prorrateo_pago=200.0 / 600.0),
            _item_reconstruccion('Depto 2', prorrateo=0.5, fila=3, monto_asegurado_sugerido=400.0, prorrateo_pago=400.0 / 600.0),
        ]

        desglose = _calcular_desglose_unidades(
            _cotizacion(), _opcion_de(_cotizacion()), desglose_reconstruccion
        )

        assert desglose[0].prorrateo == 0.5
        assert desglose[1].prorrateo == 0.5
        assert desglose[0].prorrateo_pago == pytest.approx(1 / 3)
        assert desglose[1].prorrateo_pago == pytest.approx(2 / 3)
        assert desglose[0].prima_afecta == pytest.approx(0.12)
        assert desglose[1].prima_afecta == pytest.approx(0.24)

    def test_incluye_tasa_politica_y_asistencias_prorrateadas_por_unidad(self):
        # Las tasas se aplican al monto de cada unidad y las asistencias se prorratean
        # por prorrateo_pago (1/3 y 2/3), conservando el total.
        # Depto 1 (200 UF, 1/3): afecta = 200/1000*(0,5+0,1) + 5*(1/3) = 1,7866...
        #                        exenta = 200*1,92/1000 + 3*(1/3) = 1,384
        cotizacion = _cotizacion(
            tasa_afecta=0.5,
            tasa_excenta=1.92,
            tasa_politica=0.1,
            asistencia_afecta=5.0,
            asistencia_excenta=3.0,
        )

        desglose = _calcular_desglose_unidades(
            cotizacion, _opcion_de(cotizacion), _desglose_reconstruccion_200_400()
        )

        assert desglose[0].prima_afecta == pytest.approx(1.7866666666666664)
        assert desglose[0].prima_excenta == pytest.approx(1.384)
        assert desglose[1].prima_afecta == pytest.approx(3.573333333333333)
        assert desglose[1].prima_excenta == pytest.approx(2.768)

    def test_unidad_sin_monto_asegurado_no_paga_primas(self):
        cotizacion = _cotizacion(asistencia_afecta=5.0, asistencia_excenta=3.0)
        desglose_reconstruccion = [
            _item_reconstruccion(
                'Depto 1', prorrateo=0.0, fila=2,
                monto_reconstruccion=0.0, monto_asegurado_sugerido=0.0, prorrateo_pago=0.0,
            ),
            _item_reconstruccion(
                'Depto 2', prorrateo=0.5, fila=3,
                monto_reconstruccion=2380.0, monto_asegurado_sugerido=2400.0, prorrateo_pago=1.0,
            ),
        ]

        desglose = _calcular_desglose_unidades(
            cotizacion, _opcion_de(cotizacion), desglose_reconstruccion
        )

        unidad = desglose[0]
        assert unidad.prorrateo_pago == 0.0
        assert unidad.prima_afecta == 0.0
        assert unidad.prima_excenta == 0.0
        assert unidad.prima_bruta == 0.0

        assert desglose[1].prima_bruta > 0

    def test_las_cuotas_de_las_unidades_suman_las_primas_calculadas(self):
        cotizacion = _cotizacion()

        desglose = _calcular_desglose_unidades(
            cotizacion, _opcion_de(cotizacion), _desglose_reconstruccion_200_400()
        )

        # sin redondear por unidad, las sumas coinciden con el total esperado (600 UF)
        assert sum(u.prima_afecta for u in desglose) == pytest.approx(0.36)
        assert sum(u.prima_excenta for u in desglose) == pytest.approx(1.152)
        assert sum(u.prima_neta for u in desglose) == pytest.approx(1.512)
        assert sum(u.prima_iva for u in desglose) == pytest.approx(0.0684)
        assert sum(u.prima_bruta for u in desglose) == pytest.approx(1.5804)

    def test_cada_unidad_lleva_su_desglose_de_reconstruccion(self):
        desglose = _calcular_desglose_unidades(
            _cotizacion(), _opcion_de(_cotizacion()), _desglose_reconstruccion_200_400()
        )

        assert desglose[0].monto_reconstruccion == pytest.approx(144.97303996)
        assert desglose[0].monto_asegurado_sugerido == 200.0
        assert desglose[1].monto_reconstruccion == pytest.approx(331.02696004)
        assert desglose[1].monto_asegurado_sugerido == 400.0

    def test_calcula_el_valor_de_cuota_de_cada_unidad(self):
        desglose = _calcular_desglose_unidades(
            _cotizacion(), _opcion_de(_cotizacion()), _desglose_reconstruccion_200_400()
        )

        # prima bruta 0,5268 y 1,0536 con el factor 2,0 de la compañía (sin redondear)
        assert desglose[0].valor_cuota_uf == pytest.approx(1.0536)
        assert desglose[0].valor_cuota_pesos == pytest.approx(40036.8)
        assert desglose[1].valor_cuota_uf == pytest.approx(2.1072)
        assert desglose[1].valor_cuota_pesos == pytest.approx(80073.6)

    def test_valor_de_cuota_con_factor_generico(self):
        desglose = CalculadoraDesgloseUnidades.calcular_desglose_unidades(
            _cotizacion(),
            _opcion_de(_cotizacion()),
            _desglose_reconstruccion_200_400(),
            CANTIDAD_CUOTAS,
            [],
            VALOR_UF,
        )

        # prima bruta 0,5268 -> (0,005 x 0,5268) / (1 - 1,005^-11) = 0,04933958... (sin redondear)
        assert desglose[0].valor_cuota_uf == pytest.approx(0.04933958)
        assert desglose[0].valor_cuota_pesos == pytest.approx(1874.90398887)


@pytest.mark.unit
class TestPrimaNetaMinimaIndividual:

    def test_aplicar_prima_neta_minima_sin_minimo_deja_todo_igual(self):
        afecta, excenta, neta, iva, bruta = CalculadoraDesgloseUnidades.aplicar_prima_neta_minima(
            0.12, 0.384, None
        )

        assert afecta == pytest.approx(0.12)
        assert excenta == pytest.approx(0.384)
        assert neta == pytest.approx(0.504)
        assert iva == pytest.approx(0.0228)
        assert bruta == pytest.approx(0.5268)

    def test_aplicar_prima_neta_minima_no_baja_la_prima_si_es_mayor(self):
        # La prima neta (0,504) ya supera el minimo, no se ajusta nada.
        afecta, excenta, neta, iva, bruta = CalculadoraDesgloseUnidades.aplicar_prima_neta_minima(
            0.12, 0.384, 0.1
        )

        assert afecta == pytest.approx(0.12)
        assert neta == pytest.approx(0.504)
        assert bruta == pytest.approx(0.5268)

    def test_aplicar_prima_neta_minima_iguala_la_prima_neta(self):
        # neta 0,504 -> minimo 2,5. El excedente (1,996) se suma a la afecta.
        afecta, excenta, neta, iva, bruta = CalculadoraDesgloseUnidades.aplicar_prima_neta_minima(
            0.12, 0.384, 2.5
        )

        assert neta == pytest.approx(2.5)
        assert excenta == pytest.approx(0.384)
        assert afecta == pytest.approx(2.116)  # 0,12 + 1,996
        assert iva == pytest.approx(2.116 * 0.19)
        assert bruta == pytest.approx(2.5 + 2.116 * 0.19)

    def test_el_minimo_se_aplica_por_unidad_en_el_desglose(self):
        cotizacion = _cotizacion()
        desglose = CalculadoraDesgloseUnidades.calcular_desglose_unidades(
            cotizacion,
            _opcion_de(cotizacion),
            _desglose_reconstruccion_200_400(),
            CANTIDAD_CUOTAS,
            FACTORES_CUOTAS,
            VALOR_UF,
            prima_neta_minima=2.5,
        )

        # Sin minimo las netas serian 0,504 y 1,008; ambas igualan 2,5.
        assert desglose[0].prima_neta == pytest.approx(2.5)
        assert desglose[1].prima_neta == pytest.approx(2.5)

        # El excedente se suma a la afecta y el IVA se calcula sobre ella.
        assert desglose[0].prima_afecta == pytest.approx(2.116)
        assert desglose[0].prima_iva == pytest.approx(2.116 * 0.19)
        assert desglose[0].prima_bruta == pytest.approx(2.5 + 2.116 * 0.19)

        assert desglose[1].prima_afecta == pytest.approx(1.732)  # 0,24 + 1,492
        assert desglose[1].prima_iva == pytest.approx(1.732 * 0.19)
        assert desglose[1].prima_bruta == pytest.approx(2.5 + 1.732 * 0.19)

    def test_el_minimo_no_se_aplica_en_seguro_colectivo(self):
        cotizacion = _cotizacion()
        desglose = CalculadoraDesgloseUnidades.calcular_desglose_unidades(
            cotizacion,
            _opcion_de(cotizacion),
            _desglose_reconstruccion_200_400(),
            CANTIDAD_CUOTAS,
            FACTORES_CUOTAS,
            VALOR_UF,
            prima_neta_minima=None,
        )

        assert desglose[0].prima_neta == pytest.approx(0.504)
        assert desglose[1].prima_neta == pytest.approx(1.008)

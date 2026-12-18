from datetime import datetime

import pytest

from app.aplicacion.cotizacion.cotizacion_factory import CotizacionFactory
from app.aplicacion.cotizacion.dto.datos_opcion_cotizacion import DatosOpcionCotizacion
from app.dominio.cotizacion.opcion_cobertura import GENERAL, INCENDIO, INCENDIO_SISMO
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException

MONTO = 41500.0
FECHA_EMISION = datetime(2026, 1, 1)
FECHA_VENCIMIENTO = datetime(2026, 12, 31)


def _crear(opciones: list[DatosOpcionCotizacion]):
    return CotizacionFactory.crear(
        id_company=1,
        monto_total_asegurado=MONTO,
        fecha_emision=FECHA_EMISION,
        fecha_vencimiento=FECHA_VENCIMIENTO,
        datos_opciones=opciones,
    )


@pytest.mark.unit
class TestCotizacionFactoryModoTasa:

    def test_reproduce_los_totales_del_ejemplo(self):
        # 41500 UF, tasa afecta 0,6 y tasa excenta 1,92 (sin redondear)
        cotizacion = _crear([
            DatosOpcionCotizacion(
                tipo_cobertura=INCENDIO_SISMO,
                modo='tasa',
                tasa_afecta=0.6,
                tasa_excenta=1.92,
                tasa_politica=0.0,
            )
        ])

        opcion = cotizacion.opciones[0]
        assert opcion.tasa_afecta == 0.6
        assert opcion.tasa_excenta == 1.92
        assert opcion.tasa_politica == 0.0
        assert opcion.prima_afecta == pytest.approx(24.9)
        assert opcion.prima_excenta == pytest.approx(79.68)
        assert opcion.prima_neta == pytest.approx(104.58)
        assert opcion.prima_iva == pytest.approx(4.731)
        assert opcion.prima_bruta == pytest.approx(109.311)

    def test_dos_opciones_se_calculan_por_separado(self):
        cotizacion = _crear([
            DatosOpcionCotizacion(
                tipo_cobertura=INCENDIO,
                modo='tasa',
                tasa_afecta=1.7,
            ),
            DatosOpcionCotizacion(
                tipo_cobertura=INCENDIO_SISMO,
                modo='tasa',
                tasa_afecta=0.5,
                tasa_excenta=1.4,
            ),
        ])

        incendio = cotizacion.opcion_por_tipo(INCENDIO)
        assert incendio.prima_afecta == pytest.approx(70.55)
        assert incendio.prima_excenta == 0.0

        sismo = cotizacion.opcion_por_tipo(INCENDIO_SISMO)
        assert sismo.prima_afecta == pytest.approx(20.75)
        assert sismo.prima_excenta == pytest.approx(58.1)


@pytest.mark.unit
class TestCotizacionFactoryModoPrima:

    def test_reproduce_las_tasas_del_ejemplo(self):
        cotizacion = _crear([
            DatosOpcionCotizacion(
                tipo_cobertura=INCENDIO_SISMO,
                modo='prima',
                prima_afecta=24.9,
                prima_excenta=79.68,
            )
        ])

        opcion = cotizacion.opciones[0]
        assert opcion.tasa_afecta == pytest.approx(0.6)
        assert opcion.tasa_excenta == pytest.approx(1.92)
        assert opcion.tasa_politica == 0.0
        assert opcion.prima_afecta == pytest.approx(24.9)
        assert opcion.prima_excenta == pytest.approx(79.68)
        assert opcion.prima_neta == pytest.approx(104.58)
        assert opcion.prima_bruta == pytest.approx(109.311)

    def test_la_asistencia_se_suma_a_la_prima(self):
        cotizacion = _crear([
            DatosOpcionCotizacion(
                tipo_cobertura=INCENDIO_SISMO,
                modo='prima',
                prima_afecta=20.0,
                prima_excenta=55.0,
                asistencia_afecta=5.0,
                asistencia_excenta=3.0,
            )
        ])

        opcion = cotizacion.opciones[0]
        assert opcion.prima_afecta == pytest.approx(25.0)
        assert opcion.prima_excenta == pytest.approx(58.0)


@pytest.mark.unit
class TestCotizacionFactoryReglaIncendio:

    def test_incendio_con_tasa_excenta_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='debe ser 0'):
            _crear([
                DatosOpcionCotizacion(
                    tipo_cobertura=INCENDIO,
                    modo='tasa',
                    tasa_afecta=1.7,
                    tasa_excenta=1.4,
                )
            ])

    def test_incendio_con_asistencia_excenta_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='debe ser 0'):
            _crear([
                DatosOpcionCotizacion(
                    tipo_cobertura=INCENDIO,
                    modo='tasa',
                    tasa_afecta=1.7,
                    asistencia_excenta=3.0,
                )
            ])

    def test_incendio_con_prima_excenta_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='debe ser 0'):
            _crear([
                DatosOpcionCotizacion(
                    tipo_cobertura=INCENDIO,
                    modo='prima',
                    prima_afecta=24.9,
                    prima_excenta=79.68,
                )
            ])

    def test_incendio_sismo_con_asistencia_excenta_se_acepta(self):
        cotizacion = _crear([
            DatosOpcionCotizacion(
                tipo_cobertura=INCENDIO_SISMO,
                modo='tasa',
                tasa_afecta=0.5,
                tasa_excenta=1.4,
                asistencia_excenta=3.0,
            )
        ])

        assert cotizacion.opciones[0].prima_excenta == pytest.approx(61.1)


@pytest.mark.unit
class TestCotizacionFactoryModo:

    def test_modo_invalido_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='El modo debe ser'):
            _crear([
                DatosOpcionCotizacion(
                    tipo_cobertura=GENERAL,
                    modo='otro',
                )
            ])

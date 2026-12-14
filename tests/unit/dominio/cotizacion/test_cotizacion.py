from datetime import datetime
from unittest.mock import MagicMock

import pytest

from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import (
    GENERAL,
    INCENDIO,
    INCENDIO_SISMO,
    OpcionCobertura,
)
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException


def _opcion(tipo_cobertura: str) -> OpcionCobertura:
    return OpcionCobertura(
        id=None,
        tipo_cobertura=tipo_cobertura,
        tasa_afecta=0.5,
        tasa_excenta=0.0,
        tasa_politica=0.0,
        asistencia_afecta=0.0,
        asistencia_excenta=0.0,
        prima_afecta=100.0,
        prima_excenta=0.0,
        prima_neta=100.0,
        prima_iva=19.0,
        prima_bruta=119.0,
    )


def _cotizacion(opciones: list[OpcionCobertura]) -> Cotizacion:
    return Cotizacion(
        id=7,
        monto_total_asegurado=41500.0,
        company=MagicMock(),
        fecha_emision=datetime(2026, 1, 1),
        fecha_vencimiento=datetime(2026, 12, 31),
        opciones=opciones,
    )


@pytest.mark.unit
class TestCotizacionOpciones:

    def test_sin_opciones_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='al menos una opción'):
            _cotizacion([])

    def test_tipo_de_cobertura_repetido_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='no puede repetir'):
            _cotizacion([_opcion(INCENDIO), _opcion(INCENDIO)])

    def test_incendio_e_incendio_sismo_se_aceptan(self):
        cotizacion = _cotizacion([_opcion(INCENDIO), _opcion(INCENDIO_SISMO)])

        assert [o.tipo_cobertura for o in cotizacion.opciones] == [INCENDIO, INCENDIO_SISMO]

    def test_unica_opcion_general_se_acepta(self):
        cotizacion = _cotizacion([_opcion(GENERAL)])

        assert len(cotizacion.opciones) == 1

    def test_opcion_por_tipo_devuelve_la_coincidente(self):
        cotizacion = _cotizacion([_opcion(INCENDIO), _opcion(INCENDIO_SISMO)])

        assert cotizacion.opcion_por_tipo(INCENDIO_SISMO).tipo_cobertura == INCENDIO_SISMO
        assert cotizacion.opcion_por_tipo(INCENDIO).tipo_cobertura == INCENDIO

    def test_opcion_por_tipo_ausente_devuelve_none(self):
        cotizacion = _cotizacion([_opcion(INCENDIO)])

        assert cotizacion.opcion_por_tipo(GENERAL) is None

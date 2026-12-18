import pytest

from app.dominio.cotizacion.opcion_cobertura import (
    GENERAL,
    INCENDIO,
    INCENDIO_SISMO,
    OpcionCobertura,
)
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException


def _opcion(
    tipo_cobertura=INCENDIO_SISMO,
    tasa_afecta=0.5,
    tasa_excenta=1.4,
    tasa_politica=0.0,
    asistencia_afecta=0.0,
    asistencia_excenta=0.0,
    prima_afecta=100.0,
    prima_excenta=50.0,
    prima_neta=150.0,
    prima_iva=19.0,
    prima_bruta=169.0,
) -> OpcionCobertura:
    return OpcionCobertura(
        id=None,
        tipo_cobertura=tipo_cobertura,
        tasa_afecta=tasa_afecta,
        tasa_excenta=tasa_excenta,
        tasa_politica=tasa_politica,
        asistencia_afecta=asistencia_afecta,
        asistencia_excenta=asistencia_excenta,
        prima_afecta=prima_afecta,
        prima_excenta=prima_excenta,
        prima_neta=prima_neta,
        prima_iva=prima_iva,
        prima_bruta=prima_bruta,
    )


@pytest.mark.unit
class TestOpcionCoberturaValidaciones:

    def test_tipo_de_cobertura_invalido_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='Tipo de cobertura inválido'):
            _opcion(tipo_cobertura='otro')

    def test_incendio_con_tasa_excenta_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='debe ser 0'):
            _opcion(tipo_cobertura=INCENDIO, tasa_excenta=1.4)

    def test_incendio_con_asistencia_excenta_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='debe ser 0'):
            _opcion(tipo_cobertura=INCENDIO, asistencia_excenta=3.0)

    def test_incendio_con_prima_excenta_se_rechaza(self):
        with pytest.raises(DatoInvalidoException, match='debe ser 0'):
            _opcion(tipo_cobertura=INCENDIO, prima_excenta=50.0)

    def test_incendio_sin_parte_excenta_se_acepta(self):
        opcion = _opcion(
            tipo_cobertura=INCENDIO,
            tasa_excenta=0.0,
            asistencia_excenta=0.0,
            prima_excenta=0.0,
        )

        assert opcion.tipo_cobertura == INCENDIO

    def test_incendio_sismo_con_parte_excenta_se_acepta(self):
        opcion = _opcion(tipo_cobertura=INCENDIO_SISMO, tasa_excenta=1.4)

        assert opcion.tasa_excenta == 1.4

    def test_general_con_parte_excenta_se_acepta(self):
        opcion = _opcion(tipo_cobertura=GENERAL, tasa_excenta=1.4)

        assert opcion.tipo_cobertura == GENERAL


@pytest.mark.unit
class TestOpcionCoberturaEtiqueta:

    def test_etiqueta_incendio(self):
        assert _opcion(
            tipo_cobertura=INCENDIO,
            tasa_excenta=0.0,
            asistencia_excenta=0.0,
            prima_excenta=0.0,
        ).etiqueta == 'Incendio'

    def test_etiqueta_incendio_sismo(self):
        assert _opcion(tipo_cobertura=INCENDIO_SISMO).etiqueta == 'Incendio + Sismo'

    def test_etiqueta_general_es_vacia(self):
        # Las líneas de negocio sin distinción de cobertura no llevan sufijo
        assert _opcion(tipo_cobertura=GENERAL).etiqueta == ''

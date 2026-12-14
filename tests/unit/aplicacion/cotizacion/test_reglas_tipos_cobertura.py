import pytest

from app.aplicacion.cotizacion.reglas_tipos_cobertura import validar_tipos_opciones
from app.dominio.cotizacion.opcion_cobertura import GENERAL, INCENDIO, INCENDIO_SISMO
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException


@pytest.mark.unit
class TestValidarTiposOpcionesUnidades:

    @pytest.mark.parametrize('tipo_solicitud', ['unidades', 'espacios_comunes'])
    def test_solo_incendio_es_valido(self, tipo_solicitud):
        validar_tipos_opciones(tipo_solicitud, [INCENDIO])

    @pytest.mark.parametrize('tipo_solicitud', ['unidades', 'espacios_comunes'])
    def test_solo_incendio_sismo_es_valido(self, tipo_solicitud):
        validar_tipos_opciones(tipo_solicitud, [INCENDIO_SISMO])

    @pytest.mark.parametrize('tipo_solicitud', ['unidades', 'espacios_comunes'])
    def test_incendio_e_incendio_sismo_juntos_son_validos(self, tipo_solicitud):
        validar_tipos_opciones(tipo_solicitud, [INCENDIO, INCENDIO_SISMO])

    @pytest.mark.parametrize('tipo_solicitud', ['unidades', 'espacios_comunes'])
    def test_sin_opciones_no_es_valido(self, tipo_solicitud):
        with pytest.raises(DatoInvalidoException, match='al menos una opción'):
            validar_tipos_opciones(tipo_solicitud, [])

    @pytest.mark.parametrize('tipo_solicitud', ['unidades', 'espacios_comunes'])
    def test_opcion_general_no_es_valida(self, tipo_solicitud):
        with pytest.raises(DatoInvalidoException, match='solo se permiten'):
            validar_tipos_opciones(tipo_solicitud, [GENERAL])

    @pytest.mark.parametrize('tipo_solicitud', ['unidades', 'espacios_comunes'])
    def test_opcion_repetida_no_es_valida(self, tipo_solicitud):
        with pytest.raises(DatoInvalidoException, match='repetir'):
            validar_tipos_opciones(tipo_solicitud, [INCENDIO, INCENDIO])


@pytest.mark.unit
class TestValidarTiposOpcionesGeneral:

    @pytest.mark.parametrize('tipo_solicitud', ['vida', 'accidentes_personales', 'otra'])
    def test_unica_opcion_general_es_valida(self, tipo_solicitud):
        validar_tipos_opciones(tipo_solicitud, [GENERAL])

    @pytest.mark.parametrize('tipo_solicitud', ['vida', 'accidentes_personales', 'otra'])
    def test_opcion_incendio_no_es_valida(self, tipo_solicitud):
        with pytest.raises(DatoInvalidoException, match='única opción'):
            validar_tipos_opciones(tipo_solicitud, [INCENDIO])

    @pytest.mark.parametrize('tipo_solicitud', ['vida', 'accidentes_personales', 'otra'])
    def test_opcion_incendio_sismo_no_es_valida(self, tipo_solicitud):
        with pytest.raises(DatoInvalidoException, match='única opción'):
            validar_tipos_opciones(tipo_solicitud, [INCENDIO_SISMO])

    @pytest.mark.parametrize('tipo_solicitud', ['vida', 'accidentes_personales', 'otra'])
    def test_dos_opciones_generales_no_son_validas(self, tipo_solicitud):
        with pytest.raises(DatoInvalidoException, match='repetir'):
            validar_tipos_opciones(tipo_solicitud, [GENERAL, GENERAL])

    @pytest.mark.parametrize('tipo_solicitud', ['vida', 'accidentes_personales', 'otra'])
    def test_sin_opciones_no_es_valida(self, tipo_solicitud):
        with pytest.raises(DatoInvalidoException, match='única opción'):
            validar_tipos_opciones(tipo_solicitud, [])

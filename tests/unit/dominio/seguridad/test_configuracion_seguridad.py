import pytest
from datetime import datetime

from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException
from app.dominio.seguridad.configuracion_seguridad import (
    ConfiguracionSeguridad,
    UNIDAD_DIAS,
    UNIDAD_MESES,
)


@pytest.mark.unit
class TestConfiguracionSeguridad:

    def test_sin_vigencia_es_valida_y_esta_deshabilitada(self):
        configuracion = ConfiguracionSeguridad()

        configuracion.validar()

        assert configuracion.vigencia_habilitada is False
        assert configuracion.vigencia_en_dias is None

    def test_vigencia_en_dias(self):
        configuracion = ConfiguracionSeguridad(
            vigencia_password_valor=90,
            vigencia_password_unidad=UNIDAD_DIAS,
        )

        configuracion.validar()

        assert configuracion.vigencia_habilitada is True
        assert configuracion.vigencia_en_dias == 90

    def test_vigencia_en_meses_se_convierte_a_dias(self):
        configuracion = ConfiguracionSeguridad(
            vigencia_password_valor=3,
            vigencia_password_unidad=UNIDAD_MESES,
        )

        configuracion.validar()

        assert configuracion.vigencia_en_dias == 90

    def test_valor_sin_unidad_es_invalida(self):
        configuracion = ConfiguracionSeguridad(vigencia_password_valor=90)

        with pytest.raises(DatoInvalidoException, match='valor como la unidad'):
            configuracion.validar()

    def test_unidad_sin_valor_es_invalida(self):
        configuracion = ConfiguracionSeguridad(vigencia_password_unidad=UNIDAD_DIAS)

        with pytest.raises(DatoInvalidoException, match='valor como la unidad'):
            configuracion.validar()

    def test_unidad_desconocida_es_invalida(self):
        configuracion = ConfiguracionSeguridad(
            vigencia_password_valor=10,
            vigencia_password_unidad='AÑOS',
        )

        with pytest.raises(DatoInvalidoException, match='La unidad debe ser'):
            configuracion.validar()

    @pytest.mark.parametrize('valor', [0, -5])
    def test_valor_no_positivo_es_invalido(self, valor):
        configuracion = ConfiguracionSeguridad(
            vigencia_password_valor=valor,
            vigencia_password_unidad=UNIDAD_DIAS,
        )

        with pytest.raises(DatoInvalidoException, match='mayor a cero'):
            configuracion.validar()

    def test_vigencia_en_dias_demasiado_alta_es_invalida(self):
        configuracion = ConfiguracionSeguridad(
            vigencia_password_valor=3651,
            vigencia_password_unidad=UNIDAD_DIAS,
        )

        with pytest.raises(DatoInvalidoException, match='vigencia máxima en días'):
            configuracion.validar()

    def test_vigencia_en_meses_demasiado_alta_es_invalida(self):
        configuracion = ConfiguracionSeguridad(
            vigencia_password_valor=121,
            vigencia_password_unidad=UNIDAD_MESES,
        )

        with pytest.raises(DatoInvalidoException, match='vigencia máxima en meses'):
            configuracion.validar()

    def test_configuracion_completa_con_servidor(self):
        ahora = datetime(2026, 1, 1)
        configuracion = ConfiguracionSeguridad(
            vigencia_password_valor=1,
            vigencia_password_unidad=UNIDAD_MESES,
            actualizado_por='12345678-9',
            actualizado_en=ahora,
        )

        assert configuracion.actualizado_por == '12345678-9'
        assert configuracion.actualizado_en == ahora

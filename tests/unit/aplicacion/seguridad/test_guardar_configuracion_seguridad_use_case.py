import pytest
from unittest.mock import MagicMock

from app.aplicacion.auditoria.dtos.contexto_peticion import ContextoPeticion
from app.aplicacion.auditoria.servicio_auditoria import ServicioAuditoria
from app.aplicacion.seguridad.use_cases.guardar_configuracion_seguridad import (
    EVENTO_ACTUALIZAR_POLITICA_PASSWORD,
    GuardarConfiguracionSeguridadUseCase,
)
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.dato_invalido_exception import DatoInvalidoException
from app.dominio.seguridad.configuracion_seguridad import UNIDAD_DIAS, UNIDAD_MESES
from app.dominio.seguridad.repositorio_configuracion_seguridad import RepositorioConfiguracionSeguridad
from tests.factories.usuario_factory import crear_usuario_mock


@pytest.fixture
def repositorio_mock():
    return MagicMock(spec=RepositorioConfiguracionSeguridad)


@pytest.fixture
def servicio_auditoria_mock():
    return MagicMock(spec=ServicioAuditoria)


@pytest.fixture
def contexto():
    return ContextoPeticion(ip_origen='127.0.0.1', user_agent='pytest', id_peticion='test-1')


@pytest.mark.unit
class TestGuardarConfiguracionSeguridadUseCase:

    def test_guardar_vigencia_exitoso(
        self, repositorio_mock, servicio_auditoria_mock, contexto
    ):
        repositorio_mock.guardar.return_value = True

        uc = GuardarConfiguracionSeguridadUseCase(
            repositorio_mock, servicio_auditoria_mock
        )
        resultado = uc.ejecutar(
            vigencia_password_valor=3,
            vigencia_password_unidad=UNIDAD_MESES,
            usuario_ejecutor=crear_usuario_mock(),
            contexto=contexto,
        )

        assert resultado.vigencia_en_dias == 90
        repositorio_mock.guardar.assert_called_once()
        configuracion_guardada = repositorio_mock.guardar.call_args.args[0]
        assert configuracion_guardada.vigencia_password_valor == 3
        assert configuracion_guardada.vigencia_password_unidad == UNIDAD_MESES
        assert configuracion_guardada.actualizado_por == '12345678-9'

        kwargs = servicio_auditoria_mock.registrar_accion_negocio.call_args.kwargs
        assert kwargs['evento'] == EVENTO_ACTUALIZAR_POLITICA_PASSWORD
        assert '3 meses' in kwargs['detalle']

    def test_desactivar_vigencia(
        self, repositorio_mock, servicio_auditoria_mock, contexto
    ):
        repositorio_mock.guardar.return_value = True

        uc = GuardarConfiguracionSeguridadUseCase(
            repositorio_mock, servicio_auditoria_mock
        )
        resultado = uc.ejecutar(
            vigencia_password_valor=None,
            vigencia_password_unidad=None,
            usuario_ejecutor=crear_usuario_mock(),
            contexto=contexto,
        )

        assert resultado.vigencia_habilitada is False
        kwargs = servicio_auditoria_mock.registrar_accion_negocio.call_args.kwargs
        assert 'Desactivó la vigencia' in kwargs['detalle']

    def test_politica_invalida_no_persiste(
        self, repositorio_mock, servicio_auditoria_mock, contexto
    ):
        uc = GuardarConfiguracionSeguridadUseCase(
            repositorio_mock, servicio_auditoria_mock
        )

        with pytest.raises(DatoInvalidoException):
            uc.ejecutar(
                vigencia_password_valor=3,
                vigencia_password_unidad=None,
                usuario_ejecutor=crear_usuario_mock(),
                contexto=contexto,
            )

        repositorio_mock.guardar.assert_not_called()
        servicio_auditoria_mock.registrar_accion_negocio.assert_not_called()

    def test_fallo_de_repositorio_es_conflicto(
        self, repositorio_mock, servicio_auditoria_mock, contexto
    ):
        repositorio_mock.guardar.return_value = False

        uc = GuardarConfiguracionSeguridadUseCase(
            repositorio_mock, servicio_auditoria_mock
        )

        with pytest.raises(ConflictoEnAccionException, match='No se pudo guardar'):
            uc.ejecutar(
                vigencia_password_valor=30,
                vigencia_password_unidad=UNIDAD_DIAS,
                usuario_ejecutor=crear_usuario_mock(),
                contexto=contexto,
            )

        servicio_auditoria_mock.registrar_accion_negocio.assert_not_called()

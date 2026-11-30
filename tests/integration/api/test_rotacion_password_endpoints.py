import pytest
from unittest.mock import MagicMock

from app.aplicacion.seguridad.use_cases.guardar_configuracion_seguridad import GuardarConfiguracionSeguridadUseCase
from app.aplicacion.seguridad.use_cases.obtener_configuracion_seguridad import ObtenerConfiguracionSeguridadUseCase
from app.aplicacion.usuario.use_cases.forzar_cambio_password import ForzarCambioPasswordUseCase
from app.dominio.seguridad.configuracion_seguridad import ConfiguracionSeguridad, UNIDAD_MESES
from app.main import app
from app.presentacion.api.auth.dependencias.get_current_user import get_current_user
from app.presentacion.api.configuracion_seguridad.deps import (
    get_guardar_configuracion_seguridad_use_case,
    get_obtener_configuracion_seguridad_use_case,
)
from app.presentacion.api.usuario.deps import get_forzar_cambio_password_use_case
from tests.factories.auth_factory import crear_token_mock, headers_auth
from tests.factories.usuario_factory import (
    crear_permiso_mock,
    crear_rol_mock,
    crear_usuario_mock,
)

RUT = '12345678-9'


def _usuario_con_permiso(*codigos_permiso: str):
    return crear_usuario_mock(
        rut=RUT,
        roles=[
            crear_rol_mock(
                permisos=[crear_permiso_mock(codigo=codigo) for codigo in codigos_permiso]
            )
        ],
    )


@pytest.fixture
def headers_auth_validos():
    return headers_auth(crear_token_mock())


@pytest.fixture
def usuario_holder():
    return {'usuario': _usuario_con_permiso('ADMINISTRAR_POLITICA_PASSWORD')}


@pytest.fixture
def obtener_configuracion_mock():
    mock = MagicMock(spec=ObtenerConfiguracionSeguridadUseCase)
    mock.ejecutar.return_value = ConfiguracionSeguridad(
        vigencia_password_valor=3,
        vigencia_password_unidad=UNIDAD_MESES,
        actualizado_por=RUT,
    )
    return mock


@pytest.fixture
def guardar_configuracion_mock():
    mock = MagicMock(spec=GuardarConfiguracionSeguridadUseCase)
    mock.ejecutar.return_value = ConfiguracionSeguridad()
    return mock


@pytest.fixture
def forzar_cambio_mock():
    mock = MagicMock(spec=ForzarCambioPasswordUseCase)
    mock.ejecutar.return_value = True
    return mock


@pytest.fixture
def client(
    usuario_holder,
    obtener_configuracion_mock,
    guardar_configuracion_mock,
    forzar_cambio_mock,
):
    def override_get_current_user():
        return usuario_holder['usuario']

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_obtener_configuracion_seguridad_use_case] = (
        lambda: obtener_configuracion_mock
    )
    app.dependency_overrides[get_guardar_configuracion_seguridad_use_case] = (
        lambda: guardar_configuracion_mock
    )
    app.dependency_overrides[get_forzar_cambio_password_use_case] = (
        lambda: forzar_cambio_mock
    )

    from starlette.testclient import TestClient

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.mark.integration
class TestConfiguracionSeguridadEndpoints:

    def test_obtener_configuracion(self, client, headers_auth_validos, obtener_configuracion_mock):
        response = client.get('/configuracion-seguridad/', headers=headers_auth_validos)

        assert response.status_code == 200
        data = response.json()['data']
        assert data['vigencia_password_valor'] == 3
        assert data['vigencia_password_unidad'] == 'MESES'
        obtener_configuracion_mock.ejecutar.assert_called_once()

    def test_guardar_configuracion(self, client, headers_auth_validos, guardar_configuracion_mock):
        response = client.put('/configuracion-seguridad/', json={
            'vigencia_password_valor': 90,
            'vigencia_password_unidad': 'DIAS',
        }, headers=headers_auth_validos)

        assert response.status_code == 200
        guardar_configuracion_mock.ejecutar.assert_called_once()
        kwargs = guardar_configuracion_mock.ejecutar.call_args.kwargs
        assert kwargs['vigencia_password_valor'] == 90
        assert kwargs['vigencia_password_unidad'] == 'DIAS'

    def test_desactivar_vigencia(self, client, headers_auth_validos, guardar_configuracion_mock):
        response = client.put('/configuracion-seguridad/', json={
            'vigencia_password_valor': None,
            'vigencia_password_unidad': None,
        }, headers=headers_auth_validos)

        assert response.status_code == 200
        kwargs = guardar_configuracion_mock.ejecutar.call_args.kwargs
        assert kwargs['vigencia_password_valor'] is None
        assert kwargs['vigencia_password_unidad'] is None

    def test_obtener_sin_permiso_retorna_403(
        self, client, headers_auth_validos, obtener_configuracion_mock, usuario_holder
    ):
        usuario_holder['usuario'] = _usuario_con_permiso('USUARIO_LISTAR')

        response = client.get('/configuracion-seguridad/', headers=headers_auth_validos)

        assert response.status_code == 403
        obtener_configuracion_mock.ejecutar.assert_not_called()

    def test_guardar_sin_permiso_retorna_403(
        self, client, headers_auth_validos, guardar_configuracion_mock, usuario_holder
    ):
        usuario_holder['usuario'] = _usuario_con_permiso('USUARIO_LISTAR')

        response = client.put('/configuracion-seguridad/', json={
            'vigencia_password_valor': 90,
            'vigencia_password_unidad': 'DIAS',
        }, headers=headers_auth_validos)

        assert response.status_code == 403
        guardar_configuracion_mock.ejecutar.assert_not_called()


@pytest.mark.integration
class TestForzarCambioPasswordEndpoint:

    def test_forzar_cambio(self, client, headers_auth_validos, forzar_cambio_mock):
        response = client.post(f'/usuarios/{RUT}/forzar-cambio-password', json={
            'obligatorio': True,
        }, headers=headers_auth_validos)

        assert response.status_code == 200
        assert 'forzó el cambio' in response.json()['message'].lower()
        forzar_cambio_mock.ejecutar.assert_called_once()
        kwargs = forzar_cambio_mock.ejecutar.call_args.kwargs
        assert kwargs['rut'] == RUT
        assert kwargs['obligatorio'] is True

    def test_quitar_obligacion(self, client, headers_auth_validos, forzar_cambio_mock):
        response = client.post(f'/usuarios/{RUT}/forzar-cambio-password', json={
            'obligatorio': False,
        }, headers=headers_auth_validos)

        assert response.status_code == 200
        assert 'quitó la obligación' in response.json()['message'].lower()
        kwargs = forzar_cambio_mock.ejecutar.call_args.kwargs
        assert kwargs['obligatorio'] is False

    def test_sin_permiso_retorna_403(
        self, client, headers_auth_validos, forzar_cambio_mock, usuario_holder
    ):
        usuario_holder['usuario'] = _usuario_con_permiso('ADMINISTRAR_USUARIOS')

        response = client.post(f'/usuarios/{RUT}/forzar-cambio-password', json={
            'obligatorio': True,
        }, headers=headers_auth_validos)

        assert response.status_code == 403
        forzar_cambio_mock.ejecutar.assert_not_called()

"""Gate de cambio de contraseña pendiente.

Ejercita el `get_current_user` real (sin override) con el servicio de
autenticación y el repositorio de usuarios simulados: un usuario con el cambio
de contraseña pendiente solo puede usar las rutas para cambiarla y cerrar
sesión; todo lo demás responde 403 con codigo CAMBIO_PASSWORD_REQUERIDO.
"""
import pytest
from unittest.mock import MagicMock
from uuid import uuid4

from app.aplicacion.auth.authentication_service import AuthenticationService
from app.aplicacion.usuario.use_cases.cambiar_password import CambiarPasswordUseCase
from app.aplicacion.usuario.use_cases.obtener_usuarios import ObtenerUsuariosUseCase
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.main import app
from app.presentacion.api.auth.dependencias.get_current_user import get_authentication_service
from app.presentacion.api.usuario.deps import (
    get_cambiar_password_use_case,
    get_obtener_usuarios_use_case,
    get_repositorio_usuarios,
)
from tests.factories.auth_factory import crear_token_mock, headers_auth
from tests.factories.usuario_factory import (
    crear_permiso_mock,
    crear_rol_mock,
    crear_usuario_mock,
)

RUT = '12345678-9'
CODIGO_CAMBIO_REQUERIDO = 'CAMBIO_PASSWORD_REQUERIDO'


def _usuario(rut: str, requiere_cambio_password: bool):
    return crear_usuario_mock(
        rut=rut,
        roles=[
            crear_rol_mock(
                permisos=[
                    crear_permiso_mock(codigo='USUARIO_LISTAR'),
                    crear_permiso_mock(codigo='VER_ALERTAS'),
                ]
            )
        ],
        cambio_password_obligatorio=requiere_cambio_password,
        requiere_cambio_password=requiere_cambio_password,
    )


@pytest.fixture
def headers_auth_validos():
    return headers_auth(crear_token_mock(rut=RUT))


@pytest.fixture
def usuario_holder():
    return {'usuario': _usuario(RUT, requiere_cambio_password=True)}


@pytest.fixture
def auth_service_mock():
    service = MagicMock(spec=AuthenticationService)
    service.decodificar_token.return_value = {
        'rut': RUT,
        'sid': str(uuid4()),
    }
    service.obtener_sesion_viva.return_value = MagicMock()
    return service


@pytest.fixture
def repositorio_mock(usuario_holder):
    repositorio = MagicMock(spec=RepositorioUsuarios)
    repositorio.buscar.side_effect = lambda rut: usuario_holder['usuario']
    return repositorio


@pytest.fixture
def obtener_usuarios_mock():
    mock = MagicMock(spec=ObtenerUsuariosUseCase)
    mock.ejecutar_paginado.return_value = ([], 0)
    return mock


@pytest.fixture
def cambiar_password_mock():
    mock = MagicMock(spec=CambiarPasswordUseCase)
    mock.ejecutar.return_value = True
    return mock


@pytest.fixture
def client(
    auth_service_mock,
    repositorio_mock,
    obtener_usuarios_mock,
    cambiar_password_mock,
):
    # NO se overridea get_current_user: el gate real es lo que se está probando.
    app.dependency_overrides[get_authentication_service] = lambda: auth_service_mock
    app.dependency_overrides[get_repositorio_usuarios] = lambda: repositorio_mock
    app.dependency_overrides[get_obtener_usuarios_use_case] = (
        lambda: obtener_usuarios_mock
    )
    app.dependency_overrides[get_cambiar_password_use_case] = (
        lambda: cambiar_password_mock
    )

    from starlette.testclient import TestClient

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.mark.integration
class TestCambioPasswordRequeridoGate:

    def test_acciones_bloqueadas_con_cambio_pendiente(
        self, client, headers_auth_validos, obtener_usuarios_mock
    ):
        response = client.get('/usuarios/', headers=headers_auth_validos)

        assert response.status_code == 403
        body = response.json()
        assert body['codigo'] == CODIGO_CAMBIO_REQUERIDO
        assert 'cambiar tu contraseña' in body['detail']
        obtener_usuarios_mock.ejecutar_paginado.assert_not_called()

    def test_ws_ticket_bloqueado_con_cambio_pendiente(self, client, headers_auth_validos):
        response = client.post('/auth/ws-ticket', headers=headers_auth_validos)

        assert response.status_code == 403
        assert response.json()['codigo'] == CODIGO_CAMBIO_REQUERIDO

    def test_auth_me_disponible_con_cambio_pendiente(self, client, headers_auth_validos):
        response = client.get('/auth/me', headers=headers_auth_validos)

        assert response.status_code == 200
        assert response.json()['requiere_cambio_password'] is True

    def test_cambiar_password_propia_disponible_con_cambio_pendiente(
        self, client, headers_auth_validos, cambiar_password_mock
    ):
        response = client.put(f'/usuarios/{RUT}/password', json={
            'password_actual': 'PasswordActual1',
            'password_nueva': 'PasswordNueva1',
        }, headers=headers_auth_validos)

        assert response.status_code == 200
        cambiar_password_mock.ejecutar.assert_called_once()

    def test_sin_cambio_pendiente_no_bloquea(
        self, client, headers_auth_validos, obtener_usuarios_mock, usuario_holder
    ):
        usuario_holder['usuario'] = _usuario(RUT, requiere_cambio_password=False)

        response = client.get('/usuarios/', headers=headers_auth_validos)

        assert response.status_code == 200
        obtener_usuarios_mock.ejecutar_paginado.assert_called_once()

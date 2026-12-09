from unittest.mock import MagicMock

import pytest

from app.aplicacion.auth.use_cases.obtener_sesiones import ObtenerSesionesUseCase
from app.aplicacion.auth.use_cases.revocar_sesion_admin import RevocarSesionAdminUseCase
from app.aplicacion.auth.use_cases.revocar_todas_sesiones_usuario_admin import (
    RevocarTodasSesionesUsuarioAdminUseCase,
)
from app.dominio.usuario.usuario import Usuario
from app.main import app
from app.presentacion.api.auth.dependencias.get_current_user import get_current_user
from app.presentacion.api.sesiones.dependencias.deps import (
    get_obtener_sesiones_use_case,
    get_revocar_sesion_admin_use_case,
    get_revocar_todas_sesiones_usuario_admin_use_case,
)
from tests.factories.auth_factory import crear_token_mock, headers_auth
from tests.factories.usuario_factory import (
    PASSWORD_PRUEBA,
    crear_permiso_mock,
    crear_rol_mock,
    crear_usuario_mock,
)


def _usuario_con_permisos(*codigos: str) -> Usuario:
    permisos = [crear_permiso_mock(codigo=codigo) for codigo in codigos]
    return crear_usuario_mock(roles=[crear_rol_mock(permisos=permisos)])


SESION_ID = '00000000-0000-0000-0000-000000000001'
RUT_USUARIO = '11.111.111-1'


@pytest.fixture
def headers_auth_validos():
    return headers_auth(crear_token_mock())


@pytest.fixture
def obtener_sesiones_mock():
    mock = MagicMock(spec=ObtenerSesionesUseCase)
    mock.ejecutar_paginado.return_value = ([], 0)
    return mock


@pytest.fixture
def revocar_sesion_mock():
    return MagicMock(spec=RevocarSesionAdminUseCase)


@pytest.fixture
def revocar_todas_mock():
    return MagicMock(spec=RevocarTodasSesionesUsuarioAdminUseCase)


@pytest.fixture
def usuario_holder():
    return {'usuario': _usuario_con_permisos('VER_SESIONES')}


@pytest.fixture
def client(
    usuario_holder,
    obtener_sesiones_mock,
    revocar_sesion_mock,
    revocar_todas_mock,
):
    def override_get_current_user():
        return usuario_holder['usuario']

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_obtener_sesiones_use_case] = (
        lambda: obtener_sesiones_mock
    )
    app.dependency_overrides[get_revocar_sesion_admin_use_case] = (
        lambda: revocar_sesion_mock
    )
    app.dependency_overrides[get_revocar_todas_sesiones_usuario_admin_use_case] = (
        lambda: revocar_todas_mock
    )

    from starlette.testclient import TestClient

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.mark.integration
class TestSesionesAutorizacion:
    """Fase 1.3 (M-07): VER_SESIONES da lectura; REVOCAR_SESIONES da revocación."""

    def test_listar_con_ver_sesiones_retorna_200(self, client, headers_auth_validos):
        response = client.get('/sesiones/', headers=headers_auth_validos)

        assert response.status_code == 200

    def test_revocar_con_solo_ver_sesiones_retorna_403(
        self, client, revocar_sesion_mock, headers_auth_validos
    ):
        response = client.patch(
            f'/sesiones/{SESION_ID}/revocar', headers=headers_auth_validos
        )

        assert response.status_code == 403
        revocar_sesion_mock.ejecutar.assert_not_called()

    def test_revocar_todas_con_solo_ver_sesiones_retorna_403(
        self, client, revocar_todas_mock, headers_auth_validos
    ):
        response = client.patch(
            f'/sesiones/usuario/{RUT_USUARIO}/revocar-todas',
            headers=headers_auth_validos,
        )

        assert response.status_code == 403
        revocar_todas_mock.ejecutar.assert_not_called()

    def test_revocar_con_revocar_sesiones_retorna_200(
        self, client, usuario_holder, revocar_sesion_mock, headers_auth_validos
    ):
        usuario_holder['usuario'] = _usuario_con_permisos('REVOCAR_SESIONES')

        response = client.patch(
            f'/sesiones/{SESION_ID}/revocar',
            headers=headers_auth_validos,
            json={'contrasena_reautenticacion': PASSWORD_PRUEBA},
        )

        assert response.status_code == 200
        revocar_sesion_mock.ejecutar.assert_called_once()

    def test_revocar_todas_con_revocar_sesiones_retorna_200(
        self, client, usuario_holder, revocar_todas_mock, headers_auth_validos
    ):
        usuario_holder['usuario'] = _usuario_con_permisos('REVOCAR_SESIONES')

        response = client.patch(
            f'/sesiones/usuario/{RUT_USUARIO}/revocar-todas',
            headers=headers_auth_validos,
            json={'contrasena_reautenticacion': PASSWORD_PRUEBA},
        )

        assert response.status_code == 200
        revocar_todas_mock.ejecutar.assert_called_once()

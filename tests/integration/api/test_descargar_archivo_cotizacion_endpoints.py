from unittest.mock import MagicMock

import pytest

from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.usuario.usuario import Usuario
from app.main import app
from app.presentacion.api.auth.dependencias.get_current_user import get_current_user
from app.presentacion.api.cotizacion.dependencias.deps import get_repositorio_cotizaciones
from app.presentacion.api.solicitud_cotizacion.dependencias.deps import get_authorization_service
from tests.integration.api.conftest_api import *  # noqa: F401,F403
from tests.factories.usuario_factory import crear_permiso_mock, crear_rol_mock, crear_usuario_mock

URL = '/solicitudes-cotizacion/1/cotizaciones/5/archivo'
CONTENIDO_PDF = b'%PDF-1.4 contenido de prueba'


def _usuario_con_permisos(*codigos: str) -> Usuario:
    permisos = [crear_permiso_mock(codigo=codigo, descripcion=codigo) for codigo in codigos]
    return crear_usuario_mock(roles=[crear_rol_mock(permisos=permisos)])


def _cotizacion_mock(nombre_archivo: str | None = 'cotizacion_1.pdf') -> MagicMock:
    cotizacion = MagicMock(spec=Cotizacion)
    cotizacion.id = 5
    cotizacion.nombre_archivo = nombre_archivo
    return cotizacion


@pytest.fixture
def usuario_ver():
    return _usuario_con_permisos('VER_COTIZACIONES_GLOBAL')


@pytest.fixture
def usuario_sin_permisos():
    return _usuario_con_permisos('SOLICITAR_COTIZACION')


@pytest.fixture
def authorization_service_mock():
    return MagicMock()


@pytest.fixture
def repositorio_cotizaciones_mock():
    return MagicMock()


def _client(usuario, authorization_service_mock, repositorio_cotizaciones_mock):
    def override_get_current_user():
        return usuario

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_authorization_service] = lambda: authorization_service_mock
    app.dependency_overrides[get_repositorio_cotizaciones] = lambda: repositorio_cotizaciones_mock

    from starlette.testclient import TestClient
    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.fixture
def client_descarga(usuario_ver, authorization_service_mock, repositorio_cotizaciones_mock):
    yield from _client(usuario_ver, authorization_service_mock, repositorio_cotizaciones_mock)


@pytest.fixture
def client_sin_permiso(usuario_sin_permisos, authorization_service_mock, repositorio_cotizaciones_mock):
    yield from _client(usuario_sin_permisos, authorization_service_mock, repositorio_cotizaciones_mock)


@pytest.fixture
def carpeta_documentos(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    ruta = tmp_path / 'documentos' / 'cotizaciones'
    ruta.mkdir(parents=True)
    return ruta


@pytest.mark.integration
class TestDescargarArchivoCotizacionEndpoint:

    @pytest.mark.auth
    def test_sin_permiso_retorna_403(self, client_sin_permiso, repositorio_cotizaciones_mock, headers_auth_validos):
        response = client_sin_permiso.get(URL, headers=headers_auth_validos)

        assert response.status_code == 403
        repositorio_cotizaciones_mock.obtener_por_id.assert_not_called()

    @pytest.mark.auth
    def test_archivo_ajeno_retorna_403(self, client_descarga, authorization_service_mock, repositorio_cotizaciones_mock, headers_auth_validos):
        authorization_service_mock.usuario_puede_ver_cotizaciones.return_value = False

        response = client_descarga.get(URL, headers=headers_auth_validos)

        assert response.status_code == 403
        repositorio_cotizaciones_mock.obtener_por_id.assert_not_called()

    def test_cotizacion_no_existe_retorna_404(self, client_descarga, authorization_service_mock, repositorio_cotizaciones_mock, headers_auth_validos):
        authorization_service_mock.usuario_puede_ver_cotizaciones.return_value = True
        repositorio_cotizaciones_mock.obtener_por_id.return_value = None

        response = client_descarga.get(URL, headers=headers_auth_validos)

        assert response.status_code == 404

    def test_cotizacion_no_pertenece_a_solicitud_retorna_404(self, client_descarga, authorization_service_mock, repositorio_cotizaciones_mock, headers_auth_validos):
        authorization_service_mock.usuario_puede_ver_cotizaciones.return_value = True
        repositorio_cotizaciones_mock.obtener_por_id.return_value = _cotizacion_mock()
        repositorio_cotizaciones_mock.cotizacion_pertenece_a_solicitud.return_value = False

        response = client_descarga.get(URL, headers=headers_auth_validos)

        assert response.status_code == 404

    def test_cotizacion_sin_archivo_retorna_404(self, client_descarga, authorization_service_mock, repositorio_cotizaciones_mock, headers_auth_validos):
        authorization_service_mock.usuario_puede_ver_cotizaciones.return_value = True
        repositorio_cotizaciones_mock.obtener_por_id.return_value = _cotizacion_mock(nombre_archivo=None)
        repositorio_cotizaciones_mock.cotizacion_pertenece_a_solicitud.return_value = True

        response = client_descarga.get(URL, headers=headers_auth_validos)

        assert response.status_code == 404

    def test_archivo_faltante_en_disco_retorna_404(self, client_descarga, authorization_service_mock, repositorio_cotizaciones_mock, carpeta_documentos, headers_auth_validos):
        authorization_service_mock.usuario_puede_ver_cotizaciones.return_value = True
        repositorio_cotizaciones_mock.obtener_por_id.return_value = _cotizacion_mock()
        repositorio_cotizaciones_mock.cotizacion_pertenece_a_solicitud.return_value = True

        response = client_descarga.get(URL, headers=headers_auth_validos)

        assert response.status_code == 404

    def test_descarga_exitosa_retorna_200_con_pdf(self, client_descarga, authorization_service_mock, repositorio_cotizaciones_mock, carpeta_documentos, headers_auth_validos):
        (carpeta_documentos / 'cotizacion_1.pdf').write_bytes(CONTENIDO_PDF)
        authorization_service_mock.usuario_puede_ver_cotizaciones.return_value = True
        repositorio_cotizaciones_mock.obtener_por_id.return_value = _cotizacion_mock()
        repositorio_cotizaciones_mock.cotizacion_pertenece_a_solicitud.return_value = True

        response = client_descarga.get(URL, headers=headers_auth_validos)

        assert response.status_code == 200
        assert response.content == CONTENIDO_PDF
        assert response.headers['content-type'] == 'application/pdf'
        assert 'cotizacion_1.pdf' in response.headers['content-disposition']

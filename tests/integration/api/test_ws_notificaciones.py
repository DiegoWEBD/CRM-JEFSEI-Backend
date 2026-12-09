import pytest
from unittest.mock import MagicMock
from uuid import uuid4

from fastapi import Request
from starlette.websockets import WebSocketDisconnect

from app.aplicacion.auth.authentication_service import AuthenticationService
from app.aplicacion.notificacion.use_cases.marcar_notificacion_leida import MarcarNotificacionLeidaUseCase
from app.aplicacion.notificacion.use_cases.marcar_notificaciones_leidas import MarcarNotificacionesLeidasUseCase
from app.core.hub_notificaciones import (
    EVENTO_CONEXION_ABIERTA,
    EVENTO_NOTIFICACIONES_ACTUALIZADAS,
    hub,
)
from app.dominio.notificacion.repositorio_notificaciones import RepositorioNotificaciones
from app.dominio.usuario.repositorio_usuarios import RepositorioUsuarios
from app.infraestructura.auth.jwt_authentication_service import JwtAuthenticationService
from app.main import app
from app.presentacion.api.auth.dependencias.get_authentication_service import get_authentication_service_dependency
from app.presentacion.api.auth.dependencias.get_current_user import get_current_user
from app.presentacion.api.notificacion.dependencias.deps import (
    get_marcar_notificacion_leida_use_case,
    get_marcar_notificaciones_leidas_use_case,
)
from app.presentacion.api.usuario.deps import get_repositorio_usuarios
from tests.factories.auth_factory import crear_token_mock, headers_auth
from tests.factories.usuario_factory import (
    crear_permiso_mock,
    crear_rol_mock,
    crear_usuario_admin_mock,
    crear_usuario_mock,
)

RUT_ADMIN = '12345678-9'
RUT_SIN_PERMISO = '22222222-2'

# JWT real para decodificar tokens (no toca BD)
_jwt_real = JwtAuthenticationService()


def _usuario_sin_ver_alertas() -> object:
    rol = crear_rol_mock(
        codigo='EJECUTIVO_COMERCIAL',
        nombre='Ejecutivo Comercial',
        permisos=[crear_permiso_mock(codigo='OTRO_PERMISO', descripcion='Otro')],
    )
    return crear_usuario_mock(rut=RUT_SIN_PERMISO, roles=[rol])


def _mock_auth_service(sesion_viva: bool = True) -> AuthenticationService:
    """Servicio mock que decodifica tokens de verdad pero no toca la BD.

    Args:
        sesion_viva: si True, obtener_sesion_viva devuelve una sesión mock.
                     Si False, devuelve None (sesión revocada/no existe).
    """
    mock_service = MagicMock(spec=AuthenticationService)
    mock_service.decodificar_token.side_effect = _jwt_real.decodificar_token
    mock_service.obtener_sesion_viva.return_value = (
        MagicMock() if sesion_viva else None
    )
    return mock_service


def _ticket(rut: str = RUT_ADMIN) -> str:
    return _jwt_real.crear_ticket_websocket(rut, sid=str(uuid4()))


@pytest.fixture
def usuario_autenticado():
    return crear_usuario_admin_mock()


@pytest.fixture
def headers_auth_validos():
    return headers_auth(crear_token_mock())


@pytest.fixture
def client(usuario_autenticado):
    def override_get_current_user(request: Request):
        request.state.sid = str(uuid4())
        return usuario_autenticado

    def override_repositorio_usuarios():
        repositorio = MagicMock(spec=RepositorioUsuarios)
        repositorio.buscar.return_value = usuario_autenticado
        return repositorio

    def override_marcar_leida():
        # Use case REAL sobre un repo mockeado: el aviso por WebSocket vive en el
        # use case, y mockearlo haría que esta suite no probara nada.
        from tests.factories.notificacion_factory import crear_notificacion_mock
        repositorio = MagicMock(spec=RepositorioNotificaciones)
        repositorio.buscar.return_value = crear_notificacion_mock(
            id=7, nivel='INFO', leible=True, leida=False,
        )
        return MarcarNotificacionLeidaUseCase(repositorio)

    def override_marcar_todas():
        repositorio = MagicMock(spec=RepositorioNotificaciones)
        repositorio.marcar_todas_leidas.return_value = 3
        return MarcarNotificacionesLeidasUseCase(repositorio)

    app.dependency_overrides[get_current_user] = override_get_current_user
    app.dependency_overrides[get_repositorio_usuarios] = override_repositorio_usuarios
    app.dependency_overrides[get_marcar_notificacion_leida_use_case] = override_marcar_leida
    app.dependency_overrides[get_marcar_notificaciones_leidas_use_case] = override_marcar_todas
    app.dependency_overrides[get_authentication_service_dependency] = lambda: _mock_auth_service(sesion_viva=True)

    from starlette.testclient import TestClient

    with TestClient(app) as c:
        yield c

    app.dependency_overrides.clear()


@pytest.mark.integration
class TestTicketWebSocket:

    def test_emite_ticket_de_un_solo_proposito(self, client, headers_auth_validos):
        response = client.post('/auth/ws-ticket', headers=headers_auth_validos)

        assert response.status_code == 200
        cuerpo = response.json()
        assert cuerpo['expira_en'] > 0

        payload = _jwt_real.decodificar_token(cuerpo['ticket'])
        assert payload is not None
        assert payload['proposito'] == 'ws'
        assert payload['rut'] == RUT_ADMIN

    def test_sin_permiso_ver_alertas_retorna_403(self, headers_auth_validos):
        app.dependency_overrides[get_current_user] = _usuario_sin_ver_alertas

        from starlette.testclient import TestClient

        with TestClient(app) as cliente:
            response = cliente.post('/auth/ws-ticket', headers=headers_auth_validos)

        app.dependency_overrides.clear()

        assert response.status_code == 403


@pytest.mark.integration
class TestWebSocketNotificaciones:

    def test_sin_ticket_se_cierra_con_1008(self, client):
        with pytest.raises(WebSocketDisconnect) as excinfo:
            with client.websocket_connect('/ws/notificaciones'):
                pass

        assert excinfo.value.code == 1008

    def test_ticket_sin_proposito_websocket_se_cierra(self, client):
        # Un access token de sesión no sirve para abrir el canal.
        token = _jwt_real.crear_access_token(
            crear_usuario_mock(rut=RUT_ADMIN), sid=str(uuid4())
        )

        with pytest.raises(WebSocketDisconnect) as excinfo:
            with client.websocket_connect(f'/ws/notificaciones?ticket={token}'):
                pass

        assert excinfo.value.code == 1008

    def test_ticket_de_un_solo_uso(self, client):
        """L-01 (3.4): el segundo uso del mismo ticket cierra con 1008."""
        ticket = _ticket()

        with client.websocket_connect(f'/ws/notificaciones?ticket={ticket}'):
            pass

        with pytest.raises(WebSocketDisconnect) as excinfo:
            with client.websocket_connect(f'/ws/notificaciones?ticket={ticket}'):
                pass

        assert excinfo.value.code == 1008

    def test_origen_no_permitido_se_cierra(self, client):
        with pytest.raises(WebSocketDisconnect) as excinfo:
            with client.websocket_connect(
                f'/ws/notificaciones?ticket={_ticket()}',
                headers={'origin': 'http://sitio-malo.test'},
            ):
                pass

        assert excinfo.value.code == 1008

    def test_origen_permitido_conecta(self, client):
        with client.websocket_connect(
            f'/ws/notificaciones?ticket={_ticket()}',
            headers={'origin': 'http://localhost:3000'},
        ) as websocket:
            mensaje = websocket.receive_json()

        assert mensaje['evento'] == EVENTO_CONEXION_ABIERTA

    def test_sesion_revocada_no_conecta(self, client):
        """La validación de sesión rechaza tickets con sesión revocada o inexistente."""
        app.dependency_overrides[get_authentication_service_dependency] = (
            lambda: _mock_auth_service(sesion_viva=False)
        )

        try:
            with pytest.raises(WebSocketDisconnect) as excinfo:
                with client.websocket_connect(
                    f'/ws/notificaciones?ticket={_ticket()}',
                    headers={'origin': 'http://localhost:3000'},
                ):
                    pass
        finally:
            app.dependency_overrides[get_authentication_service_dependency] = (
                lambda: _mock_auth_service(sesion_viva=True)
            )

        assert excinfo.value.code == 1008

    def test_usuario_sin_permiso_no_conecta(self, client):
        usuario_sin_permiso = _usuario_sin_ver_alertas()

        def override_repositorio_sin_permiso():
            repositorio = MagicMock(spec=RepositorioUsuarios)
            repositorio.buscar.return_value = usuario_sin_permiso
            return repositorio

        app.dependency_overrides[get_repositorio_usuarios] = override_repositorio_sin_permiso

        try:
            with pytest.raises(WebSocketDisconnect) as excinfo:
                with client.websocket_connect(f'/ws/notificaciones?ticket={_ticket(RUT_SIN_PERMISO)}'):
                    pass
        finally:
            app.dependency_overrides[get_repositorio_usuarios] = (
                lambda: MagicMock(spec=RepositorioUsuarios, **{'buscar.return_value': crear_usuario_admin_mock()})
            )

        assert excinfo.value.code == 1008

    def test_publicacion_del_backend_llega_al_cliente(self, client):
        with client.websocket_connect(f'/ws/notificaciones?ticket={_ticket()}') as websocket:
            assert websocket.receive_json()['evento'] == EVENTO_CONEXION_ABIERTA

            hub.publicar_desde_hilo(
                [RUT_ADMIN],
                {'evento': EVENTO_NOTIFICACIONES_ACTUALIZADAS, 'motivo': 'alertas_generadas'},
            )

            mensaje = websocket.receive_json()

        assert mensaje == {
            'evento': EVENTO_NOTIFICACIONES_ACTUALIZADAS,
            'motivo': 'alertas_generadas',
        }
        assert hub.conexiones_de(RUT_ADMIN) == 0

    def test_desconexion_limpia_el_hub(self, client):
        with client.websocket_connect(f'/ws/notificaciones?ticket={_ticket()}') as websocket:
            websocket.receive_json()
            assert hub.conexiones_de(RUT_ADMIN) == 1

        assert hub.conexiones_de(RUT_ADMIN) == 0

    def test_leer_todas_avisa_al_resto_de_pestanas(self, client, headers_auth_validos):
        # Regresión: "Marcar todas leídas" no refrescaba las demás pestañas
        # porque el endpoint no publicaba en el hub.
        with client.websocket_connect(f'/ws/notificaciones?ticket={_ticket()}') as websocket:
            assert websocket.receive_json()['evento'] == EVENTO_CONEXION_ABIERTA

            response = client.post('/notificaciones/leer-todas', headers=headers_auth_validos)

            assert response.status_code == 200
            assert response.json()['total'] == 3
            mensaje = websocket.receive_json()

        assert mensaje == {
            'evento': EVENTO_NOTIFICACIONES_ACTUALIZADAS,
            'motivo': 'marcadas_leidas',
        }

    def test_marcar_leida_avisa_al_resto_de_pestanas(self, client, headers_auth_validos):
        with client.websocket_connect(f'/ws/notificaciones?ticket={_ticket()}') as websocket:
            assert websocket.receive_json()['evento'] == EVENTO_CONEXION_ABIERTA

            response = client.patch('/notificaciones/7/leer', headers=headers_auth_validos)

            assert response.status_code == 200
            mensaje = websocket.receive_json()

        assert mensaje == {
            'evento': EVENTO_NOTIFICACIONES_ACTUALIZADAS,
            'motivo': 'marcadas_leidas',
        }
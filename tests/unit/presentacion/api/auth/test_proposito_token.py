from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi import HTTPException

from app.presentacion.api.auth.dependencias.get_current_user import get_current_user
from app.presentacion.api.notificacion.ws_router import _desempaquetar_ticket
from tests.factories.usuario_factory import crear_usuario_mock


def _request():
    req = MagicMock()
    req.cookies.get.return_value = 'token-falso'
    req.url.path = '/usuarios/'
    return req


def _auth_service_con(payload):
    auth_service = MagicMock()
    auth_service.decodificar_token.return_value = payload
    return auth_service


@pytest.mark.unit
class TestGetCurrentUserProposito:
    """L-01: un token tiene un único propósito; el access token exige sid."""

    def test_rechaza_ticket_ws_como_access_token(self):
        auth = _auth_service_con({'proposito': 'ws', 'rut': '12345678-9', 'sid': 'x'})

        with pytest.raises(HTTPException) as exc:
            get_current_user(_request(), auth, MagicMock())

        assert exc.value.status_code == 401

    def test_rechaza_access_token_sin_sid(self):
        auth = _auth_service_con({'rut': '12345678-9'})

        with pytest.raises(HTTPException) as exc:
            get_current_user(_request(), auth, MagicMock())

        assert exc.value.status_code == 401

    def test_acepta_access_token_con_sid_y_sesion_viva(self):
        auth = _auth_service_con({'rut': '12345678-9', 'sid': str(uuid4())})
        auth.obtener_sesion_viva.return_value = object()
        repo = MagicMock()
        repo.buscar.return_value = crear_usuario_mock(
            rut='12345678-9', requiere_cambio_password=False
        )

        usuario = get_current_user(_request(), auth, repo)

        assert usuario.rut == '12345678-9'


@pytest.mark.unit
class TestTicketWsProposito:
    """L-01: el ticket WS solo abre el WebSocket (typ: ws) y exige sid."""

    def test_ticket_valido_devuelve_rut_sid_y_jti(self):
        auth = _auth_service_con(
            {'typ': 'ws', 'proposito': 'ws', 'rut': '12345678-9', 'sid': 's-1', 'jti': 'j-1'}
        )

        assert _desempaquetar_ticket('t', auth) == ('12345678-9', 's-1', 'j-1')

    def test_ticket_sin_sid_es_invalido(self):
        auth = _auth_service_con(
            {'typ': 'ws', 'proposito': 'ws', 'rut': '12345678-9', 'sid': '', 'jti': 'j-1'}
        )

        assert _desempaquetar_ticket('t', auth) == (None, None, None)

    def test_ticket_sin_jti_es_invalido(self):
        auth = _auth_service_con(
            {'typ': 'ws', 'proposito': 'ws', 'rut': '12345678-9', 'sid': 's-1'}
        )

        assert _desempaquetar_ticket('t', auth) == (None, None, None)

    def test_access_token_no_sirve_como_ticket(self):
        auth = _auth_service_con(
            {'typ': 'access', 'rut': '12345678-9', 'sid': 's-1', 'jti': 'j-1'}
        )

        assert _desempaquetar_ticket('t', auth) == (None, None, None)
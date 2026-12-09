"""Contrato de los claims del access token.

Los permisos no viajan en el JWT: la lista es O(100+) y su peso en las
cookies de rotación de tokens disparaba los 502 de nginx (proxy_buffer_size).
El frontend los obtiene de GET /auth/me.
"""
import jwt as pyjwt
import pytest

from app.core.config import settings
from app.infraestructura.auth.jwt_authentication_service import JwtAuthenticationService
from tests.factories.usuario_factory import crear_usuario_admin_mock


class TestJwtClaims:

    def test_access_token_no_embebe_permisos(self):
        service = JwtAuthenticationService()
        usuario = crear_usuario_admin_mock()

        token = service.crear_access_token(usuario, sid='sesion-test-001')

        payload = pyjwt.decode(
            token,
            settings.ACCESS_TOKEN_SECRET_KEY,
            algorithms=[settings.ACCESS_TOKEN_ALGORITHM],
        )
        assert 'codigo_permisos' not in payload

    def test_access_token_conserva_identidad_y_roles(self):
        service = JwtAuthenticationService()
        usuario = crear_usuario_admin_mock()

        token = service.crear_access_token(usuario, sid='sesion-test-001')

        payload = pyjwt.decode(
            token,
            settings.ACCESS_TOKEN_SECRET_KEY,
            algorithms=[settings.ACCESS_TOKEN_ALGORITHM],
        )
        assert payload['rut'] == usuario.rut
        assert payload['nombre'] == usuario.nombre
        assert payload['codigo_roles'] == ['ADMIN']
        # nombre_roles se queda en el token: lo usa el header en SSR.
        assert payload['nombre_roles'] == ['Administrador']

    def test_access_token_incluye_el_flag_de_cambio_password(self):
        # El flag viaja como claim (un booleano no pesa) para que el frontend
        # detecte el cambio obligatorio sin ir al backend. La fuente de verdad
        # sigue siendo la BD, que es la que usa el gate.
        service = JwtAuthenticationService()
        usuario = crear_usuario_admin_mock(requiere_cambio_password=True)

        token = service.crear_access_token(usuario, sid='sesion-test-001')

        payload = pyjwt.decode(
            token,
            settings.ACCESS_TOKEN_SECRET_KEY,
            algorithms=[settings.ACCESS_TOKEN_ALGORITHM],
        )
        assert payload['requiere_cambio_password'] is True

    def test_access_token_lleva_typ_y_sid(self):
        """L-01: el access token se distingue del ticket WS y queda ligado a una sesión."""
        service = JwtAuthenticationService()
        usuario = crear_usuario_admin_mock()

        token = service.crear_access_token(usuario, sid='sesion-test-001')

        payload = pyjwt.decode(
            token,
            settings.ACCESS_TOKEN_SECRET_KEY,
            algorithms=[settings.ACCESS_TOKEN_ALGORITHM],
        )
        assert payload['typ'] == 'access'
        assert payload['sid'] == 'sesion-test-001'

    def test_ticket_websocket_lleva_typ_ws_y_sid(self):
        service = JwtAuthenticationService()

        ticket = service.crear_ticket_websocket('12345678-9', 'sesion-test-001')

        payload = pyjwt.decode(
            ticket,
            settings.ACCESS_TOKEN_SECRET_KEY,
            algorithms=[settings.ACCESS_TOKEN_ALGORITHM],
        )
        assert payload['typ'] == 'ws'
        assert payload['proposito'] == 'ws'
        assert payload['sid'] == 'sesion-test-001'
        assert payload['jti']

    def test_ticket_websocket_exige_sid(self):
        service = JwtAuthenticationService()

        with pytest.raises(ValueError):
            service.crear_ticket_websocket('12345678-9', '')

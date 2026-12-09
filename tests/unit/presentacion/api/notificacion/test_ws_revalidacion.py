import asyncio
from unittest.mock import AsyncMock, MagicMock
from uuid import uuid4

import pytest
from starlette.websockets import WebSocketDisconnect

from app.core.config import settings
from app.core.hub_notificaciones import hub
from app.infraestructura.auth.jwt_authentication_service import JwtAuthenticationService
from app.presentacion.api.notificacion.ws_router import _origen_permitido, _reenviar


@pytest.mark.unit
class TestOriginWebSocket:
    """L-01 (3.5): en producción se exige Origin; en desarrollo se tolera su ausencia."""

    def test_origin_ausente_en_produccion_es_rechazado(self, monkeypatch):
        monkeypatch.setattr(settings, 'CRM_ENTORNO', 'produccion')
        ws = MagicMock()
        ws.headers.get.return_value = None

        assert _origen_permitido(ws) is False

    def test_origin_ausente_en_desarrollo_es_aceptado(self, monkeypatch):
        monkeypatch.setattr(settings, 'CRM_ENTORNO', 'desarrollo')
        ws = MagicMock()
        ws.headers.get.return_value = None

        assert _origen_permitido(ws) is True

    def test_origin_permitido_es_aceptado(self, monkeypatch):
        monkeypatch.setattr(settings, 'CRM_ENTORNO', 'produccion')
        ws = MagicMock()
        ws.headers.get.return_value = 'http://localhost:3000'

        assert _origen_permitido(ws) is True


@pytest.mark.unit
class TestRevalidacionSesionEnCanal:

    def test_sesion_revocada_cierra_el_canal(self):
        cola = asyncio.Queue()
        cola.put_nowait({'evento': 'sesion_revocada'})
        auth = MagicMock()
        auth.obtener_sesion_viva.return_value = None  # sesión ya revocada
        ws = MagicMock()
        ws.close = AsyncMock()

        with pytest.raises(WebSocketDisconnect):
            asyncio.run(_reenviar(ws, cola, str(uuid4()), auth))

        ws.close.assert_awaited()


@pytest.mark.unit
class TestPublicaSenalAlRevocar:

    def test_revocar_todas_publica_la_senal(self, monkeypatch):
        avisos = []
        monkeypatch.setattr(
            hub,
            'publicar_desde_hilo',
            lambda ruts, payload: avisos.append((ruts, payload)),
        )
        service = JwtAuthenticationService(repositorio_sesiones=MagicMock())

        service.revocar_todas_las_sesiones('11.111.111-1', 'test')

        assert avisos == [(['11.111.111-1'], {'evento': 'sesion_revocada'})]

    def test_revocar_una_sesion_publica_al_propietario(self, monkeypatch):
        avisos = []
        monkeypatch.setattr(
            hub,
            'publicar_desde_hilo',
            lambda ruts, payload: avisos.append((ruts, payload)),
        )
        repositorio = MagicMock()
        sesion = MagicMock()
        sesion.rut_usuario = '11.111.111-1'
        repositorio.obtener_sesion_viva.return_value = sesion
        service = JwtAuthenticationService(repositorio_sesiones=repositorio)

        service.revocar_sesion(uuid4(), 'test')

        assert avisos == [(['11.111.111-1'], {'evento': 'sesion_revocada'})]
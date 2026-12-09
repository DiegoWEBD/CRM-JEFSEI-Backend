import asyncio
import json
from unittest.mock import MagicMock

import pytest
from fastapi import HTTPException

from app.presentacion.api.auth.dependencias import rate_limiter as rl


@pytest.fixture(autouse=True)
def _limpiar_contadores():
    rl._limit_rut._intentos.clear()
    rl._limit_ip._intentos.clear()
    rl._bloqueo._fallos.clear()
    rl._bloqueo._bloqueado_hasta.clear()
    yield


def _request_con_rut(rut: str, ip: str = '10.0.0.1'):
    req = MagicMock()

    async def _body():
        return json.dumps({'rut': rut}).encode('utf-8')

    req.body = _body
    req.headers = {}
    req.client = MagicMock(host=ip)
    return req


@pytest.mark.unit
class TestBloqueoProgresivo:
    """M-01: bloqueo por cuenta tras varios fallos, con reinicio al entrar."""

    def test_bloquea_tras_los_fallos_permitidos(self):
        for _ in range(10):
            rl.registrar_fallo_login('77.777.777-7')

        with pytest.raises(HTTPException) as exc:
            rl.verificar_bloqueo_login('77.777.777-7')

        assert exc.value.status_code == 429

    def test_el_exito_reinicia_los_fallos(self):
        for _ in range(9):
            rl.registrar_fallo_login('88.888.888-8')
        rl.registrar_exito_login('88.888.888-8')
        rl.registrar_fallo_login('88.888.888-8')

        # No debe lanzar: el login exitoso reinició el contador.
        rl.verificar_bloqueo_login('88.888.888-8')

    def test_formatos_del_mismo_rut_acumulan_juntos(self):
        for _ in range(5):
            rl.registrar_fallo_login('99.999.999-9')
            rl.registrar_fallo_login('99999999-9')

        with pytest.raises(HTTPException):
            rl.verificar_bloqueo_login('99999999-9')


@pytest.mark.unit
class TestRateLimitPorPeticion:

    def test_mismo_rut_en_distinto_formato_comparte_limite(self):
        for i in range(5):
            rut = '12.345.678-9' if i % 2 == 0 else '12345678-9'
            asyncio.run(rl.rate_limit_login(_request_con_rut(rut, ip='10.0.0.5')))

        with pytest.raises(HTTPException) as exc:
            asyncio.run(
                rl.rate_limit_login(_request_con_rut('12345678-9', ip='10.0.0.5'))
            )

        assert exc.value.status_code == 429

    def test_primeras_peticiones_no_bloquean(self):
        asyncio.run(rl.rate_limit_login(_request_con_rut('11.111.111-1', ip='10.0.0.6')))

        rl.verificar_bloqueo_login('11.111.111-1')

import time

import pytest

from app.core.tickets_websocket import TicketsWebsocket


@pytest.mark.unit
class TestTicketsWebsocket:
    """L-01 (3.4): el ticket de WebSocket es de uso único."""

    def test_primer_consumo_es_valido(self):
        tickets = TicketsWebsocket(ttl_segundos=60.0)

        assert tickets.consumir('j-1') is True

    def test_segundo_consumo_del_mismo_jti_es_rechazado(self):
        tickets = TicketsWebsocket(ttl_segundos=60.0)
        tickets.consumir('j-1')

        assert tickets.consumir('j-1') is False

    def test_jti_distintos_son_independientes(self):
        tickets = TicketsWebsocket(ttl_segundos=60.0)
        tickets.consumir('j-1')

        assert tickets.consumir('j-2') is True

    def test_expirado_permite_reusar(self):
        tickets = TicketsWebsocket(ttl_segundos=0.0)
        tickets.consumir('j-1')
        time.sleep(0.01)

        assert tickets.consumir('j-1') is True
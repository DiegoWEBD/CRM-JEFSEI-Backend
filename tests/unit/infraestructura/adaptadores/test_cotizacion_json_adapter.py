import base64
from datetime import datetime, timezone
from unittest.mock import MagicMock

import pytest

from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import GENERAL, OpcionCobertura
from app.infraestructura.cotizacion.adaptadores.cotizacion_json_adapter import (
    CotizacionJsonAdapter,
)

CONTENIDO_PDF = b'%PDF-1.4 contenido de prueba'


def _cotizacion(nombre_archivo: str | None = 'cotizacion_1.pdf') -> Cotizacion:
    company = MagicMock()
    company.id = 1
    company.nombre = 'Compania de Seguros'

    opcion = OpcionCobertura(
        id=None,
        tipo_cobertura=GENERAL,
        tasa_afecta=1.0,
        tasa_excenta=2.0,
        tasa_politica=3.0,
        asistencia_afecta=10.0,
        asistencia_excenta=20.0,
        prima_afecta=100.0,
        prima_excenta=200.0,
        prima_neta=300.0,
        prima_iva=40.0,
        prima_bruta=340.0,
    )

    return Cotizacion(
        id=7,
        monto_total_asegurado=1000.0,
        company=company,
        fecha_emision=datetime(2026, 1, 1, tzinfo=timezone.utc),
        fecha_vencimiento=datetime(2026, 12, 31, tzinfo=timezone.utc),
        opciones=[opcion],
        nombre_archivo=nombre_archivo,
    )


@pytest.fixture
def ruta_base_con_archivo(tmp_path, monkeypatch):
    ruta = tmp_path / 'documentos' / 'cotizaciones'
    ruta.mkdir(parents=True)
    (ruta / 'cotizacion_1.pdf').write_bytes(CONTENIDO_PDF)
    monkeypatch.setattr(CotizacionJsonAdapter, 'RUTA_BASE', str(ruta))
    return ruta


@pytest.mark.unit
class TestCotizacionJsonAdapter:

    def test_por_defecto_no_embebe_el_archivo_en_el_listado(self, ruta_base_con_archivo):
        json = CotizacionJsonAdapter(_cotizacion()).to_cotizacion_json()

        assert json.archivo_base64 is None
        assert json.nombre_archivo == 'cotizacion_1.pdf'

    def test_por_defecto_no_abre_el_archivo_en_disco(self, ruta_base_con_archivo, monkeypatch):
        def _open_prohibido(*args, **kwargs):
            raise AssertionError('to_cotizacion_json no debe leer el archivo sin incluir_archivo')

        monkeypatch.setattr('builtins.open', _open_prohibido)

        json = CotizacionJsonAdapter(_cotizacion()).to_cotizacion_json()

        assert json.archivo_base64 is None

    def test_incluir_archivo_embebe_el_pdf_en_base64(self, ruta_base_con_archivo):
        json = CotizacionJsonAdapter(_cotizacion()).to_cotizacion_json(incluir_archivo=True)

        assert json.archivo_base64 == base64.b64encode(CONTENIDO_PDF).decode('utf-8')

    def test_incluir_archivo_sin_archivo_en_disco_deja_none(self, ruta_base_con_archivo):
        cotizacion = _cotizacion(nombre_archivo='no_existe.pdf')

        json = CotizacionJsonAdapter(cotizacion).to_cotizacion_json(incluir_archivo=True)

        assert json.archivo_base64 is None

    def test_serializa_los_metadatos_de_la_cotizacion(self, ruta_base_con_archivo):
        json = CotizacionJsonAdapter(_cotizacion()).to_cotizacion_json()

        assert json.id == 7
        assert json.id_company == 1
        assert json.company == 'Compania de Seguros'
        assert json.monto_total_asegurado == 1000.0
        assert len(json.opciones) == 1
        assert json.opciones[0].tipo_cobertura == GENERAL
        assert json.opciones[0].prima_bruta == 340.0
        assert json.fecha_emision == datetime(2026, 1, 1, tzinfo=timezone.utc).isoformat()
        assert json.estado is not None

    def test_cotizacion_sin_id_lanza_error(self):
        cotizacion = _cotizacion()
        cotizacion.id = None

        with pytest.raises(Exception, match='Cotización inválida'):
            CotizacionJsonAdapter(cotizacion).to_cotizacion_json()

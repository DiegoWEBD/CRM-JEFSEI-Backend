import pytest

from pptx import Presentation
from pptx.util import Emu

from app.aplicacion.evaluacion_proyectos.use_cases.armar_estudio_unidades import (
    _clonar_fila,
    completar_tabla,
    reconstruir_texto,
    renderizar_plantilla_pptx,
)

PLANTILLA = 'app/infraestructura/templates/Plantilla Estudio Unidades.pptx'


def _tabla_de_prueba(filas: int = 1, columnas: int = 4):
    """Una tabla de prueba con encabezado, una fila de tipos y fila de total."""

    presentacion = Presentation()
    diapositiva = presentacion.slides.add_slide(presentacion.slide_layouts[6])
    forma = diapositiva.shapes.add_table(
        2, columnas, Emu(0), Emu(0), Emu(9144000), Emu(9144000)
    )

    return forma.table


def _escribir(tabla, fila: int, columna: int, texto: str) -> None:
    tabla.cell(fila, columna).text = texto


def _texto(tabla, fila: int, columna: int) -> str:
    return tabla.cell(fila, columna).text


@pytest.mark.unit
class TestReconstruirTexto:

    def test_reemplaza_marcador(self):
        assert reconstruir_texto('UF {{ monto }}', {'monto': '1.000'}) == 'UF 1.000'

    def test_marcador_sin_valor_queda_vacio(self):
        assert reconstruir_texto('UF {{ monto }}', {}) == 'UF '

    def test_marcador_pegado_al_texto(self):
        assert reconstruir_texto('{{nombre}} y {{ otro }}', {'nombre': 'A', 'otro': 'B'}) == 'A y B'


@pytest.mark.unit
class TestCompletarTabla:

    PLANTILLA_TIPO = [
        'Tipo 1 ({{ fila1_cantidad_unidades }} deptos.)',
        '{{ fila1_m2_unidad }} m²',
        'UF {{ fila1_costo_reconstruccion }}',
        'UF {{ fila1_monto_asegurado }}',
    ]
    PLANTILLA_TOTAL = [
        'Total condominio',
        '{{ fila0_cantidad_unidades }}',
        'UF {{ fila0_costo_reconstruccion }}',
        'UF {{ fila0_monto_asegurado }}',
    ]

    def _tipos(self, cantidad: int) -> list[dict[str, object]]:
        return [
            {
                'cantidad_unidades': str(10 * (i + 1)),
                'm2_unidad': f'{60 + i},5',
                'costo_reconstruccion': str(900 + i),
                'monto_asegurado': str(1000 + i),
            }
            for i in range(cantidad)
        ]

    def _total(self) -> dict[str, object]:
        return {
            'cantidad_unidades': '60',
            'costo_reconstruccion': '2.703',
            'monto_asegurado': '3.003',
        }

    def _armar_tabla(self, cantidad_tipos: int):
        tabla = _tabla_de_prueba(1, 4)

        for _ in range(cantidad_tipos + 1):
            _clonar_fila(tabla, 1, len(tabla.rows))

        for i in range(cantidad_tipos):
            for columna, texto in enumerate(self.PLANTILLA_TIPO):
                _escribir(tabla, 1 + i, columna, texto)

        for columna, texto in enumerate(self.PLANTILLA_TOTAL):
            _escribir(tabla, 1 + cantidad_tipos, columna, texto)

        return tabla

    def test_clona_filas_cuando_faltan(self):
        tabla = self._armar_tabla(2)

        completar_tabla(tabla, self.PLANTILLA_TIPO, self._tipos(3), self.PLANTILLA_TOTAL, self._total())

        assert len(tabla.rows) == 5
        assert _texto(tabla, 1, 0) == 'Tipo 1 (10 deptos.)'
        assert _texto(tabla, 2, 0) == 'Tipo 2 (20 deptos.)'
        assert _texto(tabla, 3, 0) == 'Tipo 3 (30 deptos.)'
        assert _texto(tabla, 3, 3) == 'UF 1002'
        assert _texto(tabla, 4, 0) == 'Total condominio'

    def test_elimina_filas_cuando_sobran(self):
        tabla = self._armar_tabla(3)

        completar_tabla(tabla, self.PLANTILLA_TIPO, self._tipos(1), self.PLANTILLA_TOTAL, self._total())

        assert len(tabla.rows) == 3
        assert _texto(tabla, 1, 0) == 'Tipo 1 (10 deptos.)'
        assert _texto(tabla, 2, 0) == 'Total condominio'

    def test_conserva_el_total_al_final(self):
        tabla = self._armar_tabla(2)

        completar_tabla(tabla, self.PLANTILLA_TIPO, self._tipos(2), self.PLANTILLA_TOTAL, self._total())

        assert _texto(tabla, 3, 0) == 'Total condominio'
        assert _texto(tabla, 3, 1) == '60'
        assert _texto(tabla, 3, 3) == 'UF 3.003'

    def test_sin_tipos_deja_solo_el_total(self):
        tabla = self._armar_tabla(2)

        completar_tabla(tabla, self.PLANTILLA_TIPO, [], self.PLANTILLA_TOTAL, self._total())

        assert len(tabla.rows) == 2
        assert _texto(tabla, 1, 0) == 'Total condominio'

    def test_mantiene_prefijos_de_la_plantilla(self):
        tabla = _tabla_de_prueba(1, 4)

        plantilla = [
            'Tipo 1 ({{ fila1_cantidad_unidades }} deptos.)',
            '{{ fila1_m2_unidad }} m²',
            'hasta UF {{ fila1_costo_reconstruccion }}',
            'UF {{ fila1_monto_asegurado }}',
        ]

        for columna, texto in enumerate(plantilla):
            _escribir(tabla, 1, columna, texto)
        _clonar_fila(tabla, 1, len(tabla.rows))
        for columna, texto in enumerate(self.PLANTILLA_TOTAL):
            _escribir(tabla, 2, columna, texto)

        completar_tabla(tabla, plantilla, self._tipos(2), self.PLANTILLA_TOTAL, self._total())

        assert _texto(tabla, 1, 2) == 'hasta UF 900'
        assert _texto(tabla, 2, 2) == 'hasta UF 901'

    def test_plantilla_con_distinta_cantidad_de_columnas_falla(self):
        tabla = _tabla_de_prueba(1, 3)

        with pytest.raises(ValueError):
            completar_tabla(tabla, self.PLANTILLA_TIPO, self._tipos(1), self.PLANTILLA_TOTAL, self._total())


@pytest.mark.unit
class TestRenderizarPlantillaConTablas:

    def _contexto(self):
        tipos = []
        for i in range(3):
            numero = i + 1
            tipos.append({
                'cantidad_unidades': str(10 * numero),
                'm2_unidad': f'{60 + i},5',
                'costo_reconstruccion': str(900 + i),
                'monto_asegurado': str(1000 + i),
            })
        return tipos

    def test_rellena_tablas_de_la_plantilla(self, tmp_path):
        salida = tmp_path / 'salida.pptx'

        renderizar_plantilla_pptx(PLANTILLA, salida, {'tipos': self._contexto(), 'total': {}})

        presentacion = Presentation(salida)
        tablas = [
            forma.table
            for diapositiva in presentacion.slides
            for forma in diapositiva.shapes
            if forma.has_table
        ]

        tabla_tipos = tablas[0]
        assert len(tabla_tipos.rows) == 4
        assert _texto(tabla_tipos, 1, 0) == 'Tipo 1 (10 deptos.)'
        assert _texto(tabla_tipos, 1, 1) == '60,5 m²'
        assert _texto(tabla_tipos, 2, 2) == 'UF 901'
        assert _texto(tabla_tipos, 3, 0) == 'Tipo 3 (30 deptos.)'

        tabla_costos = tablas[1]
        assert len(tabla_costos.rows) == 5
        assert _texto(tabla_costos, 1, 0) == 'Tipo 1 · UF 1000'
        assert _texto(tabla_costos, 3, 1) == '30'
        assert _texto(tabla_costos, 4, 0) == 'Total condominio'

    def test_tabla_companias_dinamica_tres_companies(self, tmp_path):
        salida = tmp_path / 'salida.pptx'
        contexto = {
            'tipos': [
                {'cantidad_unidades': '5', 'm2_unidad': '50', 'costo_reconstruccion': '900', 'monto_asegurado': '1000',
                 'company_1_prima_anual': '1', 'company_1_cuota': '10', 'company_2_prima_anual': '2', 'company_2_cuota': '20', 'company_3_prima_anual': '3', 'company_3_cuota': '30'},
            ],
            'total': {'cantidad_unidades': '5', 'company_1_prima_anual': '10', 'company_1_cuota': '100', 'company_2_prima_anual': '20', 'company_2_cuota': '200', 'company_3_prima_anual': '30', 'company_3_cuota': '300'},
            'companies_table': [{'nombre': 'A'}, {'nombre': 'B'}, {'nombre': 'C'}],
        }
        renderizar_plantilla_pptx(PLANTILLA, salida, contexto)
        p = Presentation(salida)
        tablas = [s.table for sl in p.slides for s in sl.shapes if s.has_table]
        tabla = tablas[1]
        assert len(tabla.columns) == 8
        assert _texto(tabla, 0, 2) == 'A anual'
        assert _texto(tabla, 0, 4) == 'B anual'
        assert _texto(tabla, 0, 6) == 'C anual'
        assert _texto(tabla, 1, 3) == '10'
        assert _texto(tabla, 1, 7) == '30'

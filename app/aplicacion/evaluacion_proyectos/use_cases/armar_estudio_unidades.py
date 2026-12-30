from pathlib import Path
from datetime import datetime, timezone
from copy import deepcopy
from dataclasses import dataclass
from typing import TypedDict
import zipfile
import re

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.presentation import Presentation as PptxPresentation

from app.aplicacion.authorization.authorization_service import AuthorizationService
from app.dominio.estudio_comercial.estudio_unidades.estudio_unidades_result.estudio_unidades_result import EstudioUnidadesResult
from app.dominio.estudio_comercial.estudio_unidades.grupo_unidades.grupo_unidades import GrupoUnidades
from app.dominio.estudio_comercial.estudio_unidades.prima_company.prima_company import PrimaCompany
from app.dominio.estudio_comercial.estudio_unidades.total_company.total_company import TotalCompany
from app.dominio.estudio_comercial.estudio_unidades.valorizacion_unidades.valorizacion_unidades import ValorizacionUnidades
from app.aplicacion.proceso_comercial.use_cases.calcular_desglose_reconstruccion_unidades import (
    CalcularDesgloseReconstruccionUnidadesUseCase,
)
from app.dominio.company_seguros.repositorio_company_seguros import RepositorioCompanySeguros
from app.dominio.concepto_cobertura.concepto_cobertura import ConceptoCobertura, ConceptoCoberturaProductoCompany
from app.dominio.concepto_cobertura.repositorio_concepto_cobertura import RepositorioConceptoCobertura
from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import OpcionCobertura
from app.dominio.cotizacion.repositorio_cotizaciones import RepositorioCotizaciones
from app.dominio.cotizacion.servicio_calculo_valor_cuota import ServicioCalculoValorCuota
from app.dominio.estudio_comercial.desglose_unidades.calculadora_desglose_unidades import CalculadoraDesgloseUnidades
from app.dominio.exceptions.conflicto_en_accion_exception import ConflictoEnAccionException
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.exceptions.usuario_no_autorizado import UsuarioNoAutorizadoException
from app.dominio.factor_cuotas_company.factor_cuotas_company import FactorCuotasCompany
from app.dominio.proceso_comercial.repositorio_procesos_comerciales import RepositorioProcesosComerciales
from app.dominio.prospecto.prospecto_condominio.prospecto_condominio import ProspectoCondominio
from app.dominio.prospecto.prospecto_condominio.servicio_calculo_reconstruccion import ServicioCalculoReconstruccion
from app.dominio.prospecto.repositorio_prospectos import RepositorioProspectos
from app.dominio.solicitud_cotizacion.repositorio_solicitudes_cotizacion import RepositorioSolicitudesCotizacion
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.calculadora_desglose_reconstruccion import CalculadoraDesgloseReconstruccion
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.desglose_reconstruccion_unidad import DesgloseReconstruccionUnidad
from app.dominio.unidades.repositorio_unidades_alicuotas import RepositorioUnidadesAlicuotas
from app.dominio.usuario.usuario import Usuario
from app.infraestructura.lib.convertir_numero_a_formato_chileno import convertir_numero_a_formato_chileno

ETIQUETA_COBERTURA_ESTUDIO = {
    'incendio': 'Sólo incendio',
    'incendio_sismo': 'Incendio + Sismo',
    'general': '',
}

ORDEN_COBERTURA_ESTUDIO = {
    'incendio': 0,
    'incendio_sismo': 1,
    'general': 2,
}

MESES = (
    'enero', 'febrero', 'marzo', 'abril', 'mayo', 'junio',
    'julio', 'agosto', 'septiembre', 'octubre', 'noviembre', 'diciembre',
)

PATRON_MARCADOR_PPTX = re.compile(r'\{\{\s*([^}]*?)\s*\}\}')

IVA_PCT = 0.19

COLOR_FILA_CLARA = RGBColor(0xF6, 0xF4, 0xEF)
COLOR_FILA_BEIGE = RGBColor(0xEC, 0xE8, 0xDE)


def titulo_grupo_unidades(cantidad_unidades: int, monto_asegurado: float) -> str:
    """Título de un grupo de unidades por monto asegurado, en singular o plural."""

    monto = convertir_numero_a_formato_chileno(monto_asegurado)

    if cantidad_unidades == 1:
        return f'1 unidad por {monto} UF'

    return f'{cantidad_unidades} unidades por {monto} UF cada una'


def formato_porcentaje(valor: float) -> str:
    """Porcentaje en formato chileno (0,0085 -> '0,85 %')."""

    return f'{round(valor * 100)} %'


def ordenar_tipos_por_cantidad(grupos: list[GrupoUnidades]) -> list[GrupoUnidades]:
    """Ordena los grupos por cantidad de unidades (mayor a menor), desempate por monto."""

    return sorted(grupos, key=lambda g: (-g.cantidad_unidades, -g.monto_asegurado))


def seleccionar_companies_baratas(totales: list[TotalCompany]) -> list[TotalCompany]:
    """Selecciona las dos compañías más baratas por prima anual total."""

    return sorted(totales, key=lambda t: t.prima_anual_uf)[:2]


def reconstruir_texto(texto: str, contexto: dict[str, object]) -> str:
    """Reemplaza los marcadores {{ nombre }} por su valor.

    Un marcador que no llega en el contexto se deja vacío para no dejar texto
    crudo en el documento.
    """

    def reemplazar(match):
        nombre = match.group(1).strip()
        return str(contexto.get(nombre, ''))

    return PATRON_MARCADOR_PPTX.sub(reemplazar, texto)


def renderizar_parrafo(parrafo, contexto: dict[str, object]) -> None:
    """Reemplaza los marcadores de un párrafo dejando el formato del primer run.

    Los marcadores de la plantilla están repartidos entre varios runs de un mismo
    párrafo, así que se une el texto del párrafo antes de reemplazar.
    """

    runs = parrafo.runs

    if not runs:
        return

    runs[0].text = reconstruir_texto(''.join(run.text for run in runs), contexto)

    for run in runs[1:]:
        run.text = ''


def renderizar_plantilla_pptx(ruta_plantilla, ruta_salida, contexto):
    """Rinde la plantilla .pptx reemplazando los marcadores {{ nombre }}.

    Recorre los cuerpos de texto y las celdas de las tablas, y deja las tablas
    de tipos con una fila por tipo. Los marcadores que no llegan en el contexto
    se dejan vacíos para no dejar texto crudo en el documento.
    """

    presentacion = Presentation(pptx=ruta_plantilla)
    contexto_plano = _contexto_plano(contexto)

    for diapositiva in presentacion.slides:
        tablas = list(_tablas_de_tipos(diapositiva))
        tablas_conceptos = list(_tablas_de_conceptos(diapositiva))

        for forma in diapositiva.shapes:
            for parrafo in _parrafos_de(forma):
                renderizar_parrafo(parrafo, contexto_plano)

        for tabla, plantilla_tipo, plantilla_total in tablas:
            if _es_tabla_companias(plantilla_tipo) or _es_tabla_companias(_texto_de_fila(tabla.rows[0], tabla)):
                companies = contexto.get('companies_table', [])
                n = max(len(companies), 1)
                _ajustar_columnas_companias(tabla, n)
                plantilla_tipo = _expandir_fila_companias(plantilla_tipo, n)
                plantilla_total = _expandir_fila_companias(plantilla_total, n)
                _rellenar_encabezado_companias(tabla, companies)

            completar_tabla(
                tabla,
                plantilla_tipo,
                contexto.get('tipos', []),
                plantilla_total,
                contexto.get('total', {}),
            )

        for tabla, plantilla_fila in tablas_conceptos:
            companies = contexto.get('companies_table', [])
            filas = contexto.get('deducibles_table', []) if 'deducible' in ' '.join(plantilla_fila) else contexto.get('conceptos_table', [])
            completar_tabla_conceptos(tabla, plantilla_fila, filas, companies)

    if len(contexto.get('companies_table', [])) <= 1 and len(presentacion.slides) >= 10:
        _eliminar_diapositiva(presentacion, 9)

    presentacion.save(ruta_salida)


def _contexto_plano(contexto: dict[str, object]) -> dict[str, object]:
    """Contexto plano con las claves filaN_ de cada tipo para párrafos sueltos."""

    plano: dict[str, object] = {}
    plano.update(contexto)

    tipos = contexto.get('tipos', [])
    if isinstance(tipos, list):
        for indice, tipo in enumerate(tipos, start=1):
            if isinstance(tipo, dict):
                for clave, valor in tipo.items():
                    plano[f'fila{indice}_{clave}'] = valor

    total = contexto.get('total', {})
    if isinstance(total, dict):
        for clave, valor in total.items():
            plano[f'fila0_{clave}'] = valor

    return plano


def _parrafos_de(forma):
    """Los párrafos de una forma, de su tabla y de las formas agrupadas."""

    if forma.has_text_frame:
        yield from forma.text_frame.paragraphs

    if forma.has_table:
        for fila in range(len(forma.table.rows)):
            for columna in range(len(forma.table.columns)):
                yield from forma.table.cell(fila, columna).text_frame.paragraphs

    if getattr(forma, 'shapes', None):
        for hijo in forma.shapes:
            yield from _parrafos_de(hijo)


def _tabla_de(diapositiva):
    """La primera tabla de la diapositiva."""

    for forma in diapositiva.shapes:
        if forma.has_table:
            return forma.table

    return None


def _texto_celda(celda) -> str:
    """El texto de una celda, útil como plantilla de una fila."""

    return '\n'.join(''.join(run.text for run in parrafo.runs) for parrafo in celda.text_frame.paragraphs)


def _escribir_celda(celda, texto: str) -> None:
    parrafos = celda.text_frame.paragraphs

    if not parrafos:
        return

    if not parrafos[0].runs:
        parrafos[0].add_run()

    parrafos[0].runs[0].text = texto

    for run in parrafos[0].runs[1:]:
        run.text = ''

    for parrafo in parrafos[1:]:
        for run in parrafo.runs:
            run.text = ''


def _texto_de_fila(fila, tabla) -> list[str]:
    return [_texto_celda(fila.cells[columna]) for columna in range(len(tabla.columns))]


def _clonar_fila(tabla, indice_plantilla: int, indice_destino: int) -> None:
    """Copia el XML de una fila de la tabla para usarla como plantilla."""

    filas = tabla.rows
    nueva = deepcopy(filas[indice_plantilla]._tr)

    if indice_destino < len(filas):
        filas[indice_destino]._tr.addprevious(nueva)
    else:
        tabla._tbl.append(nueva)

    return nueva


def _eliminar_fila(tabla, indice: int) -> None:
    tabla._tbl.remove(tabla.rows[indice]._tr)


def _es_tabla_companias(textos_fila: list[str]) -> bool:
    """Tabla que tiene columnas dinámicas por compañía."""

    return any('company_' in texto for texto in textos_fila)


def _ajustar_columnas_companias(tabla, cantidad_companies: int, columnas_por_company: int = 2, columnas_fijas: int = 2) -> None:
    """Ajusta la tabla para tener N bloques de columnas por compañía.

    La plantilla tiene `columnas_fijas` y bloques plantilla de
    `columnas_por_company`. Se clonan o eliminan bloques para llegar a N, y se
    redistribuyen anchos para mantener el ancho total de la tabla.
    """

    cantidad_actual = max((len(tabla.columns) - columnas_fijas) // columnas_por_company, 0)
    cantidad_objetivo = max(cantidad_companies, 1)

    tbl = tabla._tbl
    grid = tbl.tblGrid
    grid_cols = list(grid.gridCol_lst)

    ancho_total = sum(int(c.w) for c in grid_cols)
    ancho_fijas = sum(int(grid_cols[i].w) for i in range(min(columnas_fijas, len(grid_cols))))

    # Si no hay columnas de compañía en la plantilla, no podemos clonar.
    if cantidad_actual == 0:
        return

    while cantidad_actual < cantidad_objetivo:
        for offset in range(columnas_por_company):
            idx = columnas_fijas + (cantidad_actual - 1) * columnas_por_company + offset
            nueva = deepcopy(grid_cols[idx])
            grid.append(nueva)
        for fila in tabla.rows:
            tr = fila._tr
            tcs = list(tr.tc_lst)
            for offset in range(columnas_por_company):
                idx = columnas_fijas + (cantidad_actual - 1) * columnas_por_company + offset
                nueva_tc = deepcopy(tcs[idx])
                tr.append(nueva_tc)
        cantidad_actual += 1
        grid_cols = list(grid.gridCol_lst)

    while cantidad_actual > cantidad_objetivo:
        grid_cols = list(grid.gridCol_lst)
        for offset in range(columnas_por_company - 1, -1, -1):
            idx = columnas_fijas + (cantidad_actual - 1) * columnas_por_company + offset
            grid.remove(grid_cols[idx])
        for fila in tabla.rows:
            tr = fila._tr
            tcs = list(tr.tc_lst)
            for offset in range(columnas_por_company - 1, -1, -1):
                idx = columnas_fijas + (cantidad_actual - 1) * columnas_por_company + offset
                tr.remove(tcs[idx])
        cantidad_actual -= 1

    # Redistribuir anchos de columnas de compañía para ocupar el ancho total
    grid_cols = list(grid.gridCol_lst)
    ancho_disponible = ancho_total - ancho_fijas
    cantidad_cols_company = cantidad_objetivo * columnas_por_company
    if cantidad_cols_company > 0:
        ancho_base = ancho_disponible // cantidad_cols_company
        resto = ancho_disponible - ancho_base * cantidad_cols_company
        for i in range(cantidad_cols_company):
            idx = columnas_fijas + i
            if idx < len(grid_cols):
                grid_cols[idx].w = ancho_base + (1 if i < resto else 0)


def _expandir_fila_companias(textos_plantilla: list[str], cantidad_companies: int, columnas_por_company: int = 2, columnas_fijas: int = 2) -> list[str]:
    """Expande una fila plantilla (con 1 bloque de compañía) a N bloques."""

    fijas = textos_plantilla[:columnas_fijas]
    plantilla_bloque = textos_plantilla[columnas_fijas:columnas_fijas + columnas_por_company]

    resultado = list(fijas)
    for indice in range(1, cantidad_companies + 1):
        for texto in plantilla_bloque:
            reemplazado = re.sub(r'company_1_', f'company_{indice}_', texto)
            resultado.append(reemplazado)

    return resultado


def _rellenar_encabezado_companias(tabla, companies: list[dict[str, object]], columnas_por_company: int = 2, columnas_fijas: int = 2) -> None:
    """Rellena la fila de encabezado con los nombres de las compañías."""

    fila_header = tabla.rows[0]
    for j, company in enumerate(companies, start=1):
        nombre = str(company.get('nombre', ''))
        col_base = columnas_fijas + (j - 1) * columnas_por_company
        if columnas_por_company == 2:
            if col_base < len(tabla.columns):
                _escribir_celda(fila_header.cells[col_base], f'{nombre} anual')
            if col_base + 1 < len(tabla.columns):
                _escribir_celda(fila_header.cells[col_base + 1], f'{nombre} cuota')
        else:
            for offset in range(columnas_por_company):
                col = col_base + offset
                if col < len(tabla.columns):
                    _escribir_celda(fila_header.cells[col], nombre)


def _eliminar_diapositiva(presentacion, indice: int) -> None:
    """Elimina una diapositiva por índice (0-based)."""

    sld_id_lst = presentacion.slides._sldIdLst
    sld_id = sld_id_lst[indice]
    r_id = sld_id.rId
    presentacion.part.drop_rel(r_id)
    sld_id_lst.remove(sld_id)


PATRON_FILA_MARCADOR = re.compile(r'\{\{\s*fila\d+_([^}]*?)\s*\}\}')


def _reconstruir_fila(textos: list[str], indice: int, extras: dict[str, object]) -> list[str]:
    """Adapta el texto de una fila plantilla a la fila con ese índice.

    Los marcadores filaN_ pasan a fila{indice}_ y los literales "Tipo N" y
    "(tipo N)" quedan numerados igual. El resto de los marcadores se resuelve
    contra los valores extra, así que una fila sin índices también funciona.
    """

    contexto = {}
    contexto.update(extras)
    contexto['numero_fila'] = str(indice)
    resultado = []

    for texto in textos:
        texto = re.sub(r'\{\{\s*fila\d+_(.*?)\s*\}\}', rf'{{{{ fila{indice}_\1 }}}}', texto)
        texto = re.sub(r'(?<![\d])Tipo \d+', f'Tipo {indice}', texto)
        texto = re.sub(r'\(tipo \d+\)', f'(tipo {indice})', texto)

        def reemplazar(match):
            nombre = match.group(1).strip()
            sin_prefijo = nombre.split('_', 1)[-1] if nombre.startswith('fila') else nombre
            if nombre in contexto:
                return str(contexto[nombre])
            if sin_prefijo in contexto:
                return str(contexto[sin_prefijo])
            return ''

        resultado.append(PATRON_MARCADOR_PPTX.sub(reemplazar, texto))

    return resultado


def _celdas_de_fila(fila) -> list:
    return list(fila.cells)


def completar_tabla(
    tabla,
    plantilla_tipo: list[str],
    tipos: list[dict[str, object]],
    plantilla_total: list[str],
    total: dict[str, object],
) -> None:
    """Deja la tabla con una fila por tipo y, si la plantilla la tiene, una fila de total.

    La fila de tipos se clona según la cantidad de tipos que llegan: sobran
    filas plantilla se eliminan y faltan se agregan. Si hay fila de total queda
    siempre al final. La primera fila de la tabla (el encabezado) no se toca.
    """

    cantidad_columnas = len(tabla.columns)
    tiene_total = len(plantilla_total) == cantidad_columnas

    if len(plantilla_tipo) != cantidad_columnas:
        raise ValueError('la plantilla de la fila no coincide con las columnas de la tabla')

    if plantilla_total and not tiene_total:
        raise ValueError('la plantilla de la fila no coincide con las columnas de la tabla')

    filas_necesarias = len(tipos) + (1 if tiene_total else 0)
    filas = list(tabla.rows)

    while len(filas) > filas_necesarias + 1:
        _eliminar_fila(tabla, 1)
        filas = list(tabla.rows)

    while len(filas) < filas_necesarias + 1:
        _clonar_fila(tabla, 1, len(filas))
        filas = list(tabla.rows)

    for posicion in range(1, len(filas)):
        fila = tabla.rows[posicion]
        es_fila_total = tiene_total and posicion == len(filas) - 1

        if es_fila_total:
            textos = _reconstruir_fila(plantilla_total, 0, total)
        elif posicion - 1 < len(tipos):
            textos = _reconstruir_fila(plantilla_tipo, posicion, tipos[posicion - 1])
        else:
            textos = _reconstruir_fila(plantilla_tipo, posicion, {})

        for columna, texto in enumerate(textos):
            _escribir_celda(_celdas_de_fila(fila)[columna], texto)


def _tablas_de_tipos(diapositiva):
    """Las tablas de la diapositiva con las filas plantilla de tipos y total.

    Una tabla es de tipos si su primera fila de datos tiene marcadores filaN_.
    La última fila es de total solo cuando no repite el patrón filaN_ del
    último índice (por ejemplo usa fila0_ o no usa marcadores de fila).
    """

    for forma in diapositiva.shapes:
        if not forma.has_table:
            continue

        tabla = forma.table

        if len(tabla.rows) < 2:
            continue

        plantilla_tipo = _texto_de_fila(tabla.rows[1], tabla)

        if not any(PATRON_FILA_MARCADOR.search(texto) for texto in plantilla_tipo):
            continue

        if any(PATRON_FILA_MARCADOR.search(texto) for texto in _texto_de_fila(tabla.rows[0], tabla)):
            continue

        ultima = len(tabla.rows) - 1
        textos_ultima = _texto_de_fila(tabla.rows[ultima], tabla)
        es_total = not any(
            re.search(rf'\{{\{{\s*fila{ultima}_', texto) for texto in textos_ultima
        )

        plantilla_total = textos_ultima if es_total else []

        yield tabla, plantilla_tipo, plantilla_total


def _es_tabla_conceptos(textos_fila: list[str]) -> bool:
    return any(('company_1_valor' in t or 'company_1_deducible' in t) for t in textos_fila)


def _tablas_de_conceptos(diapositiva):
    """Tablas de coberturas/deducibles con columnas dinámicas por compañía."""

    for forma in diapositiva.shapes:
        if not forma.has_table:
            continue

        tabla = forma.table
        if len(tabla.rows) < 2:
            continue

        plantilla = _texto_de_fila(tabla.rows[1], tabla)
        if not _es_tabla_conceptos(plantilla):
            continue
        if any(PATRON_FILA_MARCADOR.search(t) for t in plantilla):
            continue

        yield tabla, plantilla


def _reconstruir_fila_concepto(textos: list[str], datos: dict[str, object]) -> list[str]:
    resultado = []
    for texto in textos:
        def reemplazar(match):
            nombre = match.group(1).strip()
            return str(datos.get(nombre, ''))

        resultado.append(PATRON_MARCADOR_PPTX.sub(reemplazar, texto))
    return resultado


def completar_tabla_conceptos(
    tabla,
    plantilla_fila: list[str],
    filas: list[dict[str, object]],
    companies: list[dict[str, object]],
) -> None:
    """Deja la tabla de conceptos con una fila por concepto y N columnas por compañía."""

    columnas_fijas = 1
    columnas_por_company = 1
    n = max(len(companies), 1)

    _ajustar_columnas_companias(
        tabla,
        n,
        columnas_por_company=columnas_por_company,
        columnas_fijas=columnas_fijas,
    )
    plantilla_expandida = _expandir_fila_companias(
        plantilla_fila,
        n,
        columnas_por_company=columnas_por_company,
        columnas_fijas=columnas_fijas,
    )
    _rellenar_encabezado_companias(
        tabla,
        companies,
        columnas_por_company=columnas_por_company,
        columnas_fijas=columnas_fijas,
    )

    filas_necesarias = len(filas)
    filas_actuales = list(tabla.rows)
    while len(filas_actuales) > filas_necesarias + 1:
        _eliminar_fila(tabla, 1)
        filas_actuales = list(tabla.rows)
    while len(filas_actuales) < filas_necesarias + 1:
        _clonar_fila(tabla, 1, len(filas_actuales))
        filas_actuales = list(tabla.rows)

    for posicion in range(1, len(tabla.rows)):
        datos = filas[posicion - 1] if posicion - 1 < len(filas) else {}
        textos = _reconstruir_fila_concepto(plantilla_expandida, datos)
        color_fila = COLOR_FILA_CLARA if (posicion - 1) % 2 == 0 else COLOR_FILA_BEIGE

        for columna, texto in enumerate(textos):
            if columna < len(tabla.columns):
                celda = _celdas_de_fila(tabla.rows[posicion])[columna]
                _escribir_celda(celda, texto)
                celda.fill.solid()
                celda.fill.fore_color.rgb = color_fila

        # Colorear también celdas sobrantes de la fila (si las hay).
        for columna in range(len(textos), len(tabla.columns)):
            celda = _celdas_de_fila(tabla.rows[posicion])[columna]
            celda.fill.solid()
            celda.fill.fore_color.rgb = color_fila



@dataclass
class EscenarioEstudioUnidades:
    """Resultado del estudio para un escenario de monto (un PPT por escenario)."""

    etiqueta: str
    resultado: EstudioUnidadesResult
    total_monto: float



COBERTURAS_RESUMEN = (
    ('incendio', 'Incendio'),
    ('incendio_sismo', 'Incendio + Sismo'),
    ('general', ''),
)

# Marcadores de slide 5 que dependen de la cobertura (se prefijan para el 2do bloque).
MARCADORES_COBERTURA = [
    'etiqueta_cobertura',
    'company_1_nombre',
    'company_2_nombre',
    'frase_diferencia',
    'diferencia_pct',
    'diferencia_mensual',
    'diferencia_anual_txt',
]
# + marcadores de filas fila0..fila3 company_1/2 prima_anual/cuota y cantidad_unidades total
for _i in range(0, 4):
    MARCADORES_COBERTURA.extend([
        f'fila{_i}_company_1_prima_anual',
        f'fila{_i}_company_1_cuota',
        f'fila{_i}_company_2_prima_anual',
        f'fila{_i}_company_2_cuota',
    ])
# fila0_cantidad_unidades es compartida? no, es el total de unidades (igual en ambas coberturas)
# pero la dejamos sin prefijo (compartida). company_*_cuota/prima_anual sí son por cobertura.


class _TotalAcumulado(TypedDict):
    id_company: int
    nombre_company: str
    tipo_cobertura: str
    etiqueta_cobertura: str
    prima_anual_uf: float
    cuota_uf: float
    cuota_pesos: float


class ArmarEstudioUnidadesUseCase:
    """Arma los datos del estudio comercial del seguro de unidades.

    La fuente es la alícuota importada de la oportunidad: solo las unidades no
    descartadas, agrupadas por su monto asegurado. Por cada grupo se calculan la
    prima anual y las cuotas de cada compañía y opción de cobertura, en UF y en
    pesos, además del prorrateo por propietario (valor de la unidad). También se
    calcula la valorización del metro cuadrado y los totales por compañía.

    Soporta escenarios de monto (sugerido / personalizado / montos de ejemplo):
    genera un PPT por escenario. El resumen se construye por cobertura (una tabla
    por cobertura) para no mezclar incendio e incendio+sismo.
    """

    def __init__(
        self,
        authorization_service: AuthorizationService,
        repositorio_prospectos: RepositorioProspectos,
        repositorio_company_seguros: RepositorioCompanySeguros,
        repositorio_cotizaciones: RepositorioCotizaciones,
        repositorio_procesos_comerciales: RepositorioProcesosComerciales,
        repositorio_solicitudes_cotizacion: RepositorioSolicitudesCotizacion,
        repositorio_unidades: RepositorioUnidadesAlicuotas,
        calcular_desglose_reconstruccion: CalcularDesgloseReconstruccionUnidadesUseCase,
        repositorio_conceptos: RepositorioConceptoCobertura,
    ) -> None:
        self.authorization_service = authorization_service
        self.repositorio_prospectos = repositorio_prospectos
        self.repositorio_company_seguros = repositorio_company_seguros
        self.repositorio_cotizaciones = repositorio_cotizaciones
        self.repositorio_procesos_comerciales = repositorio_procesos_comerciales
        self.repositorio_solicitudes_cotizacion = repositorio_solicitudes_cotizacion
        self.repositorio_unidades = repositorio_unidades
        self.calcular_desglose_reconstruccion = calcular_desglose_reconstruccion
        self.repositorio_conceptos = repositorio_conceptos

    def ejecutar(
        self,
        id_proceso_comercial: int,
        ids_cotizacion: list[int],
        cantidad_cuotas: int,
        valor_uf: float,
        usuario: Usuario,
        tipo_seguro: str = 'colectiva',
        usar_monto_sugerido: bool = True,
        usar_monto_personalizado: bool = False,
        montos_ejemplo: list[float] | None = None,
    ) -> list[EscenarioEstudioUnidades]:
        montos_ejemplo = montos_ejemplo or []

        if len(ids_cotizacion) == 0:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades sin cotizaciones')

        if cantidad_cuotas <= 0:
            raise ConflictoEnAccionException('La cantidad de cuotas debe ser mayor a cero')

        if valor_uf <= 0:
            raise ConflictoEnAccionException('El valor de la UF debe ser mayor a cero')

        if tipo_seguro not in ('colectiva', 'individual'):
            raise ConflictoEnAccionException('El tipo de seguro debe ser colectiva o individual')

        proceso = self.repositorio_procesos_comerciales.buscar(id_proceso_comercial)

        if not proceso:
            raise RecursoNoEncontradoException('Oportunidad no encontrada')

        if proceso.cerrado:
            raise ConflictoEnAccionException('No se puede armar un estudio de una oportunidad cerrada')

        if proceso.producto.codigo != 'unidades':
            raise ConflictoEnAccionException('El estudio de unidades solo aplica a la línea de unidades')

        prospecto = self.repositorio_prospectos.buscar_prospecto_condominio(proceso.id_prospecto)

        if not prospecto or prospecto.id is None:
            raise RecursoNoEncontradoException('Prospecto no encontrado')

        if not self.authorization_service.usuario_puede_crear_estudio_comercial(usuario.rut, prospecto.id):
            raise UsuarioNoAutorizadoException

        if prospecto.year_construccion is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta el año de construcción del condominio')

        if prospecto.metros_cuadrados is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, faltan los metros cuadrados')

        if prospecto.uf_por_metro_cuadrado is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta el valor de la UF / m²')

        if prospecto.numero_torres is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta el número de torres del condominio')

        if prospecto.materialidad is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta la materialidad del condominio')

        if prospecto.comuna is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta la comuna del condominio')

        if prospecto.direccion is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta la dirección del condominio')

        if prospecto.condominio_vertical is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta la establecer si el condominio es vertical u horizontal')

        if prospecto.tiene_locales_comerciales is None:
            raise ConflictoEnAccionException('No se puede armar el estudio de unidades con datos incompletos, falta la establecer si el condominio tiene locales comerciales')

        unidades = self.repositorio_unidades.listar_por_oportunidad(id_proceso_comercial)

        if not unidades:
            raise ConflictoEnAccionException('La oportunidad no tiene alícuota importada')

        desglose_reconstruccion, total_asegurado = self.calcular_desglose_reconstruccion.ejecutar(
            proceso.id_prospecto, unidades
        )

        if desglose_reconstruccion is None:
            raise ConflictoEnAccionException(
                'El desglose de reconstrucción de las unidades no se puede calcular, complete los datos de reconstrucción del prospecto'
            )

        if total_asegurado is None or total_asegurado <= 0:
            raise ConflictoEnAccionException(
                'El monto asegurado total de las unidades activas debe ser mayor a cero'
            )

        total_sugerido = CalculadoraDesgloseReconstruccion.total_monto_asegurado_sugerido(desglose_reconstruccion)

        if total_sugerido <= 0:
            raise ConflictoEnAccionException(
                'El monto asegurado sugerido total de las unidades activas debe ser mayor a cero'
            )

        montos_ejemplo_validos = [float(m) for m in montos_ejemplo if m is not None and m > 0]

        if not usar_monto_sugerido and not usar_monto_personalizado and not montos_ejemplo_validos:
            raise ConflictoEnAccionException(
                'Debe configurar al menos un monto (sugerido, personalizado o de ejemplo) para generar el estudio'
            )

        id_solicitud = self.__id_solicitud_unidades(id_proceso_comercial)
        cotizaciones = self.__buscar_cotizaciones(ids_cotizacion, id_solicitud)
        conceptos_cobertura, valores_cobertura_por_company = self.__cargar_conceptos_cobertura(
            cotizaciones=cotizaciones,
            id_producto=proceso.producto.id,
        )

        escenarios: list[EscenarioEstudioUnidades] = []

        if usar_monto_sugerido:
            unidades_escenario = CalculadoraDesgloseReconstruccion.unidades_escenario_por_prorrateo_sugerido(
                desglose_reconstruccion, total_sugerido, total_sugerido
            )
            escenarios.append(EscenarioEstudioUnidades(
                etiqueta='Monto sugerido',
                resultado=self.__armar_resultado(
                    prospecto, unidades_escenario, total_sugerido, total_sugerido,
                    cotizaciones, cantidad_cuotas, valor_uf, tipo_seguro,
                    conceptos_cobertura, valores_cobertura_por_company,
                ),
                total_monto=total_sugerido,
            ))

        if usar_monto_personalizado:
            unidades_escenario = CalculadoraDesgloseReconstruccion.unidades_escenario_personalizado(
                desglose_reconstruccion
            )
            escenarios.append(EscenarioEstudioUnidades(
                etiqueta='Monto personalizado',
                resultado=self.__armar_resultado(
                    prospecto, unidades_escenario, total_asegurado, total_sugerido,
                    cotizaciones, cantidad_cuotas, valor_uf, tipo_seguro,
                    conceptos_cobertura, valores_cobertura_por_company,
                ),
                total_monto=total_asegurado,
            ))

        for monto in montos_ejemplo_validos:
            unidades_escenario = CalculadoraDesgloseReconstruccion.unidades_escenario_por_prorrateo_sugerido(
                desglose_reconstruccion, float(monto), total_sugerido
            )
            escenarios.append(EscenarioEstudioUnidades(
                etiqueta=f'Monto {convertir_numero_a_formato_chileno(monto, decimales=0)} UF',
                resultado=self.__armar_resultado(
                    prospecto, unidades_escenario, float(monto), total_sugerido,
                    cotizaciones, cantidad_cuotas, valor_uf, tipo_seguro,
                    conceptos_cobertura, valores_cobertura_por_company,
                ),
                total_monto=float(monto),
            ))

        return escenarios
    def __id_solicitud_unidades(self, id_proceso_comercial: int) -> int:
        """La solicitud de la línea de unidades de la oportunidad, para validar
        que cada cotización del estudio le pertenezca."""

        for solicitud in self.repositorio_solicitudes_cotizacion.obtener_solicitudes(id_proceso_comercial):
            if solicitud.tipo == 'unidades' and solicitud.id is not None:
                return solicitud.id

        raise ConflictoEnAccionException('La oportunidad no tiene una solicitud de la línea de unidades')

    def __buscar_cotizaciones(self, ids_cotizacion: list[int], id_solicitud: int) -> list[Cotizacion]:
        """Carga las cotizaciones del body validando que cada una pertenezca a la
        solicitud de unidades (evita filtrar cotizaciones ajenas al estudio)."""

        cotizaciones: list[Cotizacion] = []

        for id_cotizacion in ids_cotizacion:
            cotizacion = self.repositorio_cotizaciones.obtener_por_id(id_cotizacion)

            if cotizacion is None:
                raise RecursoNoEncontradoException(f'Cotización {id_cotizacion} no encontrada')

            if not self.repositorio_cotizaciones.cotizacion_pertenece_a_solicitud(cotizacion, id_solicitud):
                raise ConflictoEnAccionException(
                    f'La cotización {id_cotizacion} no pertenece a la solicitud de unidades de la oportunidad'
                )

            cotizaciones.append(cotizacion)

        return cotizaciones

    def __cargar_conceptos_cobertura(
        self,
        cotizaciones: list[Cotizacion],
        id_producto: int | None,
    ) -> tuple[list[ConceptoCobertura], dict[int, dict[int, ConceptoCoberturaProductoCompany]]]:
        """Carga el catálogo de conceptos y los valores por compañía del estudio."""

        conceptos = self.repositorio_conceptos.obtener_conceptos()

        if id_producto is None:
            return conceptos, {}

        valores_por_company: dict[int, dict[int, ConceptoCoberturaProductoCompany]] = {}

        for cotizacion in cotizaciones:
            id_company = cotizacion.company.id
            if id_company in valores_por_company:
                continue
            valores = self.repositorio_conceptos.obtener_por_producto_company(id_company, id_producto)
            valores_por_company[id_company] = {v.id_concepto: v for v in valores}

        return conceptos, valores_por_company

    def __armar_resultado(
        self,
        prospecto: ProspectoCondominio,
        unidades_escenario: list[DesgloseReconstruccionUnidad],
        total_monto_escenario: float,
        total_sugerido: float,
        cotizaciones: list[Cotizacion],
        cantidad_cuotas: int,
        valor_uf: float,
        tipo_seguro: str,
        conceptos_cobertura: list[ConceptoCobertura] | None = None,
        valores_cobertura_por_company: dict[int, dict[int, ConceptoCoberturaProductoCompany]] | None = None,
    ) -> EstudioUnidadesResult:

        assert prospecto.id is not None
        assert prospecto.uf_por_metro_cuadrado is not None
        assert prospecto.metros_cuadrados is not None
        assert prospecto.year_construccion is not None
        assert prospecto.numero_torres is not None
        assert prospecto.materialidad is not None

        id_prospecto = prospecto.id
        uf_por_metro_cuadrado = prospecto.uf_por_metro_cuadrado
        metros_cuadrados = prospecto.metros_cuadrados
        year_construccion = prospecto.year_construccion
        numero_torres = prospecto.numero_torres
        materialidad = prospecto.materialidad
        direccion = prospecto.direccion or ''
        comuna = prospecto.comuna or ''
        numero_pisos = prospecto.numero_pisos or 0
        cantidad_unidades = prospecto.cantidad_departamentos or 0

        valor_reconstruccion = ServicioCalculoReconstruccion.calcular_valor_reconstruccion(
            uf_por_metro_cuadrado, metros_cuadrados
        )

        valorizacion = ValorizacionUnidades(
            uf_por_metro_cuadrado=uf_por_metro_cuadrado,
            metros_cuadrados=metros_cuadrados,
            valor_reconstruccion=valor_reconstruccion,
            monto_asegurado_total_uf=total_monto_escenario,
            monto_asegurado_total_pesos=total_monto_escenario * valor_uf,
            monto_asegurado_sugerido_total=total_sugerido,
        )

        detalle_locales_comerciales = 'M?s locales comerciales' if prospecto.tiene_locales_comerciales else 'Sin locales comerciales'

        resultado = EstudioUnidadesResult(
            id_prospecto=id_prospecto,
            nombre_condominio=prospecto.nombre_riesgo if prospecto.nombre_riesgo else '',
            direccion=direccion,
            comuna=comuna,
            year_construccion=year_construccion,
            numero_pisos=numero_pisos,
            numero_torres=numero_torres,
            materialidad=materialidad,
            metros_cuadrados=metros_cuadrados,
            cantidad_unidades=cantidad_unidades,
            valorizacion=valorizacion,
            tipo_unidades='deptos.' if prospecto.condominio_vertical else 'casas',
            detalle_locales_comerciales=detalle_locales_comerciales
        )
        resultado.cantidad_subterraneos = prospecto.cantidad_subterraneos

        activos = [item for item in unidades_escenario if not item.descartada]
        resultado.cantidad_unidades_descartadas = len(unidades_escenario) - len(activos)

        resultado.grupos = self.__armar_grupos(
            activos, total_monto_escenario, cotizaciones, cantidad_cuotas, valor_uf, tipo_seguro,
            metros_cuadrados=metros_cuadrados,
        )
        resultado.totales = self.__armar_totales(resultado.grupos)
        resultado.tipo_seguro = tipo_seguro
        resultado.conceptos_cobertura = conceptos_cobertura or []
        resultado.valores_cobertura_por_company = valores_cobertura_por_company or {}

        return resultado

    def __armar_grupos(
        self,
        activos: list[DesgloseReconstruccionUnidad],
        total_asegurado: float,
        cotizaciones: list[Cotizacion],
        cantidad_cuotas: int,
        valor_uf: float,
        tipo_seguro: str,
        metros_cuadrados: float = 0.0,
    ) -> list[GrupoUnidades]:
        """Agrupa las unidades activas por monto asegurado (mayor a menor) y
        calcula la prima de cada compañía por grupo.

        Los metros cuadrados de cada unidad se calculan multiplicando su
        prorrateo (alícuota) por los metros cuadrados totales construidos del
        condominio; el grupo conserva el máximo.
        """

        por_monto: dict[float, list[DesgloseReconstruccionUnidad]] = {}

        for item in activos:
            monto = round(item.monto_asegurado, 2)
            por_monto.setdefault(monto, []).append(item)

        factores_por_company = self.__factores_por_company(cotizaciones)
        primas_minimas = self.__primas_minimas(tipo_seguro, cotizaciones)

        grupos: list[GrupoUnidades] = []

        for monto in sorted(por_monto, reverse=True):
            items = por_monto[monto]
            cantidad_unidades = len(items)
            monto_total_uf = round(sum(item.monto_asegurado for item in items), 2)

            grupo = GrupoUnidades(
                monto_asegurado=monto,
                cantidad_unidades=cantidad_unidades,
                monto_total_uf=monto_total_uf,
                monto_total_pesos=monto_total_uf * valor_uf,
                prorrateo_pago=(monto_total_uf / total_asegurado) if total_asegurado > 0 else 0.0,
            )
            grupo.m2_maximo = max((item.prorrateo * metros_cuadrados for item in items), default=0.0)
            grupo.costo_reconstruccion_maximo = max((item.monto_reconstruccion for item in items), default=0.0)

            for cotizacion in cotizaciones:
                for opcion in cotizacion.opciones:
                    grupo.primas.append(
                        self.__prima_company(
                            cotizacion=cotizacion,
                            opcion=opcion,
                            item_grupo=items[0],
                            cantidad_unidades=cantidad_unidades,
                            cantidad_cuotas=cantidad_cuotas,
                            valor_uf=valor_uf,
                            factores_cuotas=factores_por_company[cotizacion.company.id],
                            prima_neta_minima=primas_minimas.get(cotizacion.company.id),
                        )
                    )

            grupos.append(grupo)

        return grupos

    def __armar_totales(self, grupos: list[GrupoUnidades]) -> list[TotalCompany]:
        """Suma la prima de cada compañía sobre todos los grupos de unidades.

        Separa por (compañía, tipo_cobertura) para no mezclar incendio e incendio+sismo.
        """

        acumulado: dict[tuple[int, str], _TotalAcumulado] = {}

        for grupo in grupos:
            for prima in grupo.primas:
                clave = (prima.id_company, prima.tipo_cobertura)

                if clave not in acumulado:
                    acumulado[clave] = {
                        'id_company': prima.id_company,
                        'nombre_company': prima.nombre_company,
                        'tipo_cobertura': prima.tipo_cobertura,
                        'etiqueta_cobertura': prima.etiqueta_cobertura,
                        'prima_anual_uf': 0.0,
                        'cuota_uf': 0.0,
                        'cuota_pesos': 0.0,
                    }

                total = acumulado[clave]
                total['prima_anual_uf'] += prima.prima_anual_uf
                total['cuota_uf'] += prima.cuota_uf
                total['cuota_pesos'] += prima.cuota_pesos

        totales = [
            TotalCompany(
                id_company=datos['id_company'],
                nombre_company=datos['nombre_company'],
                tipo_cobertura=datos['tipo_cobertura'],
                etiqueta_cobertura=datos['etiqueta_cobertura'],
                prima_anual_uf=round(datos['prima_anual_uf'], 2),
                cuota_uf=round(datos['cuota_uf'], 2),
                cuota_pesos=round(datos['cuota_pesos'], 0),
            )
            for datos in acumulado.values()
        ]

        return sorted(
            totales,
            key=lambda total: (
                ORDEN_COBERTURA_ESTUDIO.get(total.tipo_cobertura, 99),
                total.nombre_company,
            ),
        )

    def __prima_company(
        self,
        cotizacion: Cotizacion,
        opcion: OpcionCobertura,
        item_grupo: DesgloseReconstruccionUnidad,
        cantidad_unidades: int,
        cantidad_cuotas: int,
        valor_uf: float,
        factores_cuotas: list[FactorCuotasCompany],
        prima_neta_minima: float | None = None,
    ) -> PrimaCompany:
        """Prima y cuotas de un grupo de unidades para una opción de cobertura.

        Usa el mismo cálculo por unidad que el desglose Excel
        (`calcular_desglose_unidad_pago`), que prorratea las asistencias por el
        peso de la unidad en el total activo. El grupo es homogéneo (mismo monto
        asegurado/prorrateo), por lo que se calcula una unidad representativa y se
        escala por la cantidad de unidades del grupo.
        """

        desglose_unidad = CalculadoraDesgloseUnidades.calcular_desglose_unidad_pago(
            opcion=opcion,
            item=item_grupo,
            cantidad_cuotas=cantidad_cuotas,
            factores_cuotas=factores_cuotas,
            valor_uf=valor_uf,
            prima_neta_minima=prima_neta_minima,
        )

        valor_cuota_uf = desglose_unidad.valor_cuota_uf if desglose_unidad.valor_cuota_uf is not None else 0.0
        valor_cuota_pesos = desglose_unidad.valor_cuota_pesos if desglose_unidad.valor_cuota_pesos is not None else 0.0

        prima_bruta_unidad = desglose_unidad.prima_bruta
        prima_anual_uf = prima_bruta_unidad * cantidad_unidades
        cuota_uf = valor_cuota_uf * cantidad_unidades
        cuota_pesos = valor_cuota_pesos * cantidad_unidades

        return PrimaCompany(
            id_company=cotizacion.company.id,
            nombre_company=cotizacion.company.nombre.upper(),
            tipo_cobertura=opcion.tipo_cobertura,
            etiqueta_cobertura=ETIQUETA_COBERTURA_ESTUDIO.get(opcion.tipo_cobertura, opcion.etiqueta),
            prima_anual_uf=prima_anual_uf,
            cuota_uf=cuota_uf,
            cuota_pesos=cuota_pesos,
            prima_anual_unidad_uf=prima_bruta_unidad,
            cuota_unidad_uf=valor_cuota_uf,
            cuota_unidad_pesos=valor_cuota_pesos,
        )

    def __factores_por_company(self, cotizaciones: list[Cotizacion]) -> dict[int, list[FactorCuotasCompany]]:
        """Factores de cuotas de cada compañía, consultados una sola vez por compañía."""

        factores: dict[int, list[FactorCuotasCompany]] = {}

        for cotizacion in cotizaciones:
            id_company = cotizacion.company.id

            if id_company not in factores:
                factores[id_company] = self.repositorio_company_seguros.obtener_factores_cuotas(id_company)

        return factores

    def __primas_minimas(
        self,
        tipo_seguro: str,
        cotizaciones: list[Cotizacion],
    ) -> dict[int, float | None]:
        """Prima neta mínima por compañía, solo cuando el seguro es individual.

        Con seguro colectivo no se aplica piso, así que el diccionario queda
        vacío y ninguna prima se ajusta. El mismo mínimo aplica por igual a las
        opciones de cobertura Incendio e Incendio + Sismo.
        """

        if tipo_seguro != 'individual':
            return {}

        minimas: dict[int, float | None] = {}

        for cotizacion in cotizaciones:
            id_company = cotizacion.company.id

            if id_company not in minimas:
                minimas[id_company] = self.repositorio_company_seguros.obtener_prima_neta_minima_unidades(id_company)

        return minimas
    def generar_archivos_pptx(
        self,
        escenarios: list[EscenarioEstudioUnidades],
        valor_uf: float,
        cantidad_cuotas: int,
    ) -> list[Path]:
        """Renderiza la plantilla del estudio de unidades y guarda los .pptx.

        Genera un PPT por escenario. Dentro de cada PPT se incluye una tabla por
        cobertura (incendio / incendio+sismo) para no mezclar opciones.
        Devuelve las rutas de los PPTs generados.
        """

        if not escenarios:
            raise ConflictoEnAccionException('No hay escenarios para generar el estudio de unidades')

        id_prospecto = escenarios[0].resultado.id_prospecto
        nombre_base = f'estudio_unidades_id_{id_prospecto}'
        carpeta_estudio = Path(f'documentos/estudios/{nombre_base}')
        carpeta_estudio.mkdir(parents=True, exist_ok=True)

        rutas_pptx: list[Path] = []

        for indice, escenario in enumerate(escenarios, start=1):
            rutas_pptx.append(
                self.__generar_pptx_escenario(
                    escenario=escenario,
                    valor_uf=valor_uf,
                    cantidad_cuotas=cantidad_cuotas,
                    carpeta_estudio=carpeta_estudio,
                    nombre_base=nombre_base,
                    indice=indice,
                )
            )

        return rutas_pptx

    def generar_documento(
        self,
        escenarios: list[EscenarioEstudioUnidades],
        valor_uf: float,
        cantidad_cuotas: int,
    ) -> str:
        """Renderiza la plantilla del estudio de unidades y guarda los .pptx.

        Genera un PPT por escenario. Dentro de cada PPT se incluye una tabla por
        cobertura (incendio / incendio+sismo) para no mezclar opciones.
        Devuelve la ruta de un ZIP con los PPTs generados.
        """

        rutas_pptx = self.generar_archivos_pptx(escenarios, valor_uf, cantidad_cuotas)

        if not rutas_pptx:
            raise ConflictoEnAccionException('No hay escenarios para generar el estudio de unidades')

        carpeta_estudio = rutas_pptx[0].parent
        nombre_base = f'estudio_unidades_id_{escenarios[0].resultado.id_prospecto}'

        # Siempre devolver un ZIP (consistente para 1 o N escenarios).
        ruta_zip = carpeta_estudio / f'{nombre_base}.zip'
        with zipfile.ZipFile(ruta_zip, 'w', compression=zipfile.ZIP_DEFLATED) as zf:
            for ruta in rutas_pptx:
                zf.write(ruta, arcname=ruta.name)

        return str(ruta_zip)

    def __generar_pptx_escenario(
        self,
        escenario: EscenarioEstudioUnidades,
        valor_uf: float,
        cantidad_cuotas: int,
        carpeta_estudio: Path,
        nombre_base: str,
        indice: int,
    ) -> Path:
        """Genera el PPT de un escenario, con una tabla por cobertura."""

        bloques = self.__bloques_cobertura(escenario.resultado, cantidad_cuotas)

        if not bloques:
            # Sin coberturas: renderizar con contexto base (tabla vacía).
            contexto = self.__contexto_base(escenario.resultado, cantidad_cuotas, valor_uf)
            ruta = carpeta_estudio / f'{nombre_base}_{indice}_{self.__slug(escenario.etiqueta)}.pptx'
            renderizar_plantilla_pptx(
                'app/infraestructura/templates/Plantilla Estudio Unidades.pptx',
                ruta,
                contexto,
            )
            return ruta

        # Renderizar un PPT completo por bloque de cobertura (renderer intacto).
        rutas_temporales: list[Path] = []
        for i, bloque in enumerate(bloques, start=1):
            contexto = self.__contexto_base(escenario.resultado, cantidad_cuotas, valor_uf)
            contexto.update(bloque)
            ruta_tmp = carpeta_estudio / f'_tmp_{indice}_{i}.pptx'
            renderizar_plantilla_pptx(
                'app/infraestructura/templates/Plantilla Estudio Unidades.pptx',
                ruta_tmp,
                contexto,
            )
            rutas_temporales.append(ruta_tmp)

        ruta_final = carpeta_estudio / f'{nombre_base}_{indice}_{self.__slug(escenario.etiqueta)}.pptx'

        if len(rutas_temporales) == 1:
            rutas_temporales[0].replace(ruta_final)
            return ruta_final

        # Combinar: base = primer bloque.
        base = Presentation(pptx=str(rutas_temporales[0]))

        # Fase 1: insertar la slide de tabla de costos (slide 5) de cada bloque extra.
        indice_insercion = 6  # después de la slide 5 (0-based) del primer bloque
        for ruta_tmp in rutas_temporales[1:]:
            extra = Presentation(pptx=str(ruta_tmp))
            if len(extra.slides) > 5:
                self.__copiar_slide_en_posicion(extra, 5, base, indice_insercion)
                indice_insercion += 1

        # Fase 2: insertar la slide "En resumen" (slide 8) de cada bloque extra,
        # ya etiquetada, para que cada cobertura tenga su propio resumen.
        indice_resumen_base = 8 + (len(rutas_temporales) - 1)
        indice_insercion_resumen = indice_resumen_base + 1
        for ruta_tmp in rutas_temporales[1:]:
            extra = Presentation(pptx=str(ruta_tmp))
            if len(extra.slides) > 8:
                self.__copiar_slide_en_posicion(extra, 8, base, indice_insercion_resumen)
                indice_insercion_resumen += 1

        base.save(str(ruta_final))

        for ruta_tmp in rutas_temporales:
            try:
                ruta_tmp.unlink(missing_ok=True)
            except Exception:
                pass

        return ruta_final

    @staticmethod
    def __copiar_slide_en_posicion(origen_prs: PptxPresentation, indice_origen: int, destino_prs: PptxPresentation, indice_destino: int) -> None:
        """Copia una diapositiva de una presentación a otra en la posición indicada."""

        origen = origen_prs.slides[indice_origen]
        layout = destino_prs.slide_layouts[0]
        # Intentar usar un layout compatible; fallback al primero.
        if len(destino_prs.slide_layouts) > 1:
            layout = destino_prs.slide_layouts[1]

        nueva = destino_prs.slides.add_slide(layout)

        for shape in list(nueva.shapes):
            nueva.shapes._spTree.remove(shape._element)

        for shape in origen.shapes:
            nueva.shapes._spTree.append(deepcopy(shape._element))

        for rel in origen.part.rels.values():
            if 'notesSlide' in rel.reltype:
                continue
            try:
                nueva.part.rels.add_relationship(rel.reltype, rel._target, rel.rId)  # type: ignore[attr-defined]
            except Exception:
                pass

        try:
            origen_cSld = origen.element.cSld
            nueva_cSld = nueva.element.cSld
            bg = origen_cSld.find('.//{http://schemas.openxmlformats.org/presentationml/2006/main}bg')
            if bg is not None:
                existente = nueva_cSld.find('.//{http://schemas.openxmlformats.org/presentationml/2006/main}bg')
                if existente is not None:
                    nueva_cSld.remove(existente)
                nueva_cSld.insert(0, deepcopy(bg))
        except Exception:
            pass

        sld_id_lst = destino_prs.slides._sldIdLst
        sld_ids = list(sld_id_lst)
        elemento = sld_ids[-1]
        sld_id_lst.remove(elemento)
        destino = min(indice_destino, len(sld_id_lst))
        sld_id_lst.insert(destino, elemento)

    @staticmethod
    def __slug(texto: str) -> str:
        limpio = re.sub(r'[^A-Za-z0-9]+', '_', texto).strip('_').lower()
        return limpio or 'escenario'
    def __bloques_cobertura(self, resultado: EstudioUnidadesResult, cantidad_cuotas: int) -> list[dict[str, object]]:
        """Construye un bloque de contexto por cobertura (una tabla por cobertura).

        Cada bloque contiene los datos de la tabla resumen para una cobertura,
        seleccionando las 2 compañías más baratas DENTRO de esa cobertura y
        resolviendo las primas por (compañía, cobertura) para no mezclar.
        """

        grupos_ordenados = ordenar_tipos_por_cantidad(resultado.grupos)
        tipos_visibles = grupos_ordenados[:3]
        bloques: list[dict[str, object]] = []

        for tipo_cobertura, etiqueta in COBERTURAS_RESUMEN:
            totales_cob = [t for t in resultado.totales if t.tipo_cobertura == tipo_cobertura]
            if not totales_cob:
                continue

            companies_top2 = sorted(totales_cob, key=lambda t: t.prima_anual_uf)[:2]
            company_1 = companies_top2[0] if len(companies_top2) > 0 else None
            company_2 = companies_top2[1] if len(companies_top2) > 1 else None

            # Diferencia entre compañías (misma cobertura)
            diferencia_pct = ''
            diferencia_mensual = ''
            diferencia_anual_txt = ''
            frase_diferencia = ''

            if company_1 and company_2:
                mas_cara = max(company_1.prima_anual_uf, company_2.prima_anual_uf)
                mas_barata = min(company_1.prima_anual_uf, company_2.prima_anual_uf)
                
                if mas_cara > 0:
                    diferencia_pct = formato_porcentaje((mas_cara - mas_barata) / mas_cara)

                if resultado.tipo_seguro == 'individual':
                    frase_diferencia = f'La diferencia entre compañías es de aproximadamente {diferencia_pct}.'
                else:
                    frase_diferencia = (
                        f'{company_1.nombre_company} es alrededor de {diferencia_pct} '
                        f'más económica en todos los tipos de departamento ({etiqueta.lower()}).'
                    )

            # Diferencia mensual por departamento del tipo 1 (misma cobertura)
            if tipos_visibles and company_1 and company_2:
                grupo_1 = tipos_visibles[0]
                prima_1 = next(
                    (p for p in grupo_1.primas
                     if p.id_company == company_1.id_company and p.tipo_cobertura == tipo_cobertura),
                    None,
                )
                prima_2 = next(
                    (p for p in grupo_1.primas
                     if p.id_company == company_2.id_company and p.tipo_cobertura == tipo_cobertura),
                    None,
                )
                if prima_1 and prima_2:
                    cuota_cara = max(prima_1.cuota_unidad_pesos, prima_2.cuota_unidad_pesos)
                    cuota_barata = min(prima_1.cuota_unidad_pesos, prima_2.cuota_unidad_pesos)
                    dif_cuota = cuota_cara - cuota_barata
                    diferencia_mensual = f'${convertir_numero_a_formato_chileno(dif_cuota, decimales=0)}'
                    diferencia_anual_txt = f'Unos ${convertir_numero_a_formato_chileno(dif_cuota * cantidad_cuotas, decimales=0)} al año'

            # Nota: diferencia_anual_txt se recalcula abajo con cantidad_cuotas; se deja marcador.

            tipos: list[dict[str, object]] = []
            for grupo in tipos_visibles:
                tipo: dict[str, object] = {
                    'cantidad_unidades': str(grupo.cantidad_unidades),
                    'm2_unidad': convertir_numero_a_formato_chileno(grupo.m2_maximo),
                    'costo_reconstruccion': convertir_numero_a_formato_chileno(grupo.costo_reconstruccion_maximo),
                    'monto_asegurado': convertir_numero_a_formato_chileno(grupo.monto_asegurado),
                }
                for j, company in enumerate(companies_top2, start=1):
                    prima = next(
                        (p for p in grupo.primas
                         if p.id_company == company.id_company and p.tipo_cobertura == tipo_cobertura),
                        None,
                    )
                    if prima:
                        tipo[f'company_{j}_prima_anual'] = convertir_numero_a_formato_chileno(prima.prima_anual_unidad_uf)
                        tipo[f'company_{j}_cuota'] = f'${convertir_numero_a_formato_chileno(prima.cuota_unidad_pesos, decimales=0)}'
                    else:
                        tipo[f'company_{j}_prima_anual'] = ''
                        tipo[f'company_{j}_cuota'] = ''
                tipos.append(tipo)

            total: dict[str, object] = {
                'cantidad_unidades': str(sum(g.cantidad_unidades for g in resultado.grupos)),
            }
            for j, company in enumerate(companies_top2, start=1):
                total[f'company_{j}_prima_anual'] = convertir_numero_a_formato_chileno(company.prima_anual_uf)
                total[f'company_{j}_cuota'] = f'${convertir_numero_a_formato_chileno(company.cuota_pesos, decimales=0)}'

            conceptos_table: list[dict[str, object]] = []
            deducibles_table: list[dict[str, object]] = []
            for concepto in resultado.conceptos_cobertura:
                fila_concepto: dict[str, object] = {'concepto_nombre': concepto.nombre}
                fila_deducible: dict[str, object] = {'concepto_nombre': concepto.nombre}
                tiene_deducible = False

                for j, company in enumerate(companies_top2, start=1):
                    valores_company = resultado.valores_cobertura_por_company.get(company.id_company, {})
                    valor = valores_company.get(concepto.id)
                    valor_texto = valor.valor if valor and valor.valor else '—'
                    deducible_texto = valor.deducible if valor and valor.deducible else None
                    fila_concepto[f'company_{j}_valor'] = valor_texto
                    fila_deducible[f'company_{j}_deducible'] = deducible_texto or '—'
                    if deducible_texto:
                        tiene_deducible = True

                conceptos_table.append(fila_concepto)
                if tiene_deducible:
                    deducibles_table.append(fila_deducible)

            titulo_tabla = f'{etiqueta} - COSTO POR TIPO DE UNIDAD' if etiqueta else 'COSTO POR TIPO DE UNIDAD'
            bloques.append({
                'etiqueta_cobertura': etiqueta,
                'tipo_cobertura_txt': etiqueta,
                'titulo_tabla_cobertura': titulo_tabla.upper(),
                'tipo_cobertura': tipo_cobertura,
                'company_1_nombre': company_1.nombre_company if company_1 else '',
                'company_2_nombre': company_2.nombre_company if company_2 else '',
                'diferencia_pct': diferencia_pct,
                'frase_diferencia': frase_diferencia,
                'diferencia_mensual': diferencia_mensual,
                'diferencia_anual_txt': diferencia_anual_txt,
                'tipos': tipos,
                'total': total,
                'companies_table': [{'nombre': c.nombre_company} for c in companies_top2],
                'conceptos_table': conceptos_table,
                'deducibles_table': deducibles_table,
            })

        return bloques

    def __contexto_base(self, resultado: EstudioUnidadesResult, cantidad_cuotas: int, valor_uf: float) -> dict[str, object]:
        """Contexto común de la plantilla (independiente de la cobertura)."""

        mes_anio = f'{MESES[datetime.now(tz=timezone.utc).month - 1]} de {datetime.now(tz=timezone.utc).year}'
        valorizacion = resultado.valorizacion
        IVA = IVA_PCT

        grupos_ordenados = ordenar_tipos_por_cantidad(resultado.grupos)
        tipos_visibles = grupos_ordenados[:3]

        costo_m2_base = convertir_numero_a_formato_chileno(valorizacion.uf_por_metro_cuadrado)
        costo_m2_con_iva = convertir_numero_a_formato_chileno(valorizacion.uf_por_metro_cuadrado * (1 + IVA))
        iva_pct = f'{int(IVA * 100)}%'

        valores_tipo: dict[str, str] = {}
        for i, grupo in enumerate(tipos_visibles, start=1):
            valores_tipo[f'monto_asegurado_tipo_{i}'] = convertir_numero_a_formato_chileno(grupo.monto_asegurado)
            valores_tipo[f'cantidad_unidades_tipo_{i}'] = str(grupo.cantidad_unidades)

        # Diferencia anual depende de cantidad_cuotas; se recalcula al combinar con bloque.
        # (se completa en _aplicar_bloque)

        return {
            'mes_anio': mes_anio.upper(),
            'nombre_condominio': resultado.nombre_condominio,
            'direccion': resultado.direccion,
            'comuna': resultado.comuna,
            'construccion': str(resultado.year_construccion),
            'numero_pisos': str(resultado.numero_pisos),
            'torres': str(resultado.numero_torres),
            'materialidad': resultado.materialidad,
            'unidades': str(resultado.cantidad_unidades),
            'tipo_unidades': resultado.tipo_unidades,
            'detalle_locales_comerciales': resultado.detalle_locales_comerciales,
            'm2': convertir_numero_a_formato_chileno(resultado.metros_cuadrados),
            'descripcion_m2_unidad': 'Tu departamento más tu parte de los espacios comunes',
            'costo_m2_base': costo_m2_base,
            'costo_m2_con_iva': costo_m2_con_iva,
            'iva_pct': iva_pct,
            'monto_asegurado_total': convertir_numero_a_formato_chileno(valorizacion.monto_asegurado_total_uf),
            'unidades_activas': str(sum(g.cantidad_unidades for g in resultado.grupos)),
            'cantidad_cuotas': str(cantidad_cuotas),
            'valor_uf': convertir_numero_a_formato_chileno(valor_uf),
            # valores por defecto (se sobreescriben por bloque de cobertura)
            'etiqueta_cobertura': '',
            'tipo_cobertura_txt': 'General',
            'titulo_tabla_cobertura': 'COSTO POR TIPO DE UNIDAD',
            'company_1_nombre': '',
            'company_2_nombre': '',
            'diferencia_pct': '',
            'frase_diferencia': '',
            'diferencia_mensual': '',
            'diferencia_anual_txt': '',
            'tipos': [],
            'total': {'cantidad_unidades': str(sum(g.cantidad_unidades for g in resultado.grupos))},
            'companies_table': [],
            'conceptos_table': [],
            'deducibles_table': [],
            **valores_tipo,
        }









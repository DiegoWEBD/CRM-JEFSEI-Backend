from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import INCENDIO, INCENDIO_SISMO, OpcionCobertura
from app.dominio.estudio_comercial.desglose_unidades.desglose_unidad import DesgloseUnidad
from app.dominio.estudio_comercial.desglose_unidades.totales_prima import TotalesPrima
from app.dominio.solicitud_cotizacion.solicitud_cotizacion_unidades.desglose_reconstruccion_unidad import DesgloseReconstruccionUnidad
from app.infraestructura.lib.estilo_excel import (
    COLORES_GRUPO,
    COLOR_REFERENCIA,
    COLOR_TOTAL,
    FORMATO_MONTO_CLP,
    FORMATO_MONTO_UF,
    FORMATO_PRORRATEO,
    escribir_celda,
    escribir_encabezado,
    escribir_grupo,
    escribir_linea_informativa,
    escribir_titulo,
)

HOJA_PRORRATEO = 'Prorrateo metros cuadrados'

# Etiquetas de las opciones de cobertura dentro de una hoja de monto. Siguen el
# orden del Excel de referencia: primero solo incendio y luego incendio + sismo.
COBERTURAS_HOJA = (
    (INCENDIO, 'COBERTURA INCENDIO + ADICIONALES'),
    (INCENDIO_SISMO, 'COBERTURA INCENDIO + ADICIONALES + SISMO'),
)

# Hoja «Prorrateo metros cuadrados»
COLUMNAS_PRORRATEO = (
    'Unidad',
    'Prorrateo (m²)',
    'Monto de reconstrucción (UF)',
    'Monto asegurado sugerido (UF)',
    'Monto asegurado (UF)',
)

# Hojas de monto: columnas compartidas por todas las coberturas
COLUMNAS_COMPARTIDAS = (
    'Unidad',
    'Monto asegurado (UF)',
    'Prorrateo por monto asegurado',
)

COLUMNAS_COTIZACION = (
    'Prima afecta (UF)',
    'Prima excenta (UF)',
    'Prima neta (UF)',
    'Prima IVA (UF)',
    'Prima bruta (UF)',
    'Valor cuota (UF)',
    'Valor cuota (CLP)',
)

ETIQUETA_TOTALES = 'TOTAL'
ETIQUETA_REFERENCIA = 'TOTALES COTIZACIÓN (referencia)'
ETIQUETA_SIN_MONTOS = 'No hay montos configurados para el desglose'

FILA_TITULO = 1
FILA_INFORMACION = 2
FILA_RESUMEN = 3
FILA_VACIA = 4

# Encabezado de tres niveles de las hojas de monto
FILA_COBERTURAS = FILA_VACIA + 1
FILA_COMPANIAS = FILA_COBERTURAS + 1
FILA_ENCABEZADOS = FILA_COMPANIAS + 1


@dataclass
class DetalleDesglose:
    """Desglose por unidad de una opción de cobertura de una cotización."""

    cotizacion: Cotizacion
    opcion: OpcionCobertura
    totales: TotalesPrima
    desglose: list[DesgloseUnidad]
    cuota_referencia_uf: float
    cuota_referencia_pesos: float


@dataclass
class EscenarioMonto:
    """Un monto asegurado total del que cuelga una hoja del Excel.

    `etiqueta` es el nombre de la hoja («Monto sugerido», «Monto 400000 UF», ...).
    `total_monto` es el monto asegurado total repartido entre las unidades y
    `detalles` los desgloses de cada cotización y opción de cobertura sobre ese
    monto, alineados posición a posición por unidad.
    """

    etiqueta: str
    total_monto: float
    detalles: list[DetalleDesglose]


class GeneradorExcelDesgloseUnidades:
    """Genera el Excel con el desglose por unidad de una solicitud de unidades.

    Una hoja de referencia «Prorrateo metros cuadrados» más una hoja por cada
    monto configurado («Monto sugerido» y los montos de ejemplo del ejecutivo).
    Cada hoja de monto agrupa las coberturas «Incendio + adicionales» e
    «Incendio + adicionales + Sismo» lado a lado, y dentro de cada cobertura a
    todas las compañías que cotizaron esa opción, con su prima bruta repartida y
    el valor de la cuota de cada unidad.

    Solo se listan las unidades no descartadas; los totales suman las unidades
    mostradas.
    """

    def __init__(self, carpeta_base: str = 'documentos/estudios') -> None:
        self.carpeta_base = Path(carpeta_base)

    def generar(
        self,
        id_solicitud: int,
        unidades_base: list[DesgloseReconstruccionUnidad],
        escenarios: list[EscenarioMonto],
        encabezado: dict,
    ) -> str:
        # El desglose solo incluye las unidades no descartadas. Se filtra la
        # referencia y cada lista de desglose por escenario, conservando el
        # alineamiento posicional entre opciones.
        unidades_base = [u for u in unidades_base if not u.descartada]

        for escenario in escenarios:
            escenario.detalles = [
                DetalleDesglose(
                    cotizacion=detalle.cotizacion,
                    opcion=detalle.opcion,
                    totales=detalle.totales,
                    desglose=[u for u in detalle.desglose if not u.descartada],
                    cuota_referencia_uf=detalle.cuota_referencia_uf,
                    cuota_referencia_pesos=detalle.cuota_referencia_pesos,
                )
                for detalle in escenario.detalles
            ]

        nombre = f'desglose_unidades_solicitud_{id_solicitud}'
        carpeta = self.carpeta_base / nombre
        carpeta.mkdir(parents=True, exist_ok=True)

        libro = Workbook()

        hoja_prorrateo = libro.active
        hoja_prorrateo.title = HOJA_PRORRATEO
        self.__armar_hoja_prorrateo(hoja_prorrateo, unidades_base, encabezado)

        for escenario in escenarios:
            if not escenario.detalles:
                continue

            hoja = libro.create_sheet(escenario.etiqueta)
            self.__armar_hoja_escenario(hoja, escenario, encabezado)

        if not escenarios:
            hoja = libro.create_sheet('Sin montos')
            self.__escribir_bloque_encabezado(hoja, encabezado, len(COLUMNAS_COMPARTIDAS))
            escribir_celda(hoja, FILA_ENCABEZADOS, 1, ETIQUETA_SIN_MONTOS, negrita=True)

        ruta = carpeta / f'{nombre}.xlsx'
        libro.save(ruta)

        return str(ruta)

    # ------------------------------------------------------------------
    # Hoja «Prorrateo metros cuadrados»
    # ------------------------------------------------------------------

    def __armar_hoja_prorrateo(
        self,
        hoja,
        unidades: list[DesgloseReconstruccionUnidad],
        encabezado: dict,
    ) -> None:
        cantidad_columnas = len(COLUMNAS_PRORRATEO)
        self.__escribir_bloque_encabezado(hoja, encabezado, cantidad_columnas)

        fila_encabezados = FILA_VACIA + 1
        for columna, texto in enumerate(COLUMNAS_PRORRATEO, start=1):
            escribir_encabezado(hoja, fila_encabezados, columna, texto)

        fila = fila_encabezados + 1

        for indice, unidad in enumerate(unidades):
            self.__escribir_fila_prorrateo(hoja, fila + indice, unidad, indice)

        self.__escribir_totales_prorrateo(hoja, fila + len(unidades), unidades)

        hoja.freeze_panes = hoja.cell(row=fila_encabezados + 1, column=1)
        self.__ajustar_anchos(hoja, [16, 14, 22, 22, 18])

    def __escribir_fila_prorrateo(
        self,
        hoja,
        fila: int,
        unidad: DesgloseReconstruccionUnidad,
        indice: int,
    ) -> None:
        relleno = 'F7F9FC' if indice % 2 == 0 else None

        escribir_celda(hoja, fila, 1, unidad.identificador_unidad, negrita=True, color_relleno=relleno)
        escribir_celda(hoja, fila, 2, unidad.prorrateo, FORMATO_PRORRATEO, color_relleno=relleno)
        escribir_celda(hoja, fila, 3, unidad.monto_reconstruccion, FORMATO_MONTO_UF, color_relleno=relleno)
        escribir_celda(hoja, fila, 4, unidad.monto_asegurado_sugerido, FORMATO_MONTO_UF, color_relleno=relleno)
        escribir_celda(hoja, fila, 5, unidad.monto_asegurado, FORMATO_MONTO_UF, color_relleno=relleno)

    def __escribir_totales_prorrateo(
        self,
        hoja,
        fila: int,
        unidades: list[DesgloseReconstruccionUnidad],
    ) -> None:
        escribir_celda(hoja, fila, 1, ETIQUETA_TOTALES, negrita=True, color_relleno=COLOR_TOTAL)
        escribir_celda(
            hoja, fila, 2, sum(u.prorrateo or 0.0 for u in unidades),
            FORMATO_PRORRATEO, negrita=True, color_relleno=COLOR_TOTAL,
        )
        escribir_celda(
            hoja, fila, 3, sum(u.monto_reconstruccion or 0.0 for u in unidades),
            FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
        )
        escribir_celda(
            hoja, fila, 4, sum(u.monto_asegurado_sugerido or 0.0 for u in unidades),
            FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
        )
        escribir_celda(
            hoja, fila, 5, sum(u.monto_asegurado or 0.0 for u in unidades),
            FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
        )

    # ------------------------------------------------------------------
    # Hoja por monto configurado
    # ------------------------------------------------------------------

    @staticmethod
    def __bloques_cobertura(detalles: list[DetalleDesglose]) -> list[tuple[str, list[DetalleDesglose]]]:
        """Agrupa los detalles por opción de cobertura, en el orden del Excel."""

        bloques: list[tuple[str, list[DetalleDesglose]]] = []

        for tipo_cobertura, etiqueta in COBERTURAS_HOJA:
            sub = [d for d in detalles if d.opcion.tipo_cobertura == tipo_cobertura]

            if sub:
                bloques.append((etiqueta, sub))

        return bloques

    def __armar_hoja_escenario(
        self,
        hoja,
        escenario: EscenarioMonto,
        encabezado: dict,
    ) -> None:
        bloques = self.__bloques_cobertura(escenario.detalles)
        detalles_ordenados = [d for _, sub in bloques for d in sub]

        cantidad_compartidas = len(COLUMNAS_COMPARTIDAS)
        cantidad_columnas = cantidad_compartidas + len(detalles_ordenados) * len(COLUMNAS_COTIZACION)

        self.__escribir_bloque_encabezado(
            hoja, encabezado, cantidad_columnas, total_monto=escenario.total_monto
        )

        # Encabezado de coberturas (bloques lado a lado)
        escribir_grupo(
            hoja, FILA_COBERTURAS, 1, cantidad_compartidas,
            escenario.etiqueta, COLORES_GRUPO[0],
        )

        inicio = cantidad_compartidas + 1
        for indice_bloque, (etiqueta, sub) in enumerate(bloques):
            fin = inicio + len(sub) * len(COLUMNAS_COTIZACION) - 1
            escribir_grupo(
                hoja, FILA_COBERTURAS, inicio, fin, etiqueta,
                COLORES_GRUPO[(indice_bloque + 1) % len(COLORES_GRUPO)],
            )
            inicio = fin + 1

        # Encabezado de compañías
        escribir_grupo(
            hoja, FILA_COMPANIAS, 1, cantidad_compartidas, 'Unidades', COLORES_GRUPO[0]
        )

        for indice, detalle in enumerate(detalles_ordenados):
            inicio = cantidad_compartidas + 1 + indice * len(COLUMNAS_COTIZACION)
            fin = inicio + len(COLUMNAS_COTIZACION) - 1
            escribir_grupo(
                hoja,
                FILA_COMPANIAS,
                inicio,
                fin,
                detalle.cotizacion.company.nombre.upper(),
                COLORES_GRUPO[(indice + 1) % len(COLORES_GRUPO)],
            )

        encabezados = list(COLUMNAS_COMPARTIDAS)
        for _ in detalles_ordenados:
            encabezados.extend(COLUMNAS_COTIZACION)

        for columna, texto in enumerate(encabezados, start=1):
            escribir_encabezado(hoja, FILA_ENCABEZADOS, columna, texto)

        unidades = detalles_ordenados[0].desglose if detalles_ordenados else []
        fila = FILA_ENCABEZADOS + 1

        for indice, unidad in enumerate(unidades):
            filas_opcion = [detalle.desglose[indice] for detalle in detalles_ordenados]
            self.__escribir_fila_unidad(hoja, fila + indice, unidad, filas_opcion, indice)

        fila_totales = fila + len(unidades)
        self.__escribir_fila_totales(hoja, fila_totales, detalles_ordenados)
        self.__escribir_fila_referencia(hoja, fila_totales + 1, detalles_ordenados)

        hoja.freeze_panes = hoja.cell(row=FILA_ENCABEZADOS + 1, column=1)
        anchos = [14, 16, 14] + [12, 12, 12, 11, 12, 13, 14] * len(detalles_ordenados)
        self.__ajustar_anchos(hoja, anchos)

    def __escribir_fila_unidad(
        self,
        hoja,
        fila: int,
        unidad: DesgloseUnidad,
        filas_opcion: list[DesgloseUnidad],
        indice: int,
    ) -> None:
        relleno = 'F7F9FC' if indice % 2 == 0 else None

        escribir_celda(hoja, fila, 1, unidad.identificador_unidad, negrita=True, color_relleno=relleno)
        escribir_celda(hoja, fila, 2, unidad.monto_asegurado, FORMATO_MONTO_UF, color_relleno=relleno)
        escribir_celda(hoja, fila, 3, unidad.prorrateo_pago, FORMATO_PRORRATEO, color_relleno=relleno)

        columna = len(COLUMNAS_COMPARTIDAS) + 1
        for fila_opcion in filas_opcion:
            escribir_celda(
                hoja, fila, columna,
                fila_opcion.prima_afecta,
                FORMATO_MONTO_UF, color_relleno=relleno,
            )
            escribir_celda(
                hoja, fila, columna + 1,
                fila_opcion.prima_excenta,
                FORMATO_MONTO_UF, color_relleno=relleno,
            )
            escribir_celda(
                hoja, fila, columna + 2,
                fila_opcion.prima_neta,
                FORMATO_MONTO_UF, color_relleno=relleno,
            )
            escribir_celda(
                hoja, fila, columna + 3,
                fila_opcion.prima_iva,
                FORMATO_MONTO_UF, color_relleno=relleno,
            )
            escribir_celda(
                hoja, fila, columna + 4,
                fila_opcion.prima_bruta,
                FORMATO_MONTO_UF, color_relleno=relleno,
            )
            escribir_celda(
                hoja, fila, columna + 5,
                fila_opcion.valor_cuota_uf,
                FORMATO_MONTO_UF, color_relleno=relleno,
            )
            escribir_celda(
                hoja, fila, columna + 6,
                fila_opcion.valor_cuota_pesos,
                FORMATO_MONTO_CLP, color_relleno=relleno,
            )
            columna += len(COLUMNAS_COTIZACION)

    def __escribir_fila_totales(self, hoja, fila: int, datos: list[DetalleDesglose]) -> None:
        unidades = datos[0].desglose if datos else []

        escribir_celda(hoja, fila, 1, ETIQUETA_TOTALES, negrita=True, color_relleno=COLOR_TOTAL)
        escribir_celda(
            hoja, fila, 2, sum(u.monto_asegurado or 0.0 for u in unidades),
            FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
        )
        escribir_celda(
            hoja, fila, 3, sum(u.prorrateo_pago or 0.0 for u in unidades),
            FORMATO_PRORRATEO, negrita=True, color_relleno=COLOR_TOTAL,
        )

        columna = len(COLUMNAS_COMPARTIDAS) + 1
        for detalle in datos:
            escribir_celda(
                hoja, fila, columna, sum(u.prima_afecta for u in detalle.desglose),
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
            )
            escribir_celda(
                hoja, fila, columna + 1, sum(u.prima_excenta for u in detalle.desglose),
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
            )
            escribir_celda(
                hoja, fila, columna + 2, sum(u.prima_neta for u in detalle.desglose),
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
            )
            escribir_celda(
                hoja, fila, columna + 3, sum(u.prima_iva for u in detalle.desglose),
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
            )
            escribir_celda(
                hoja, fila, columna + 4, sum(u.prima_bruta for u in detalle.desglose),
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
            )
            escribir_celda(
                hoja, fila, columna + 5, sum(u.valor_cuota_uf or 0.0 for u in detalle.desglose),
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
            )
            escribir_celda(
                hoja, fila, columna + 6, sum(u.valor_cuota_pesos or 0 for u in detalle.desglose),
                FORMATO_MONTO_CLP, negrita=True, color_relleno=COLOR_TOTAL,
            )
            columna += len(COLUMNAS_COTIZACION)

    def __escribir_fila_referencia(self, hoja, fila: int, datos: list[DetalleDesglose]) -> None:
        for columna in range(1, len(COLUMNAS_COMPARTIDAS) + 1):
            escribir_celda(
                hoja, fila, columna,
                ETIQUETA_REFERENCIA if columna == 1 else None,
                negrita=True, color_relleno=COLOR_REFERENCIA,
            )

        columna = len(COLUMNAS_COMPARTIDAS) + 1
        for detalle in datos:
            escribir_celda(
                hoja, fila, columna, detalle.totales.prima_afecta,
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            escribir_celda(
                hoja, fila, columna + 1, detalle.totales.prima_excenta,
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            escribir_celda(
                hoja, fila, columna + 2, detalle.totales.prima_neta,
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            escribir_celda(
                hoja, fila, columna + 3, detalle.totales.prima_iva,
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            escribir_celda(
                hoja, fila, columna + 4, detalle.totales.prima_bruta,
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            escribir_celda(
                hoja, fila, columna + 5, detalle.cuota_referencia_uf,
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            escribir_celda(
                hoja, fila, columna + 6, detalle.cuota_referencia_pesos,
                FORMATO_MONTO_CLP, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            columna += len(COLUMNAS_COTIZACION)

    # ------------------------------------------------------------------
    # Comunes
    # ------------------------------------------------------------------

    def __escribir_bloque_encabezado(
        self,
        hoja,
        encabezado: dict,
        cantidad_columnas: int,
        total_monto: float | None = None,
    ) -> None:
        escribir_titulo(hoja, FILA_TITULO, 'Desglose por unidad', cantidad_columnas)

        cliente = encabezado.get('cliente') or '—'
        id_solicitud = encabezado.get('id_solicitud')
        fecha = encabezado.get('fecha')
        texto_fecha = fecha.strftime('%d-%m-%Y') if isinstance(fecha, datetime) else str(fecha or '—')

        escribir_linea_informativa(
            hoja,
            FILA_INFORMACION,
            f'Cliente: {cliente}   ·   Solicitud N° {id_solicitud}   ·   Generado: {texto_fecha}',
            cantidad_columnas,
        )

        monto = encabezado.get('monto_asegurado_total') if total_monto is None else total_monto

        escribir_linea_informativa(
            hoja,
            FILA_RESUMEN,
            (
                f'Unidades: {encabezado.get("cantidad_unidades", 0)}'
                f'   ·   Monto asegurado total: {monto} UF'
                f'   ·   Cuotas: {encabezado.get("cantidad_cuotas", 0)}'
                f'   ·   Valor UF: ${encabezado.get("valor_uf")}'
            ),
            cantidad_columnas,
        )

    @staticmethod
    def __ajustar_anchos(hoja, anchos: list[int]) -> None:
        for columna, ancho in enumerate(anchos, start=1):
            hoja.column_dimensions[get_column_letter(columna)].width = ancho

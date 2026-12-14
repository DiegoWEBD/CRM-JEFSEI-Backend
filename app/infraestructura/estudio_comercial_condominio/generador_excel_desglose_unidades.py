from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from openpyxl import Workbook
from openpyxl.utils import get_column_letter

from app.dominio.cotizacion.cotizacion import Cotizacion
from app.dominio.cotizacion.opcion_cobertura import INCENDIO, INCENDIO_SISMO, OpcionCobertura
from app.dominio.estudio_comercial.desglose_unidades.desglose_unidad import DesgloseUnidad
from app.dominio.estudio_comercial.desglose_unidades.totales_prima import TotalesPrima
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

# Hoja por cada opción de cobertura. Los nombres son fijos y menores a los
# 31 caracteres que permite Excel.
HOJAS_COBERTURA = (
    (INCENDIO, 'Incendio'),
    (INCENDIO_SISMO, 'Incendio + Sismo'),
)

# Hoja «Prorrateo metros cuadrados»
COLUMNAS_PRORRATEO = (
    'Unidad',
    'Prorrateo (m²)',
    'Monto de reconstrucción (UF)',
    'Monto asegurado sugerido (UF)',
    'Monto asegurado (UF)',
)

# Hojas de cobertura
COLUMNAS_COMPARTIDAS = (
    'Unidad',
    'Monto asegurado (UF)',
    'Prorrateo por monto asegurado',
)

COLUMNAS_COTIZACION = (
    'Prima bruta (UF)',
    'Valor cuota (UF)',
    'Valor cuota (CLP)',
)

ETIQUETA_TOTALES = 'TOTAL'
ETIQUETA_REFERENCIA = 'TOTALES COTIZACIÓN (referencia)'

FILA_TITULO = 1
FILA_INFORMACION = 2
FILA_RESUMEN = 3
FILA_VACIA = 4


@dataclass
class DetalleDesglose:
    """Desglose por unidad de una opción de cobertura de una cotización."""

    cotizacion: Cotizacion
    opcion: OpcionCobertura
    totales: TotalesPrima
    desglose: list[DesgloseUnidad]
    cuota_referencia_uf: float
    cuota_referencia_pesos: float


class GeneradorExcelDesgloseUnidades:
    """Genera el Excel con el desglose por unidad de una solicitud de unidades.

    Dos hojas de alícuota más una hoja por opción de cobertura: «Incendio» y
    «Incendio + Sismo». Cada hoja de cobertura agrupa a todas las compañías
    que cotizaron esa opción, con su prima bruta repartida y el valor de la
    cuota de cada unidad.

    Solo se listan las unidades no descartadas; los totales suman las unidades
    mostradas.
    """

    def __init__(self, carpeta_base: str = 'documentos/estudios') -> None:
        self.carpeta_base = Path(carpeta_base)

    def generar(
        self,
        id_solicitud: int,
        datos: list[DetalleDesglose],
        encabezado: dict,
    ) -> str:
        # El desglose solo incluye las unidades no descartadas. Cada lista de
        # desglose por opción se filtra igual, conservando el alineamiento
        # posicional entre opciones.
        datos = [
            DetalleDesglose(
                cotizacion=detalle.cotizacion,
                opcion=detalle.opcion,
                totales=detalle.totales,
                desglose=[u for u in detalle.desglose if not u.descartada],
                cuota_referencia_uf=detalle.cuota_referencia_uf,
                cuota_referencia_pesos=detalle.cuota_referencia_pesos,
            )
            for detalle in datos
        ]

        nombre = f'desglose_unidades_solicitud_{id_solicitud}'
        carpeta = self.carpeta_base / nombre
        carpeta.mkdir(parents=True, exist_ok=True)

        libro = Workbook()

        hoja_prorrateo = libro.active
        hoja_prorrateo.title = HOJA_PRORRATEO
        self.__armar_hoja_prorrateo(hoja_prorrateo, datos, encabezado)

        for tipo_cobertura, titulo_hoja in HOJAS_COBERTURA:
            detalles = [d for d in datos if d.opcion.tipo_cobertura == tipo_cobertura]

            if not detalles:
                continue

            hoja = libro.create_sheet(titulo_hoja)
            self.__armar_hoja_cobertura(hoja, detalles, encabezado)

        ruta = carpeta / f'{nombre}.xlsx'
        libro.save(ruta)

        return str(ruta)

    # ------------------------------------------------------------------
    # Hoja «Prorrateo metros cuadrados»
    # ------------------------------------------------------------------

    def __armar_hoja_prorrateo(self, hoja, datos: list[DetalleDesglose], encabezado: dict) -> None:
        cantidad_columnas = len(COLUMNAS_PRORRATEO)
        self.__escribir_bloque_encabezado(hoja, encabezado, cantidad_columnas)

        fila_encabezados = FILA_VACIA + 1
        for columna, texto in enumerate(COLUMNAS_PRORRATEO, start=1):
            escribir_encabezado(hoja, fila_encabezados, columna, texto)

        unidades = datos[0].desglose if datos else []
        fila = fila_encabezados + 1

        for indice, unidad in enumerate(unidades):
            self.__escribir_fila_prorrateo(hoja, fila + indice, unidad, indice)

        self.__escribir_totales_prorrateo(hoja, fila + len(unidades), unidades)

        hoja.freeze_panes = hoja.cell(row=fila_encabezados + 1, column=1)
        self.__ajustar_anchos(hoja, cantidad_columnas, (18, 18, 26, 26, 22))

    def __escribir_fila_prorrateo(self, hoja, fila: int, unidad: DesgloseUnidad, indice: int) -> None:
        relleno = 'F7F9FC' if indice % 2 == 0 else None

        escribir_celda(hoja, fila, 1, unidad.identificador_unidad, negrita=True, color_relleno=relleno)
        escribir_celda(hoja, fila, 2, unidad.prorrateo, FORMATO_PRORRATEO, color_relleno=relleno)
        escribir_celda(hoja, fila, 3, unidad.monto_reconstruccion, FORMATO_MONTO_UF, color_relleno=relleno)
        escribir_celda(hoja, fila, 4, unidad.monto_asegurado_sugerido, FORMATO_MONTO_UF, color_relleno=relleno)
        escribir_celda(hoja, fila, 5, unidad.monto_asegurado, FORMATO_MONTO_UF, color_relleno=relleno)

    def __escribir_totales_prorrateo(self, hoja, fila: int, unidades: list[DesgloseUnidad]) -> None:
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
    # Hoja por opción de cobertura
    # ------------------------------------------------------------------

    def __armar_hoja_cobertura(self, hoja, datos: list[DetalleDesglose], encabezado: dict) -> None:
        cantidad_compartidas = len(COLUMNAS_COMPARTIDAS)
        cantidad_columnas = cantidad_compartidas + len(datos) * len(COLUMNAS_COTIZACION)

        self.__escribir_bloque_encabezado(hoja, encabezado, cantidad_columnas)

        fila_grupos = FILA_VACIA + 1
        fila_encabezados = fila_grupos + 1

        escribir_grupo(
            hoja, fila_grupos, 1, cantidad_compartidas, 'Unidades', COLORES_GRUPO[0]
        )

        for indice, detalle in enumerate(datos):
            inicio = cantidad_compartidas + 1 + indice * len(COLUMNAS_COTIZACION)
            fin = inicio + len(COLUMNAS_COTIZACION) - 1
            escribir_grupo(
                hoja,
                fila_grupos,
                inicio,
                fin,
                detalle.cotizacion.company.nombre.upper(),
                COLORES_GRUPO[(indice + 1) % len(COLORES_GRUPO)],
            )

        encabezados = list(COLUMNAS_COMPARTIDAS)
        for _ in datos:
            encabezados.extend(COLUMNAS_COTIZACION)

        for columna, texto in enumerate(encabezados, start=1):
            escribir_encabezado(hoja, fila_encabezados, columna, texto)

        unidades = datos[0].desglose if datos else []
        fila = fila_encabezados + 1

        for indice, unidad in enumerate(unidades):
            filas_opcion = [detalle.desglose[indice] for detalle in datos]
            self.__escribir_fila_unidad(hoja, fila + indice, unidad, filas_opcion, indice)

        fila_totales = fila + len(unidades)
        self.__escribir_fila_totales(hoja, fila_totales, datos)
        self.__escribir_fila_referencia(hoja, fila_totales + 1, datos)

        hoja.freeze_panes = hoja.cell(row=fila_encabezados + 1, column=1)
        self.__ajustar_anchos(hoja, cantidad_columnas, (18, 22, 26))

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
                fila_opcion.prima_bruta,
                FORMATO_MONTO_UF, color_relleno=relleno,
            )
            escribir_celda(
                hoja, fila, columna + 1,
                fila_opcion.valor_cuota_uf,
                FORMATO_MONTO_UF, color_relleno=relleno,
            )
            escribir_celda(
                hoja, fila, columna + 2,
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
                hoja, fila, columna, sum(u.prima_bruta for u in detalle.desglose),
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
            )
            escribir_celda(
                hoja, fila, columna + 1, sum(u.valor_cuota_uf or 0.0 for u in detalle.desglose),
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_TOTAL,
            )
            escribir_celda(
                hoja, fila, columna + 2, sum(u.valor_cuota_pesos or 0 for u in detalle.desglose),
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
                hoja, fila, columna, detalle.totales.prima_bruta,
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            escribir_celda(
                hoja, fila, columna + 1, detalle.cuota_referencia_uf,
                FORMATO_MONTO_UF, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            escribir_celda(
                hoja, fila, columna + 2, detalle.cuota_referencia_pesos,
                FORMATO_MONTO_CLP, negrita=True, color_relleno=COLOR_REFERENCIA,
            )
            columna += len(COLUMNAS_COTIZACION)

    # ------------------------------------------------------------------
    # Comunes
    # ------------------------------------------------------------------

    def __escribir_bloque_encabezado(self, hoja, encabezado: dict, cantidad_columnas: int) -> None:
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

        escribir_linea_informativa(
            hoja,
            FILA_RESUMEN,
            (
                f'Unidades: {encabezado.get("cantidad_unidades", 0)}'
                f'   ·   Monto asegurado total: {encabezado.get("monto_asegurado_total")} UF'
                f'   ·   Cuotas: {encabezado.get("cantidad_cuotas", 0)}'
                f'   ·   Valor UF: ${encabezado.get("valor_uf")}'
            ),
            cantidad_columnas,
        )

    @staticmethod
    def __numero(valor, decimales: int = 3) -> str:
        if valor is None:
            return '—'
        return f'{valor:,.{decimales}f}'.replace(',', '.')

    @staticmethod
    def __ajustar_anchos(hoja, cantidad_columnas: int, anchos: tuple[int, ...]) -> None:
        for columna in range(1, cantidad_columnas + 1):
            hoja.column_dimensions[get_column_letter(columna)].width = anchos[
                min(columna - 1, len(anchos) - 1)
            ]

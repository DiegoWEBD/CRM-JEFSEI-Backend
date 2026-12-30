from typing import Literal

from pydantic import BaseModel, Field


class GenerarDocumentosUnidadesRequest(BaseModel):
    """Parámetros para generar el paquete de documentos de unidades.

    Genera en una sola operación el estudio (PPT por escenario) y el desglose por
    unidad (Excel), y los devuelve empaquetados en un ZIP con carpetas separadas.
    """

    id_proceso_comercial: int
    id_solicitud: int
    ids_cotizacion: list[int]
    cantidad_cuotas: int
    valor_uf: float
    # 'colectiva' (por defecto) o 'individual'. En el individual se aplica la
    # prima neta minima configurada por compania sobre cada unidad.
    tipo_seguro: Literal['colectiva', 'individual'] = 'colectiva'
    usar_monto_sugerido: bool = True
    usar_monto_personalizado: bool = False
    montos_ejemplo: list[float] = Field(default_factory=list)

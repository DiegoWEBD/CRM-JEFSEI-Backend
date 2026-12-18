from typing import Literal

from pydantic import BaseModel


class ArmarEstudioUnidadesRequest(BaseModel):
    id_proceso_comercial: int
    ids_cotizacion: list[int]
    cantidad_cuotas: int
    valor_uf: float
    # 'colectiva' (por defecto) o 'individual'. En el individual se aplica la
    # prima neta minima configurada por compania sobre cada unidad.
    tipo_seguro: Literal['colectiva', 'individual'] = 'colectiva'

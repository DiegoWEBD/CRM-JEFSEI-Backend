from typing import Literal

from pydantic import BaseModel, Field


class GenerarDesgloseUnidadesRequest(BaseModel):
    """Solicitud del Excel de desglose por unidad de una solicitud de unidades.

    `tipo_seguro` distingue el seguro colectivo del individual: en el individual
    se aplica la prima neta minima configurada por compania sobre cada unidad.

    La configuracion de montos genera una hoja por opcion en el Excel. El
    selector `usar_monto_sugerido` agrega la hoja «Monto sugerido»; cada valor de
    `montos_ejemplo` (total en UF) agrega su propia hoja, repartido entre las
    unidades por el prorrateo del monto sugerido. Ambos pueden convivir.
    """

    id_solicitud: int
    ids_cotizacion: list[int]
    cantidad_cuotas: int
    valor_uf: float
    tipo_seguro: Literal['colectiva', 'individual'] = 'colectiva'
    usar_monto_sugerido: bool = True
    montos_ejemplo: list[float] = Field(default_factory=list)

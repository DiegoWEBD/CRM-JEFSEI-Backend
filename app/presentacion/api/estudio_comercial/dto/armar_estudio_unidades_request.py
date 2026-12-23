from typing import Literal

from pydantic import BaseModel, Field


class ArmarEstudioUnidadesRequest(BaseModel):
    """Parámetros para armar el estudio PPT de unidades.

    La configuración de montos genera un PPT por escenario (igual que el desglose
    Excel): `usar_monto_sugerido` agrega el escenario sugerido, `usar_monto_personalizado`
    el personalizado (monto efectivo por unidad) y cada valor de `montos_ejemplo`
    (total en UF) agrega el suyo repartido por el prorrateo del monto sugerido.
    """

    id_proceso_comercial: int
    ids_cotizacion: list[int]
    cantidad_cuotas: int
    valor_uf: float
    # 'colectiva' (por defecto) o 'individual'. En el individual se aplica la
    # prima neta minima configurada por compania sobre cada unidad.
    tipo_seguro: Literal['colectiva', 'individual'] = 'colectiva'
    usar_monto_sugerido: bool = True
    usar_monto_personalizado: bool = False
    montos_ejemplo: list[float] = Field(default_factory=list)

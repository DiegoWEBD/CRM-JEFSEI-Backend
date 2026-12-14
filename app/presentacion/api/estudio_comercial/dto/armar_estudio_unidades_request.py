from pydantic import BaseModel


class ArmarEstudioUnidadesRequest(BaseModel):
    id_proceso_comercial: int
    ids_cotizacion: list[int]
    cantidad_cuotas: int
    valor_uf: float
    corredora: str = ''

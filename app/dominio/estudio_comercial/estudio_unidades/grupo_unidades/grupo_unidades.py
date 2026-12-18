from app.dominio.estudio_comercial.estudio_unidades.prima_company.prima_company import PrimaCompany


class GrupoUnidades:
    """Unidades agrupadas por monto asegurado (UF)."""

    def __init__(
        self,
        monto_asegurado: float,
        cantidad_unidades: int,
        monto_total_uf: float,
        monto_total_pesos: float,
        prorrateo_pago: float,
    ) -> None:
        self.monto_asegurado = monto_asegurado
        self.cantidad_unidades = cantidad_unidades
        self.monto_total_uf = monto_total_uf
        self.monto_total_pesos = monto_total_pesos
        self.prorrateo_pago = prorrateo_pago
        self.primas: list[PrimaCompany] = []
        self.m2_maximo: float = 0.0
        self.costo_reconstruccion_maximo: float = 0.0

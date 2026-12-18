class ValorizacionUnidades:
    """Valorización del metro cuadrado y del total asegurado."""

    def __init__(
        self,
        uf_por_metro_cuadrado: float,
        metros_cuadrados: float,
        valor_reconstruccion: float,
        monto_asegurado_total_uf: float,
        monto_asegurado_total_pesos: float,
        monto_asegurado_sugerido_total: float,
    ) -> None:
        self.uf_por_metro_cuadrado = uf_por_metro_cuadrado
        self.metros_cuadrados = metros_cuadrados
        self.valor_reconstruccion = valor_reconstruccion
        self.monto_asegurado_total_uf = monto_asegurado_total_uf
        self.monto_asegurado_total_pesos = monto_asegurado_total_pesos
        self.monto_asegurado_sugerido_total = monto_asegurado_sugerido_total

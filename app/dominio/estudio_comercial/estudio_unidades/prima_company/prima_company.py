class PrimaCompany:
    """Prima y cuotas de una compañía para un grupo de unidades por monto."""

    def __init__(
        self,
        id_company: int,
        nombre_company: str,
        tipo_cobertura: str,
        etiqueta_cobertura: str,
        prima_anual_uf: float,
        cuota_uf: float,
        cuota_pesos: float,
        prima_anual_unidad_uf: float,
        cuota_unidad_uf: float,
        cuota_unidad_pesos: float,
    ) -> None:
        self.id_company = id_company
        self.nombre_company = nombre_company
        self.tipo_cobertura = tipo_cobertura
        self.etiqueta_cobertura = etiqueta_cobertura
        self.prima_anual_uf = prima_anual_uf
        self.cuota_uf = cuota_uf
        self.cuota_pesos = cuota_pesos
        self.prima_anual_unidad_uf = prima_anual_unidad_uf
        self.cuota_unidad_uf = cuota_unidad_uf
        self.cuota_unidad_pesos = cuota_unidad_pesos

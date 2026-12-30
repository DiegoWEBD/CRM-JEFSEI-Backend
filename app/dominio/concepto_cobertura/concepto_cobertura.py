class ConceptoCobertura:
    def __init__(self, id: int, nombre: str, orden: int, nota: str | None = None):
        self.id = id
        self.nombre = nombre
        self.orden = orden
        self.nota = nota


class ConceptoCoberturaProductoCompany:
    def __init__(
        self,
        id_producto: int,
        id_company_seguro: int,
        id_concepto: int,
        valor: str,
        deducible: str | None = None,
    ):
        self.id_producto = id_producto
        self.id_company_seguro = id_company_seguro
        self.id_concepto = id_concepto
        self.valor = valor
        self.deducible = deducible

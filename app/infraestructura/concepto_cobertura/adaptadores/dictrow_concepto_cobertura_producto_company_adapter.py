from psycopg.rows import DictRow

from app.dominio.concepto_cobertura.concepto_cobertura import ConceptoCoberturaProductoCompany


class DictRowConceptoCoberturaProductoCompanyAdapter:
    def __init__(self, row: DictRow) -> None:
        self.row = row

    def to_concepto_cobertura_producto_company(self) -> ConceptoCoberturaProductoCompany:
        return ConceptoCoberturaProductoCompany(
            id_producto=self.row['id_producto'],
            id_company_seguro=self.row['id_company_seguro'],
            id_concepto=self.row['id_concepto'],
            valor=self.row['valor'],
            deducible=self.row['deducible'],
        )

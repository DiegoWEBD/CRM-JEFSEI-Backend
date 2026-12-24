from psycopg.rows import DictRow

from app.dominio.concepto_cobertura.concepto_cobertura import ConceptoCobertura


class DictRowConceptoCoberturaAdapter:
    def __init__(self, row: DictRow) -> None:
        self.row = row

    def to_concepto_cobertura(self) -> ConceptoCobertura:
        return ConceptoCobertura(
            id=self.row['id'],
            nombre=self.row['nombre'],
            orden=self.row['orden'],
            nota=self.row['nota'],
        )

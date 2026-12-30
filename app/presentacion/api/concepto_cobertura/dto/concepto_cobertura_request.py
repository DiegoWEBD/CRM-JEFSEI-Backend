from pydantic import BaseModel


class ConceptoCoberturaValorRequest(BaseModel):
    id_concepto: int
    valor: str
    deducible: str | None = None


class ActualizarConceptosCoberturaProductoCompanyRequest(BaseModel):
    valores: list[ConceptoCoberturaValorRequest]

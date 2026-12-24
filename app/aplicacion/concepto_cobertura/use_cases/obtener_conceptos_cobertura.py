from app.dominio.concepto_cobertura.concepto_cobertura import ConceptoCobertura
from app.dominio.concepto_cobertura.repositorio_concepto_cobertura import (
    RepositorioConceptoCobertura,
)


class ObtenerConceptosCoberturaUseCase:
    def __init__(self, repositorio: RepositorioConceptoCobertura):
        self.repositorio = repositorio

    def ejecutar(self) -> list[ConceptoCobertura]:
        return self.repositorio.obtener_conceptos()

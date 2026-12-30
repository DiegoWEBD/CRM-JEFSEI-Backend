from abc import ABC, abstractmethod

from app.dominio.concepto_cobertura.concepto_cobertura import (
    ConceptoCobertura,
    ConceptoCoberturaProductoCompany,
)


class RepositorioConceptoCobertura(ABC):

    @abstractmethod
    def obtener_conceptos(self) -> list[ConceptoCobertura]:
        pass

    @abstractmethod
    def obtener_por_producto_company(
        self, id_company_seguro: int, id_producto: int
    ) -> list[ConceptoCoberturaProductoCompany]:
        pass

    @abstractmethod
    def reemplazar_por_producto_company(
        self,
        id_company_seguro: int,
        id_producto: int,
        valores: list[tuple[int, str, str | None]],
    ) -> None:
        """Reemplaza los valores de la combinacion producto-compania.

        `valores` es una lista de tuplas (id_concepto, valor, deducible).
        """
        pass

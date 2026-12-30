from app.dominio.company_seguros.repositorio_company_seguros import RepositorioCompanySeguros
from app.dominio.concepto_cobertura.concepto_cobertura import ConceptoCoberturaProductoCompany
from app.dominio.concepto_cobertura.repositorio_concepto_cobertura import (
    RepositorioConceptoCobertura,
)
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.producto.repositorio_producto import RepositorioProducto


class ObtenerConceptosCoberturaProductoCompanyUseCase:
    def __init__(
        self,
        repositorio_conceptos: RepositorioConceptoCobertura,
        repositorio_company_seguros: RepositorioCompanySeguros,
        repositorio_productos: RepositorioProducto,
    ):
        self.repositorio_conceptos = repositorio_conceptos
        self.repositorio_company_seguros = repositorio_company_seguros
        self.repositorio_productos = repositorio_productos

    def ejecutar(self, id_company: int, id_producto: int) -> list[ConceptoCoberturaProductoCompany]:
        company = self.repositorio_company_seguros.buscar(id_company)
        if company is None:
            raise RecursoNoEncontradoException('Compañía no encontrada')

        producto = self.repositorio_productos.obtener_por_id(id_producto)
        if producto is None:
            raise RecursoNoEncontradoException('Producto no encontrado')

        return self.repositorio_conceptos.obtener_por_producto_company(id_company, id_producto)

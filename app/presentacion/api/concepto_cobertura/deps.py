from app.aplicacion.concepto_cobertura.use_cases.actualizar_conceptos_cobertura_producto_company import (
    ActualizarConceptosCoberturaProductoCompanyUseCase,
)
from app.aplicacion.concepto_cobertura.use_cases.obtener_conceptos_cobertura import (
    ObtenerConceptosCoberturaUseCase,
)
from app.aplicacion.concepto_cobertura.use_cases.obtener_conceptos_cobertura_producto_company import (
    ObtenerConceptosCoberturaProductoCompanyUseCase,
)
from app.infraestructura.company_seguros.repositorio_company_seguros_postgres import (
    RepositorioCompanySegurosPostgres,
)
from app.infraestructura.concepto_cobertura.repositorio_concepto_cobertura_postgres import (
    RepositorioConceptoCoberturaPostgres,
)
from app.infraestructura.producto.repositorio_producto_postgres import (
    RepositorioProductoPostgres,
)


def get_obtener_conceptos_cobertura_use_case() -> ObtenerConceptosCoberturaUseCase:
    return ObtenerConceptosCoberturaUseCase(RepositorioConceptoCoberturaPostgres())


def get_obtener_conceptos_cobertura_producto_company_use_case() -> ObtenerConceptosCoberturaProductoCompanyUseCase:
    return ObtenerConceptosCoberturaProductoCompanyUseCase(
        repositorio_conceptos=RepositorioConceptoCoberturaPostgres(),
        repositorio_company_seguros=RepositorioCompanySegurosPostgres(),
        repositorio_productos=RepositorioProductoPostgres(),
    )


def get_actualizar_conceptos_cobertura_producto_company_use_case() -> ActualizarConceptosCoberturaProductoCompanyUseCase:
    return ActualizarConceptosCoberturaProductoCompanyUseCase(
        repositorio_conceptos=RepositorioConceptoCoberturaPostgres(),
        repositorio_company_seguros=RepositorioCompanySegurosPostgres(),
        repositorio_productos=RepositorioProductoPostgres(),
    )

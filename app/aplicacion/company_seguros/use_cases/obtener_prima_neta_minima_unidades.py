from app.dominio.company_seguros.repositorio_company_seguros import RepositorioCompanySeguros
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException


class ObtenerPrimaNetaMinimaUnidadesUseCase:
    """Devuelve la prima neta minima (UF) del seguro individual de unidades de una compania.

    `None` cuando la compania no define minimo.
    """

    def __init__(self, repositorio_company_seguros: RepositorioCompanySeguros):
        self.repositorio_company_seguros = repositorio_company_seguros

    def ejecutar(self, id_company: int) -> float | None:
        company = self.repositorio_company_seguros.buscar(id_company)

        if company is None:
            raise RecursoNoEncontradoException("Compania no encontrada")

        return self.repositorio_company_seguros.obtener_prima_neta_minima_unidades(id_company)

from app.dominio.company_seguros.repositorio_company_seguros import RepositorioCompanySeguros
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.presentacion.api.exceptions.bad_request_exception import BadRequestException


class ActualizarPrimaNetaMinimaUnidadesUseCase:
    """Guarda la prima neta minima (UF) del seguro individual de unidades de una compania.

    Con `prima_neta_minima` en `None` se elimina la configuracion y la compania
    deja de aplicar piso de prima neta. El mismo valor aplica por igual a las
    opciones de cobertura Incendio e Incendio + Sismo.
    """

    def __init__(self, repositorio_company_seguros: RepositorioCompanySeguros):
        self.repositorio_company_seguros = repositorio_company_seguros

    def ejecutar(self, id_company: int, prima_neta_minima: float | None) -> None:
        company = self.repositorio_company_seguros.buscar(id_company)

        if company is None:
            raise RecursoNoEncontradoException("Compania no encontrada")

        if prima_neta_minima is not None and prima_neta_minima <= 0:
            raise BadRequestException("La prima neta minima debe ser mayor a 0")

        self.repositorio_company_seguros.actualizar_prima_neta_minima_unidades(
            id_company, prima_neta_minima
        )

from app.dominio.company_seguros.repositorio_company_seguros import RepositorioCompanySeguros
from app.dominio.concepto_cobertura.repositorio_concepto_cobertura import (
    RepositorioConceptoCobertura,
)
from app.dominio.exceptions.recurso_no_encontrado import RecursoNoEncontradoException
from app.dominio.producto.repositorio_producto import RepositorioProducto
from app.presentacion.api.exceptions.bad_request_exception import BadRequestException


class ActualizarConceptosCoberturaProductoCompanyUseCase:
    def __init__(
        self,
        repositorio_conceptos: RepositorioConceptoCobertura,
        repositorio_company_seguros: RepositorioCompanySeguros,
        repositorio_productos: RepositorioProducto,
    ):
        self.repositorio_conceptos = repositorio_conceptos
        self.repositorio_company_seguros = repositorio_company_seguros
        self.repositorio_productos = repositorio_productos

    def ejecutar(self, id_company: int, id_producto: int, valores: list[dict]) -> None:
        company = self.repositorio_company_seguros.buscar(id_company)
        if company is None:
            raise RecursoNoEncontradoException('Compañía no encontrada')

        producto = self.repositorio_productos.obtener_por_id(id_producto)
        if producto is None:
            raise RecursoNoEncontradoException('Producto no encontrado')

        conceptos = self.repositorio_conceptos.obtener_conceptos()
        ids_conceptos_validos = {c.id for c in conceptos}

        normalizados: list[tuple[int, str, str | None]] = []
        ids_vistos: set[int] = []
        for item in valores:
            id_concepto = item.get('id_concepto')
            valor = item.get('valor')
            deducible = item.get('deducible')

            if not isinstance(id_concepto, int) or isinstance(id_concepto, bool):
                raise BadRequestException('El id_concepto debe ser un entero')
            if id_concepto not in ids_conceptos_validos:
                raise BadRequestException(f'Concepto de cobertura no válido: {id_concepto}')
            if id_concepto in ids_vistos:
                raise BadRequestException('No se puede repetir el mismo concepto de cobertura')
            ids_vistos.append(id_concepto)

            if valor is None or (isinstance(valor, str) and not valor.strip()):
                # Sin valor: se omite esta cobertura para la combinaci?n.
                continue

            if not isinstance(valor, str):
                raise BadRequestException('El valor de la cobertura debe ser texto')

            if deducible is not None:
                if not isinstance(deducible, str):
                    raise BadRequestException('El deducible debe ser texto')
                deducible = deducible.strip() or None

            normalizados.append((id_concepto, valor.strip(), deducible))

        self.repositorio_conceptos.reemplazar_por_producto_company(
            id_company,
            id_producto,
            normalizados,
        )

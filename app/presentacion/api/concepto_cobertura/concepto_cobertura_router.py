from fastapi import APIRouter, Depends, status

from app.aplicacion.concepto_cobertura.use_cases.obtener_conceptos_cobertura import (
    ObtenerConceptosCoberturaUseCase,
)
from app.presentacion.api.auth.dependencias.permisos_requeridos import permisos_requeridos
from app.presentacion.api.concepto_cobertura.deps import (
    get_obtener_conceptos_cobertura_use_case,
)


router = APIRouter(prefix='/conceptos-cobertura', tags=['Conceptos Cobertura'])


@router.get('/', status_code=status.HTTP_200_OK)
def obtener_conceptos_cobertura(
    _ = Depends(permisos_requeridos('VER_COMPANIES')),
    use_case: ObtenerConceptosCoberturaUseCase = Depends(get_obtener_conceptos_cobertura_use_case),
):
    conceptos = use_case.ejecutar()
    return {
        'data': [
            {
                'id': c.id,
                'nombre': c.nombre,
                'orden': c.orden,
                'nota': c.nota,
            }
            for c in conceptos
        ]
    }

from fastapi import APIRouter, Depends, Request, status

from app.aplicacion.seguridad.use_cases.guardar_configuracion_seguridad import GuardarConfiguracionSeguridadUseCase
from app.aplicacion.seguridad.use_cases.obtener_configuracion_seguridad import ObtenerConfiguracionSeguridadUseCase
from app.dominio.seguridad.configuracion_seguridad import ConfiguracionSeguridad
from app.dominio.usuario.usuario import Usuario
from app.presentacion.api.auditoria.lib.construir_contexto_peticion import construir_contexto_peticion
from app.presentacion.api.auth.dependencias.permisos_requeridos import permisos_requeridos
from app.presentacion.api.configuracion_seguridad.deps import get_guardar_configuracion_seguridad_use_case, get_obtener_configuracion_seguridad_use_case
from app.presentacion.api.configuracion_seguridad.dto.configuracion_seguridad_json import ConfiguracionSeguridadJson
from app.presentacion.api.configuracion_seguridad.dto.guardar_configuracion_seguridad_request import GuardarConfiguracionSeguridadRequest

router = APIRouter(prefix='/configuracion-seguridad', tags=['Configuración de seguridad'])


def _a_json(configuracion: ConfiguracionSeguridad) -> ConfiguracionSeguridadJson:
    return ConfiguracionSeguridadJson(
        vigencia_password_valor=configuracion.vigencia_password_valor,
        vigencia_password_unidad=configuracion.vigencia_password_unidad,
        actualizado_por=configuracion.actualizado_por,
        actualizado_en=(
            configuracion.actualizado_en.isoformat()
            if configuracion.actualizado_en
            else None
        ),
    )


@router.get('/', status_code=status.HTTP_200_OK)
def obtener_configuracion_seguridad(
    _ = Depends(permisos_requeridos('ADMINISTRAR_POLITICA_PASSWORD')),
    use_case: ObtenerConfiguracionSeguridadUseCase = Depends(get_obtener_configuracion_seguridad_use_case)
):
    configuracion = use_case.ejecutar()

    return {
        'data': _a_json(configuracion)
    }


@router.put('/', status_code=status.HTTP_200_OK)
def guardar_configuracion_seguridad(
    request: GuardarConfiguracionSeguridadRequest,
    http_request: Request,
    usuario: Usuario = Depends(permisos_requeridos('ADMINISTRAR_POLITICA_PASSWORD')),
    use_case: GuardarConfiguracionSeguridadUseCase = Depends(get_guardar_configuracion_seguridad_use_case)
):
    use_case.ejecutar(
        vigencia_password_valor=request.vigencia_password_valor,
        vigencia_password_unidad=request.vigencia_password_unidad,
        usuario_ejecutor=usuario,
        contexto=construir_contexto_peticion(http_request),
    )

    return {
        'message': 'Política de contraseñas actualizada correctamente'
    }

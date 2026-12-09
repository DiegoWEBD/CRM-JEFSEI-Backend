import math
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from app.aplicacion.recordatorio.use_cases.obtener_proximo_contacto import ObtenerProximoContactoUseCase
from app.aplicacion.usuario.use_cases.actualizar_perfil import ActualizarPerfilUseCase
from app.aplicacion.usuario.use_cases.actualizar_roles_usuario import ActualizarRolesUsuarioUseCase
from app.aplicacion.usuario.use_cases.actualizar_usuario import ActualizarUsuarioUseCase
from app.aplicacion.usuario.use_cases.cambiar_password import CambiarPasswordUseCase
from app.aplicacion.usuario.use_cases.eliminar_usuario import EliminarUsuarioUseCase
from app.aplicacion.usuario.use_cases.forzar_cambio_password import ForzarCambioPasswordUseCase
from app.aplicacion.usuario.use_cases.habilitar_usuario import HabilitarUsuarioUseCase
from app.aplicacion.usuario.use_cases.obtener_usuario import ObtenerUsuarioUseCase
from app.aplicacion.usuario.use_cases.obtener_usuarios import ObtenerUsuariosUseCase
from app.aplicacion.usuario.use_cases.registrar_usuario import RegistrarUsuarioUseCase
from app.aplicacion.usuario.use_cases.restablecer_password_temporal import RestablecerPasswordTemporalUseCase
from app.dominio.usuario.usuario import Usuario
from app.infraestructura.usuario.adaptadores.usuario_json_adapter import UsuarioJsonAdapter
from app.presentacion.api.auditoria.lib.construir_contexto_peticion import construir_contexto_peticion
from app.presentacion.api.auth.dependencias.get_current_user import get_current_user
from app.presentacion.api.auth.dependencias.permisos_requeridos import permisos_requeridos
from app.presentacion.api.auth.reautenticacion import verificar_reautenticacion
from app.presentacion.api.dto.deps import get_paginacion_params
from app.presentacion.api.dto.paginacion_params import PaginacionParams
from app.presentacion.api.recordatorio.dependencias.deps import get_obtener_proximo_contacto_use_case
from app.presentacion.api.usuario.deps import (
    get_actualizar_perfil_use_case,
    get_actualizar_roles_usuario_use_case,
    get_actualizar_usuario_use_case,
    get_cambiar_password_use_case,
    get_eliminar_usuario_use_case,
    get_forzar_cambio_password_use_case,
    get_habilitar_usuario_use_case,
    get_obtener_usuario_use_case,
    get_obtener_usuarios_use_case,
    get_registrar_usuario_use_case,
    get_restablecer_password_temporal_use_case,
)
from app.presentacion.api.usuario.dto.actualizar_perfil_request import ActualizarPerfilRequest
from app.presentacion.api.usuario.dto.actualizar_roles_usuario_request import ActualizarRolesUsuarioRequest
from app.presentacion.api.usuario.dto.actualizar_usuario_request import ActualizarUsuarioRequest
from app.presentacion.api.usuario.dto.cambiar_password_request import CambiarPasswordRequest
from app.presentacion.api.usuario.dto.forzar_cambio_password_request import ForzarCambioPasswordRequest
from app.presentacion.api.usuario.dto.habilitar_usuario_request import HabilitarUsuarioRequest
from app.presentacion.api.usuario.dto.registrar_usuario_request import RegistrarUsuarioRequest
from app.presentacion.api.usuario.dto.usuario_password_temporal_response import (
    RegistrarUsuarioResponse,
    RestablecerPasswordTemporalResponse,
)

router = APIRouter(prefix='/usuarios', tags=['Usuarios'])

@router.get('/', status_code=status.HTTP_200_OK)
def obtener_usuarios(
    _ = Depends(permisos_requeridos('USUARIO_LISTAR')),
    paginacion: PaginacionParams = Depends(get_paginacion_params),
    use_case: ObtenerUsuariosUseCase = Depends(get_obtener_usuarios_use_case)
):
    datos, total = use_case.ejecutar_paginado(
        texto_busqueda=paginacion.texto_busqueda,
        pagina=paginacion.pagina,
        tamano_pagina=paginacion.tamano_pagina,
    )
    total_paginas = math.ceil(total / paginacion.tamano_pagina) if total > 0 else 1

    return {
        'data': [UsuarioJsonAdapter.Adapt(usuario) for usuario in datos],
        'total': total,
        'pagina': paginacion.pagina,
        'tamano_pagina': paginacion.tamano_pagina,
        'total_paginas': total_paginas,
    }

@router.get('/{rut}', status_code = status.HTTP_200_OK)
def obtener_usuario(
    rut: str,
    usuario: Usuario = Depends(permisos_requeridos('USUARIO_LISTAR', 'USUARIO_VER_DETALLE')),
    use_case: ObtenerUsuarioUseCase = Depends(get_obtener_usuario_use_case)
):
    usuario_obtenido = use_case.ejecutar(
        rut_consultado=rut,
        usuario_accion=usuario
    )

    return {
        'data': UsuarioJsonAdapter.Adapt(usuario_obtenido)
    }


@router.get('/{rut}/recordatorios/proximo-contacto', status_code=status.HTTP_200_OK)
def obtener_proximo_contacto(
    rut: str,
    id_prospecto: int = Query(),
    usuario: Usuario = Depends(permisos_requeridos('GESTIONAR_RECORDATORIO_PROPIO', 'GESTIONAR_RECORDATORIO_GLOBAL')),
    use_case: ObtenerProximoContactoUseCase = Depends(get_obtener_proximo_contacto_use_case),
):
    recordatorio = use_case.ejecutar(usuario=usuario, rut_objetivo=rut, id_prospecto=id_prospecto)
    return {'data': recordatorio}


@router.post('/', status_code = status.HTTP_201_CREATED, response_model=RegistrarUsuarioResponse)
def registrar_usuario(
    request: RegistrarUsuarioRequest,
    _ = Depends(permisos_requeridos('USUARIO_CREAR')),
    use_case: RegistrarUsuarioUseCase = Depends(get_registrar_usuario_use_case)
):
    registrado, contrasena_temporal = use_case.ejecutar(
        rut=request.rut,
        nombre=request.nombre,
        correo=request.correo,
        telefono=request.telefono,
        id_sucursal=request.id_sucursal,
        meta_mensual_uf=request.meta_mensual_uf,
        porcentaje_comision=request.porcentaje_comision,
    )

    if not registrado:
        raise HTTPException(
            status_code=400,
            detail='Error al registrar el usuario'
        )

    return RegistrarUsuarioResponse(
        message='Usuario registrado correctamente',
        contrasena_temporal=contrasena_temporal,
    )


@router.put('/{rut}', status_code=status.HTTP_200_OK)
def actualizar_usuario(
    rut: str,
    request: ActualizarUsuarioRequest,
    _ = Depends(permisos_requeridos('USUARIO_EDITAR_DATOS')),
    use_case: ActualizarUsuarioUseCase = Depends(get_actualizar_usuario_use_case)
):
    actualizado = use_case.ejecutar(
        rut=rut,
        nombre=request.nombre,
        correo=request.correo,
        telefono=request.telefono,
        id_sucursal=request.id_sucursal,
        meta_mensual_uf=request.meta_mensual_uf,
        porcentaje_comision=request.porcentaje_comision,
    )

    if not actualizado:
        raise HTTPException(
            status_code=400,
            detail='Error al actualizar el usuario'
        )

    return {
        'message': 'Usuario actualizado correctamente'
    }


@router.patch('/{rut}', status_code=status.HTTP_200_OK)
def actualizar_perfil(
    rut: str,
    request: ActualizarPerfilRequest,
    http_request: Request,
    usuario: Usuario = Depends(get_current_user),
    use_case: ActualizarPerfilUseCase = Depends(get_actualizar_perfil_use_case)
):
    # Self-service: cada usuario solo actualiza su propio perfil
    if usuario.rut != rut:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Solo puede actualizar su propio perfil'
        )

    actualizado = use_case.ejecutar(
        rut=rut,
        nombre=request.nombre,
        contexto=construir_contexto_peticion(http_request),
    )

    if not actualizado:
        raise HTTPException(
            status_code=400,
            detail='Error al actualizar el perfil'
        )

    return {
        'message': 'Perfil actualizado correctamente'
    }


@router.patch('/{rut}/habilitado', status_code=status.HTTP_200_OK)
def habilitar_usuario(
    rut: str,
    request: HabilitarUsuarioRequest,
    http_request: Request,
    usuario: Usuario = Depends(permisos_requeridos('USUARIO_HABILITAR')),
    use_case: HabilitarUsuarioUseCase = Depends(get_habilitar_usuario_use_case)
):
    actualizado = use_case.ejecutar(
        rut=rut,
        habilitado=request.habilitado,
        usuario_ejecutor_rut=usuario.rut,
        usuario_ejecutor_nombre=usuario.nombre,
        contexto=construir_contexto_peticion(http_request),
    )

    if not actualizado:
        raise HTTPException(
            status_code=400,
            detail='Error al cambiar el estado del usuario'
        )

    return {
        'message': (
            'Usuario habilitado correctamente'
            if request.habilitado
            else 'Usuario deshabilitado correctamente'
        )
    }


@router.put('/{rut}/password', status_code=status.HTTP_200_OK)
def cambiar_password(
    rut: str,
    request: CambiarPasswordRequest,
    http_request: Request,
    usuario: Usuario = Depends(get_current_user),
    use_case: CambiarPasswordUseCase = Depends(get_cambiar_password_use_case)
):
    # Self-service: cada usuario solo cambia su propia contraseña
    if usuario.rut != rut:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail='Solo puede cambiar su propia contraseña'
        )

    sid = getattr(http_request.state, 'sid', None)
    sesion_id_actual = UUID(sid) if sid else None

    actualizado = use_case.ejecutar(
        rut=rut,
        password_actual=request.password_actual,
        password_nueva=request.password_nueva,
        sesion_id_actual=sesion_id_actual,
        contexto=construir_contexto_peticion(http_request),
    )

    if not actualizado:
        raise HTTPException(
            status_code=400,
            detail='Error al cambiar la contraseña'
        )

    return {
        'message': 'Contraseña actualizada correctamente'
    }


@router.post(
    '/{rut}/password-temporal',
    status_code=status.HTTP_200_OK,
    response_model=RestablecerPasswordTemporalResponse,
)
def restablecer_password_temporal(
    rut: str,
    http_request: Request,
    usuario: Usuario = Depends(permisos_requeridos('USUARIO_RESTABLECER_PASSWORD')),
    use_case: RestablecerPasswordTemporalUseCase = Depends(get_restablecer_password_temporal_use_case)
):
    ok, contrasena_temporal = use_case.ejecutar(
        rut=rut,
        usuario_ejecutor_rut=usuario.rut,
        usuario_ejecutor_nombre=usuario.nombre,
        contexto=construir_contexto_peticion(http_request),
    )

    if not ok:
        raise HTTPException(
            status_code=400,
            detail='Error al restablecer la contraseña'
        )

    return RestablecerPasswordTemporalResponse(
        message='Contraseña temporal generada. Se mostrará una sola vez.',
        contrasena_temporal=contrasena_temporal,
    )


@router.post('/{rut}/forzar-cambio-password', status_code=status.HTTP_200_OK)
def forzar_cambio_password(
    rut: str,
    request: ForzarCambioPasswordRequest,
    http_request: Request,
    usuario: Usuario = Depends(permisos_requeridos('ADMINISTRAR_POLITICA_PASSWORD')),
    use_case: ForzarCambioPasswordUseCase = Depends(get_forzar_cambio_password_use_case)
):
    actualizado = use_case.ejecutar(
        rut=rut,
        obligatorio=request.obligatorio,
        usuario_ejecutor=usuario,
        contexto=construir_contexto_peticion(http_request),
    )

    if not actualizado:
        raise HTTPException(
            status_code=400,
            detail='Error al actualizar la obligación de cambio de contraseña'
        )

    return {
        'message': (
            'Se forzó el cambio de contraseña del usuario'
            if request.obligatorio
            else 'Se quitó la obligación de cambio de contraseña'
        )
    }


@router.put('/{rut}/roles', status_code=status.HTTP_200_OK)
def actualizar_roles_usuario(
    rut: str,
    request: ActualizarRolesUsuarioRequest,
    http_request: Request,
    usuario: Usuario = Depends(permisos_requeridos('USUARIO_ASIGNAR_ROLES')),
    use_case: ActualizarRolesUsuarioUseCase = Depends(get_actualizar_roles_usuario_use_case)
):
    # L-10: cambiar roles es una acción sensible → exige reautenticación.
    verificar_reautenticacion(usuario, request.contrasena_reautenticacion)

    actualizado = use_case.ejecutar(
        rut=rut,
        codigo_roles=request.codigo_roles,
        usuario_ejecutor=usuario,
        contexto=construir_contexto_peticion(http_request),
    )

    if not actualizado:
        raise HTTPException(
            status_code=400,
            detail='Error al actualizar los roles del usuario'
        )

    return {
        'message': 'Roles del usuario actualizados correctamente'
    }


@router.delete('/{rut}', status_code=status.HTTP_200_OK)
def eliminar_usuario(
    rut: str,
    usuario: Usuario = Depends(permisos_requeridos('USUARIO_ELIMINAR')),
    use_case: EliminarUsuarioUseCase = Depends(get_eliminar_usuario_use_case)
):
    use_case.ejecutar(rut, usuario_ejecutor_rut=usuario.rut)

    return {
        'message': 'Usuario eliminado correctamente'
    }
